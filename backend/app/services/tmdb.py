"""Title search and title details through the TMDB API (https://developer.themoviedb.org).

Only the backend talks to TMDB: the token never reaches clients. A search sends TMDB
the query text and the language, nothing about the user. The TMDB API terms forbid
keeping TMDB data for longer than 6 months and using it with AI applications.
"""

import re
import uuid
from dataclasses import dataclass
from typing import Any

import httpx2
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Genre, Locale, Title, TitleKind, TmdbMediaType
from app.models.title import POSTER_PATH_PATTERN, TITLE_MAX_LENGTH

API_URL = "https://api.themoviedb.org/3"
# TMDB's genre "Animation" (the same ID for movies and TV).
ANIMATION_GENRE = 16
# A search waits this long for TMDB, then gives up: the user is typing.
_TIMEOUT = httpx2.Timeout(5.0)
# TMDB language codes for our locales.
_LANGUAGES = {Locale.EN: "en-US", Locale.RU: "ru-RU"}


class TmdbUnavailableError(Exception):
    """No TMDB token is configured, or TMDB did not answer properly."""


@dataclass(frozen=True)
class TmdbDetails:
    """What an entry keeps from TMDB. Names are None when TMDB has none in that language."""

    title_en: str | None
    title_ru: str | None
    original_title: str | None
    year: int | None
    poster_path: str | None


@dataclass(frozen=True)
class MediaResult:
    tmdb_type: TmdbMediaType
    tmdb_id: int
    title: str
    original_title: str | None
    year: int | None
    poster_path: str | None
    overview: str | None
    suggested_kind: TitleKind
    genre_ids: list[uuid.UUID]
    # The entry with this title in the watchlist the search was made for, if any.
    title_id: uuid.UUID | None


def suggest_kind(tmdb_type: TmdbMediaType, genres: list[int], language: str | None) -> TitleKind:
    """Animation from Japan is anime; other animation is a cartoon or an animated series."""
    animated = ANIMATION_GENRE in genres
    if animated and language == "ja":
        return TitleKind.ANIME
    if tmdb_type == TmdbMediaType.MOVIE:
        return TitleKind.CARTOON if animated else TitleKind.MOVIE
    return TitleKind.ANIMATED_SERIES if animated else TitleKind.SERIES


