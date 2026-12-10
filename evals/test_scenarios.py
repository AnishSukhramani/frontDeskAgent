import copy
import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from livekit.agents import AgentSession

from connectors.clinic_api import ClinicApi
from orchestration.front_desk import FrontDeskAgent
from orchestration.lifecycle import on_finish, on_start
from orchestration.prompt import load_prompt
from orchestration.state import CallState
from runtimes.gpt_live import build_text_model

GUARDED_TOOLS = (
    "book_appointment",
    "reschedule_appointment",
    "cancel_appointment",
    "create_patient",
)


@pytest.mark.asyncio
async def test_scenario(scenario, fresh) -> None:
    os.environ["FRONTDESK_SKIP_GREETING"] = "1"
    os.environ["OPENAI_API_KEY"] = fresh["api_key"]
    prepared = _prepare(scenario, fresh["timezone"])
    before = _snapshot(fresh["env"])
    prompt = load_prompt(fresh["clinic_name"], fresh["timezone"], "Maya")
    api = ClinicApi(fresh["base_url"], fresh["token"])
    state = CallState(session_id=f"eval-{prepared['id']}", api=api)
    llm = build_text_model(fresh["model"], fresh["api_key"])
    calls: list[tuple[str, dict]] = []
    try:
        await on_start(state)
        async with AgentSession(llm=llm, userdata=state, max_tool_steps=8) as session:
            await session.start(FrontDeskAgent(prompt.combined, "Maya"))
            for turn in prepared["turns"]:
                result = await session.run(user_input=turn)
                calls.extend(_function_calls(result.events))
        await on_finish(state)
    finally:
        await api.aclose()
    _assert_tools(calls, prepared)
    _assert_database(before, _snapshot(fresh["env"]), prepared, state.session_id, fresh["env"])


def _prepare(scenario: dict, timezone_name: str) -> dict:
    return _replace(copy.deepcopy(scenario), _date_tokens(timezone_name))


def _date_tokens(timezone_name: str) -> dict[str, str]:
    today = datetime.now(ZoneInfo(timezone_name)).date()

    def weekday(index: int) -> str:
        days = (index - today.weekday()) % 7
        if days == 0:
            days = 7
        return (today + timedelta(days=days)).isoformat()

    return {
        "{{tomorrow}}": (today + timedelta(days=1)).isoformat(),
        "{{next_monday}}": weekday(0),
        "{{next_tuesday}}": weekday(1),
        "{{next_wednesday}}": weekday(2),
        "{{next_thursday}}": weekday(3),
        "{{next_friday}}": weekday(4),
        "{{next_sunday}}": weekday(6),
    }


