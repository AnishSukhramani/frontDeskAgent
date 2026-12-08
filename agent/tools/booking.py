from livekit.agents import RunContext, function_tool

from orchestration.state import CallState
from tools.support import dump, failure, perform, success
from tools.validation import (
    not_verified_message,
    parse_positive_int,
    validate_iso_datetime,
    validate_reason,
)


async def run_find_appointments(state: CallState) -> dict:
    async def action() -> dict:
        if state.patient_id is None:
            return failure("not_verified", not_verified_message())
        body = await state.api.appointments(state.patient_id)
        return success(appointments=body.get("appointments", []))

    return await perform(state, "find_appointments", {}, action)


async def run_book_appointment(state: CallState, slot_start: str, provider_id: int, reason: str) -> dict:
    async def action() -> dict:
        if state.patient_id is None:
            return failure("not_verified", not_verified_message())
        time_error = validate_iso_datetime(slot_start)
        if time_error:
            return failure("invalid_input", time_error)
        parsed_id, id_error = parse_positive_int(provider_id, "provider_id")
        if id_error or parsed_id is None:
            return failure("invalid_input", id_error or "provider_id must be a positive number.")
        reason_error = validate_reason(reason)
        if reason_error:
            return failure("invalid_input", reason_error)
        body = await state.api.book(
            patient_id=state.patient_id,
            provider_id=parsed_id,
            start=slot_start.strip(),
            reason=reason.strip(),
        )
        appointment = body["appointment"]
        return success(
            appointment_id=appointment["id"],
            provider_id=appointment["provider_id"],
            provider_name=appointment["provider_name"],
            start=appointment["start"],
            end=appointment["end"],
            reason=appointment["reason"],
            status=appointment["status"],
        )

    return await perform(
        state,
        "book_appointment",
        {"slot_start": slot_start, "provider_id": provider_id, "reason": reason},
        action,
    )


async def run_reschedule_appointment(state: CallState, appointment_id: int, new_start: str) -> dict:
    async def action() -> dict:
        if state.patient_id is None:
            return failure("not_verified", not_verified_message())
        parsed_id, id_error = parse_positive_int(appointment_id, "appointment_id")
        if id_error or parsed_id is None:
            return failure("invalid_input", id_error or "appointment_id must be a positive number.")
        time_error = validate_iso_datetime(new_start)
        if time_error:
            return failure("invalid_input", time_error)
        body = await state.api.reschedule(
            appointment_id=parsed_id,
            patient_id=state.patient_id,
            new_start=new_start.strip(),
        )
        appointment = body["appointment"]
        return success(
            appointment_id=appointment["id"],
            start=appointment["start"],
            end=appointment["end"],
            provider_name=appointment["provider_name"],
            status=appointment["status"],
            rescheduled_from=appointment_id,
        )

    return await perform(
        state,
        "reschedule_appointment",
        {"appointment_id": appointment_id, "new_start": new_start},
        action,
    )


async def run_cancel_appointment(state: CallState, appointment_id: int) -> dict:
    async def action() -> dict:
        if state.patient_id is None:
            return failure("not_verified", not_verified_message())
        parsed_id, id_error = parse_positive_int(appointment_id, "appointment_id")
        if id_error or parsed_id is None:
            return failure("invalid_input", id_error or "appointment_id must be a positive number.")
        body = await state.api.cancel(appointment_id=parsed_id, patient_id=state.patient_id)
        appointment = body["appointment"]
        return success(
            appointment_id=appointment["id"],
            status=appointment["status"],
            start=appointment["start"],
            provider_name=appointment["provider_name"],
        )

    return await perform(state, "cancel_appointment", {"appointment_id": appointment_id}, action)


@function_tool
async def find_appointments(ctx: RunContext) -> str:
    """List the verified caller's upcoming booked appointments."""
    return dump(await run_find_appointments(ctx.userdata))


@function_tool
async def book_appointment(ctx: RunContext, slot_start: str, provider_id: int, reason: str) -> str:
    """Book a slot that check_availability returned, after the caller confirms it.

    Args:
        slot_start: Slot start timestamp copied from check_availability.
        provider_id: Provider id copied from that same slot.
        reason: Short reason for the visit, such as cleaning.
    """
    return dump(await run_book_appointment(ctx.userdata, slot_start, provider_id, reason))


@function_tool
async def reschedule_appointment(ctx: RunContext, appointment_id: int, new_start: str) -> str:
    """Move one of the verified caller's appointments after they confirm the new slot.

    Args:
        appointment_id: Appointment id from find_appointments or a previous booking.
        new_start: New slot start timestamp copied from check_availability.
    """
    return dump(await run_reschedule_appointment(ctx.userdata, appointment_id, new_start))


@function_tool
async def cancel_appointment(ctx: RunContext, appointment_id: int) -> str:
    """Cancel one of the verified caller's appointments after they confirm.

    Args:
        appointment_id: Appointment id from find_appointments or a previous booking.
    """
    return dump(await run_cancel_appointment(ctx.userdata, appointment_id))
