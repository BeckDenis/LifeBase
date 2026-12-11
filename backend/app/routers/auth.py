"""The signed-in user's own account. Sign-in endpoints are public and live in auth_google."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.rate_limiting import RATE_LIMIT_RESPONSE, limit_per_user
from app.core.security import CurrentUser, clear_session_cookies
from app.core.storage import FileStorage, get_storage
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.users import (
    DeletionRequest,
    DeletionScheduled,
    ProfileUpdate,
    Username,
    UsernameAvailability,
    UserResponse,
)
from app.services.account_deletion import EmailMismatchError, cancel_deletion, request_deletion
from app.services.avatars import (
    MAX_UPLOAD_BYTES,
    UnsupportedImageError,
    remove_uploaded_avatar,
    set_uploaded_avatar,
)
from app.services.profile import set_enabled_sections, set_onboarding_completed
from app.services.usernames import (
    UsernameChangeTooSoonError,
    UsernameTakenError,
    change_username,
    is_available,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_limit_uploads = limit_per_user("uploads", lambda settings: settings.rate_limit_uploads)
_limit_username_checks = limit_per_user(
    "username_checks", lambda settings: settings.rate_limit_username_checks
)


@router.get("/me", response_model=UserResponse, operation_id="get_current_user")
def get_me(user: CurrentUser) -> UserResponse:
    """Who is signed in: profile of the user the access token belongs to."""
    return UserResponse.model_validate(user)


@router.patch(
    "/me",
    response_model=UserResponse,
    operation_id="update_current_user",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Nickname taken or changed too recently "
            "(codes: username_taken, username_change_too_soon)",
        }
    },
)
def update_me(
    changes: ProfileUpdate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_storage)],
) -> UserResponse:
    """Change the signed-in user's profile settings. Fields left out stay as they are."""
    values = changes.model_dump(exclude_unset=True)
    username = values.pop("username", None)
    if username is not None:
        # Before onboarding is marked complete, so a nickname chosen there is free.
        try:
            change_username(db, user, username)
        except UsernameTakenError:
            raise ApiError(409, ErrorCode.USERNAME_TAKEN) from None
        except UsernameChangeTooSoonError:
            raise ApiError(409, ErrorCode.USERNAME_CHANGE_TOO_SOON) from None
    sections = values.pop("enabled_sections", None)
    completed = values.pop("onboarding_completed", None)
    if values.get("default_avatar") is not None:
        # Choosing a default picture replaces an uploaded one.
        remove_uploaded_avatar(storage, user)
    for field, value in values.items():
        setattr(user, field, value)
    if sections is not None:
        set_enabled_sections(db, user, sections)
    if completed is not None:
        set_onboarding_completed(user, completed=completed)
    try:
        db.commit()
    except IntegrityError:
        # Another request took the same nickname a moment earlier.
        db.rollback()
        raise ApiError(409, ErrorCode.USERNAME_TAKEN) from None
    return UserResponse.model_validate(user)


@router.get(
    "/username-availability",
    response_model=UsernameAvailability,
    operation_id="check_username_availability",
    dependencies=[Depends(_limit_username_checks)],
    responses=RATE_LIMIT_RESPONSE,
)
def check_username(
    username: Annotated[Username, Query()],
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> UsernameAvailability:
    """Whether the signed-in user could take this nickname (format errors: 422)."""
    return UsernameAvailability(username=username, available=is_available(db, username, user))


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
    clear_session_cookies(response, settings)
    return DeletionScheduled(deletion_scheduled_at=scheduled_at)


@router.delete("/me/deletion", response_model=UserResponse, operation_id="cancel_account_deletion")
def cancel_my_deletion(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> UserResponse:
    """Cancel a requested deletion; the account works as before. Does nothing if none."""
    cancel_deletion(db, user)
    db.commit()
    return UserResponse.model_validate(user)


@router.put(
    "/me/avatar",
    response_model=UserResponse,
    operation_id="upload_avatar",
    dependencies=[Depends(_limit_uploads)],
    responses={
        400: {"model": ErrorResponse, "description": "Not a picture (code: unsupported_image)"},
        413: {"model": ErrorResponse, "description": "Over 5 MB (code: file_too_large)"},
        **RATE_LIMIT_RESPONSE,
    },
)
async def upload_my_avatar(
    file: UploadFile,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_storage)],
) -> UserResponse:
    """Upload a picture as the avatar (JPEG, PNG or WebP, up to 5 MB).

    It is cut to a centered square, reduced to 512x512 and stored as WebP without the
    photo's metadata. It replaces the previous upload and a chosen default avatar.
    """
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ApiError(413, ErrorCode.FILE_TOO_LARGE)
    try:
        set_uploaded_avatar(storage, user, data)
    except UnsupportedImageError:
        raise ApiError(400, ErrorCode.UNSUPPORTED_IMAGE) from None
    db.commit()
    return UserResponse.model_validate(user)


@router.delete("/me/avatar", response_model=UserResponse, operation_id="delete_avatar")
def delete_my_avatar(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_storage)],
) -> UserResponse:
    """Remove the uploaded avatar. Does nothing if there is none."""
    remove_uploaded_avatar(storage, user)
    db.commit()
    return UserResponse.model_validate(user)
