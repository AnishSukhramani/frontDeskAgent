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


def greeting_instruction(name: str) -> str:
    return (
        f"Greet the caller naturally as {name} from the clinic front desk, "
        f"for example: thanks for calling, this is {name}, how can I help? One short sentence."
    )


class FrontDeskAgent(Agent):
    def __init__(self, instructions: str, receptionist_name: str) -> None:
        super().__init__(instructions=instructions, tools=TOOLS)
        self.receptionist_name = receptionist_name

    async def on_enter(self) -> None:
        if os.environ.get("FRONTDESK_SKIP_GREETING") == "1":
            return
        try:
            handle = self.session.generate_reply(instructions=greeting_instruction(self.receptionist_name))
            await handle
            error = handle.exception() if hasattr(handle, "exception") else None
            if error is not None:
                logger.info("greeting was not spoken: %s", type(error).__name__)
        except Exception as exc:
            logger.info("greeting was not spoken: %s", type(exc).__name__)
