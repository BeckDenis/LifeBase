"""The signed-in user's own account. Sign-in endpoints are public and live in auth_google."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import CurrentUser
from app.schemas.users import ProfileUpdate, UserResponse
from app.services.profile import set_enabled_sections, set_onboarding_completed

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserResponse, operation_id="get_current_user")
def get_me(user: CurrentUser) -> UserResponse:
    """Who is signed in: profile of the user the access token belongs to."""
    return UserResponse.model_validate(user)


@router.patch("/me", response_model=UserResponse, operation_id="update_current_user")
def update_me(
    changes: ProfileUpdate, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> UserResponse:
    """Change the signed-in user's profile settings. Fields left out stay as they are."""
    values = changes.model_dump(exclude_unset=True)
    sections = values.pop("enabled_sections", None)
    completed = values.pop("onboarding_completed", None)
    for field, value in values.items():
        setattr(user, field, value)
    if sections is not None:
        set_enabled_sections(db, user, sections)
    if completed is not None:
        set_onboarding_completed(user, completed=completed)
    db.commit()
    return UserResponse.model_validate(user)
