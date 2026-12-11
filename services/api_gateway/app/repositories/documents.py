from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import Select, or_, select, update
from sqlalchemy.orm import Session

from ..models.entities import Document, User


def visible_documents(actor: User) -> Select[tuple[Document]]:
    """L'appelant fournit le compte identifié par le backend."""
    visible = Document.visibility == "UNIVERSITY"
    if actor.role == "STUDENT":
        visible = or_(visible & (Document.status == "ready"),
                      (Document.visibility == "PERSONAL") & (Document.owner_id == actor.user_id))
    elif actor.role != "ADMIN":
        raise PermissionError("Compte non autorisé.")
    return select(Document).where(Document.deleted_at.is_(None), visible)


def searchable_documents(actor: User, scope: Literal["UNIVERSITY", "PERSONAL"]) -> Select[tuple[Document]]:
    if actor.role != "STUDENT" or scope not in ("UNIVERSITY", "PERSONAL"):
        raise PermissionError("Recherche non autorisée.")
    return visible_documents(actor).where(Document.status == "ready", Document.visibility == scope)


def documents_for_course(user_id: UUID, course_id: UUID) -> Select[tuple[Document]]:
    return select(Document).where(Document.owner_id == user_id, Document.course_id == course_id,
                                  Document.visibility == "PERSONAL", Document.deleted_at.is_(None))


def revoke_university_document(session: Session, actor: User, document_id: UUID) -> bool:
    """Révoquer en SQL avant la purge distante. Le marqueur permet de reprendre la purge."""
    if actor.role != "ADMIN":
        raise PermissionError("Rôle ADMIN requis.")
    result = session.execute(
        update(Document).where(Document.document_id == document_id, Document.visibility == "UNIVERSITY",
                               Document.deleted_at.is_(None)).values(deleted_at=datetime.now(UTC))
    )
    return result.rowcount == 1
