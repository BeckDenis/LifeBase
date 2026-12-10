"""The manage_users command line. Made-up demo values only (example.test addresses)."""

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.cli.manage_users import main
from app.core.db import create_db_engine
from app.models import Role
from app.services import users


@pytest.fixture
def factory(db_session: Session) -> sessionmaker[Session]:
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)
    return sessionmaker(bind=engine)


def run(factory: sessionmaker[Session], *argv: str) -> int:
    return main(list(argv), session_factory=factory)


def test_full_admin_workflow(
    factory: sessionmaker[Session], capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(factory, "create-admin", "admin@example.test", "--name", "Demo Admin") == 0
    assert run(factory, "allow", "friend@example.test") == 0
    assert run(factory, "disable", "admin@example.test") == 0

    capsys.readouterr()
    assert run(factory, "list") == 0
    assert run(factory, "list-allowed") == 0
    output = capsys.readouterr().out

    assert "admin@example.test\tadmin\tdisabled\t-\tDemo Admin" in output
    assert "1 user(s)." in output
    assert "friend@example.test" in output
    assert "1 email(s)." in output

    # Changes are committed: a new session sees them.
    with factory() as session:
        admin = users.get_user_by_email(session, "admin@example.test")
        assert admin is not None and admin.role is Role.ADMIN and not admin.is_active


def test_enable_and_disallow(factory: sessionmaker[Session]) -> None:
    run(factory, "create-admin", "admin@example.test", "--name", "Demo Admin")
    run(factory, "allow", "friend@example.test")

    assert run(factory, "enable", "admin@example.test") == 0
    assert run(factory, "disallow", "friend@example.test") == 0

    with factory() as session:
        assert users.list_allowed_emails(session) == []


def test_errors_are_reported_without_traceback(
    factory: sessionmaker[Session], capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(factory, "disable", "nobody@example.test") == 1
    assert capsys.readouterr().err == "Error: No user with this email.\n"


def test_failed_command_changes_nothing(factory: sessionmaker[Session]) -> None:
    assert run(factory, "create-admin", "bad-email", "--name", "Demo") == 1

    with factory() as session:
        assert users.list_users(session) == []


def test_missing_tables_give_a_hint(db_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    engine = create_db_engine(db_url)  # no migrations applied
    try:
        assert main(["list"], session_factory=sessionmaker(bind=engine)) == 1
    finally:
        engine.dispose()

    assert "Apply migrations first" in capsys.readouterr().err


def test_command_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main([])

    assert exit_info.value.code == 2
    assert "COMMAND" in capsys.readouterr().err
