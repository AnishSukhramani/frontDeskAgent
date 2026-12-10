from pathlib import Path

from pydantic import SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_BY_FIELD = {
    "livekit_url": "LIVEKIT_URL",
    "livekit_api_key": "LIVEKIT_API_KEY",
    "livekit_api_secret": "LIVEKIT_API_SECRET",
    "openai_api_key": "OPENAI_API_KEY",
    "gpt_live_model": "GPT_LIVE_MODEL",
    "gpt_live_voice": "GPT_LIVE_VOICE",
    "gpt_live_backend_model": "GPT_LIVE_BACKEND_MODEL",
    "gpt_live_service_tier": "GPT_LIVE_SERVICE_TIER",
    "receptionist_name": "RECEPTIONIST_NAME",
    "runtime": "RUNTIME",
    "langfuse_public_key": "LANGFUSE_PUBLIC_KEY",
    "langfuse_secret_key": "LANGFUSE_SECRET_KEY",
    "langfuse_host": "LANGFUSE_HOST",
    "clinic_api_url": "CLINIC_API_URL",
    "clinic_api_token": "CLINIC_API_TOKEN",
    "clinic_name": "CLINIC_NAME",
    "clinic_timezone": "CLINIC_TIMEZONE",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    livekit_url: str
    livekit_api_key: SecretStr
    livekit_api_secret: SecretStr
    openai_api_key: SecretStr
    gpt_live_model: str
    gpt_live_voice: str
    gpt_live_backend_model: str = "gpt-5.6-luna"
    gpt_live_service_tier: str = ""
    receptionist_name: str = "Maya"
    runtime: str
    langfuse_public_key: SecretStr = SecretStr("")
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_host: str = "https://cloud.langfuse.com"
    clinic_api_url: str
    clinic_api_token: SecretStr
    clinic_name: str
    clinic_timezone: str


def find_env_file() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "docker-compose.yml").is_file() and (parent / ".env.example").is_file():
            candidate = parent / ".env"
            return candidate if candidate.is_file() else None
    return None


def load_settings(*, env_file: Path | None | bool = True) -> Settings:
    chosen = find_env_file() if env_file is True else env_file
    try:
        if chosen is None:
            return Settings()
        return Settings(_env_file=chosen)
    except ValidationError as exc:
        names: list[str] = []
        for error in exc.errors():
            field = str(error["loc"][0]) if error.get("loc") else "config"
            names.append(ENV_BY_FIELD.get(field, field.upper()))
        unique = list(dict.fromkeys(names))
        raise SystemExit("Missing or invalid environment variables: " + ", ".join(unique)) from None
