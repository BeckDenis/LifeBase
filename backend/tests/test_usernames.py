"""Nicknames: suggestions, availability and changes in the profile. Made-up demo values only."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Provider, User
from app.models.common import utc_now
from app.models.user import USERNAME_CHANGE_INTERVAL, USERNAME_MAX_LENGTH
from app.services import usernames, users
from app.services.sign_in import resolve_user
from tests.conftest import SignedInUser

ME = "/api/v1/auth/me"
AVAILABILITY = "/api/v1/auth/username-availability"


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


@pytest.fixture
def onboarded(sign_in: Callable[..., SignedInUser]) -> SignedInUser:
    """A user who has finished onboarding, so nickname changes are limited."""
    return sign_in("onboarded@example.test", "Onboarded", onboarding_completed_at=utc_now())


def reload(db_session: Session, signed_in: SignedInUser) -> User:
    db_session.expire_all()
    return db_session.get_one(User, signed_in.user.id)


# Suggestions


# Russian names are written as escapes: the repository keeps Cyrillic out of code.
@pytest.mark.parametrize(
    ("display_name", "expected"),
    [
        ("Anna Smith", "anna_smith"),
        ("\u0418\u0432\u0430\u043d \u041f\u0435\u0442\u0440\u043e\u0432", "ivan_petrov"),
        ("\u0429\u0443\u043a\u0430 \u0401\u0436", "shchuka_ezh"),
        ("  O'Brien-Jones!  ", "o_brien_jones"),
        ("🙂", "user"),
        ("Al", "user"),
    ],
)
def test_suggestion_from_display_name(
    db_session: Session, display_name: str, expected: str
) -> None:
    assert usernames.suggest_username(db_session, display_name) == expected


def test_long_name_leaves_room_for_a_suffix(db_session: Session) -> None:
    suggestion = usernames.suggest_username(db_session, "N" * 100)

    assert len(suggestion) == USERNAME_MAX_LENGTH - 5


def test_taken_suggestion_gets_a_number(
    db_session: Session, sign_in: Callable[..., SignedInUser]
) -> None:
    sign_in("anna@example.test", username="anna_smith")

    suggestion = usernames.suggest_username(db_session, "Anna Smith")

    assert suggestion.startswith("anna_smith_")
    assert len(suggestion) == len("anna_smith_0000")


def test_reserved_name_is_never_suggested(db_session: Session) -> None:
    assert usernames.suggest_username(db_session, "Admin").startswith("admin_")


def test_placeholder_when_every_attempt_is_taken(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(usernames, "_taken", lambda *_args, **_kwargs: True)

    assert usernames.suggest_username(db_session, "Anna").startswith("user_")


def test_new_google_user_gets_a_nickname_from_the_name(db_session: Session) -> None:
    user = resolve_user(
        db_session,
        provider=Provider.GOOGLE,
        subject="google-sub-1",
        email="new@example.test",
        name="Anna Smith",
        mode="open",
    )

    assert user.username == "anna_smith"


def test_admin_created_by_the_script_gets_a_nickname(db_session: Session) -> None:
    assert users.create_admin(db_session, "admin@example.test", "Demo Admin").username == (
        "demo_admin"
    )


def test_every_user_has_a_nickname_by_default(db_session: Session) -> None:
    user = User(email="plain@example.test", display_name="Plain")
    db_session.add(user)
    db_session.flush()

    assert user.username.startswith("user_")


# Changing the nickname


def test_change_nickname_during_onboarding_is_free(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    first = client.patch(ME, json={"username": "  Anna_Smith "}, headers=user_a.headers)
    second = client.patch(ME, json={"username": "anna"}, headers=user_a.headers)

    assert first.status_code == 200
    assert first.json()["username"] == "anna_smith"
    assert second.status_code == 200
    assert second.json()["username_change_available_at"] is None
    assert reload(db_session, user_a).username_changed_at is None


def test_nickname_chosen_with_onboarding_completion_is_free(
    client: TestClient, user_a: SignedInUser
) -> None:
    response = client.patch(
        ME, json={"username": "anna", "onboarding_completed": True}, headers=user_a.headers
    )

    assert response.status_code == 200
    assert response.json()["username_change_available_at"] is None


def test_change_after_onboarding_starts_the_interval(
    client: TestClient, db_session: Session, onboarded: SignedInUser
) -> None:
    response = client.patch(ME, json={"username": "first_choice"}, headers=onboarded.headers)

    assert response.status_code == 200
    available_at = response.json()["username_change_available_at"]
    assert available_at is not None
    assert reload(db_session, onboarded).username_change_available_at is not None

    again = client.patch(ME, json={"username": "second_choice"}, headers=onboarded.headers)

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "username_change_too_soon"
    assert reload(db_session, onboarded).username == "first_choice"


def test_change_is_allowed_again_after_the_interval(
    client: TestClient, db_session: Session, onboarded: SignedInUser
) -> None:
    user = reload(db_session, onboarded)
    user.username_changed_at = utc_now() - USERNAME_CHANGE_INTERVAL - timedelta(minutes=1)
    db_session.commit()

    response = client.patch(ME, json={"username": "later_choice"}, headers=onboarded.headers)

    assert response.status_code == 200
    assert response.json()["username"] == "later_choice"


def test_sending_the_same_nickname_changes_nothing(
    client: TestClient, db_session: Session, onboarded: SignedInUser
) -> None:
    current = reload(db_session, onboarded).username

    response = client.patch(ME, json={"username": current.upper()}, headers=onboarded.headers)

    assert response.status_code == 200
    assert reload(db_session, onboarded).username_changed_at is None


def test_nickname_of_another_user_is_taken(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    taken = reload(db_session, user_b).username

    response = client.patch(ME, json={"username": taken.upper()}, headers=user_a.headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "username_taken"
    assert reload(db_session, user_a).username != taken


def test_reserved_nickname_is_taken(client: TestClient, user_a: SignedInUser) -> None:
    response = client.patch(ME, json={"username": "Support"}, headers=user_a.headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "username_taken"


def test_simultaneous_change_to_the_same_nickname_is_taken(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The check passed for both requests; the unique constraint stops the second one.
    taken = reload(db_session, user_b).username
    monkeypatch.setattr(usernames, "_taken", lambda *_args, **_kwargs: False)

    response = client.patch(ME, json={"username": taken}, headers=user_a.headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "username_taken"


@pytest.mark.parametrize(
    "username",
    [
        "ab",
        "a" * 31,
        "anna-smith",
        "anna smith",
        "\u0430\u043d\u043d\u0430",
        "anna.smith",
        None,
        123,
    ],
)
def test_invalid_nickname_is_rejected(
    client: TestClient, db_session: Session, user_a: SignedInUser, username: Any
) -> None:
    before = reload(db_session, user_a).username

    response = client.patch(ME, json={"username": username}, headers=user_a.headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["loc"] == ["body", "username"]
    assert reload(db_session, user_a).username == before


# Availability


def test_free_nickname_is_available(client: TestClient, user_a: SignedInUser) -> None:
    response = client.get(AVAILABILITY, params={"username": " Free_Name "}, headers=user_a.headers)

    assert response.status_code == 200
    assert response.json() == {"username": "free_name", "available": True}


def test_own_nickname_is_available(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    own = reload(db_session, user_a).username

    response = client.get(AVAILABILITY, params={"username": own}, headers=user_a.headers)

    assert response.json()["available"] is True


@pytest.mark.parametrize("reserved", [False, True])
def test_taken_or_reserved_nickname_is_not_available(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    reserved: bool,
) -> None:
    username = "admin" if reserved else reload(db_session, user_b).username

    response = client.get(AVAILABILITY, params={"username": username}, headers=user_a.headers)

    assert response.json()["available"] is False


def test_availability_of_an_invalid_nickname_is_a_validation_error(
    client: TestClient, user_a: SignedInUser
) -> None:
    response = client.get(AVAILABILITY, params={"username": "a-b"}, headers=user_a.headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["loc"] == ["query", "username"]


def test_profile_shows_nickname_to_its_owner(client: TestClient, user_a: SignedInUser) -> None:
    body = client.get(ME, headers=user_a.headers).json()

    assert body["username"] == user_a.user.username
    assert body["username_change_available_at"] is None
