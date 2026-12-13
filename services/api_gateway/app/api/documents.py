from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .pdf_form import PDF_BODY, pdf_form
from ..clients.ingestion import IngestionClient, ingestion_client
from ..core.config import Settings
from ..core.security import auth_settings, current_user, db_session, require_role
from ..models.entities import Document, User
from ..repositories.documents import visible_documents
from ..schemas.documents import DocumentInfo, DocumentList
from ..services import documents
from ..services.pdf_storage import original_path

router = APIRouter(prefix="/api/v1", tags=["Documents PDF"])
PDF = Annotated[UploadFile, Depends(pdf_form)]
Admin = Annotated[User, Depends(require_role("ADMIN"))]
Student = Annotated[User, Depends(require_role("STUDENT"))]
Actor = Annotated[User, Depends(current_user)]
DB = Annotated[Session, Depends(db_session, scope="function")]
Config = Annotated[Settings, Depends(auth_settings)]
Ingestion = Annotated[IngestionClient, Depends(ingestion_client)]


@router.post("/university/documents", status_code=201, response_model=DocumentInfo, openapi_extra=PDF_BODY)
def upload_guide(request: Request, actor: Admin, file: PDF, session: DB, settings: Config, client: Ingestion):
    return documents.upload(session, actor, "UNIVERSITY", file, settings, client, request.state.request_id)


@router.post("/me/documents", status_code=201, response_model=DocumentInfo, openapi_extra=PDF_BODY)
def upload_personal(request: Request, actor: Student, file: PDF, session: DB, settings: Config, client: Ingestion):
    return documents.upload(session, actor, "PERSONAL", file, settings, client, request.state.request_id)


def list_documents(session: Session, actor: User, visibility: str):
    query = visible_documents(actor).where(Document.visibility == visibility).order_by(Document.created_at.desc())
    return {"items": session.scalars(query).all()}


@router.get("/university/documents", response_model=DocumentList)
def guides(actor: Actor, session: DB):
    return list_documents(session, actor, "UNIVERSITY")


@router.get("/me/documents", response_model=DocumentList)
def personal(actor: Student, session: DB):
    return list_documents(session, actor, "PERSONAL")


@router.get("/documents/{document_id}", response_model=DocumentInfo)
def info(document_id: UUID, actor: Actor, session: DB):
    return documents.readable(session, actor, document_id)


@router.get("/documents/{document_id}/file", response_class=FileResponse,
            responses={200: {"content": {"application/pdf": {}}}})
def original(document_id: UUID, actor: Actor, session: DB, settings: Config):
    doc = documents.readable(session, actor, document_id)
    path = original_path(settings, doc.storage_key)
    if not path.is_file():
        raise HTTPException(409 if doc.status != "ready" else 503, "Original PDF inaccessible.")
    return FileResponse(path, media_type="application/pdf", filename=doc.filename,
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/documents/{document_id}/retry", response_model=DocumentInfo)
def retry(document_id: UUID, request: Request, actor: Actor, session: DB, settings: Config, client: Ingestion):
    return documents.retry(session, actor, document_id, settings, client, request.state.request_id)


@router.delete("/university/documents/{document_id}", status_code=204)
def remove_guide(document_id: UUID, request: Request, actor: Admin, session: DB, settings: Config, client: Ingestion):
    documents.revoke(session, actor, document_id, "UNIVERSITY", settings, client, request.state.request_id)
    return Response(status_code=204)


@router.delete("/me/documents/{document_id}", status_code=204)
def remove_personal(document_id: UUID, request: Request, actor: Student, session: DB, settings: Config, client: Ingestion):
    documents.revoke(session, actor, document_id, "PERSONAL", settings, client, request.state.request_id)
    return Response(status_code=204)
