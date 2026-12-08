from livekit.agents import RunContext, function_tool

from orchestration.state import CallState
from tools.support import dump, failure, perform, success
from tools.validation import validate_outcome, validate_summary


async def run_end_call(state: CallState, outcome: str, summary: str) -> dict:
    async def action() -> dict:
        if state.ended:
            return failure("invalid_input", "This call is already closed.")
        outcome_error = validate_outcome(outcome)
        if outcome_error:
            return failure("invalid_input", outcome_error)
        summary_error = validate_summary(summary)
        if summary_error:
            return failure("invalid_input", summary_error)
        await state.api.end_call(
            session_id=state.session_id,
            outcome=outcome,
            summary=(summary or "").strip(),
            patient_id=state.patient_id,
            langfuse_trace_id=state.trace_id,
        )
        state.ended = True
        state.outcome = outcome
        return success(outcome=outcome)

    return await perform(state, "end_call", {"outcome": outcome, "summary": summary}, action)


@function_tool
async def end_call(ctx: RunContext, outcome: str, summary: str) -> str:
    """Close the call once, after the caller's request is finished.

    Args:
        outcome: booked, rescheduled, cancelled, handoff, or info_only.
        summary: One sentence describing what happened.
    """
    return dump(await run_end_call(ctx.userdata, outcome, summary))
