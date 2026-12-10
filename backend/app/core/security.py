"""Access control for endpoints.

Every router is protected by `require_auth` unless it is explicitly listed as public
in app/main.py. Tests check through the OpenAPI schema and real requests that no other
endpoint is reachable without sign-in.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import ApiError
from app.schemas.errors import ErrorCode

# How clients send the access token. Declared as security schemes, so OpenAPI marks
# protected endpoints and generated clients know how to authenticate.
# Web: an httpOnly cookie set by the server. Mobile apps: an "Authorization: Bearer" header.
ACCESS_TOKEN_COOKIE = "access_token"
cookie_scheme = APIKeyCookie(name=ACCESS_TOKEN_COOKIE, auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


def require_auth(
    cookie_token: Annotated[str | None, Depends(cookie_scheme)],
    bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> None:
    """FastAPI dependency: the request must come from a signed-in user.

    Sign-in is added in roadmap stage 3, step 7, which verifies the token here.
    Until then no token is valid, so every protected endpoint answers 401.
    """
    raise ApiError(401, ErrorCode.NOT_AUTHENTICATED)
