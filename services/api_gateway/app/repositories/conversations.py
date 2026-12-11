from sqlalchemy import Select, select

from ..models.entities import Conversation, User


def student_conversations(actor: User) -> Select[tuple[Conversation]]:
    if actor.role != "STUDENT":
        raise PermissionError("Historique réservé au compte étudiant.")
    return select(Conversation).where(Conversation.owner_id == actor.user_id)
