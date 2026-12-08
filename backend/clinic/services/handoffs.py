from typing import Any

from clinic.db.writer import Actor, WriteAction, write
from clinic.models import Handoff


def create_handoff(*, session_id: str, reason: str, callback_number: str, actor: Actor) -> Handoff:
    return write(
        WriteAction.CREATE_HANDOFF,
        {
            "session_id": session_id,
            "reason": reason.strip(),
            "callback_number": callback_number.strip(),
        },
        actor,
    )


def close_handoff(*, handoff_id: int, actor: Actor) -> Handoff:
    return write(WriteAction.CLOSE_HANDOFF, {"handoff_id": handoff_id}, actor)


def handoff_payload(handoff: Handoff) -> dict[str, Any]:
    return {
        "id": handoff.id,
        "call_id": handoff.call_id,
        "reason": handoff.reason,
        "callback_number": handoff.callback_number,
        "status": handoff.status,
    }
