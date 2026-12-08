import re
from datetime import date, datetime

NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,119}$")
OUTCOMES = frozenset({"booked", "rescheduled", "cancelled", "handoff", "info_only", "abandoned"})


def validate_full_name(value: str) -> str | None:
    if not value or not NAME_RE.match(value.strip()):
        return "Give a full name using letters."
    return None


def validate_iso_date(value: str) -> str | None:
    try:
        date.fromisoformat(value.strip())
    except (ValueError, AttributeError):
        return "Use YYYY-MM-DD for the date."
    return None


def validate_iso_datetime(value: str) -> str | None:
    try:
        datetime.fromisoformat(value.strip())
    except (ValueError, AttributeError):
        return "Use an ISO date and time from the availability result."
    return None


def validate_phone(value: str) -> str | None:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) < 7 or len(digits) > 15:
        return "Give a phone number with 7 to 15 digits."
    return None


def parse_positive_int(value: object, field: str) -> tuple[int | None, str | None]:
    if isinstance(value, bool):
        return None, f"{field} must be a positive number."
    if isinstance(value, int) and value > 0:
        return value, None
    if isinstance(value, str) and value.isdigit() and int(value) > 0:
        return int(value), None
    return None, f"{field} must be a positive number."


def validate_outcome(value: str) -> str | None:
    if value not in OUTCOMES:
        return "outcome must be booked, rescheduled, cancelled, handoff, info_only, or abandoned."
    return None


def validate_reason(value: str) -> str | None:
    cleaned = (value or "").strip()
    if not cleaned:
        return "A short reason is required."
    if len(cleaned) > 500:
        return "Use a shorter reason."
    return None


def validate_summary(value: str) -> str | None:
    if len(value or "") > 2000:
        return "Use a shorter summary."
    return None


def not_verified_message() -> str:
    return "Verify the caller with full name and date of birth before looking up or changing appointments."
