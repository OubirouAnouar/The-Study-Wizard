import asyncio

import httpx
from fastapi import HTTPException

from ..schemas.conversations import GenerationResult


async def generate_peer(settings, question, passages, request_id):
    timeout = settings.generation_timeout_seconds
    url = str(settings.generation_service_url).rstrip("/") + "/internal/v1/generate"
    payload = {"question": question, "passages": [p.model_dump(mode="json") for p in passages]}
    try:
        async with asyncio.timeout(timeout):
            async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
                reply = await client.post(url, json=payload, headers={"X-Request-ID": request_id})
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, "Délai de génération dépassé.") from None
    except httpx.RequestError:
        raise HTTPException(503, "Service de génération indisponible.") from None
    if reply.status_code in (429, 503):
        try:
            quota = reply.json()["error"]["code"] == "LLM_RATE_LIMIT"
        except (ValueError, KeyError, TypeError):
            quota = False
        raise HTTPException(503, "Quota du fournisseur atteint." if quota else "Génération indisponible.")
    if reply.status_code == 504:
        raise HTTPException(504, "Délai de génération dépassé.")
    if reply.status_code == 200:
        try:
            return GenerationResult.model_validate_json(reply.content)
        except ValueError:
            pass
    raise HTTPException(502, "Réponse de génération invalide.")
