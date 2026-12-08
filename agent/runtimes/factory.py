from collections.abc import Callable

from config import Settings
from runtimes.base import VoiceRuntime
from runtimes.gpt_live import build_gpt_live

REGISTRY: dict[str, Callable[[Settings, str], VoiceRuntime]] = {
    "gpt_live": build_gpt_live,
}


def build_runtime(settings: Settings, backend_instructions: str) -> VoiceRuntime:
    builder = REGISTRY.get(settings.runtime)
    if builder is None:
        valid = ", ".join(sorted(REGISTRY))
        raise SystemExit(f"Unknown RUNTIME {settings.runtime!r}. Valid values: {valid}")
    return builder(settings, backend_instructions)
