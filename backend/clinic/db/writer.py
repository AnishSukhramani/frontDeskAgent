from datetime import date, datetime
from enum import StrEnum
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from clinic.errors import ClinicError
from clinic.models import (
    Appointment,
    AppointmentStatus,
    AuditLog,
    CallLog,
    CallOutcome,
    Handoff,
    HandoffStatus,
    Patient,
    Provider,
)
from clinic.rules import ensure_bookable


class Actor(StrEnum):
    AGENT = "agent"
    ADMIN = "admin"
    SEED = "seed"


class WriteAction(StrEnum):
    CREATE_PROVIDER = "create_provider"
    CREATE_PATIENT = "create_patient"
    BOOK = "book"
    RESCHEDULE = "reschedule"
    CANCEL = "cancel"
    CREATE_HANDOFF = "create_handoff"
    CLOSE_HANDOFF = "close_handoff"
    START_CALL = "start_call"
    END_CALL = "end_call"


_SECRET_KEY_PARTS = ("token", "secret", "password", "authorization", "api_key")


def write(action: WriteAction, data: dict[str, Any], actor: Actor) -> Any:
    action = action if isinstance(action, WriteAction) else WriteAction(action)
    actor = actor if isinstance(actor, Actor) else Actor(actor)
    try:
        with transaction.atomic():
            record = _HANDLERS[action](data)
            _audit(action, record, actor, data)
            return record
    except IntegrityError as exc:
        if "uniq_booked_provider_start" in str(exc):
            raise ClinicError("slot_taken", "That time is already booked.", 409) from exc
        raise


def _audit(action: WriteAction, record: Any, actor: Actor, data: dict[str, Any]) -> None:
    entry = AuditLog(
        action=action.value,
        model=record._meta.model_name,
        record_id=str(record.pk),
        actor=actor.value,
        payload=_public_payload(data),
    )
    entry.save()


