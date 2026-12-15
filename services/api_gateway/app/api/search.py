from fastapi import APIRouter, Depends, Request

from ..services.search import authorized_search
from ..core.security import auth_settings, db_session, require_role
from ..schemas.search import SearchRequest, SearchResult

router = APIRouter(prefix="/api/v1", tags=["Recherche"])


@router.post("/search", response_model=SearchResult)
def search(body: SearchRequest, request: Request, actor=Depends(require_role("STUDENT")),
           session=Depends(db_session, scope="function"), settings=Depends(auth_settings)):
    return authorized_search(body, actor, session, settings, request.state.request_id)
