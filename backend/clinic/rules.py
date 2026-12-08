from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from clinic.errors import ClinicError

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def clinic_zone(timezone_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name)
    except Exception as exc:
        raise ClinicError("invalid_input", "CLINIC_TIMEZONE is not a valid IANA timezone.", 500) from exc


def to_local_iso(value: datetime, timezone_name: str) -> str:
    return value.astimezone(clinic_zone(timezone_name)).isoformat(timespec="seconds")


def ensure_aware(value: datetime, timezone_name: str) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=clinic_zone(timezone_name))
    return value


def clock_on(day: date, clock: str, timezone_name: str) -> datetime:
    hour_text, minute_text = clock.split(":")
    return datetime(
        day.year,
        day.month,
        day.day,
        int(hour_text),
        int(minute_text),
        tzinfo=clinic_zone(timezone_name),
    )


def ensure_bookable(
    *,
    working_hours: dict,
    slot_minutes: int,
    start: datetime,
    timezone_name: str,
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    current = now or timezone.now()
    local = ensure_aware(start, timezone_name).astimezone(clinic_zone(timezone_name))
    utc_start = local.astimezone(UTC)
    if utc_start <= current.astimezone(UTC):
        raise ClinicError("slot_in_past", "That time is already past.")
    if local.second or local.microsecond:
        raise ClinicError("slot_outside_hours", "Choose a time on the schedule.")
    windows = working_hours.get(WEEKDAYS[local.weekday()]) or []
    for window in windows:
        if not isinstance(window, (list, tuple)) or len(window) != 2:
            continue
        window_start = clock_on(local.date(), str(window[0]), timezone_name)
        window_end = clock_on(local.date(), str(window[1]), timezone_name)
        slot_end = local + timedelta(minutes=slot_minutes)
        if window_start <= local and slot_end <= window_end:
            elapsed = int((local - window_start).total_seconds() // 60)
            if elapsed % slot_minutes == 0:
                return utc_start, slot_end.astimezone(UTC)
    raise ClinicError("slot_outside_hours", "That time is outside clinic hours.")


def iter_slot_bounds(
    *,
    working_hours: dict,
    slot_minutes: int,
    day: date,
    timezone_name: str,
) -> list[tuple[datetime, datetime]]:
    slots: list[tuple[datetime, datetime]] = []
    windows = working_hours.get(WEEKDAYS[day.weekday()]) or []
    for window in windows:
        if not isinstance(window, (list, tuple)) or len(window) != 2:
            continue
        cursor = clock_on(day, str(window[0]), timezone_name)
        window_end = clock_on(day, str(window[1]), timezone_name)
        while cursor + timedelta(minutes=slot_minutes) <= window_end:
            end = cursor + timedelta(minutes=slot_minutes)
            slots.append((cursor.astimezone(UTC), end.astimezone(UTC)))
            cursor = end
    return slots
