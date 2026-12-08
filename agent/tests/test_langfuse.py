from datetime import UTC, datetime

from pydantic import SecretStr

from config import Settings
from connectors.langfuse import CallTrace, tracing_enabled


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "livekit_url": "wss://example.livekit.cloud",
        "livekit_api_key": "lk-key",
        "livekit_api_secret": "lk-secret",
        "openai_api_key": "sk-test",
        "gpt_live_model": "gpt-live-1",
        "gpt_live_voice": "marin",
        "runtime": "gpt_live",
        "clinic_api_url": "http://backend:8000/api",
        "clinic_api_token": "clinic-token",
        "clinic_name": "Maple Grove Family Dental",
        "clinic_timezone": "America/New_York",
    }
    values.update(overrides)
    return Settings(**values)


def test_placeholder_langfuse_keys_are_off() -> None:
    settings = _settings(
        langfuse_public_key=SecretStr("pk-lf-changeme"),
        langfuse_secret_key=SecretStr("sk-lf-changeme"),
    )
    assert tracing_enabled(settings) is False


def test_blank_langfuse_keys_are_off() -> None:
    assert tracing_enabled(_settings()) is False


def test_real_langfuse_keys_are_on() -> None:
    settings = _settings(
        langfuse_public_key=SecretStr("pk-lf-public"),
        langfuse_secret_key=SecretStr("sk-lf-secret"),
    )
    assert tracing_enabled(settings) is True


def test_disabled_trace_finish_does_not_raise() -> None:
    CallTrace.disabled().finish(
        outcome="info_only",
        tool_errors=0,
        started_at=datetime.now(UTC),
        runtime="gpt_live",
    )
