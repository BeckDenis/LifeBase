"""Health check: the server is up and its database answers.

External monitoring calls it; a failure means the site does not work for users.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.schemas.errors import ErrorCode, ErrorResponse

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


class HealthResponse(BaseModel):
    status: str
    app: str


@router.get(
    "/health",
    response_model=HealthResponse,
    operation_id="get_health",
    responses={
        503: {
            "model": ErrorResponse,
            "description": "The database does not answer (code: service_unavailable)",
        }
    },
)
def health(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # The reason goes to the server log only; the answer reveals nothing internal.
        logger.exception("Health check: the database does not answer")
        raise ApiError(503, ErrorCode.SERVICE_UNAVAILABLE) from None
    return HealthResponse(status="ok", app=settings.app_name)
