"""Uploaded avatar pictures by their unguessable address.

Public on purpose (agreed with the author in stage 4, step 8): the address contains a
random token that the API gives only to people allowed to see the user (the owner now;
members of shared lists and the public profile later). Without sign-in the picture
shows everywhere: in the website, the apps and Telegram. A new upload or removal makes
the old address stop working.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import ApiError
from app.core.storage import FileStorage, get_storage
from app.models import User
from app.schemas.errors import ErrorCode, ErrorResponse
from app.services.avatars import avatar_key

router = APIRouter(prefix="/avatars", tags=["avatars"])


@router.get(
    "/{token}",
    operation_id="get_avatar",
    response_class=Response,
    responses={
        200: {"content": {"image/webp": {}}, "description": "The picture (WebP)"},
        404: {"model": ErrorResponse, "description": "No such picture (code: not_found)"},
    },
)
def get_avatar(
    token: Annotated[str, Path(max_length=64, pattern=r"^[A-Za-z0-9_-]+$")],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_storage)],
) -> Response:
    """An uploaded avatar. The address changes with every upload, so it is cached for good."""
    owner = db.scalars(select(User).where(User.avatar_token == token)).one_or_none()
    hidden = owner is None or not owner.is_active or owner.deletion_scheduled_at is not None
    picture = None if hidden else storage.load(avatar_key(token))
    if picture is None:
        raise ApiError(404, ErrorCode.NOT_FOUND)
    return Response(
        picture,
        media_type="image/webp",
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )
