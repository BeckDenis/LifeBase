"""Turns every error into the one API error format (app/schemas/errors.py).

Endpoints and services raise ApiError with a code; FastAPI and Starlette errors
(unknown path, validation, unexpected exceptions) are converted here as well.
"""

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.errors import ErrorBody, ErrorCode, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

# Codes for the errors that Starlette and FastAPI raise themselves, by HTTP status.
_CODE_BY_STATUS = {
    400: ErrorCode.BAD_REQUEST,
    401: ErrorCode.NOT_AUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    409: ErrorCode.CONFLICT,
}


class ApiError(Exception):
    """An expected error with an HTTP status and a machine-readable code."""

    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        details: list[ErrorDetail] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code.value)
        self.status_code = status_code
        self.code = code
        self.details = details
        self.headers = headers


def error_response(
    status_code: int,
    code: ErrorCode,
    details: list[ErrorDetail] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, details=details))
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json", exclude_none=True),
        headers=headers,
    )


async def _handle_api_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return error_response(exc.status_code, exc.code, exc.details, exc.headers)


async def _handle_http_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _CODE_BY_STATUS.get(exc.status_code, ErrorCode.HTTP_ERROR)
    return error_response(exc.status_code, code, headers=exc.headers)


async def _handle_validation_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Only the location and the type of each problem: the submitted values are not
    # echoed back, so personal data never ends up in error responses or logs.
    errors: list[dict[str, Any]] = list(exc.errors())
    details = [ErrorDetail(loc=list(err["loc"]), type=str(err["type"])) for err in errors]
    return error_response(422, ErrorCode.VALIDATION_ERROR, details)


async def _handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
    # Full details go to the server log only; the client learns nothing about internals.
    logger.exception("Unhandled error", exc_info=exc)
    return error_response(500, ErrorCode.INTERNAL_ERROR)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _handle_api_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)


# Documented in OpenAPI for every endpoint, so generated clients know the error shape.
COMMON_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "Invalid request (code: validation_error)"},
    500: {"model": ErrorResponse, "description": "Unexpected server error (code: internal_error)"},
}
AUTH_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Not signed in (code: not_authenticated)"},
    403: {
        "model": ErrorResponse,
        "description": "Account scheduled for deletion (code: account_pending_deletion)",
    },
}
