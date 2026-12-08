from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VoiceRuntime:
    name: str
    model: Any
    vad: Any
