import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
AGENT_ROOT = ROOT / "agent"
BACKEND_ROOT = ROOT / "backend"
sys.path.insert(0, str(AGENT_ROOT))

RESULTS: dict[str, dict] = {}
EVAL_PORT = "8011"


def load_scenarios() -> list[dict]:
    raw = yaml.safe_load((Path(__file__).parent / "scenarios.yaml").read_text())
    if not isinstance(raw, list) or len(raw) != 40:
        raise RuntimeError("evals/scenarios.yaml must contain 40 scenarios.")
    return raw


def _env_file() -> dict[str, str]:
    path = ROOT / ".env"
    if not path.is_file():
        pytest.exit(".env is missing. Run make init-env and fill in the keys.", returncode=1)
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _redact(text: str, env: dict[str, str]) -> str:
    redacted = text
    for key in (
        "POSTGRES_PASSWORD",
        "CLINIC_API_TOKEN",
        "DJANGO_SECRET_KEY",
        "DJANGO_SUPERUSER_PASSWORD",
        "OPENAI_API_KEY",
        "LIVEKIT_API_SECRET",
        "LANGFUSE_SECRET_KEY",
    ):
        secret = env.get(key, "")
        if secret:
            redacted = redacted.replace(secret, "**********")
    return redacted


def _child_env(source: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    env.update(source)
    env["POSTGRES_HOST"] = "127.0.0.1"
    env["POSTGRES_PORT"] = "5433"
    env["POSTGRES_DB"] = "frontdesk_eval"
    env["DJANGO_SETTINGS_MODULE"] = "config.settings"
    return env


def _run(args: list[str], env: dict[str, str]) -> None:
    completed = subprocess.run(
        ["uv", "run", *args],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        detail = _redact((completed.stderr or completed.stdout)[-2000:], env)
        raise RuntimeError(args[-1] + " failed\n" + detail)


def _ensure_database(env: dict[str, str]) -> None:
    import psycopg
    from psycopg import sql

    try:
        connection = psycopg.connect(
            dbname="postgres",
            user=env["POSTGRES_USER"],
            password=env["POSTGRES_PASSWORD"],
            host="127.0.0.1",
            port=5433,
            connect_timeout=3,
        )
    except Exception as exc:
        raise RuntimeError(
            "Postgres is not reachable at 127.0.0.1:5433. Start it with make up. " + type(exc).__name__
        ) from None
    connection.autocommit = True
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", ("frontdesk_eval",))
        if cursor.fetchone() is None:
            cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier("frontdesk_eval")))
    connection.close()


def _wait_for_health(process: subprocess.Popen[str], env: dict[str, str]) -> None:
    deadline = time.time() + 45
    url = f"http://127.0.0.1:{EVAL_PORT}/api/health"
    while time.time() < deadline:
        if process.poll() is not None:
            error = process.stderr.read() if process.stderr else ""
            raise RuntimeError("eval server exited\n" + _redact(error[-2000:], env))
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.4)
    process.terminate()
    raise RuntimeError("The eval clinic API did not become healthy.")


@pytest.fixture(scope="session")
def clinic():
    source = _env_file()
    model = source.get("EVAL_LLM_MODEL", "")
    key = source.get("OPENAI_API_KEY", "")
    if not model or model == "changeme":
        pytest.fail("Set EVAL_LLM_MODEL in .env to a small OpenAI text model.")
    if not key or "changeme" in key:
        pytest.fail("Set OPENAI_API_KEY in .env before running evals.")
    _ensure_database(source)
    env = _child_env(source)
    _run(["python", "manage.py", "migrate"], env)
    process = subprocess.Popen(
        ["uv", "run", "python", "manage.py", "runserver", f"127.0.0.1:{EVAL_PORT}", "--noreload"],
        cwd=BACKEND_ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_health(process, env)
        yield {
            "base_url": f"http://127.0.0.1:{EVAL_PORT}/api",
            "token": source["CLINIC_API_TOKEN"],
            "env": env,
            "model": model,
            "api_key": key,
            "clinic_name": source.get("CLINIC_NAME", "Maple Grove Family Dental"),
            "timezone": source.get("CLINIC_TIMEZONE", "America/New_York"),
        }
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


@pytest.fixture
def fresh(clinic):
    _run(["python", "manage.py", "flush", "--no-input"], clinic["env"])
    _run(["python", "manage.py", "seed"], clinic["env"])
    return clinic


def pytest_generate_tests(metafunc) -> None:
    if "scenario" in metafunc.fixturenames:
        scenarios = load_scenarios()
        metafunc.parametrize("scenario", scenarios, ids=[item["id"] for item in scenarios])


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if "scenario" not in getattr(item, "fixturenames", []):
        return
    scenario = item.callspec.params.get("scenario") if hasattr(item, "callspec") else None
    if not isinstance(scenario, dict):
        return
    if report.when == "call" or (report.when == "setup" and not report.passed):
        RESULTS[scenario["id"]] = {
            "id": scenario["id"],
            "category": scenario["category"],
            "passed": bool(report.passed),
        }


def pytest_sessionfinish(session, exitstatus) -> None:
    output = Path(__file__).parent / "output" / "results.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(list(RESULTS.values()), indent=2))
