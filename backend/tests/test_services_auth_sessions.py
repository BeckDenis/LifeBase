"""Sign-in sessions: tokens are issued, checked and revoked. Made-up demo values only."""

import uuid
from datetime import timedelta

import jwt
import pytest
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.models import AuthSession, ClientType, User
from app.models.common import utc_now
from app.services import auth_sessions, users
from app.services.auth_sessions import InvalidTokenError, authenticate, create_session
from tests.conftest import TEST_SECRET_KEY

SECRET = SecretStr(TEST_SECRET_KEY)


@pytest.fixture
def user(db_session: Session) -> User:
    user = User(email="demo@example.test", display_name="Demo User")
    db_session.add(user)
    db_session.flush()
    return user


def test_create_session_stores_only_the_refresh_token_hash(db_session: Session, user: User) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)

    stored = db_session.get_one(AuthSession, tokens.session_id)
    assert stored.refresh_token_hash == auth_sessions.hash_token(tokens.refresh_token)
    assert tokens.refresh_token not in stored.refresh_token_hash
    assert stored.client is ClientType.WEB
    assert stored.revoked_at is None
    assert stored.expires_at == tokens.refresh_expires_at
    assert tokens.access_expires_at - utc_now() <= auth_sessions.ACCESS_TOKEN_TTL


def test_every_session_gets_different_tokens(db_session: Session, user: User) -> None:
    first = create_session(db_session, user, ClientType.WEB, SECRET)
    second = create_session(db_session, user, ClientType.MOBILE, SECRET)

    assert first.refresh_token != second.refresh_token
    assert first.access_token != second.access_token


def test_valid_access_token_returns_the_user(db_session: Session, user: User) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)

    assert authenticate(db_session, tokens.access_token, SECRET) is user


def _claims(token: str) -> dict[str, object]:
    return jwt.decode(token, options={"verify_signature": False})


def _sign(claims: dict[str, object], key: str = TEST_SECRET_KEY, alg: str = "HS256") -> str:
    return jwt.encode(claims, key, algorithm=alg)


@pytest.mark.parametrize(
    "make_token",
    [
        pytest.param(lambda c: "not-a-jwt", id="garbage"),
        pytest.param(
            lambda c: _sign(c, key="another-secret-key-0123456789-abcdef"), id="wrong-key"
        ),
        pytest.param(lambda c: jwt.encode(c, None, algorithm="none"), id="alg-none"),
        pytest.param(lambda c: _sign({**c, "aud": "someone-else"}), id="wrong-audience"),
        pytest.param(lambda c: _sign({**c, "exp": utc_now() - timedelta(seconds=1)}), id="expired"),
        pytest.param(lambda c: _sign({**c, "sid": str(uuid.uuid4())}), id="unknown-session"),
        pytest.param(lambda c: _sign({**c, "sub": str(uuid.uuid4())}), id="other-user"),
        pytest.param(lambda c: _sign({**c, "sid": "not-a-uuid"}), id="malformed-session-id"),
        pytest.param(lambda c: _sign({k: v for k, v in c.items() if k != "sid"}), id="no-sid"),
    ],
)
def test_bad_access_tokens_are_rejected(db_session: Session, user: User, make_token) -> None:  # type: ignore[no-untyped-def]  # lambdas in params
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)

    with pytest.raises(InvalidTokenError):
        authenticate(db_session, make_token(_claims(tokens.access_token)), SECRET)


def test_revoked_session_is_rejected(db_session: Session, user: User) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)
    db_session.get_one(AuthSession, tokens.session_id).revoked_at = utc_now()

    with pytest.raises(InvalidTokenError):
        authenticate(db_session, tokens.access_token, SECRET)


def test_expired_session_is_rejected(db_session: Session, user: User) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)
    db_session.get_one(AuthSession, tokens.session_id).expires_at = utc_now() - timedelta(1)

    with pytest.raises(InvalidTokenError):
        authenticate(db_session, tokens.access_token, SECRET)


def test_disabling_a_user_revokes_all_their_sessions(db_session: Session, user: User) -> None:
    other = User(email="other@example.test", display_name="Other User")
    db_session.add(other)
    db_session.flush()
    first = create_session(db_session, user, ClientType.WEB, SECRET)
    second = create_session(db_session, user, ClientType.MOBILE, SECRET)
    others = create_session(db_session, other, ClientType.WEB, SECRET)

    users.set_active(db_session, "demo@example.test", active=False)

    for tokens in (first, second):
        assert db_session.get_one(AuthSession, tokens.session_id).revoked_at is not None
        with pytest.raises(InvalidTokenError):
            authenticate(db_session, tokens.access_token, SECRET)
    # Other users are not affected.
    assert authenticate(db_session, others.access_token, SECRET) is other


def test_re_enabled_user_must_sign_in_again(db_session: Session, user: User) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)
    users.set_active(db_session, "demo@example.test", active=False)
    users.set_active(db_session, "demo@example.test", active=True)

    with pytest.raises(InvalidTokenError):
        authenticate(db_session, tokens.access_token, SECRET)
    fresh = create_session(db_session, user, ClientType.WEB, SECRET)
    assert authenticate(db_session, fresh.access_token, SECRET) is user


def test_inactive_user_is_rejected_even_with_an_open_session(
    db_session: Session, user: User
) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)
    user.is_active = False

    with pytest.raises(InvalidTokenError):
        authenticate(db_session, tokens.access_token, SECRET)


def test_revoke_returns_the_number_of_ended_sessions(db_session: Session, user: User) -> None:
    create_session(db_session, user, ClientType.WEB, SECRET)
    create_session(db_session, user, ClientType.WEB, SECRET)

    assert auth_sessions.revoke_user_sessions(db_session, user.id) == 2
    assert auth_sessions.revoke_user_sessions(db_session, user.id) == 0


def test_deleting_a_user_deletes_their_sessions(db_session: Session, user: User) -> None:
    tokens = create_session(db_session, user, ClientType.WEB, SECRET)
    db_session.commit()

    db_session.delete(user)
    db_session.commit()

    assert db_session.get(AuthSession, tokens.session_id) is None
