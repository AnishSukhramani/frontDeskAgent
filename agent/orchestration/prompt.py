from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "front_desk.md"


@dataclass(frozen=True)
class FrontDeskPrompt:
    voice: str
    backend: str

    @property
    def combined(self) -> str:
        return f"{self.voice.rstrip()}\n\n{self.backend.lstrip()}"


def load_prompt(clinic_name: str, timezone_name: str, receptionist_name: str) -> FrontDeskPrompt:
    raw = PROMPT_PATH.read_text()
    voice, marker, backend = raw.partition("\n# Backend\n")
    if not marker:
        raise SystemExit("prompts/front_desk.md is missing the Backend section.")
    try:
        now = datetime.now(ZoneInfo(timezone_name))
    except Exception as exc:
        raise SystemExit("CLINIC_TIMEZONE is not a valid IANA timezone.") from exc
    rendered_voice = _fill(
        voice.removeprefix("# Voice").strip(),
        clinic_name,
        timezone_name,
        now,
        receptionist_name,
    )
    rendered_backend = _fill(backend.strip(), clinic_name, timezone_name, now, receptionist_name)
    return FrontDeskPrompt(voice=rendered_voice, backend=rendered_backend)


def _fill(
    text: str,
    clinic_name: str,
    timezone_name: str,
    now: datetime,
    receptionist_name: str,
) -> str:
    replacements = {
        "{{CLINIC_NAME}}": clinic_name,
        "{{CLINIC_TIMEZONE}}": timezone_name,
        "{{TODAY}}": now.date().isoformat(),
        "{{WEEKDAY}}": now.strftime("%A"),
        "{{RECEPTIONIST_NAME}}": receptionist_name,
    }
    for key, value in replacements.items():
        text = text.replace(key, value)
    return text
