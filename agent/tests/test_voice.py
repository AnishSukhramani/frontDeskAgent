from config import Settings
from orchestration.front_desk import greeting_instruction
from orchestration.prompt import load_prompt
from runtimes.gpt_live import backend_responses_options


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


def test_receptionist_name_defaults_to_maya() -> None:
    settings = _settings()
    assert settings.receptionist_name == "Maya"
    assert settings.gpt_live_service_tier == ""


def test_prompt_uses_receptionist_name() -> None:
    prompt = load_prompt("Maple Grove Family Dental", "America/New_York", "Maya")
    assert prompt.voice.startswith("You are Maya, the front desk receptionist")
    assert "{{RECEPTIONIST_NAME}}" not in prompt.voice
    assert "# Backend" not in prompt.voice
    assert "verify_patient" in prompt.backend


def test_greeting_names_the_receptionist() -> None:
    instruction = greeting_instruction("Maya")
    assert "as Maya from the clinic front desk" in instruction
    assert "this is Maya, how can I help?" in instruction


def test_service_tier_is_omitted_until_set() -> None:
    blank = backend_responses_options(_settings(), "Use the tools.")
    assert "service_tier" not in blank
    selected = backend_responses_options(_settings(gpt_live_service_tier="priority"), "Use the tools.")
    assert selected["service_tier"] == "priority"
