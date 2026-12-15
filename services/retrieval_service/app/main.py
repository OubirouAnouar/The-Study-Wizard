from http import HTTPStatus
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .core.config import Settings
from .repositories.passages import PassageRepository
from .schemas.search import SearchRequest, SearchResult
from .services.encoder import Encoder


def create_app(settings):
    app = FastAPI(title="Retrieval Service")
    store = PassageRepository(settings)
    encoder = Encoder(settings)

    @app.middleware("http")
    async def correlate(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(HTTPException)
    async def failure(request, exc):
        status = getattr(exc, "status_code", 422)
        return JSONResponse({"error": {"code": HTTPStatus(status).name,
                                      "message": getattr(exc, "detail", "Paramètres de recherche invalides."),
                                      "request_id": request.state.request_id}}, status_code=status)

    @app.get("/health")
    def health():
        return {"service": "Retrieval Service", "status": "up"}

    @app.post("/internal/v1/search", response_model=SearchResult)
    def search(body: SearchRequest):
        return SearchResult(passages=store.search(body, encoder.encode(body.question)))

    return app


app = create_app(Settings())
