"""User administration service. Made-up demo values only (example.test addresses)."""

import pytest
from sqlalchemy.orm import Session

from app.models import AllowedEmail, Provider, Role, User, UserIdentity
from app.services import users
from app.services.users import UserAdminError


def test_create_admin(db_session: Session) -> None:
    user = users.create_admin(db_session, " Admin@Example.TEST ", "  Demo Admin ")

    assert user.email == "admin@example.test"
    assert user.display_name == "Demo Admin"
    assert user.role is Role.ADMIN
    assert user.is_active is True


def test_create_admin_rejects_existing_email(db_session: Session) -> None:
    users.create_admin(db_session, "admin@example.test", "Demo Admin")

    with pytest.raises(UserAdminError) as error:
        users.create_admin(db_session, "ADMIN@example.test", "Second")
    assert error.value.code == "user_exists"


@pytest.mark.parametrize(
    "email", ["", "no-at-sign", "two@@example.test", "with space@example.test", "a@nodot"]
)
def test_invalid_emails_are_rejected(db_session: Session, email: str) -> None:
    with pytest.raises(UserAdminError) as error:
        users.create_admin(db_session, email, "Demo")
    assert error.value.code == "invalid_email"

    with pytest.raises(UserAdminError):
        users.allow_email(db_session, email)


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_invalid_display_names_are_rejected(db_session: Session, name: str) -> None:
    with pytest.raises(UserAdminError) as error:
        users.create_admin(db_session, "admin@example.test", name)
    assert error.value.code == "invalid_display_name"


def test_allow_and_disallow_email(db_session: Session) -> None:
    users.allow_email(db_session, "Friend@Example.TEST")
    assert [e.email for e in users.list_allowed_emails(db_session)] == ["friend@example.test"]

    with pytest.raises(UserAdminError) as error:
        users.allow_email(db_session, "friend@example.test")
    assert error.value.code == "email_already_allowed"

    users.disallow_email(db_session, "FRIEND@example.test")
    assert users.list_allowed_emails(db_session) == []
    assert db_session.get(AllowedEmail, "friend@example.test") is None


def test_disallow_unknown_email(db_session: Session) -> None:
    with pytest.raises(UserAdminError) as error:
        users.disallow_email(db_session, "nobody@example.test")
    assert error.value.code == "email_not_allowed"


def test_disable_and_enable_user(db_session: Session) -> None:
    users.create_admin(db_session, "admin@example.test", "Demo Admin")

    assert users.set_active(db_session, "Admin@example.test", active=False).is_active is False
    assert users.set_active(db_session, "admin@example.test", active=True).is_active is True


def test_disable_unknown_user(db_session: Session) -> None:
    with pytest.raises(UserAdminError) as error:
        users.set_active(db_session, "nobody@example.test", active=False)
    assert error.value.code == "user_not_found"


def test_list_users_is_sorted_and_includes_identities(db_session: Session) -> None:
    second = User(email="b@example.test", display_name="B")
    second.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="sub-b"))
    db_session.add_all([second, User(email="a@example.test", display_name="A")])
    db_session.flush()

    listed = users.list_users(db_session)

    assert [u.email for u in listed] == ["a@example.test", "b@example.test"]
    assert [i.provider for i in listed[1].identities] == [Provider.GOOGLE]
