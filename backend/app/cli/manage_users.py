"""Manage users from the command line: there is no public sign-up page for this.

Run from the repository root (see scripts/manage_users.py):
    python scripts/manage_users.py --help
The database comes from DATABASE_URL, as for the server.
"""

import argparse
import sys
from collections.abc import Callable, Sequence

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.core.storage import get_storage
from app.services import account_deletion, invites, rate_limits, users

# Human-readable explanations of the service error codes (this is a tool for admins,
# not the portal UI, so plain English text is fine here).
MESSAGES = {
    "invalid_email": "This does not look like an email address.",
    "invalid_display_name": "The display name must be 1 to 100 characters.",
    "user_exists": "A user with this email already exists.",
    "user_not_found": "No user with this email.",
    "email_already_allowed": "This email is already on the allow-list.",
    "email_not_allowed": "This email is not on the allow-list.",
}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage_users", description="Manage LifeBase users and the email allow-list."
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    admin = commands.add_parser("create-admin", help="create an administrator account")
    admin.add_argument("email")
    admin.add_argument("--name", required=True, help="display name shown in the interface")

    for name, text in [
        ("allow", "add an email to the allow-list"),
        ("disallow", "remove an email from the allow-list"),
        ("disable", "disable a user: signs them out, blocks sign-in, keeps data"),
        ("enable", "enable a disabled user again"),
    ]:
        commands.add_parser(name, help=text).add_argument("email")

    commands.add_parser(
        "purge-deleted",
        help="delete accounts whose requested deletion is due, with all their data; "
        "also clears expired rate-limit counters and used or expired invites",
    )
    commands.add_parser("list", help="list users")
    commands.add_parser("list-allowed", help="list the email allow-list")
    return parser


def _run(args: argparse.Namespace, session: Session) -> None:
    match args.command:
        case "create-admin":
            user = users.create_admin(session, args.email, args.name)
            print(f"Created admin {user.email}. They sign in with Google using this email.")
        case "allow":
            print(f"Allowed {users.allow_email(session, args.email).email}.")
        case "disallow":
            users.disallow_email(session, args.email)
            print("Removed from the allow-list.")
        case "disable":
            user = users.set_active(session, args.email, active=False)
            print(f"Disabled {user.email}; their open sessions are signed out.")
        case "enable":
            print(f"Enabled {users.set_active(session, args.email, active=True).email}.")
        case "purge-deleted":
            emails = account_deletion.purge_due_accounts(session, get_storage())
            for email in emails:
                print(f"Deleted {email}.")
            print(f"{len(emails)} account(s) deleted.")
            # The same daily job clears expired rate-limit counters.
            rate_limits.purge_expired(session)
            # And used or expired invites, which can no longer let anyone in.
            invites.purge_closed(session)
        case "list":
            rows = users.list_users(session)
            for user in rows:
                providers = ",".join(sorted(i.provider.value for i in user.identities)) or "-"
                state = "active" if user.is_active else "disabled"
                if user.deletion_scheduled_at is not None:
                    state += f" (deletion {user.deletion_scheduled_at:%Y-%m-%d})"
                print(f"{user.email}\t{user.role.value}\t{state}\t{providers}\t{user.display_name}")
            print(f"{len(rows)} user(s).")
        case "list-allowed":
            allowed = users.list_allowed_emails(session)
            for entry in allowed:
                print(entry.email)
            print(f"{len(allowed)} email(s).")


def main(
    argv: Sequence[str] | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> int:
    args = _build_parser().parse_args(argv)
    make_session = session_factory or get_session_factory()
    try:
        with make_session() as session:
            _run(args, session)
            session.commit()
    except users.UserAdminError as error:
        print(f"Error: {MESSAGES.get(error.code, error.code)}", file=sys.stderr)
        return 1
    except OperationalError as error:
        if "no such table" in str(error):
            print(
                "Error: the database has no tables yet. Apply migrations first:\n"
                "  python -m alembic -c backend/alembic.ini upgrade head",
                file=sys.stderr,
            )
            return 1
        raise
    return 0
