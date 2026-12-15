import httpx
from fastapi import HTTPException
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from ..schemas.search import Passage


class PassageRepository:
    def __init__(self, settings):
        self.settings = settings
        self.client = QdrantClient(url=settings.qdrant_url, timeout=settings.qdrant_timeout_seconds,
                                   check_compatibility=False)

    def search(self, request, vector):
        allowed = {str(value) for value in request.document_ids}
        conditions = [
            models.FieldCondition(key="document_id", match=models.MatchAny(any=sorted(allowed))),
            models.FieldCondition(key="visibility", match=models.MatchValue(value=request.scope)),
        ]
        if request.scope == "PERSONAL":
            conditions.append(models.FieldCondition(key="owner_id", match=models.MatchValue(value=str(request.requester_id))))
        try:
            hits = self.client.query_points(self.settings.qdrant_collection, query=vector,
                                            query_filter=models.Filter(must=conditions),
                                            limit=self.settings.search_top_k, score_threshold=self.settings.search_min_score,
                                            with_payload=True, with_vectors=False).points
        except (ResponseHandlingException, UnexpectedResponse, httpx.HTTPError) as exc:
            if isinstance(getattr(exc, "source", exc), httpx.TimeoutException) or getattr(exc, "status_code", 0) in (408, 504):
                raise HTTPException(504, "Délai Qdrant dépassé.") from exc
            raise HTTPException(503, "Collection Qdrant indisponible.") from exc
        passages = []
        for hit in hits:
            data = hit.payload or {}
            if (data.get("chunk_id") != hit.id or data.get("document_id") not in allowed
                    or data.get("visibility") != request.scope
                    or (request.scope == "PERSONAL" and data.get("owner_id") != str(request.requester_id))):
                raise HTTPException(503, "Provenance Qdrant incohérente.")
            try:
                passages.append(Passage(**data, score=hit.score))
            except ValueError as exc:
                raise HTTPException(503, "Passage Qdrant invalide.") from exc
        return passages