def _text(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _year(value: Any) -> int | None:
    # TMDB dates are "YYYY-MM-DD" or empty.
    if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
        year = int(value[:4])
        return year if 1870 <= year <= 2100 else None
    return None


def _poster(value: Any) -> str | None:
    # Only a plain TMDB image path ("/abc.jpg"), the same rule as for saved entries.
    if isinstance(value, str) and re.fullmatch(POSTER_PATH_PATTERN, value):
        return value
    return None


def _get(
    http: httpx2.Client, token: SecretStr | None, path: str, params: dict[str, Any]
) -> dict[str, Any] | None:
    """A TMDB API answer as a JSON object; None when TMDB says there is no such thing.
    The token goes in a header, never in the address."""
    if token is None:
        raise TmdbUnavailableError
    try:
        response = http.get(
            f"{API_URL}{path}",
            params=params,
            headers={
                "Authorization": f"Bearer {token.get_secret_value()}",
                "Accept": "application/json",
            },
            timeout=_TIMEOUT,
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        body = response.json()
    except (httpx2.HTTPError, ValueError):
        raise TmdbUnavailableError from None
    if not isinstance(body, dict):
        raise TmdbUnavailableError
    return body


def search_tmdb(
    http: httpx2.Client, token: SecretStr | None, query: str, locale: Locale
) -> list[dict[str, Any]]:
    """Movies and TV shows matching the query (TMDB's first page, best matches first)."""
    body = _get(
        http,
        token,
        "/search/multi",
        {"query": query, "language": _LANGUAGES[locale], "include_adult": "false", "page": 1},
    )
    results = None if body is None else body.get("results")
    if not isinstance(results, list):
        raise TmdbUnavailableError
    return [item for item in results if isinstance(item, dict)]


def _translated_name(body: dict[str, Any], language: str, field: str) -> str | None:
    translations = body.get("translations")
    items = translations.get("translations") if isinstance(translations, dict) else None
    if not isinstance(items, list):
        return None
    home: list[str] = []
    elsewhere: list[str] = []
    for item in items:
        if not isinstance(item, dict) or item.get("iso_639_1") != language:
            continue
        data = item.get("data")
        name = _text(data.get(field)) if isinstance(data, dict) else None
        if name is not None:
            # The language's home country first (Russia for Russian).
            (home if item.get("iso_3166_1") == language.upper() else elsewhere).append(name)
    names = home + elsewhere
    return names[0] if names else None


def fetch_details(
    http: httpx2.Client, token: SecretStr | None, tmdb_type: TmdbMediaType, tmdb_id: int
) -> TmdbDetails | None:
    """A movie's or TV show's names in English and Russian, original name, year and
    poster, in one request. None when TMDB no longer has it."""
    body = _get(
        http,
        token,
        f"/{tmdb_type.value}/{tmdb_id}",
        {"language": "en-US", "append_to_response": "translations"},
    )
    if body is None:
        return None
    is_movie = tmdb_type == TmdbMediaType.MOVIE
    field = "title" if is_movie else "name"
    original = _text(body.get("original_title" if is_movie else "original_name"))
    # With language=en-US TMDB gives the English name, or the original one if it has none.
    title_en = _text(body.get(field))
    return TmdbDetails(
        title_en=None if title_en is None else title_en[:TITLE_MAX_LENGTH],
        title_ru=(_translated_name(body, "ru", field) or "")[:TITLE_MAX_LENGTH] or None,
        original_title=None if original is None else original[:TITLE_MAX_LENGTH],
        year=_year(body.get("release_date" if is_movie else "first_air_date")),
        poster_path=_poster(body.get("poster_path")),
    )


def to_results(
    session: Session, items: list[dict[str, Any]], watchlist_id: uuid.UUID | None
) -> list[MediaResult]:
    """Turn TMDB search items into results: movies and TV only, our genre IDs, and the
    watchlist's existing entries marked."""
    genres = {genre.tmdb_id: genre.id for genre in session.scalars(select(Genre))}
    parsed: list[tuple[dict[str, Any], TmdbMediaType, int, str]] = []
    for item in items:
        media_type = item.get("media_type")
        tmdb_id = item.get("id")
        if media_type not in ("movie", "tv") or not isinstance(tmdb_id, int) or tmdb_id <= 0:
            continue
        tmdb_type = TmdbMediaType(media_type)
        is_movie = tmdb_type == TmdbMediaType.MOVIE
        title = _text(item.get("title" if is_movie else "name"))
        if title is None:
            continue
        parsed.append((item, tmdb_type, tmdb_id, title[:TITLE_MAX_LENGTH]))

    existing: dict[tuple[TmdbMediaType, int], uuid.UUID] = {}
    if watchlist_id is not None and parsed:
        rows = session.execute(
            select(Title.tmdb_type, Title.tmdb_id, Title.id).where(
                Title.watchlist_id == watchlist_id,
                Title.tmdb_id.in_({tmdb_id for _, _, tmdb_id, _ in parsed}),
            )
        )
        # Entries with a TMDB link always have both parts (a database check).
        existing = {
            (tmdb_type, tmdb_id): title_id
            for tmdb_type, tmdb_id, title_id in rows
            if tmdb_type is not None and tmdb_id is not None
        }

    results = []
    for item, tmdb_type, tmdb_id, title in parsed:
        is_movie = tmdb_type == TmdbMediaType.MOVIE
        raw_genres = [g for g in item.get("genre_ids") or [] if isinstance(g, int)]
        original = _text(item.get("original_title" if is_movie else "original_name"))
        language = item.get("original_language")
        results.append(
            MediaResult(
                tmdb_type=tmdb_type,
                tmdb_id=tmdb_id,
                title=title,
                original_title=None if original is None else original[:TITLE_MAX_LENGTH],
                year=_year(item.get("release_date" if is_movie else "first_air_date")),
                poster_path=_poster(item.get("poster_path")),
                overview=_text(item.get("overview")),
                suggested_kind=suggest_kind(
                    tmdb_type, raw_genres, language if isinstance(language, str) else None
                ),
                genre_ids=[genres[g] for g in raw_genres if g in genres],
                title_id=existing.get((tmdb_type, tmdb_id)),
            )
        )
    return results
