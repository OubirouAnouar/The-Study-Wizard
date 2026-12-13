from http import HTTPStatus
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from sqlalchemy.exc import OperationalError, TimeoutError as DatabaseTimeout

logger = logging.getLogger("uvicorn.error.gateway")


def error_response(request, status, code, message, headers=None):
    request_id = request.state.request_id
    return JSONResponse(
        {"error": {"code": code, "message": message, "request_id": request_id}},
        status_code=status,
        headers={**(headers or {}), "X-Request-ID": request_id},
    )


def register_errors(app: FastAPI) -> None:
    @app.exception_handler(OperationalError)
    @app.exception_handler(DatabaseTimeout)
    async def database_unavailable(request: Request, exc: Exception):
        logger.warning("PostgreSQL indisponible request_id=%s", request.state.request_id)
        return error_response(request, 503, "DATABASE_UNAVAILABLE", "PostgreSQL est indisponible.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error_response(request, exc.status_code, HTTPStatus(exc.status_code).name,
                              exc.detail, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return error_response(request, 422, "INVALID_REQUEST", "Requête invalide.")

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("Erreur interne request_id=%s", request.state.request_id, exc_info=exc)
        return error_response(request, 500, "INTERNAL_ERROR", "Erreur interne.")
