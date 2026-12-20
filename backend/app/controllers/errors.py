"""Translate domain errors raised by the model layer into HTTP responses."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.models.errors import Conflict, DomainError, NotFound


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error(_, exc: DomainError):
        status = 404 if isinstance(exc, NotFound) else 409 if isinstance(exc, Conflict) else 422
        return JSONResponse({"detail": str(exc)}, status_code=status)
