from tools.validation import (
    not_verified_message,
    parse_positive_int,
    validate_full_name,
    validate_iso_date,
    validate_iso_datetime,
    validate_outcome,
    validate_phone,
)


def test_names_and_dates() -> None:
    assert validate_full_name("Avery Quinn") is None
    assert validate_full_name("123") is not None
    assert validate_iso_date("1990-04-12") is None
    assert validate_iso_date("April 12") is not None
    assert validate_iso_datetime("2026-12-10T10:00:00-05:00") is None
    assert validate_iso_datetime("tomorrow") is not None


def test_phone_outcome_and_ids() -> None:
    assert validate_phone("555-010-1001") is None
    assert validate_phone("12") is not None
    assert validate_outcome("booked") is None
    assert validate_outcome("unknown") is not None
    assert parse_positive_int(3, "provider_id") == (3, None)
    assert parse_positive_int(True, "provider_id")[0] is None
    assert "full name" in not_verified_message()