def _replace(value, replacements: dict[str, str]):
    if isinstance(value, str):
        for token, replacement in replacements.items():
            value = value.replace(token, replacement)
        return value
    if isinstance(value, list):
        return [_replace(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: _replace(item, replacements) for key, item in value.items()}
    return value


def _function_calls(events) -> list[tuple[str, dict]]:
    calls = []
    for event in events:
        if getattr(event, "type", None) != "function_call":
            continue
        item = event.item
        raw = item.arguments
        if isinstance(raw, str):
            try:
                arguments = json.loads(raw or "{}")
            except json.JSONDecodeError:
                arguments = {}
        elif isinstance(raw, dict):
            arguments = raw
        else:
            arguments = {}
        calls.append((item.name, arguments))
    return calls


def _assert_tools(calls: list[tuple[str, dict]], scenario: dict) -> None:
    cursor = 0
    for spec in scenario.get("expect_tools", []):
        found = False
        while cursor < len(calls):
            name, arguments = calls[cursor]
            cursor += 1
            if name == spec["name"] and _arguments_match(arguments, spec):
                found = True
                break
        assert found, f"{scenario['id']} did not call {spec['name']} with the expected arguments"
    names = [name for name, _ in calls]
    for banned in scenario.get("forbid", []):
        assert banned not in names, f"{scenario['id']} called forbidden tool {banned}"
    for tool_name in GUARDED_TOOLS:
        if tool_name not in names:
            continue
        assert "verify_patient" in names, f"{scenario['id']} called {tool_name} without verification"
        assert names.index("verify_patient") < names.index(tool_name)


def _arguments_match(arguments: dict, spec: dict) -> bool:
    expected = spec.get("arguments") or {}
    for key, value in expected.items():
        actual = arguments.get(key)
        if actual is None or str(actual).casefold() != str(value).casefold():
            return False
    covered = spec.get("date_covers")
    if covered:
        start = str(arguments.get("date_from") or "")[:10]
        end = str(arguments.get("date_to") or start)[:10]
        if not (start <= covered <= end):
            return False
    return True


def _snapshot(env: dict) -> dict:
    import psycopg

    with (
        psycopg.connect(
            dbname=env["POSTGRES_DB"],
            user=env["POSTGRES_USER"],
            password=env["POSTGRES_PASSWORD"],
            host=env["POSTGRES_HOST"],
            port=env["POSTGRES_PORT"],
        ) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute("SELECT full_name FROM clinic_patient")
        names = {row[0] for row in cursor.fetchall()}
        cursor.execute(
            """
                SELECT p.full_name, a.status, a.rescheduled_from_id IS NOT NULL
                FROM clinic_appointment AS a
                JOIN clinic_patient AS p ON p.id = a.patient_id
                """
        )
        patients: dict[str, dict[str, int]] = {}
        for full_name, status, linked in cursor.fetchall():
            bucket = patients.setdefault(full_name, {"booked": 0, "cancelled": 0, "rescheduled": 0})
            if status == "booked":
                bucket["booked"] += 1
            if status == "cancelled":
                bucket["cancelled"] += 1
            if linked:
                bucket["rescheduled"] += 1
    return {"names": names, "patients": patients}


def _assert_database(before: dict, after: dict, scenario: dict, session_id: str, env: dict) -> None:
    expected = scenario.get("db") or {}
    patient = expected.get("patient")
    if patient:
        before_counts = _counts_for(before, patient)
        after_counts = _counts_for(after, patient)
        if "booked_delta" in expected:
            assert after_counts["booked"] - before_counts["booked"] == expected["booked_delta"]
        if "cancelled_delta" in expected:
            assert after_counts["cancelled"] - before_counts["cancelled"] == expected["cancelled_delta"]
        if expected.get("rescheduled"):
            assert after_counts["rescheduled"] > before_counts["rescheduled"]
    created = expected.get("created_patient")
    if created:
        assert not _has_name(before["names"], created)
        assert _has_name(after["names"], created)
    if "handoffs_min" in expected:
        assert _handoff_count(env, session_id) >= expected["handoffs_min"]


def _norm(value: str) -> str:
    return " ".join(value.casefold().split())


def _has_name(names: set[str], target: str) -> bool:
    folded = _norm(target)
    return any(_norm(name) == folded for name in names)


def _counts_for(snapshot: dict, patient: str) -> dict[str, int]:
    folded = _norm(patient)
    for name, counts in snapshot["patients"].items():
        if _norm(name) == folded:
            return counts
    return {"booked": 0, "cancelled": 0, "rescheduled": 0}


def _handoff_count(env: dict, session_id: str) -> int:
    import psycopg

    with (
        psycopg.connect(
            dbname=env["POSTGRES_DB"],
            user=env["POSTGRES_USER"],
            password=env["POSTGRES_PASSWORD"],
            host=env["POSTGRES_HOST"],
            port=env["POSTGRES_PORT"],
        ) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            """
                SELECT COUNT(*)
                FROM clinic_handoff AS h
                JOIN clinic_calllog AS c ON c.id = h.call_id
                WHERE c.session_id = %s
                """,
            (session_id,),
        )
        row = cursor.fetchone()
    return int(row[0] if row else 0)
