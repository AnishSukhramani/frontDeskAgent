from typing import Any

from django.utils import timezone

from clinic.db.writer import Actor, WriteAction, write
from clinic.errors import ClinicError
from clinic.models import CallLog, CallOutcome, Patient


def start_call(*, session_id: str, langfuse_trace_id: str, actor: Actor) -> CallLog:
    existing = CallLog.objects.filter(session_id=session_id).first()
    if existing is not None:
        return existing
    return write(
        WriteAction.START_CALL,
        {
            "session_id": session_id,
            "started_at": timezone.now(),
            "langfuse_trace_id": langfuse_trace_id,
        },
        actor,
    )


def end_call(
    *,
    session_id: str,
    outcome: str,
    summary: str,
    patient_id: int | None,
    langfuse_trace_id: str,
    actor: Actor,
) -> CallLog:
    if outcome not in CallOutcome.values:
        raise ClinicError("invalid_input", "That call outcome is not recognized.")
    if patient_id is not None and not Patient.objects.filter(pk=patient_id).exists():
        raise ClinicError("patient_not_found", "No patient matches that record.", 404)
    existing = CallLog.objects.filter(session_id=session_id).first()
    if existing is not None and existing.ended_at is not None:
        return existing
    return write(
        WriteAction.END_CALL,
        {
            "session_id": session_id,
            "outcome": outcome,
            "summary": summary,
            "patient_id": patient_id,
            "langfuse_trace_id": langfuse_trace_id,
            "ended_at": timezone.now(),
        },
        actor,
    )


def call_payload(call: CallLog) -> dict[str, Any]:
    return {
        "session_id": call.session_id,
        "started_at": call.started_at.isoformat(),
        "ended_at": call.ended_at.isoformat() if call.ended_at else None,
        "outcome": call.outcome,
        "summary": call.summary,
        "patient_id": call.patient_id,
        "langfuse_trace_id": call.langfuse_trace_id,
    }
