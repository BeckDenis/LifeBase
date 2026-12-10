"""The one error format of the API.

Every error response has the same body:

    {"error": {"code": "validation_error",
               "details": [{"loc": ["body", "name"], "type": "missing"}]}}

`code` is machine-readable: clients translate it into the user's language.
The API never returns UI text (see "Language and internationalization" in CLAUDE.md).
"""

from enum import StrEnum

from pydantic import BaseModel


class ErrorCode(StrEnum):
    """All error codes the API can return. Clients keep a translation for each."""

    BAD_REQUEST = "bad_request"
    NOT_AUTHENTICATED = "not_authenticated"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    CONFLICT = "conflict"
    VALIDATION_ERROR = "validation_error"
    INTERNAL_ERROR = "internal_error"
    # Any other HTTP error that has no dedicated code yet.
    HTTP_ERROR = "http_error"


class ErrorDetail(BaseModel):
    """One problem in the request, for example a missing or invalid field."""

    # Where the problem is: ["body", "name"], ["query", "page"], ...
    loc: list[str | int]
    # Machine-readable problem type, for example "missing" or "string_too_short".
    type: str


class ErrorBody(BaseModel):
    code: ErrorCode
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
