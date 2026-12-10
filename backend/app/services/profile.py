"""The user's own profile settings. Functions do not commit: the caller does."""

from enum import StrEnum

from sqlalchemy.orm import Session

from app.models import Section, User, UserSection
from app.models.common import utc_now


class DefaultAvatar(StrEnum):
    """Codes of the default avatar pictures. Clients ship a picture for each code.

    The pictures may be redrawn without changing codes. New codes may be added (an
    additive API change); existing ones are never removed while installed apps exist.
    """

    AVATAR_01 = "avatar_01"
    AVATAR_02 = "avatar_02"
    AVATAR_03 = "avatar_03"
    AVATAR_04 = "avatar_04"
    AVATAR_05 = "avatar_05"
    AVATAR_06 = "avatar_06"
    AVATAR_07 = "avatar_07"
    AVATAR_08 = "avatar_08"
    AVATAR_09 = "avatar_09"
    AVATAR_10 = "avatar_10"
    AVATAR_11 = "avatar_11"
    AVATAR_12 = "avatar_12"


def set_enabled_sections(session: Session, user: User, sections: list[Section]) -> None:
    """Make exactly these sections enabled; the rest are turned off."""
    wanted = set(sections)
    current = {row.section: row for row in user.sections}
    for section, row in current.items():
        if section not in wanted:
            user.sections.remove(row)
    for section in wanted - current.keys():
        user.sections.append(UserSection(section=section))
    if wanted != current.keys():
        # The users row itself may not change, but clients sync the profile by updated_at.
        user.updated_at = utc_now()
    session.flush()


def set_onboarding_completed(user: User, *, completed: bool) -> None:
    """Mark the first-visit setup as done (keeping the first moment) or as not done."""
    if not completed:
        user.onboarding_completed_at = None
    elif user.onboarding_completed_at is None:
        user.onboarding_completed_at = utc_now()
