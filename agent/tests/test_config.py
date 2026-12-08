from config import ENV_BY_FIELD, Settings, load_settings


def _settings() -> Settings:
    return Settings(
        livekit_url="wss://example.livekit.cloud",
        livekit_api_key="lk-key",
        livekit_api_secret="lk-secret",
        openai_api_key="sk-super-secret-value",
        gpt_live_model="gpt-live-1",
        gpt_live_voice="marin",
        runtime="gpt_live",
        langfuse_public_key="pk-lf-public",
        langfuse_secret_key="sk-lf-secret",
        langfuse_host="https://cloud.langfuse.com",
        clinic_api_url="http://backend:8000/api",
        clinic_api_token="clinic-token",
        clinic_name="Maple Grove Family Dental",
        clinic_timezone="America/New_York",
    )


def test_settings_repr_hides_secrets() -> None:
    rendered = repr(_settings())
    assert "sk-super-secret-value" not in rendered
    assert "lk-secret" not in rendered
    assert "**********" in rendered


def test_missing_settings_name_the_variables(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-super-secret-value")
    for name in ENV_BY_FIELD.values():
        monkeypatch.delenv(name, raising=False)
    try:
        load_settings(env_file=None)
    except SystemExit as exc:
        message = str(exc)
    else:
        raise AssertionError("load_settings should fail when variables are missing")
    assert "LIVEKIT_URL" in message
    assert "OPENAI_API_KEY" in message
    assert "sk-super-secret-value" not in message
