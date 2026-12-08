from clinic.db.writer import Actor, WriteAction, write
from clinic.models import Provider


def create_provider(
    *,
    name: str,
    specialty: str,
    working_hours: dict,
    slot_minutes: int,
    actor: Actor,
) -> Provider:
    existing = Provider.objects.filter(name__iexact=name.strip()).first()
    if existing is not None:
        return existing
    return write(
        WriteAction.CREATE_PROVIDER,
        {
            "name": name,
            "specialty": specialty,
            "working_hours": working_hours,
            "slot_minutes": slot_minutes,
            "active": True,
        },
        actor,
    )
