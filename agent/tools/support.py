import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from connectors.clinic_api import ClinicApiError, ClinicUnavailable
from connectors.langfuse import tool_span
from logging_setup import redact
from orchestration.state import CallState

logger = logging.getLogger(__name__)


def failure(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": code, "message": message}


def success(**payload: Any) -> dict[str, Any]:
    return {"ok": True, **payload}


def dump(result: dict[str, Any]) -> str:
    return json.dumps(result)


async def perform(
    state: CallState,
    name: str,
    arguments: dict[str, Any],
    action: Callable[[], Awaitable[dict[str, Any]]],
) -> dict[str, Any]:
    with tool_span(name, arguments) as span:
        try:
            result = await action()
        except ClinicUnavailable:
            result = failure(
                "backend_unavailable",
                "The scheduling system is unavailable. Apologize, offer a callback number, "
                "and explain you cannot save it until the system is back.",
            )
        except ClinicApiError as exc:
            result = failure(exc.code, exc.message)
        except Exception as exc:
            logger.error("tool %s failed: %s", name, type(exc).__name__)
            result = failure(
                "invalid_input",
                "The scheduling step failed. Apologize and offer a staff callback.",
            )
        if not result.get("ok"):
            state.tool_errors += 1
            span.set_attribute("tool.error", str(result.get("error", "")))
            logger.info("tool %s returned %s", name, result.get("error"))
        span.set_attribute("tool.ok", bool(result.get("ok")))
        span.set_attribute("tool.result", redact(json.dumps(result, default=str))[:2000])
        return result
