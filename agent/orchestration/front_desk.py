import logging
import os

from livekit.agents import Agent

from tools.availability import check_availability
from tools.booking import (
    book_appointment,
    cancel_appointment,
    find_appointments,
    reschedule_appointment,
)
from tools.call_end import end_call
from tools.handoff import handoff_to_human
from tools.patients import create_patient, verify_patient

logger = logging.getLogger(__name__)

TOOLS = [
    verify_patient,
    create_patient,
    check_availability,
    find_appointments,
    book_appointment,
    reschedule_appointment,
    cancel_appointment,
    handoff_to_human,
    end_call,
]


class FrontDeskAgent(Agent):
    def __init__(self, instructions: str) -> None:
        super().__init__(instructions=instructions, tools=TOOLS)

    async def on_enter(self) -> None:
        if os.environ.get("FRONTDESK_SKIP_GREETING") == "1":
            return
        try:
            handle = self.session.generate_reply(
                instructions="Greet the caller as the clinic front desk and ask how you can help. One short sentence."
            )
            await handle
            error = handle.exception() if hasattr(handle, "exception") else None
            if error is not None:
                logger.info("greeting was not spoken: %s", type(error).__name__)
        except Exception as exc:
            logger.info("greeting was not spoken: %s", type(exc).__name__)
