import logging

from orchestration.state import CallState

logger = logging.getLogger(__name__)


async def on_start(state: CallState) -> None:
    try:
        await state.api.start_call(state.session_id, state.trace_id)
    except Exception as exc:
        state.tool_errors += 1
        logger.error("call start failed: %s", type(exc).__name__)


async def on_finish(state: CallState) -> None:
    if state.ended:
        return
    try:
        await state.api.end_call(
            session_id=state.session_id,
            outcome="abandoned",
            summary="The call ended before a summary was saved.",
            patient_id=state.patient_id,
            langfuse_trace_id=state.trace_id,
        )
        state.ended = True
        state.outcome = "abandoned"
    except Exception as exc:
        state.tool_errors += 1
        logger.error("abandoned call log failed: %s", type(exc).__name__)
