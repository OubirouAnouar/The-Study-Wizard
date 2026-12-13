import asyncio
from pathlib import Path
from uuid import UUID

import httpx
from fastapi import Depends

from ..core.config import Settings
from ..core.errors import DocumentError
from ..core.security import auth_settings
from ..models.entities import Document


class IngestionClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.url = str(settings.ingestion_service_url).rstrip("/")
        self.timeout = settings.ingestion_timeout_seconds
        self.transport = transport

    async def request(self, method: str, path: str, request_id: str, **kwargs) -> httpx.Response:
        try:
            async with asyncio.timeout(self.timeout):
                async with httpx.AsyncClient(timeout=self.timeout, trust_env=False,
                                             transport=self.transport) as client:
                    response = await client.request(method, self.url + path,
                                                    headers={"X-Request-ID": request_id}, **kwargs)
        except (TimeoutError, httpx.TimeoutException):
            raise DocumentError(504, "INDEX_TIMEOUT", "Délai du service d’indexation dépassé.") from None
        except httpx.RequestError:
            raise DocumentError(503, "INDEX_UNAVAILABLE", "Service d’indexation indisponible.") from None
        if response.status_code == 504:
            raise DocumentError(504, "INDEX_TIMEOUT", "Délai du service d’indexation dépassé.")
        if response.status_code == 503:
            raise DocumentError(503, "INDEX_UNAVAILABLE", "Service d’indexation indisponible.")
        return response

    def index(self, doc: Document, path: Path, request_id: str) -> int:
        data = {"document_id": str(doc.document_id), "owner_id": str(doc.owner_id),
                "visibility": doc.visibility}
        with path.open("rb") as pdf:
            response = asyncio.run(self.request("POST", "/internal/v1/index", request_id, data=data,
                                                files={"file": (doc.filename, pdf, "application/pdf")}))
        if response.status_code in (409, 413, 415, 422):
            if response.status_code == 422:
                try:
                    detail = response.json()
                except ValueError:
                    detail = None
                error = detail.get("error") if isinstance(detail, dict) else None
                if isinstance(error, dict) and error.get("code") == "PDF_NO_TEXT":
                    raise DocumentError(422, "PDF_NO_TEXT", "Le PDF ne contient aucun texte exploitable.")
            raise DocumentError(response.status_code, "INDEX_REJECTED", "Document refusé par le service d’indexation.")
        if response.status_code == 200:
            try:
                result = response.json()
            except ValueError:
                result = None
            if isinstance(result, dict) and result.get("document_id") == str(doc.document_id):
                count = result.get("chunk_count")
                if type(count) is int and 0 < count <= 2147483647:
                    return count
        raise DocumentError(502, "INDEX_INVALID_RESPONSE", "Confirmation d’indexation invalide.")

    def purge(self, document_id: UUID, request_id: str) -> None:
        response = asyncio.run(self.request("DELETE", f"/internal/v1/documents/{document_id}/chunks", request_id))
        if response.status_code != 204:
            raise DocumentError(502, "PURGE_UNCONFIRMED", "Purge des passages non confirmée.")


def ingestion_client(settings: Settings = Depends(auth_settings)) -> IngestionClient:
    return IngestionClient(settings)
