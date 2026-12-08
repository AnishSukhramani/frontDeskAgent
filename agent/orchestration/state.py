from dataclasses import dataclass, field
from datetime import UTC, datetime

from connectors.clinic_api import ClinicApi


@dataclass
class CallState:
    session_id: str
    api: ClinicApi
    patient_id: int | None = None
    patient_name: str | None = None
    ended: bool = False
    outcome: str | None = None
    trace_id: str = ""
    tool_errors: int = 0
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
