"""Rate limits as FastAPI dependencies. Counting itself is in services/rate_limits.py.

Usage on an endpoint of a protected router:

    @router.put("/me/avatar", dependencies=[Depends(limit_per_user("uploads", by_uploads))])

Client addresses come from uvicorn, which takes them from X-Forwarded-For set by the
proxies in front (the server's shared Caddy replaces any value a client sends).
"""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.limits import Limit
from app.core.security import CurrentUser
from app.schemas.errors import ErrorCode, ErrorResponse
from app.services.rate_limits import RateLimitedError, client_subject, hit

# Documented on every limited endpoint, so generated clients know the answer.
RATE_LIMIT_RESPONSE: dict[int | str, dict[str, Any]] = {
    429: {
        "model": ErrorResponse,
        "description": "Too many requests (code: rate_limited); "
        "the Retry-After header says how many seconds to wait",
    }
}


def _hash_secret(settings: Settings) -> str:
    return settings.secret_key.get_secret_value() if settings.secret_key else ""


def _count(db: Session, key: str, limit: Limit) -> None:
    """Count the request and commit at once, also when it is refused."""
    try:
        hit(db, key, limit)
    except RateLimitedError as error:
        db.commit()
        raise ApiError(
            429, ErrorCode.RATE_LIMITED, headers={"Retry-After": str(error.retry_after)}
        ) from None
    db.commit()


def limit_per_user(bucket: str, limit_of: Callable[[Settings], Limit]) -> Callable[..., None]:
    """A dependency counting the signed-in user's requests in `bucket`."""

    def dependency(
        user: CurrentUser,
        db: Annotated[Session, Depends(get_db)],
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> None:
        _count(db, f"{bucket}:user:{user.id}", limit_of(settings))

    return dependency


def within_limit_per_client(
    request: Request, db: Session, settings: Settings, bucket: str, limit: Limit
) -> bool:
    """Count a request by client address; False when it goes over the limit.

    For endpoints that answer with a redirect instead of an error (browser navigation).
    """
    host = request.client.host if request.client else None
    key = f"{bucket}:{client_subject(host, _hash_secret(settings))}"
    try:
        _count(db, key, limit)
    except ApiError:
        return False
    return True
