"""Load the made-up demo data from seed/ into a local database.

Run from the repository root (see scripts/load_demo.py):
    python scripts/load_demo.py --help
Demo people cannot sign in (they have no Google account); pass --member with the email
of your own local account to see the demo watchlists on the website. Refuses to run
with APP_ENV=production: demo data never goes to the server.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT, Settings, get_settings
from app.core.db import get_session_factory
from app.models import (
    Genre,
    Section,
    Title,
    TitleKind,
    TitleRating,
    TitleStatus,
    TmdbMediaType,
    User,
    Watchlist,
    WatchlistLabel,
    WatchlistMember,
    WatchlistRole,
)
from app.models.user import normalize_email
from app.services.profile import set_enabled_sections
from app.services.users import get_user_by_email

SEED_FILE = REPO_ROOT / "seed" / "watchlist.json"


class DemoDataError(Exception):
    pass


def _enable_watchlist(session: Session, user: User) -> None:
    enabled = [row.section for row in user.sections]
    if Section.WATCHLIST not in enabled:
        set_enabled_sections(session, user, [*enabled, Section.WATCHLIST])


def _add_member(session: Session, watchlist: Watchlist, user: User, role: WatchlistRole) -> None:
    session.add(WatchlistMember(watchlist_id=watchlist.id, user_id=user.id, role=role))
    _enable_watchlist(session, user)


def _title(
    entry: dict[str, Any],
    watchlist: Watchlist,
    genres: dict[int, Genre],
    labels: dict[str, WatchlistLabel],
    people: dict[str, User],
) -> Title:
    tmdb_type, tmdb_id = entry.get("tmdb") or (None, None)
    watched_on = entry.get("watched_on")
    title = Title(
        watchlist_id=watchlist.id,
        title=entry["title"],
        original_title=entry.get("original_title"),
        kind=TitleKind(entry["kind"]),
        year=entry.get("year"),
        status=TitleStatus(entry["status"]),
        tmdb_type=None if tmdb_type is None else TmdbMediaType(tmdb_type),
        tmdb_id=tmdb_id,
        note=entry.get("note"),
        watched_on=None if watched_on is None else date.fromisoformat(watched_on),
        season=entry.get("season"),
        episode=entry.get("episode"),
    )
    title.genres = [genres[genre_id] for genre_id in entry.get("genres", [])]
    title.labels = [labels[name] for name in entry.get("labels", [])]
    title.ratings = [
        TitleRating(user_id=people[normalize_email(email)].id, rating=rating)
        for email, rating in entry.get("ratings", {}).items()
    ]
    return title


def load(session: Session, data: dict[str, Any], member_email: str | None = None) -> int:
    """Create the demo people and watchlists; returns how many entries were added."""
    member = None
    if member_email is not None:
        member = get_user_by_email(session, normalize_email(member_email))
        if member is None:
            raise DemoDataError(f"No local user with the email {member_email}; sign in first.")
    people: dict[str, User] = {}
    for person in data["users"]:
        email = normalize_email(person["email"])
        if get_user_by_email(session, email) is not None:
            raise DemoDataError("The demo data is already loaded.")
        user = User(
            email=email,
            display_name=person["display_name"],
            username=person["username"],
            locale=person["locale"],
        )
        session.add(user)
        people[email] = user
    session.flush()

    genres = {genre.tmdb_id: genre for genre in session.scalars(select(Genre))}
    count = 0
    for spec in data["watchlists"]:
        owner = people[normalize_email(spec["owner"])]
        watchlist = Watchlist(owner_id=owner.id, name=spec["name"])
        session.add(watchlist)
        session.flush()
        _add_member(session, watchlist, owner, WatchlistRole.OWNER)
        for email in spec["members"]:
            _add_member(session, watchlist, people[normalize_email(email)], WatchlistRole.MEMBER)
        if member is not None:
            _add_member(session, watchlist, member, WatchlistRole.MEMBER)
        labels = {
            label["name"]: WatchlistLabel(
                watchlist_id=watchlist.id, name=label["name"], color=label["color"]
            )
            for label in spec["labels"]
        }
        session.add_all(labels.values())
        for entry in spec["titles"]:
            session.add(_title(entry, watchlist, genres, labels, people))
            count += 1
    session.flush()
    return count


def main(
    argv: Sequence[str] | None = None,
    session_factory: Callable[[], Session] | None = None,
    settings: Settings | None = None,
    seed_file: Path = SEED_FILE,
) -> int:
    parser = argparse.ArgumentParser(
        prog="load_demo", description="Load the made-up demo data from seed/ (local only)."
    )
    parser.add_argument(
        "--member",
        metavar="EMAIL",
        help="your own local account: added to every demo watchlist so you can see them",
    )
    args = parser.parse_args(argv)
    if (settings or get_settings()).app_env == "production":
        print("Error: demo data is never loaded with APP_ENV=production.", file=sys.stderr)
        return 1
    data = json.loads(seed_file.read_text(encoding="utf-8"))
    make_session = session_factory or get_session_factory()
    with make_session() as session:
        try:
            count = load(session, data, args.member)
        except DemoDataError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        session.commit()
    print(
        f"Loaded {len(data['users'])} demo people, {len(data['watchlists'])} watchlists, "
        f"{count} entries."
    )
    return 0
