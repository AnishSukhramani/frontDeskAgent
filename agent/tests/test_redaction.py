import logging

from logging_setup import SecretRedactionFilter, redact


def test_redact_masks_keys_and_bearer_headers() -> None:
    message = redact(
        "Authorization: Bearer sk-abcdefghijklmnopqrstuvwxyz pk-lf-publicvalue sk-lf-secretvalue API_KEY=abcd1234"
    )
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in message
    assert "pk-lf-publicvalue" not in message
    assert "sk-lf-secretvalue" not in message
    assert "abcd1234" not in message
    assert "**********" in message


def test_redact_leaves_ordinary_clinic_text() -> None:
    message = redact("Avery Quinn is booked for a cleaning.")
    assert message == "Avery Quinn is booked for a cleaning."


def test_log_filter_redacts_formatted_messages() -> None:
    record = logging.LogRecord(
        name="frontdesk",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="token=%s",
        args=("super-secret-token",),
        exc_info=None,
    )
    assert SecretRedactionFilter().filter(record) is True
    assert "super-secret-token" not in record.getMessage()
