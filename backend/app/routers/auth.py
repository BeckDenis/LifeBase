"""The signed-in user's own account. Sign-in endpoints are public and live in auth_google."""

from fastapi import APIRouter

from app.core.security import CurrentUser
from app.schemas.users import UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserResponse, operation_id="get_current_user")
def get_me(user: CurrentUser) -> UserResponse:
    """Who is signed in: profile of the user the access token belongs to."""
    return UserResponse.model_validate(user)
