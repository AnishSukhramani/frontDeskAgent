from config import Settings
from runtimes.factory import build_runtime


def test_unknown_runtime_lists_gpt_live() -> None:
    settings = Settings(
        livekit_url="wss://example.livekit.cloud",
        livekit_api_key="lk-key",
        livekit_api_secret="lk-secret",
        openai_api_key="sk-test",
        gpt_live_model="gpt-live-1",
        gpt_live_voice="marin",
        runtime="ultravox",
        langfuse_public_key="pk-lf-public",
        langfuse_secret_key="sk-lf-secret",
        langfuse_host="https://cloud.langfuse.com",
        clinic_api_url="http://backend:8000/api",
        clinic_api_token="clinic-token",
        clinic_name="Maple Grove Family Dental",
        clinic_timezone="America/New_York",
    )
    try:
        build_runtime(settings, "Handle scheduling with tools.")
    except SystemExit as exc:
        message = str(exc)
    else:
        raise AssertionError("an unknown runtime should fail fast")
    assert "ultravox" in message
    assert "gpt_live" in message
    assert "sk-test" not in message
