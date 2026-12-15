import asyncio

import httpx
from fastapi import HTTPException

from ..schemas.search import SearchResult


async def search_peer(settings, body, request_id):
    url = str(settings.retrieval_service_url).rstrip("/") + "/internal/v1/search"
    try:
        async with asyncio.timeout(settings.retrieval_timeout_seconds):
            async with httpx.AsyncClient(timeout=settings.retrieval_timeout_seconds, trust_env=False) as client:
                reply = await client.post(url, json=body, headers={"X-Request-ID": request_id})
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, "Délai du service de recherche dépassé.") from None
    except httpx.RequestError:
        raise HTTPException(503, "Service de recherche indisponible.") from None
    if reply.status_code in (503, 504):
        raise HTTPException(reply.status_code, "Recherche indisponible.")
    if reply.status_code == 200:
        try:
            return SearchResult.model_validate_json(reply.content)
        except ValueError:
            pass
    raise HTTPException(502, "Réponse de recherche invalide.")
