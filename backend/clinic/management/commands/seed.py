import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from clinic.db.writer import Actor
from clinic.models import Appointment, AppointmentStatus
from clinic.services.patients import create_patient
from clinic.services.providers import create_provider
from clinic.services.scheduling import book_appointment

HOURS = {
    "mon": [["09:00", "12:00"], ["13:00", "17:00"]],
    "tue": [["09:00", "12:00"], ["13:00", "17:00"]],
    "wed": [["09:00", "12:00"], ["13:00", "17:00"]],
    "thu": [["09:00", "12:00"], ["13:00", "17:00"]],
    "fri": [["09:00", "12:00"], ["13:00", "17:00"]],
    "sat": [],
    "sun": [],
}

PROVIDERS = (
    ("Dr. Elena Vasquez", "General Dentistry"),
    ("Dr. Marcus Chen", "Orthodontics"),
    ("Dr. Priya Shah", "Pediatric Dentistry"),
)

PATIENTS = (
    ("Avery Quinn", "1990-04-12", "555-010-1001"),
    ("Blake Moreno", "1985-11-03", "555-010-1002"),
    ("Casey Nguyen", "2001-07-19", "555-010-1003"),
    ("Drew Patel", "1978-01-28", "555-010-1004"),
    ("Eden Brooks", "1996-09-09", "555-010-1005"),
    ("Finley Ortiz", "1988-02-14", "555-010-1006"),
    ("Gray Sullivan", "1972-12-05", "555-010-1007"),
    ("Harper Ibarra", "1999-06-30", "555-010-1008"),
    ("Indigo Walsh", "2004-03-22", "555-010-1009"),
    ("Jules Okonkwo", "1993-08-17", "555-010-1010"),
)


class Command(BaseCommand):
    help = "Create the admin user, providers, patients, and a few appointments."

    def handle(self, *args, **options) -> None:
        self._superuser()
        providers = {
            name: create_provider(
                name=name,
                specialty=specialty,
                working_hours=HOURS,
                slot_minutes=30,
                actor=Actor.SEED,
            )
            for name, specialty in PROVIDERS
        }
        patients = {}
        for full_name, dob, phone in PATIENTS:
            patient = create_patient(
                full_name=full_name,
                date_of_birth=date.fromisoformat(dob),
                phone=phone,
                actor=Actor.SEED,
            )
            patients[full_name] = patient
        self._appointment(
            patients["Avery Quinn"],
            providers["Dr. Elena Vasquez"],
            weekday=0,
            hour=10,
            minute=0,
            reason="Cleaning",
        )
        self._appointment(
            patients["Blake Moreno"],
            providers["Dr. Marcus Chen"],
            weekday=1,
            hour=14,
            minute=30,
            reason="Retainer check",
        )
        self._appointment(
            patients["Casey Nguyen"],
            providers["Dr. Priya Shah"],
            weekday=2,
            hour=9,
            minute=30,
            reason="Checkup",
        )
        self.stdout.write(self.style.SUCCESS("Seeded the fictional Maple Grove clinic."))

    def _superuser(self) -> None:
        required = (
            "DJANGO_SUPERUSER_USERNAME",
            "DJANGO_SUPERUSER_EMAIL",
            "DJANGO_SUPERUSER_PASSWORD",
        )
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise CommandError("Missing required environment variables: " + ", ".join(missing))
        username = os.environ["DJANGO_SUPERUSER_USERNAME"]
        if get_user_model().objects.filter(username=username).exists():
            return
        call_command("createsuperuser", interactive=False)

    def _appointment(self, patient, provider, weekday: int, hour: int, minute: int, reason: str) -> None:
        if Appointment.objects.filter(
            patient=patient,
            provider=provider,
            status=AppointmentStatus.BOOKED,
            reason=reason,
        ).exists():
            return
        zone = ZoneInfo(settings.CLINIC_TIMEZONE)
        day = _next_weekday(datetime.now(zone).date(), weekday)
        start = datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)
        book_appointment(
            patient_id=patient.id,
            provider_id=provider.id,
            start=start,
            reason=reason,
            actor=Actor.SEED,
        )


def _next_weekday(today: date, weekday: int) -> date:
    days = (weekday - today.weekday()) % 7
    if days == 0:
        days = 7
    return today + timedelta(days=days)
