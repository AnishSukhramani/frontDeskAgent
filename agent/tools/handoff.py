from livekit.agents import RunContext, function_tool

from orchestration.state import CallState
from tools.support import dump, failure, perform, success
from tools.validation import validate_phone, validate_reason


async def run_handoff(state: CallState, reason: str, callback_number: str) -> dict:
    async def action() -> dict:
        reason_error = validate_reason(reason)
        if reason_error:
            return failure("invalid_input", reason_error)
        phone_error = validate_phone(callback_number)
        if phone_error:
            return failure("invalid_input", phone_error)
        body = await state.api.handoff(
            session_id=state.session_id,
            reason=reason.strip(),
            callback_number=callback_number.strip(),
        )
        handoff = body["handoff"]
        return success(
            handoff_id=handoff["id"],
            status=handoff["status"],
            message="A staff member will call the caller back.",
        )

    return await perform(
        state,
        "handoff_to_human",
        {"reason": reason, "callback_number": callback_number},
        action,
    )


@function_tool
async def handoff_to_human(ctx: RunContext, reason: str, callback_number: str) -> str:
    """Ask the clinic staff to call the caller back.

    Args:
        reason: Why a person is needed. Use emergency when the caller needs urgent medical help.
        callback_number: Phone number the staff should call.
    """
    return dump(await run_handoff(ctx.userdata, reason, callback_number))
