from datetime import date
from typing import Any

from clinic.db.writer import Actor, WriteAction, write
from clinic.errors import ClinicError
from clinic.models import Patient


def normalize_name(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def verify_patient(*, full_name: str, date_of_birth: date) -> Patient:
    target = normalize_name(full_name)
    if not target:
        raise ClinicError("invalid_input", "A full name is required.")
    matches = [patient for patient in Patient.objects.all() if normalize_name(patient.full_name) == target]
    if not matches:
        raise ClinicError("patient_not_found", "No patient matches that name and date of birth.", 404)
    exact = [patient for patient in matches if patient.date_of_birth == date_of_birth]
    if not exact:
        raise ClinicError("dob_mismatch", "The date of birth does not match the record for that name.", 409)
    return exact[0]


def create_patient(*, full_name: str, date_of_birth: date, phone: str, actor: Actor) -> Patient:
    try:
        return verify_patient(full_name=full_name, date_of_birth=date_of_birth)
    except ClinicError as exc:
        if exc.code != "patient_not_found":
            raise
    return write(
        WriteAction.CREATE_PATIENT,
        {"full_name": full_name, "date_of_birth": date_of_birth, "phone": phone},
        actor,
    )


def patient_payload(patient: Patient) -> dict[str, Any]:
    return {
        "id": patient.id,
        "full_name": patient.full_name,
        "date_of_birth": patient.date_of_birth.isoformat(),
        "phone": patient.phone,
    }
