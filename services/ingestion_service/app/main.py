from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from filelock import Timeout

from .core.config import Settings
from .core.errors import IngestionError
from .processors.indexing import Indexer
from .schemas.index import Confirmation


def create_app(settings: Settings):
    app = FastAPI(title="Ingestion Service")
    indexer = Indexer(settings)

    @app.middleware("http")
    async def correlate(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    def error(request, status, code, message):
        return JSONResponse({"error": {"code": code, "message": message,
                                       "request_id": request.state.request_id}}, status_code=status)

    @app.exception_handler(IngestionError)
    async def rejected(request, exc):
        return error(request, exc.status, exc.code, str(exc))

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(request, 422, "INVALID_REQUEST", "Champs du formulaire invalides.")

    @app.exception_handler(Timeout)
    async def timeout(request, exc):
        return error(request, 504, "DOCUMENT_TIMEOUT", "Délai d'attente du document dépassé.")

    @app.exception_handler(OSError)
    async def storage(request, exc):
        return error(request, 503, "STORAGE_UNAVAILABLE", "Stockage local indisponible.")

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        return error(request, 500, "INTERNAL_ERROR", "Erreur interne du service d'ingestion.")

    @app.get("/health")
    def health():
        return {"service": "Ingestion Service", "status": "up"}

    @app.post("/internal/v1/index", response_model=Confirmation)
    def index(document_id: Annotated[UUID, Form()], owner_id: Annotated[UUID, Form()],
              visibility: Annotated[Literal["UNIVERSITY", "PERSONAL"], Form()],
              file: Annotated[UploadFile, File()]):
        if file.content_type != "application/pdf":
            raise IngestionError(415, "PDF_REQUIRED", "Un fichier PDF est requis.")
        data = file.file.read(settings.pdf_max_bytes + 1)
        if len(data) > settings.pdf_max_bytes:
            raise IngestionError(413, "PDF_TOO_LARGE", "Le PDF dépasse la taille autorisée.")
        return Confirmation(document_id=document_id, chunk_count=indexer.index(document_id, owner_id, visibility, data))

    @app.delete("/internal/v1/documents/{document_id}/chunks", status_code=204)
    def purge(document_id: UUID):
        indexer.purge(document_id)
        return Response(status_code=204)

    return app


app = create_app(Settings())
