from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from clinic.db.writer import Actor
from clinic.errors import ClinicError
from clinic.models import Appointment, AppointmentStatus, AuditLog
from clinic.services.patients import create_patient, verify_patient
from clinic.services.providers import create_provider
from clinic.services.scheduling import book_appointment, open_slots, reschedule_appointment

pytestmark = pytest.mark.django_db

HOURS = {
    "mon": [["09:00", "12:00"], ["13:00", "17:00"]],
    "tue": [["09:00", "12:00"], ["13:00", "17:00"]],
    "wed": [["09:00", "12:00"], ["13:00", "17:00"]],
    "thu": [["09:00", "12:00"], ["13:00", "17:00"]],
    "fri": [["09:00", "12:00"], ["13:00", "17:00"]],
    "sat": [],
    "sun": [],
}
ZONE = ZoneInfo("America/New_York")


def _provider():
    return create_provider(
        name="Dr. Elena Vasquez",
        specialty="General Dentistry",
        working_hours=HOURS,
        slot_minutes=30,
        actor=Actor.SEED,
    )


def _patient(name: str, dob: str = "1990-04-12"):
    return create_patient(
        full_name=name,
        date_of_birth=date.fromisoformat(dob),
        phone="555-010-1001",
        actor=Actor.SEED,
    )


def _monday(hour: int, minute: int = 0, *, future: bool = True) -> datetime:
    day = datetime.now(ZONE).date()
    if future:
        day = day + timedelta(days=21)
        while day.weekday() != 0:
            day += timedelta(days=1)
    else:
        day = day - timedelta(days=21)
        while day.weekday() != 0:
            day -= timedelta(days=1)
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZONE)


def test_double_booking_is_rejected() -> None:
    provider = _provider()
    patient = _patient("Avery Quinn")
    start = _monday(10)
    book_appointment(
        patient_id=patient.id,
        provider_id=provider.id,
        start=start,
        reason="Cleaning",
        actor=Actor.AGENT,
    )
    with pytest.raises(ClinicError) as exc:
        book_appointment(
            patient_id=patient.id,
            provider_id=provider.id,
            start=start,
            reason="Cleaning",
            actor=Actor.AGENT,
        )
    assert exc.value.code == "slot_taken"
    assert Appointment.objects.filter(status=AppointmentStatus.BOOKED).count() == 1
    assert AuditLog.objects.filter(action="book", actor=Actor.AGENT).count() == 1


def test_slot_outside_hours_and_in_the_past() -> None:
    provider = _provider()
    patient = _patient("Avery Quinn")
    with pytest.raises(ClinicError) as outside:
        book_appointment(
            patient_id=patient.id,
            provider_id=provider.id,
            start=_monday(3),
            reason="Cleaning",
            actor=Actor.AGENT,
        )
    assert outside.value.code == "slot_outside_hours"
    with pytest.raises(ClinicError) as past:
        book_appointment(
            patient_id=patient.id,
            provider_id=provider.id,
            start=_monday(10, future=False),
            reason="Cleaning",
            actor=Actor.AGENT,
        )
    assert past.value.code == "slot_in_past"
    assert Appointment.objects.count() == 0


def test_reschedule_is_atomic_when_the_new_slot_is_taken() -> None:
    provider = _provider()
    first = _patient("Avery Quinn")
    second = _patient("Blake Moreno", "1985-11-03")
    morning = _monday(10)
    later = _monday(11)
    original = book_appointment(
        patient_id=first.id,
        provider_id=provider.id,
        start=morning,
        reason="Cleaning",
        actor=Actor.AGENT,
    )
    book_appointment(
        patient_id=second.id,
        provider_id=provider.id,
        start=later,
        reason="Consult",
        actor=Actor.AGENT,
    )
    before = list(
        Appointment.objects.filter(status=AppointmentStatus.BOOKED).order_by("id").values_list("id", "start", "status")
    )
    with pytest.raises(ClinicError) as exc:
        reschedule_appointment(
            appointment_id=original.id,
            patient_id=first.id,
            new_start=later,
            actor=Actor.AGENT,
        )
    assert exc.value.code == "slot_taken"
    after = list(
        Appointment.objects.filter(status=AppointmentStatus.BOOKED).order_by("id").values_list("id", "start", "status")
    )
    assert before == after
    original.refresh_from_db()
    assert original.status == AppointmentStatus.BOOKED


def test_reschedule_links_the_new_appointment_and_cancels_the_old_one() -> None:
    provider = _provider()
    patient = _patient("Avery Quinn")
    original = book_appointment(
        patient_id=patient.id,
        provider_id=provider.id,
        start=_monday(10),
        reason="Cleaning",
        actor=Actor.AGENT,
    )
    moved = reschedule_appointment(
        appointment_id=original.id,
        patient_id=patient.id,
        new_start=_monday(11),
        actor=Actor.AGENT,
    )
    original.refresh_from_db()
    assert original.status == AppointmentStatus.CANCELLED
    assert moved.status == AppointmentStatus.BOOKED
    assert moved.rescheduled_from_id == original.id
    assert Appointment.objects.filter(status=AppointmentStatus.BOOKED).count() == 1


def test_open_slots_skip_booked_times_and_return_three() -> None:
    provider = _provider()
    patient = _patient("Avery Quinn")
    start = _monday(9)
    book_appointment(
        patient_id=patient.id,
        provider_id=provider.id,
        start=start,
        reason="Cleaning",
        actor=Actor.AGENT,
    )
    slots = open_slots(
        provider_id=provider.id,
        provider_name=None,
        specialty=None,
        date_from=start.date(),
        date_to=start.date(),
        limit=3,
    )
    assert len(slots) == 3
    assert all("T09:00" not in slot["start"] for slot in slots)


def test_verify_reports_unknown_patients_and_dob_mismatches() -> None:
    _patient("Avery Quinn")
    found = verify_patient(full_name=" avery   quinn ", date_of_birth=date(1990, 4, 12))
    assert found.full_name == "Avery Quinn"
    with pytest.raises(ClinicError) as mismatch:
        verify_patient(full_name="Avery Quinn", date_of_birth=date(2000, 1, 1))
    assert mismatch.value.code == "dob_mismatch"
    with pytest.raises(ClinicError) as missing:
        verify_patient(full_name="Jordan Hale", date_of_birth=date(1994, 6, 2))
    assert missing.value.code == "patient_not_found"
