from datetime import date, datetime, timedelta
from typing import Any

from django.conf import settings
from django.utils import timezone

from clinic.db.writer import Actor, WriteAction, write
from clinic.errors import ClinicError
from clinic.models import Appointment, AppointmentStatus, Patient, Provider
from clinic.rules import clinic_zone, ensure_bookable, iter_slot_bounds, to_local_iso


def appointment_payload(appointment: Appointment) -> dict[str, Any]:
    zone = settings.CLINIC_TIMEZONE
    return {
        "id": appointment.id,
        "patient_id": appointment.patient_id,
        "provider_id": appointment.provider_id,
        "provider_name": appointment.provider.name,
        "specialty": appointment.provider.specialty,
        "start": to_local_iso(appointment.start, zone),
        "end": to_local_iso(appointment.end, zone),
        "reason": appointment.reason,
        "status": appointment.status,
    }


def slot_payload(provider: Provider, start: datetime, end: datetime) -> dict[str, Any]:
    zone = settings.CLINIC_TIMEZONE
    return {
        "provider_id": provider.id,
        "provider_name": provider.name,
        "specialty": provider.specialty,
        "start": to_local_iso(start, zone),
        "end": to_local_iso(end, zone),
    }


def _providers(*, provider_id: int | None, provider_name: str | None, specialty: str | None) -> list[Provider]:
    if provider_id is None and not provider_name and not specialty:
        raise ClinicError("invalid_input", "Choose a provider or a specialty.")
    queryset = Provider.objects.filter(active=True)
    if provider_id is not None:
        queryset = queryset.filter(pk=provider_id)
    if provider_name:
        queryset = queryset.filter(name__iexact=provider_name.strip())
    if specialty:
        queryset = queryset.filter(specialty__iexact=specialty.strip())
    return list(queryset)


def open_slots(
    *,
    provider_id: int | None,
    provider_name: str | None,
    specialty: str | None,
    date_from: date,
    date_to: date,
    limit: int = 3,
) -> list[dict[str, Any]]:
    if date_to < date_from:
        raise ClinicError("invalid_input", "date_to must be on or after date_from.")
    if (date_to - date_from).days > 31:
        raise ClinicError("invalid_input", "Ask for at most 31 days at a time.")
    providers = _providers(provider_id=provider_id, provider_name=provider_name, specialty=specialty)
    if not providers:
        return []
    zone_name = settings.CLINIC_TIMEZONE
    zone = clinic_zone(zone_name)
    range_start = datetime(date_from.year, date_from.month, date_from.day, tzinfo=zone)
    range_end = datetime(date_to.year, date_to.month, date_to.day, tzinfo=zone) + timedelta(days=1)
    busy = set(
        Appointment.objects.filter(
            provider__in=providers,
            status=AppointmentStatus.BOOKED,
            start__gte=range_start,
            start__lt=range_end,
        ).values_list("provider_id", "start")
    )
    now = timezone.now()
    found: list[tuple[datetime, dict[str, Any]]] = []
    day = date_from
    while day <= date_to:
        for provider in providers:
            for start, end in iter_slot_bounds(
                working_hours=provider.working_hours,
                slot_minutes=provider.slot_minutes,
                day=day,
                timezone_name=zone_name,
            ):
                if start <= now or (provider.id, start) in busy:
                    continue
                found.append((start, slot_payload(provider, start, end)))
        day += timedelta(days=1)
    found.sort(key=lambda item: (item[0], item[1]["provider_name"]))
    return [payload for _, payload in found[:limit]]


def upcoming_appointments(*, patient_id: int) -> list[dict[str, Any]]:
    try:
        Patient.objects.get(pk=patient_id)
    except Patient.DoesNotExist as exc:
        raise ClinicError("patient_not_found", "No patient matches that record.", 404) from exc
    now = timezone.now()
    rows = (
        Appointment.objects.filter(
            patient_id=patient_id,
            status=AppointmentStatus.BOOKED,
            start__gte=now,
        )
        .select_related("provider", "patient")
        .order_by("start")[:10]
    )
    return [appointment_payload(row) for row in rows]


def book_appointment(
    *,
    patient_id: int,
    provider_id: int,
    start: datetime,
    reason: str,
    actor: Actor,
) -> Appointment:
    try:
        patient = Patient.objects.get(pk=patient_id)
        provider = Provider.objects.get(pk=provider_id, active=True)
    except Patient.DoesNotExist as exc:
        raise ClinicError("patient_not_found", "No patient matches that record.", 404) from exc
    except Provider.DoesNotExist as exc:
        raise ClinicError("invalid_input", "That provider is not available.") from exc
    start_utc, end_utc = ensure_bookable(
        working_hours=provider.working_hours,
        slot_minutes=provider.slot_minutes,
        start=start,
        timezone_name=settings.CLINIC_TIMEZONE,
    )
    appointment = write(
        WriteAction.BOOK,
        {
            "patient_id": patient.id,
            "provider_id": provider.id,
            "start": start_utc,
            "end": end_utc,
            "reason": (reason or "General visit")[:500],
        },
        actor,
    )
    return Appointment.objects.select_related("provider", "patient").get(pk=appointment.pk)


def reschedule_appointment(
    *,
    appointment_id: int,
    patient_id: int,
    new_start: datetime,
    actor: Actor,
) -> Appointment:
    try:
        current = Appointment.objects.select_related("provider").get(pk=appointment_id)
    except Appointment.DoesNotExist as exc:
        raise ClinicError("appointment_not_found", "That appointment was not found.", 404) from exc
    if current.status != AppointmentStatus.BOOKED:
        raise ClinicError("appointment_not_found", "That appointment is not active.", 404)
    if current.patient_id != patient_id:
        raise ClinicError(
            "not_patients_appointment",
            "That appointment belongs to a different patient.",
            409,
        )
    ensure_bookable(
        working_hours=current.provider.working_hours,
        slot_minutes=current.provider.slot_minutes,
        start=new_start,
        timezone_name=settings.CLINIC_TIMEZONE,
    )
    moved = write(
        WriteAction.RESCHEDULE,
        {"appointment_id": current.id, "patient_id": patient_id, "new_start": new_start},
        actor,
    )
    return Appointment.objects.select_related("provider", "patient").get(pk=moved.pk)


def cancel_appointment(*, appointment_id: int, patient_id: int, actor: Actor) -> Appointment:
    cancelled = write(
        WriteAction.CANCEL,
        {"appointment_id": appointment_id, "patient_id": patient_id},
        actor,
    )
    return Appointment.objects.select_related("provider", "patient").get(pk=cancelled.pk)
