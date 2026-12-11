"""LifeBase backend entry point.

Run locally (from the repository root):
    .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --reload
"""

from fastapi import APIRouter, Depends, FastAPI

from app.core.csrf import register_csrf_protection
from app.core.errors import AUTH_ERROR_RESPONSES, COMMON_ERROR_RESPONSES, register_error_handlers
from app.core.security import require_auth
from app.routers import (
    auth,
    auth_google,
    auth_tokens,
    avatars,
    health,
    invites,
    labels,
    media,
    titles,
    watchlists,
)

API_V1_PREFIX = "/api/v1"
# The API contract's name and version in the OpenAPI schema. Constant, not from settings:
# the committed schema (docs/api/openapi.json) must not depend on a deployment's .env.
API_TITLE = "LifeBase API"
API_VERSION = "0.1.0"

# Secure by default: endpoints require a signed-in user unless their router is listed here.
# Adding a router to this list is a security decision; tests list the public paths too.
PUBLIC_ROUTERS: list[APIRouter] = [
    health.router,
    auth_google.router,
    auth_tokens.router,
    # Uploaded avatars by unguessable address (agreed in stage 4, step 8).
    avatars.router,
]
PROTECTED_ROUTERS: list[APIRouter] = [
    auth.router,
    watchlists.router,
    invites.router,
    titles.router,
    labels.router,
    media.router,
]


def create_app() -> FastAPI:
    app = FastAPI(title=API_TITLE, version=API_VERSION)
    register_error_handlers(app)
    register_csrf_protection(app)
    for router in PUBLIC_ROUTERS:
        app.include_router(router, prefix=API_V1_PREFIX, responses=COMMON_ERROR_RESPONSES)
    for router in PROTECTED_ROUTERS:
        app.include_router(
            router,
            prefix=API_V1_PREFIX,
            dependencies=[Depends(require_auth)],
            responses={**COMMON_ERROR_RESPONSES, **AUTH_ERROR_RESPONSES},
        )
    return app


app = create_app()
