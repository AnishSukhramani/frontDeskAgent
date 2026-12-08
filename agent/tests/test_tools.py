import pytest

from connectors.clinic_api import ClinicApiError, ClinicUnavailable
from orchestration.state import CallState
from tools.booking import run_book_appointment
from tools.patients import run_verify_patient


class FakeApi:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def verify_patient(self, full_name: str, date_of_birth: str) -> dict:
        self.calls.append("verify")
        return {
            "patient": {
                "id": 4,
                "full_name": full_name.strip(),
                "date_of_birth": date_of_birth,
                "phone": "555-010-1001",
            }
        }


def _state(api: object) -> CallState:
    return CallState(session_id="test-session", api=api)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_verify_remembers_the_patient() -> None:
    api = FakeApi()
    state = _state(api)
    result = await run_verify_patient(state, "Avery Quinn", "1990-04-12")
    assert result["ok"] is True
    assert state.patient_id == 4
    assert api.calls == ["verify"]


@pytest.mark.asyncio
async def test_invalid_date_does_not_call_the_api() -> None:
    api = FakeApi()
    state = _state(api)
    result = await run_verify_patient(state, "Avery Quinn", "April 12")
    assert result["error"] == "invalid_input"
    assert api.calls == []
    assert state.patient_id is None


@pytest.mark.asyncio
async def test_booking_requires_verification() -> None:
    state = _state(FakeApi())
    result = await run_book_appointment(state, "2026-12-14T10:00:00-05:00", 1, "Cleaning")
    assert result["ok"] is False
    assert result["error"] == "not_verified"


@pytest.mark.asyncio
async def test_backend_outage_is_a_spoken_error() -> None:
    class DownApi(FakeApi):
        async def verify_patient(self, full_name: str, date_of_birth: str) -> dict:
            raise ClinicUnavailable()

    state = _state(DownApi())
    result = await run_verify_patient(state, "Avery Quinn", "1990-04-12")
    assert result["error"] == "backend_unavailable"
    assert state.tool_errors == 1


@pytest.mark.asyncio
async def test_api_error_codes_pass_through() -> None:
    class MissingApi(FakeApi):
        async def verify_patient(self, full_name: str, date_of_birth: str) -> dict:
            raise ClinicApiError("patient_not_found", "No patient matches that name and date of birth.")

    result = await run_verify_patient(_state(MissingApi()), "Jordan Hale", "1994-06-02")
    assert result["error"] == "patient_not_found"
    assert "Jordan Hale" not in result["message"] or "No patient" in result["message"]
