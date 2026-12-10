"""The signed-in user's own account. Sign-in endpoints are public and live in auth_google."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser, clear_session_cookies
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.users import DeletionRequest, DeletionScheduled, ProfileUpdate, UserResponse
from app.services.account_deletion import EmailMismatchError, cancel_deletion, request_deletion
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


@router.post(
    "/me/deletion",
    response_model=DeletionScheduled,
    operation_id="request_account_deletion",
    responses={400: {"model": ErrorResponse, "description": "Wrong email (code: email_mismatch)"}},
)
def request_my_deletion(
    body: DeletionRequest,
    user: CurrentUser,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeletionScheduled:
    """Schedule the deletion of the account and all its data.

    The user confirms by typing their email (`email_mismatch` otherwise). Every session
    ends at once. Until the returned time the user can sign in again and cancel; after
    it the account and its data are deleted for good.
    """
    try:
        scheduled_at = request_deletion(
            db,
            user,
            confirm_email=body.confirm_email,
            grace_days=settings.account_deletion_grace_days,
        )
    except EmailMismatchError:
        raise ApiError(400, ErrorCode.EMAIL_MISMATCH) from None
    db.commit()
    clear_session_cookies(response)
    return DeletionScheduled(deletion_scheduled_at=scheduled_at)


@router.delete("/me/deletion", response_model=UserResponse, operation_id="cancel_account_deletion")
def cancel_my_deletion(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> UserResponse:
    """Cancel a requested deletion; the account works as before. Does nothing if none."""
    cancel_deletion(db, user)
    db.commit()
    return UserResponse.model_validate(user)
