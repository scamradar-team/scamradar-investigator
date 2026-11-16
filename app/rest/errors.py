"""Errores de la entrada REST: mismos códigos de negocio que el BFF, sin texto interno."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.investigations.gateway import (
    InvestigationConflictError,
    InvestigationNotFoundError,
    PersistenceUnavailableError,
)


class UnauthenticatedError(Exception):
    """Falta el token interno del BFF o es incorrecto."""


def error_response(status: int, code: str, retryable: bool = False) -> JSONResponse:
    """Respuesta de error `{ "error": { "code", "retryable" } }`."""
    return JSONResponse({"error": {"code": code, "retryable": retryable}}, status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    """Traduce las excepciones de negocio a respuestas HTTP estables."""

    @app.exception_handler(UnauthenticatedError)
    async def _unauthenticated(_: Request, __: UnauthenticatedError) -> JSONResponse:
        return error_response(401, "UNAUTHENTICATED")

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, __: RequestValidationError) -> JSONResponse:
        return error_response(400, "BAD_USER_INPUT")

    @app.exception_handler(InvestigationNotFoundError)
    async def _not_found(_: Request, __: InvestigationNotFoundError) -> JSONResponse:
        return error_response(404, "NOT_FOUND")

    @app.exception_handler(InvestigationConflictError)
    async def _conflict(_: Request, __: InvestigationConflictError) -> JSONResponse:
        return error_response(409, "CONFLICT")

    @app.exception_handler(PersistenceUnavailableError)
    async def _unavailable(_: Request, __: PersistenceUnavailableError) -> JSONResponse:
        return error_response(503, "SERVICE_UNAVAILABLE", retryable=True)
