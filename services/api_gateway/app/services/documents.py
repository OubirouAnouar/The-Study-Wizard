from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..clients.ingestion import IngestionClient
from ..core.config import Settings
from ..core.errors import DocumentError
from ..models.entities import Document, User
from ..repositories.documents import visible_documents
from ..schemas.documents import DocumentInfo
from .pdf_storage import display_name, original_path, store_pdf


def readable(session: Session, actor: User, document_id: UUID) -> Document:
    doc = session.scalar(visible_documents(actor).where(Document.document_id == document_id))
    if doc is None:
        raise HTTPException(404, "Document introuvable.")
    return doc


def manageable(session: Session, actor: User, document_id: UUID, visibility: str) -> Document:
    query = select(Document).where(Document.document_id == document_id, Document.visibility == visibility)
    if visibility == "PERSONAL":
        query = query.where(Document.owner_id == actor.user_id)
    elif actor.role != "ADMIN":
        raise HTTPException(403, "Rôle ADMIN requis.")
    doc = session.scalar(query.with_for_update())
    if doc is None:
        raise HTTPException(404, "Document introuvable.")
    return doc


def finish_index(session: Session, doc: Document, settings: Settings, client: IngestionClient,
                 request_id: str) -> DocumentInfo:
    failure = None
    count = 0
    try:
        count = client.index(doc, original_path(settings, doc.storage_key), request_id)
    except OSError:
        failure = DocumentError(503, "PDF_UNAVAILABLE", "Original PDF inaccessible.")
    except DocumentError as exc:
        failure = exc
    # Une confirmation tardive ne réactive jamais un retrait ou une tentative remplacée.
    query = update(Document).where(Document.document_id == doc.document_id, Document.deleted_at.is_(None),
                                   Document.status == "indexing", Document.updated_at == doc.updated_at)
    saved = session.scalar(query.values(status="failed" if failure else "ready", chunk_count=count,
                                        error_code=failure.code if failure else None)
                           .returning(Document).execution_options(populate_existing=True))
    if saved is None:
        raise DocumentError(409, "INDEX_SUPERSEDED", "Document retiré ou tentative remplacée.", doc.document_id)
    session.commit()
    if failure:
        failure.document_id = doc.document_id
        raise failure
    return DocumentInfo.model_validate(saved)


def upload(session: Session, actor: User, visibility: str, file: UploadFile, settings: Settings,
           client: IngestionClient, request_id: str) -> DocumentInfo:
    document_id = uuid4()
    doc = Document(document_id=document_id, owner_id=actor.user_id, visibility=visibility,
                   filename=display_name(file), storage_key=f"{document_id}.pdf")
    session.add(doc)
    session.flush()
    path = store_pdf(file, settings, document_id)
    try:
        session.commit()
    except SQLAlchemyError:
        # Une perte de connexion pendant COMMIT a une issue ambiguë.
        session.rollback()
        if session.get(Document, document_id) is None:
            path.unlink(missing_ok=True)
        raise
    return finish_index(session, doc, settings, client, request_id)


def retry(session: Session, actor: User, document_id: UUID, settings: Settings,
          client: IngestionClient, request_id: str) -> DocumentInfo:
    visibility = "UNIVERSITY" if actor.role == "ADMIN" else "PERSONAL"
    doc = manageable(session, actor, document_id, visibility)
    if doc.deleted_at is not None:
        raise HTTPException(404, "Document retiré.")
    now = datetime.now(UTC)
    stale = now - timedelta(seconds=settings.ingestion_timeout_seconds + 30)
    if doc.status == "ready" or (doc.status == "indexing" and doc.updated_at >= stale):
        raise HTTPException(409, "Document prêt ou indexation encore en cours.")
    doc.status, doc.error_code, doc.updated_at = "indexing", None, now
    session.commit()
    return finish_index(session, doc, settings, client, request_id)


def revoke(session: Session, actor: User, document_id: UUID, visibility: str,
           settings: Settings, client: IngestionClient, request_id: str) -> None:
    doc = manageable(session, actor, document_id, visibility)
    if doc.deleted_at is None:
        doc.deleted_at = datetime.now(UTC)
    session.commit()
    try:
        client.purge(document_id, request_id)
        original_path(settings, doc.storage_key).unlink(missing_ok=True)
    except DocumentError as exc:
        raise DocumentError(exc.status, "PURGE_PENDING", "Document retiré. Réessayer DELETE pour terminer la purge.",
                            document_id) from None
    except OSError:
        raise DocumentError(503, "PDF_DELETE_PENDING", "Document retiré. Effacement du PDF à reprendre.",
                            document_id) from None
