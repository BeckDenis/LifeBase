"""The signed-in user's own account. Sign-in endpoints are public and live in auth_google."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import CurrentUser
from app.schemas.users import ProfileUpdate, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserResponse, operation_id="get_current_user")
def get_me(user: CurrentUser) -> UserResponse:
    """Who is signed in: profile of the user the access token belongs to."""
    return UserResponse.model_validate(user)


@router.patch("/me", response_model=UserResponse, operation_id="update_current_user")
def update_me(
    changes: ProfileUpdate, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> UserResponse:
    """Change the signed-in user's display name or interface language."""
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    return UserResponse.model_validate(user)