def _public_payload(data: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for key, value in data.items():
        lowered = key.lower()
        if any(part in lowered for part in _SECRET_KEY_PARTS):
            continue
        payload[key] = _jsonable(value)
    return payload


def _jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    return value


def _timezone_name() -> str:
    from django.conf import settings

    return settings.CLINIC_TIMEZONE


def _create_provider(data: dict[str, Any]) -> Provider:
    provider = Provider(
        name=data["name"].strip(),
        specialty=data["specialty"].strip(),
        working_hours=data["working_hours"],
        slot_minutes=int(data.get("slot_minutes") or 30),
        active=bool(data.get("active", True)),
    )
    provider.save()
    return provider


def _create_patient(data: dict[str, Any]) -> Patient:
    patient = Patient(
        full_name=" ".join(data["full_name"].split()),
        date_of_birth=data["date_of_birth"],
        phone=data["phone"].strip(),
    )
    patient.save()
    return patient


def _book(data: dict[str, Any]) -> Appointment:
    try:
        provider = Provider.objects.select_for_update().get(pk=data["provider_id"], active=True)
        patient = Patient.objects.get(pk=data["patient_id"])
    except Provider.DoesNotExist as exc:
        raise ClinicError("invalid_input", "That provider is not available.") from exc
    except Patient.DoesNotExist as exc:
        raise ClinicError("patient_not_found", "No patient matches that record.", 404) from exc
    start, end = ensure_bookable(
        working_hours=provider.working_hours,
        slot_minutes=provider.slot_minutes,
        start=data["start"],
        timezone_name=_timezone_name(),
        now=timezone.now(),
    )
    if (
        Appointment.objects.select_for_update()
        .filter(
            provider=provider,
            start=start,
            status=AppointmentStatus.BOOKED,
        )
        .exists()
    ):
        raise ClinicError("slot_taken", "That time is already booked.", 409)
    appointment = Appointment(
        patient=patient,
        provider=provider,
        start=start,
        end=end,
        reason=(data.get("reason") or "General visit")[:500],
        status=AppointmentStatus.BOOKED,
    )
    appointment.save()
    return appointment


def _reschedule(data: dict[str, Any]) -> Appointment:
    try:
        current = (
            Appointment.objects.select_for_update().select_related("provider", "patient").get(pk=data["appointment_id"])
        )
    except Appointment.DoesNotExist as exc:
        raise ClinicError("appointment_not_found", "That appointment was not found.", 404) from exc
    if current.status != AppointmentStatus.BOOKED:
        raise ClinicError("appointment_not_found", "That appointment is not active.", 404)
    if current.patient_id != data["patient_id"]:
        raise ClinicError(
            "not_patients_appointment",
            "That appointment belongs to a different patient.",
            409,
        )
    provider = Provider.objects.select_for_update().get(pk=current.provider_id)
    start, end = ensure_bookable(
        working_hours=provider.working_hours,
        slot_minutes=provider.slot_minutes,
        start=data["new_start"],
        timezone_name=_timezone_name(),
        now=timezone.now(),
    )
    if start == current.start:
        raise ClinicError("invalid_input", "Choose a different time to reschedule.")
    if (
        Appointment.objects.select_for_update()
        .filter(provider=provider, start=start, status=AppointmentStatus.BOOKED)
        .exclude(pk=current.pk)
        .exists()
    ):
        raise ClinicError("slot_taken", "That time is already booked.", 409)
    moved = Appointment(
        patient=current.patient,
        provider=provider,
        start=start,
        end=end,
        reason=current.reason,
        status=AppointmentStatus.BOOKED,
        rescheduled_from=current,
    )
    moved.save()
    current.status = AppointmentStatus.CANCELLED
    current.save(update_fields=["status", "updated_at"])
    return moved


def _cancel(data: dict[str, Any]) -> Appointment:
    try:
        appointment = Appointment.objects.select_for_update().get(pk=data["appointment_id"])
    except Appointment.DoesNotExist as exc:
        raise ClinicError("appointment_not_found", "That appointment was not found.", 404) from exc
    if appointment.status != AppointmentStatus.BOOKED:
        raise ClinicError("appointment_not_found", "That appointment is not active.", 404)
    if appointment.patient_id != data["patient_id"]:
        raise ClinicError(
            "not_patients_appointment",
            "That appointment belongs to a different patient.",
            409,
        )
    appointment.status = AppointmentStatus.CANCELLED
    appointment.save(update_fields=["status", "updated_at"])
    return appointment


def _create_handoff(data: dict[str, Any]) -> Handoff:
    try:
        call = CallLog.objects.get(session_id=data["session_id"])
    except CallLog.DoesNotExist as exc:
        raise ClinicError("invalid_input", "No call is open for this session.") from exc
    handoff = Handoff(
        call=call,
        reason=data["reason"].strip(),
        callback_number=data["callback_number"].strip(),
        status=HandoffStatus.OPEN,
    )
    handoff.save()
    return handoff


def _close_handoff(data: dict[str, Any]) -> Handoff:
    try:
        handoff = Handoff.objects.select_for_update().get(pk=data["handoff_id"])
    except Handoff.DoesNotExist as exc:
        raise ClinicError("invalid_input", "That callback request was not found.") from exc
    handoff.status = HandoffStatus.CLOSED
    handoff.save(update_fields=["status"])
    return handoff


def _start_call(data: dict[str, Any]) -> CallLog:
    call = CallLog(
        session_id=data["session_id"],
        started_at=data.get("started_at") or timezone.now(),
        langfuse_trace_id=(data.get("langfuse_trace_id") or "")[:64],
    )
    call.save()
    return call


def _end_call(data: dict[str, Any]) -> CallLog:
    try:
        call = CallLog.objects.select_for_update().get(session_id=data["session_id"])
    except CallLog.DoesNotExist as exc:
        raise ClinicError("invalid_input", "No call is open for this session.") from exc
    if call.ended_at is not None:
        return call
    outcome = data["outcome"]
    if outcome not in CallOutcome.values:
        raise ClinicError("invalid_input", "That call outcome is not recognized.")
    call.ended_at = data.get("ended_at") or timezone.now()
    call.outcome = outcome
    call.summary = (data.get("summary") or "")[:4000]
    patient_id = data.get("patient_id")
    if patient_id:
        call.patient_id = patient_id
    trace_id = data.get("langfuse_trace_id") or ""
    if trace_id:
        call.langfuse_trace_id = trace_id[:64]
    call.save()
    return call


_HANDLERS = {
    WriteAction.CREATE_PROVIDER: _create_provider,
    WriteAction.CREATE_PATIENT: _create_patient,
    WriteAction.BOOK: _book,
    WriteAction.RESCHEDULE: _reschedule,
    WriteAction.CANCEL: _cancel,
    WriteAction.CREATE_HANDOFF: _create_handoff,
    WriteAction.CLOSE_HANDOFF: _close_handoff,
    WriteAction.START_CALL: _start_call,
    WriteAction.END_CALL: _end_call,
}
