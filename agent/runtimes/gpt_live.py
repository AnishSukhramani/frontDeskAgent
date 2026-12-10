from config import Settings
from runtimes.base import VoiceRuntime


def backend_responses_options(settings: Settings, backend_instructions: str) -> dict[str, object]:
    options: dict[str, object] = {
        "model": settings.gpt_live_backend_model,
        "instructions": backend_instructions,
        "parallel_tool_calls": False,
        "reasoning": {"effort": "low"},
        "text": {"verbosity": "low"},
    }
    service_tier = settings.gpt_live_service_tier.strip()
    if service_tier:
        options["service_tier"] = service_tier
    return options


def build_gpt_live(settings: Settings, backend_instructions: str) -> VoiceRuntime:
    from livekit.plugins import openai, silero

    model = openai.realtime.GPTLiveModel(
        model=settings.gpt_live_model,
        voice=settings.gpt_live_voice,
        api_key=settings.openai_api_key.get_secret_value(),
        delegation="responses",
        responses_options=backend_responses_options(settings, backend_instructions),
    )
    return VoiceRuntime(name="gpt_live", model=model, vad=silero.VAD.load())


def build_text_model(model_name: str, api_key: str):
    from livekit.plugins.openai import LLM

    return LLM(model=model_name, api_key=api_key)
