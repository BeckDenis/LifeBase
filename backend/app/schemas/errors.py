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
    # The server is up, but something it needs (the database) does not answer.
    SERVICE_UNAVAILABLE = "service_unavailable"
    # Too many requests in a short time; the Retry-After header says how many seconds
    # to wait. Sign-in redirects to the site with ?sign_in_error=rate_limited instead.
    RATE_LIMITED = "rate_limited"
    # Any other HTTP error that has no dedicated code yet.
    HTTP_ERROR = "http_error"

    # Sign-in. The callback redirects the browser to the site with ?sign_in_error=<code>.
    # Google sign-in is not configured on this server (no client or SECRET_KEY).
    SIGN_IN_UNAVAILABLE = "sign_in_unavailable"
    # The user cancelled on Google's page.
    SIGN_IN_CANCELLED = "sign_in_cancelled"
    # Expired or forged attempt, or Google did not confirm it. Starting again helps.
    SIGN_IN_FAILED = "sign_in_failed"
    EMAIL_NOT_VERIFIED = "email_not_verified"
    # This email may not sign up (registration mode and allow-list).
    REGISTRATION_CLOSED = "registration_closed"
    # The account was disabled by an administrator.
    ACCOUNT_DISABLED = "account_disabled"
    # The email belongs to a user linked to another Google account.
    ACCOUNT_CONFLICT = "account_conflict"
    # A request that changes data with session cookies did not come from our site.
    CSRF_FAILED = "csrf_failed"

    # Account deletion.
    # The account is scheduled for deletion: only the profile can be read and the
    # deletion cancelled until then.
    ACCOUNT_PENDING_DELETION = "account_pending_deletion"
    # The email typed to confirm the deletion is not the account's email.
    EMAIL_MISMATCH = "email_mismatch"

    # Uploads.
    # The file is larger than the limit for this kind of upload.
    FILE_TOO_LARGE = "file_too_large"
    # Not a picture in a supported format (JPEG, PNG, WebP), or a damaged one.
    UNSUPPORTED_IMAGE = "unsupported_image"

    # Profile.
    # Another account has this nickname (or it is reserved).
    USERNAME_TAKEN = "username_taken"
    # The nickname was changed recently; the profile says from when it can change again.
    USERNAME_CHANGE_TOO_SOON = "username_change_too_soon"

    # Watchlists.
    # No such watchlist, or the user is not a member (existence is not revealed).
    WATCHLIST_NOT_FOUND = "watchlist_not_found"
    # Only the owner of the watchlist may do this.
    WATCHLIST_OWNER_ONLY = "watchlist_owner_only"
    # The user already owns as many watchlists as the server allows.
    WATCHLIST_LIMIT_REACHED = "watchlist_limit_reached"
    # The person is not a member of this watchlist.
    WATCHLIST_MEMBER_NOT_FOUND = "watchlist_member_not_found"
    # The watchlist has as many members as allowed; nobody else can join.
    WATCHLIST_MEMBER_LIMIT_REACHED = "watchlist_member_limit_reached"
    # The watchlist has as many open invites as allowed; revoke one first.
    INVITE_LIMIT_REACHED = "invite_limit_reached"
    # No open invite with this link: unknown, already used, revoked or expired.
    INVITE_NOT_FOUND = "invite_not_found"
    # No such entry, or the user is not a member of its watchlist.
    TITLE_NOT_FOUND = "title_not_found"
    # This TMDB title is already in the watchlist.
    TITLE_ALREADY_IN_WATCHLIST = "title_already_in_watchlist"
    # The watchlist has as many entries as allowed.
    TITLE_LIMIT_REACHED = "title_limit_reached"
    # A genre ID that is not in the fixed genre list.
    GENRE_NOT_FOUND = "genre_not_found"
    # No such label in this watchlist, or the user is not a member.
    LABEL_NOT_FOUND = "label_not_found"
    # The watchlist already has a label with this name (letter case ignored).
    LABEL_ALREADY_EXISTS = "label_already_exists"
    # The watchlist has as many labels as allowed.
    LABEL_LIMIT_REACHED = "label_limit_reached"
    # Title search is not configured on this server, or TMDB did not answer.
    MEDIA_SEARCH_UNAVAILABLE = "media_search_unavailable"
    # A TMDB entry takes its original name, year and poster from TMDB.
    TMDB_FIELD_NOT_EDITABLE = "tmdb_field_not_editable"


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
