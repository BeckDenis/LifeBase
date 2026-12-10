"""LifeBase backend entry point.

Run locally (from the repository root):
    .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --reload
"""

from fastapi import FastAPI

from app.core.config import get_settings
from app.routers import health

API_V1_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.include_router(health.router, prefix=API_V1_PREFIX)
    return app


app = create_app()
