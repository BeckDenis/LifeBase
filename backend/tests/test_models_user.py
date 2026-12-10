"""Users, identities and allowed emails: defaults and database constraints.

Made-up demo values only (example.test addresses).
"""

import uuid
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import AllowedEmail, Locale, Provider, Role, User, UserIdentity


def make_user(email: str = "demo@example.test", **fields: object) -> User:
    return User(email=email, display_name="Demo User", **fields)


def test_new_user_gets_defaults(db_session: Session) -> None:
    user = make_user()
    db_session.add(user)
    db_session.commit()

    assert isinstance(user.id, uuid.UUID)
    assert user.role is Role.USER
    assert user.locale is Locale.EN
    assert user.is_active is True
    assert user.telegram_id is None
    assert user.created_at.tzinfo is UTC
    assert user.updated_at == user.created_at


def test_client_can_choose_the_id(db_session: Session) -> None:
    # UUID keys let clients create records offline and send them later.
    chosen = uuid.uuid4()
    db_session.add(make_user(id=chosen))
    db_session.commit()

    assert db_session.get(User, chosen) is not None


def test_timestamps_are_utc_after_reload(db_session: Session) -> None:
    db_session.add(make_user())
    db_session.commit()
    db_session.expire_all()

    user = db_session.scalars(select(User)).one()
    assert user.created_at.tzinfo is UTC
    assert abs(datetime.now(UTC) - user.created_at) < timedelta(minutes=1)


def test_other_time_zones_are_stored_as_utc(db_session: Session) -> None:
    moment = datetime(2026, 1, 1, 15, 0, tzinfo=timezone(timedelta(hours=3)))
    db_session.add(make_user(created_at=moment))
    db_session.commit()
    db_session.expire_all()

    user = db_session.scalars(select(User)).one()
    assert user.created_at == moment
    assert user.created_at.hour == 12


def test_naive_datetimes_are_rejected(db_session: Session) -> None:
    db_session.add(make_user(created_at=datetime(2026, 1, 1, 12, 0)))

    with pytest.raises(StatementError, match="Naive datetime"):
        db_session.commit()


def test_updated_at_changes_on_update(db_session: Session) -> None:
    user = make_user()
    db_session.add(user)
    db_session.commit()
    first = user.updated_at

    user.display_name = "Renamed User"
    db_session.commit()

    assert user.updated_at > first
    assert user.created_at == first


def test_email_is_stored_in_lower_case(db_session: Session) -> None:
    db_session.add(make_user(email="  Demo.User@Example.TEST "))
    db_session.commit()

    assert db_session.scalars(select(User.email)).one() == "demo.user@example.test"


def test_email_is_unique_regardless_of_case(db_session: Session) -> None:
    db_session.add(make_user(email="demo@example.test"))
    db_session.commit()
    db_session.add(make_user(email="DEMO@example.test"))

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_unknown_role_is_rejected_by_the_database(db_session: Session) -> None:
    with pytest.raises(IntegrityError, match="ck_users_user_role"):
        db_session.execute(
            text(
                "INSERT INTO users (id, email, display_name, username, locale, role, is_active, "
                "created_at, updated_at) VALUES ('00000000000000000000000000000001', "
                "'raw@example.test', 'Raw', 'raw', 'en', 'superuser', 1, "
                "'2026-01-01 00:00:00', '2026-01-01 00:00:00')"
            )
        )


def test_identity_links_provider_account_to_user(db_session: Session) -> None:
    user = make_user()
    user.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="google-sub-1"))
    db_session.add(user)
    db_session.commit()

    identity = db_session.scalars(select(UserIdentity)).one()
    assert identity.user is user
    assert identity.provider is Provider.GOOGLE


def test_provider_account_belongs_to_one_user(db_session: Session) -> None:
    first, second = make_user("one@example.test"), make_user("two@example.test")
    first.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="same-sub"))
    second.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="same-sub"))
    db_session.add_all([first, second])

    with pytest.raises(IntegrityError, match="provider, user_identities.subject"):
        db_session.commit()


def test_user_links_one_account_per_provider(db_session: Session) -> None:
    user = make_user()
    user.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="sub-a"))
    user.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="sub-b"))
    db_session.add(user)

    with pytest.raises(IntegrityError, match="user_id, user_identities.provider"):
        db_session.commit()


def test_deleting_a_user_deletes_their_identities(db_session: Session) -> None:
    user = make_user()
    user.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="sub-1"))
    db_session.add(user)
    db_session.commit()

    # Deleted in the database itself (ON DELETE CASCADE), not only by the ORM.
    db_session.execute(text("DELETE FROM users"))
    db_session.commit()

    assert db_session.scalars(select(UserIdentity)).all() == []


def test_allowed_email_is_normalized_and_unique(db_session: Session) -> None:
    db_session.add(AllowedEmail(email="Friend@Example.TEST"))
    db_session.commit()
    assert db_session.get(AllowedEmail, "friend@example.test") is not None

    db_session.add(AllowedEmail(email="friend@example.test"))
    with pytest.raises(IntegrityError):
        db_session.commit()
