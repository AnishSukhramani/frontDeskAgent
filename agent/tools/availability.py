from livekit.agents import RunContext, function_tool

from orchestration.state import CallState
from tools.support import dump, failure, perform, success
from tools.validation import validate_iso_date


async def run_check_availability(
    state: CallState,
    date_from: str,
    date_to: str,
    specialty: str | None = None,
    provider: str | None = None,
) -> dict:
    async def action() -> dict:
        if not (specialty or "").strip() and not (provider or "").strip():
            return failure("invalid_input", "Ask for a specialty or a provider.")
        start_error = validate_iso_date(date_from)
        end_error = validate_iso_date(date_to)
        if start_error or end_error:
            return failure("invalid_input", start_error or end_error or "Use YYYY-MM-DD.")
        body = await state.api.availability(
            date_from=date_from.strip(),
            date_to=date_to.strip(),
            specialty=(specialty or "").strip() or None,
            provider=(provider or "").strip() or None,
        )
        return success(slots=body.get("slots", []))

    return await perform(
        state,
        "check_availability",
        {
            "date_from": date_from,
            "date_to": date_to,
            "specialty": specialty,
            "provider": provider,
        },
        action,
    )


@function_tool
async def check_availability(
    ctx: RunContext,
    date_from: str,
    date_to: str,
    specialty: str | None = None,
    provider: str | None = None,
) -> str:
    """Find up to three open appointment slots in clinic time.

    Args:
        date_from: First calendar day, YYYY-MM-DD, in the clinic timezone.
        date_to: Last calendar day, YYYY-MM-DD, in the clinic timezone.
        specialty: Clinic specialty, such as General Dentistry. Optional when provider is set.
        provider: Provider name, such as Dr. Elena Vasquez. Optional when specialty is set.
    """
    return dump(await run_check_availability(ctx.userdata, date_from, date_to, specialty, provider))
