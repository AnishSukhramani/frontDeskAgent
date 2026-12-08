from livekit.agents import RunContext, function_tool

from orchestration.state import CallState
from tools.support import dump, failure, perform, success
from tools.validation import validate_full_name, validate_iso_date, validate_phone


async def run_verify_patient(state: CallState, full_name: str, date_of_birth: str) -> dict:
    async def action() -> dict:
        name_error = validate_full_name(full_name)
        if name_error:
            return failure("invalid_input", name_error)
        dob_error = validate_iso_date(date_of_birth)
        if dob_error:
            return failure("invalid_input", dob_error)
        body = await state.api.verify_patient(full_name.strip(), date_of_birth.strip())
        patient = body["patient"]
        state.patient_id = int(patient["id"])
        state.patient_name = str(patient["full_name"])
        return success(
            patient_id=state.patient_id,
            full_name=state.patient_name,
            date_of_birth=patient["date_of_birth"],
        )

    return await perform(
        state,
        "verify_patient",
        {"full_name": full_name, "date_of_birth": date_of_birth},
        action,
    )


async def run_create_patient(state: CallState, full_name: str, date_of_birth: str, phone: str) -> dict:
    async def action() -> dict:
        name_error = validate_full_name(full_name)
        if name_error:
            return failure("invalid_input", name_error)
        dob_error = validate_iso_date(date_of_birth)
        if dob_error:
            return failure("invalid_input", dob_error)
        phone_error = validate_phone(phone)
        if phone_error:
            return failure("invalid_input", phone_error)
        body = await state.api.create_patient(full_name.strip(), date_of_birth.strip(), phone.strip())
        patient = body["patient"]
        state.patient_id = int(patient["id"])
        state.patient_name = str(patient["full_name"])
        return success(
            patient_id=state.patient_id,
            full_name=state.patient_name,
            date_of_birth=patient["date_of_birth"],
            phone=patient["phone"],
        )

    return await perform(
        state,
        "create_patient",
        {"full_name": full_name, "date_of_birth": date_of_birth, "phone": phone},
        action,
    )


@function_tool
async def verify_patient(ctx: RunContext, full_name: str, date_of_birth: str) -> str:
    """Verify the caller before any appointment lookup or change.

    Args:
        full_name: The caller's full name.
        date_of_birth: Date of birth as YYYY-MM-DD.
    """
    return dump(await run_verify_patient(ctx.userdata, full_name, date_of_birth))


@function_tool
async def create_patient(ctx: RunContext, full_name: str, date_of_birth: str, phone: str) -> str:
    """Create a patient after verification returned patient_not_found and the caller agreed.

    Args:
        full_name: The caller's full name.
        date_of_birth: Date of birth as YYYY-MM-DD.
        phone: Callback phone number.
    """
    return dump(await run_create_patient(ctx.userdata, full_name, date_of_birth, phone))
