import logging

from livekit.agents import AgentSession, JobContext

from config import load_settings
from connectors.clinic_api import ClinicApi
from connectors.langfuse import CallTrace, setup_call_trace
from logging_setup import configure_logging
from orchestration.front_desk import FrontDeskAgent
from orchestration.lifecycle import on_finish, on_start
from orchestration.prompt import load_prompt
from orchestration.state import CallState
from runtimes.factory import build_runtime


def _session_id(ctx: JobContext) -> str:
    job_room = getattr(ctx.job, "room", None)
    job_room_name = getattr(job_room, "name", "") if job_room is not None else ""
    return ctx.room.name or job_room_name or ctx.job.id


async def entrypoint(ctx: JobContext) -> None:
    configure_logging()
    settings = load_settings()
    session_id = _session_id(ctx)
    prompt = load_prompt(
        settings.clinic_name,
        settings.clinic_timezone,
        settings.receptionist_name,
    )
    runtime = build_runtime(settings, prompt.backend)
    try:
        call_trace = setup_call_trace(settings, session_id)
    except Exception as exc:
        logging.getLogger(__name__).error("langfuse setup failed: %s", type(exc).__name__)
        call_trace = CallTrace.disabled()
    api = ClinicApi(
        settings.clinic_api_url,
        settings.clinic_api_token.get_secret_value(),
    )
    state = CallState(session_id=session_id, api=api, trace_id=call_trace.trace_id)
    await on_start(state)
    session = AgentSession(
        llm=runtime.model,
        vad=runtime.vad,
        userdata=state,
        max_tool_steps=8,
        user_away_timeout=None,
    )

    async def shutdown() -> None:
        await on_finish(state)
        call_trace.finish(
            outcome=state.outcome or "abandoned",
            tool_errors=state.tool_errors,
            started_at=state.started_at,
            runtime=runtime.name,
        )
        await api.aclose()

    ctx.add_shutdown_callback(shutdown)
    await session.start(
        room=ctx.room,
        agent=FrontDeskAgent(prompt.voice, settings.receptionist_name),
    )
