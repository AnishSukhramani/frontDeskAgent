import logging
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)


class ClinicUnavailable(Exception):
    pass


class ClinicApiError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ClinicApi:
    def __init__(self, base_url: str, token: str, client: httpx.AsyncClient | None = None) -> None:
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            timeout=httpx.Timeout(10.0),
        )

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def verify_patient(self, full_name: str, date_of_birth: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/patients/verify",
            json_body={"full_name": full_name, "date_of_birth": date_of_birth},
        )

    async def create_patient(self, full_name: str, date_of_birth: str, phone: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/patients",
            json_body={"full_name": full_name, "date_of_birth": date_of_birth, "phone": phone},
        )

    async def availability(
        self,
        *,
        date_from: str,
        date_to: str,
        specialty: str | None = None,
        provider: str | None = None,
    ) -> dict[str, Any]:
        params = {"date_from": date_from, "date_to": date_to}
        if specialty:
            params["specialty"] = specialty
        if provider:
            params["provider"] = provider
        return await self._request("GET", "/availability", params=params)

    async def appointments(self, patient_id: int) -> dict[str, Any]:
        return await self._request("GET", f"/patients/{patient_id}/appointments")

    async def book(self, *, patient_id: int, provider_id: int, start: str, reason: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/appointments",
            json_body={
                "patient_id": patient_id,
                "provider_id": provider_id,
                "start": start,
                "reason": reason,
            },
        )

    async def reschedule(self, *, appointment_id: int, patient_id: int, new_start: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/appointments/{appointment_id}/reschedule",
            json_body={"patient_id": patient_id, "new_start": new_start},
        )

    async def cancel(self, *, appointment_id: int, patient_id: int) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/appointments/{appointment_id}/cancel",
            json_body={"patient_id": patient_id},
        )

    async def handoff(self, *, session_id: str, reason: str, callback_number: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/handoffs",
            json_body={
                "session_id": session_id,
                "reason": reason,
                "callback_number": callback_number,
            },
        )

    async def start_call(self, session_id: str, langfuse_trace_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/calls/start",
            json_body={"session_id": session_id, "langfuse_trace_id": langfuse_trace_id},
        )

    async def end_call(
        self,
        *,
        session_id: str,
        outcome: str,
        summary: str,
        patient_id: int | None,
        langfuse_trace_id: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/calls/{quote(session_id, safe='')}/end",
            json_body={
                "outcome": outcome,
                "summary": summary,
                "patient_id": patient_id,
                "langfuse_trace_id": langfuse_trace_id,
            },
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        try:
            response = await self._client.request(method, path, json=json_body, params=params)
        except httpx.HTTPError as exc:
            logger.error("clinic api unreachable on %s %s: %s", method, path, type(exc).__name__)
            raise ClinicUnavailable() from None
        if response.status_code >= 400:
            code = "invalid_input"
            message = "The scheduling service rejected the request."
            try:
                body = response.json()
            except ValueError:
                body = None
            if isinstance(body, dict) and isinstance(body.get("error"), str):
                code = body["error"]
                if isinstance(body.get("message"), str):
                    message = body["message"]
            raise ClinicApiError(code, message)
        if not response.content:
            return {}
        try:
            body = response.json()
        except ValueError as exc:
            raise ClinicApiError(
                "invalid_input",
                "The scheduling service returned an unreadable response.",
            ) from exc
        if not isinstance(body, dict):
            raise ClinicApiError("invalid_input", "The scheduling service returned an unreadable response.")
        return body
