"""Google sign-in with OpenID Connect (authorization code flow with PKCE).

1. start: the browser is sent to Google with a random `state`, `nonce` and a PKCE
   challenge. The three secrets are kept in a short-lived signed cookie, not in server
   memory, so the backend stays stateless.
2. callback: Google sends the browser back with a one-time code. The backend checks
   `state` against the cookie, exchanges the code (plus the PKCE verifier and the client
   secret) directly with Google, and checks the ID token's claims.

The ID token comes straight from Google's token endpoint over HTTPS, authenticated with
the client secret, so its signature does not need a separate check (OpenID Connect Core
3.1.3.7, and Google's own guidance). Its claims are always checked: issuer, audience,
expiry, nonce and a verified email.
"""

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx2
import jwt
from pydantic import SecretStr

from app.models.common import utc_now
from app.schemas.errors import ErrorCode

AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
CALLBACK_PATH = "/api/v1/auth/google/callback"
FLOW_TTL = timedelta(minutes=10)
_FLOW_AUDIENCE = "lifebase-google-flow"
_FLOW_ALGORITHM = "HS256"
_HTTP_TIMEOUT = 10.0


class SignInError(Exception):
    """Sign-in did not succeed; `code` is shown to the user (translated by the client)."""

    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code.value)
        self.code = code


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str
    name: str | None


@dataclass(frozen=True)
class AuthorizationRequest:
    url: str
    # Value for the signed flow cookie; it holds state, nonce and the PKCE verifier.
    flow_cookie: str


def redirect_uri(public_url: str) -> str:
    return public_url + CALLBACK_PATH


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def start(client_id: str, public_url: str, secret_key: SecretStr) -> AuthorizationRequest:
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    query = {
        "client_id": client_id,
        "redirect_uri": redirect_uri(public_url),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": _pkce_challenge(verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    now = utc_now()
    flow_cookie = jwt.encode(
        {
            "state": state,
            "nonce": nonce,
            "verifier": verifier,
            "aud": _FLOW_AUDIENCE,
            "iat": now,
            "exp": now + FLOW_TTL,
        },
        secret_key.get_secret_value(),
        algorithm=_FLOW_ALGORITHM,
    )
    return AuthorizationRequest(f"{AUTHORIZATION_ENDPOINT}?{urlencode(query)}", flow_cookie)


def _read_flow_cookie(flow_cookie: str | None, state: str, secret_key: SecretStr) -> dict[str, Any]:
    """The flow must have started in this browser less than FLOW_TTL ago (blocks login CSRF)."""
    if not flow_cookie:
        raise SignInError(ErrorCode.SIGN_IN_FAILED)
    try:
        flow: dict[str, Any] = jwt.decode(
            flow_cookie,
            secret_key.get_secret_value(),
            algorithms=[_FLOW_ALGORITHM],
            audience=_FLOW_AUDIENCE,
            options={"require": ["state", "nonce", "verifier", "exp"]},
        )
    except jwt.PyJWTError:
        raise SignInError(ErrorCode.SIGN_IN_FAILED) from None
    if not hmac.compare_digest(str(flow["state"]), state):
        raise SignInError(ErrorCode.SIGN_IN_FAILED)
    return flow


def _exchange_code(
    http: httpx2.Client,
    code: str,
    verifier: str,
    client_id: str,
    client_secret: SecretStr,
    public_url: str,
) -> str:
    try:
        response = http.post(
            TOKEN_ENDPOINT,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": verifier,
                "client_id": client_id,
                "client_secret": client_secret.get_secret_value(),
                "redirect_uri": redirect_uri(public_url),
            },
            timeout=_HTTP_TIMEOUT,
        )
        response.raise_for_status()
        id_token = response.json()["id_token"]
    except (httpx2.HTTPError, ValueError, KeyError, TypeError):
        raise SignInError(ErrorCode.SIGN_IN_FAILED) from None
    if not isinstance(id_token, str):
        raise SignInError(ErrorCode.SIGN_IN_FAILED)
    return id_token


def _identity_from_id_token(id_token: str, client_id: str, nonce: str) -> GoogleIdentity:
    try:
        claims: dict[str, Any] = jwt.decode(
            id_token,
            # See the module docstring: received directly from Google over HTTPS.
            # Turning off the signature check turns off every other check in PyJWT too,
            # so the claim checks are switched back on explicitly (tests cover each one).
            options={
                "verify_signature": False,
                "verify_aud": True,
                "verify_iss": True,
                "verify_exp": True,
                "require": ["iss", "sub", "aud", "exp"],
            },
            audience=client_id,
            issuer=sorted(_ISSUERS),
        )
    except jwt.PyJWTError:
        raise SignInError(ErrorCode.SIGN_IN_FAILED) from None
    if not hmac.compare_digest(str(claims.get("nonce", "")), nonce):
        raise SignInError(ErrorCode.SIGN_IN_FAILED)
    email = claims.get("email")
    if not isinstance(email, str) or claims.get("email_verified") is not True:
        raise SignInError(ErrorCode.EMAIL_NOT_VERIFIED)
    name = claims.get("name")
    return GoogleIdentity(
        subject=str(claims["sub"]), email=email, name=name if isinstance(name, str) else None
    )


def finish(
    http: httpx2.Client,
    *,
    code: str,
    state: str,
    flow_cookie: str | None,
    client_id: str,
    client_secret: SecretStr,
    public_url: str,
    secret_key: SecretStr,
) -> GoogleIdentity:
    """Check the callback and return who signed in, or raise SignInError."""
    flow = _read_flow_cookie(flow_cookie, state, secret_key)
    id_token = _exchange_code(http, code, flow["verifier"], client_id, client_secret, public_url)
    return _identity_from_id_token(id_token, client_id, flow["nonce"])
