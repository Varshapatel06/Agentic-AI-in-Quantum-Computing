"""One error shape for every endpoint: ErrorResponse {error: {code, message, details, retryable}}.

Codes: INVALID_REQUEST (422), TOOL_FAILED (400), NOT_FOUND (404), BUSY (503), TIMEOUT (504), INTERNAL (500).
Messages pass through redact() so API keys never reach a client or a log.
"""

import logging
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.agent.llm import redact
from backend.quantum.convert import QuantumEngineError
from backend.schemas.models import ErrorBody, ErrorResponse

log = logging.getLogger("qagent.api")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Optional[dict] = None, retryable: bool = False):
        super().__init__(message)
        self.status, self.code, self.message, self.details, self.retryable = status, code, message, details, retryable


def error_response(status: int, code: str, message: str, details: Optional[dict[str, Any]] = None,
                   retryable: bool = False) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=redact(message), details=details, retryable=retryable))
    return JSONResponse(status_code=status, content=body.model_dump())


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return error_response(exc.status, exc.code, exc.message, exc.details, exc.retryable)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        errors = [{"field": ".".join(str(p) for p in e.get("loc", [])[1:]), "msg": e.get("msg", "")}
                  for e in exc.errors()]
        msg = "; ".join(f"{e['field'] or 'body'}: {e['msg']}" for e in errors) or "Invalid request"
        # "detail" kept in the FastAPI shape too, so older clients that read it still work
        resp = error_response(422, "INVALID_REQUEST", msg, {"errors": errors})
        return resp

    @app.exception_handler(QuantumEngineError)
    async def _engine(_: Request, exc: QuantumEngineError):
        return error_response(400, "TOOL_FAILED", str(exc))

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "INVALID_REQUEST"}.get(exc.status_code, "HTTP_ERROR")
        return error_response(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("unhandled error: %s", redact(str(exc)))
        return error_response(500, "INTERNAL", f"Internal error: {type(exc).__name__}")
