import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request

from ..clients.retrieval import search_peer
from ..core.security import auth_settings, db_session, require_role
from ..models.entities import Document
from ..repositories.documents import searchable_documents, visible_documents
from ..schemas.search import SearchRequest, SearchResult

router = APIRouter(prefix="/api/v1", tags=["Recherche"])


@router.post("/search", response_model=SearchResult)
def search(body: SearchRequest, request: Request, actor=Depends(require_role("STUDENT")),
           session=Depends(db_session, scope="function"), settings=Depends(auth_settings)):
    ready = searchable_documents(actor, body.scope).with_only_columns(Document.document_id)
    if body.document_ids is None:
        allowed = set(session.scalars(ready))
    else:
        allowed = set(body.document_ids)
        visible = visible_documents(actor).where(Document.visibility == body.scope,
                                                  Document.document_id.in_(allowed))
        rows = dict(session.execute(visible.with_only_columns(Document.document_id, Document.status)).all())
        if rows.keys() != allowed:
            raise HTTPException(404, "Document inaccessible.")
        if any(status != "ready" for status in rows.values()):
            raise HTTPException(409, "Document non prêt.")
    if not allowed:
        return SearchResult(passages=[])
    payload = {"question": body.question, "scope": body.scope, "requester_id": str(actor.user_id),
               "document_ids": sorted(map(str, allowed))}
    session.commit()
    result = asyncio.run(search_peer(settings, payload, request.state.request_id))
    returned = {p.document_id for p in result.passages}
    if not returned.issubset(allowed):
        raise HTTPException(502, "Passage hors sélection.")
    if returned:
        current = ready.where(Document.document_id.in_(returned)).order_by(Document.document_id).with_for_update(read=True)
        if set(session.scalars(current)) != returned:
            raise HTTPException(404, "Source retirée.")
    return result
