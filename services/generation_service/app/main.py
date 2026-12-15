from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .core.config import Settings
from .core.errors import GenerationError
from .providers.chat import ChatProvider
from .schemas.generation import GenerationRequest, GenerationResult
from .services.generation import generate


def create_app(provider):
    app = FastAPI(title="Generation Service")

    @app.middleware("http")
    async def correlate(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(GenerationError)
    async def failure(request, exc):
        error = {"code": getattr(exc, "code", "INVALID_REQUEST"),
                 "message": str(exc) if isinstance(exc, GenerationError) else "Question ou passages invalides.",
                 "request_id": request.state.request_id}
        if error["code"] == "EMPTY_CONTEXT":
            error["cited_chunk_ids"] = []
        return JSONResponse({"error": error}, status_code=getattr(exc, "status", 422))

    @app.get("/health")
    def health():
        return {"service": "Generation Service", "status": "up"}

    @app.post("/internal/v1/generate", response_model=GenerationResult)
    async def generation(body: GenerationRequest):
        return await generate(body, provider)

    return app


app = create_app(ChatProvider(Settings()))
