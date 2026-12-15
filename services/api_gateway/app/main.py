import logging
import re
from time import monotonic
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .core.config import Settings
from .core.errors import register_errors
from .api.conversations import router as conversations_router
from .api.auth import router as auth_router
from .api.documents import router as documents_router
from .api.search import router as search_router

settings = Settings()
app = FastAPI(title="The Study Wizard — API Gateway", version="0.1.0", redoc_url=None)
logger = logging.getLogger("uvicorn.error.gateway")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
register_errors(app)
app.include_router(auth_router)
app.include_router(conversations_router)
app.include_router(documents_router)
app.include_router(search_router)


@app.middleware("http")
async def trace_request(request: Request, call_next):
    incoming = request.headers.get("X-Request-ID", "")
    request_id = incoming if re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", incoming) else str(uuid4())
    request.state.request_id = request_id
    start = monotonic()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logger.info("%s %s %.0f ms request_id=%s", request.method,
                response.status_code, (monotonic() - start) * 1000, request_id)
    return response


@app.get("/")
async def index() -> dict[str, str]:
    return {"service": "API Gateway", "docs": "/docs", "health": "/health"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"service": "API Gateway", "status": "up"}


if __name__ == "__main__":
    uvicorn.run(app, host=settings.gateway_bind_host, port=settings.api_gateway_url.port)
