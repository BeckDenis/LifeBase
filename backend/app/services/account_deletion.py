"""Deleting an account: requested by the user, carried out after a grace period.

1. The user asks to delete their account, confirming with their email. The deletion is
   scheduled `account_deletion_grace_days` ahead and every session is ended.
2. Until then they may sign in again; the API then lets them only read their profile
   and cancel the deletion (`core/security.py`).
3. `purge_due_accounts` deletes due accounts with all their data. It runs daily on the
   server (`scripts/manage_users.py purge-deleted`).
Functions do not commit: the caller does.
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import FileStorage
from app.models import User
from app.models.common import utc_now
from app.models.user import normalize_email
from app.services.auth_sessions import revoke_user_sessions
from app.services.avatars import remove_uploaded_avatar
from app.services.watchlists import hand_over_watchlists


class EmailMismatchError(Exception):
    """The confirmation email is not the account's email."""


def request_deletion(
    session: Session, user: User, *, confirm_email: str, grace_days: int
) -> datetime:
    """Schedule the deletion and sign the user out everywhere. Returns the deletion time.

    Asking again keeps the first date: the grace period is a promise to the user.
    """
    if normalize_email(confirm_email) != user.email:
        raise EmailMismatchError
    if user.deletion_scheduled_at is None:
        user.deletion_scheduled_at = utc_now() + timedelta(days=grace_days)
    revoke_user_sessions(session, user.id)
    session.flush()
    return user.deletion_scheduled_at


def cancel_deletion(session: Session, user: User) -> None:
    user.deletion_scheduled_at = None
    session.flush()


def purge_due_accounts(
    session: Session, storage: FileStorage, now: datetime | None = None
) -> list[str]:
    """Delete every account whose deletion time has come. Returns their emails.

    The database removes the rows that belong to the user (foreign keys with
    ON DELETE CASCADE); their files are removed from the storage here, and the
    watchlists they own pass to another member or are deleted. Tests check that
    no table and no file keeps any of the user's data.
    """
    moment = now or utc_now()
    due = list(
        session.scalars(
            select(User)
            .where(User.deletion_scheduled_at.is_not(None), User.deletion_scheduled_at <= moment)
            .order_by(User.email)
        )
    )
    emails = [user.email for user in due]
    for user in due:
        remove_uploaded_avatar(storage, user)
        hand_over_watchlists(session, user)
        session.delete(user)
    session.flush()
    return emails
