"""Fetch entries' TMDB data again before the TMDB API terms' 6-month limit.

Run from the repository root (see scripts/refresh_tmdb.py). Each run refreshes up to
TMDB_REFRESH_BATCH TMDB titles not refreshed for TMDB_REFRESH_AFTER_DAYS days, entries
never fetched first. Prints what it did; nothing personal is printed.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import timedelta

import httpx2
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_session_factory
from app.services.tmdb import TmdbUnavailableError
from app.services.tmdb_refresh import refresh_due


def main(
    argv: Sequence[str] | None = None,
    session_factory: Callable[[], Session] | None = None,
    http_client: Callable[[], httpx2.Client] = httpx2.Client,
    settings: Settings | None = None,
) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    settings = settings or get_settings()
    make_session = session_factory or get_session_factory()
    if settings.tmdb_api_token is None:
        print("TMDB_API_TOKEN is not set: nothing refreshed.", file=sys.stderr)
        return 1
    with make_session() as session, http_client() as http:
        try:
            report = refresh_due(
                session,
                http,
                settings.tmdb_api_token,
                older_than=timedelta(days=settings.tmdb_refresh_after_days),
                batch=settings.tmdb_refresh_batch,
            )
        except TmdbUnavailableError:
            print("TMDB could not be reached; the next run continues.", file=sys.stderr)
            return 1
    print(
        f"Refreshed {report.titles} TMDB titles: {report.entries_changed} entries changed, "
        f"{report.unlinked} unlinked (gone from TMDB)."
    )
    return 0
