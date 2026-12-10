"""Outgoing HTTP requests (Google sign-in, later TMDB). Tests replace the client."""

from collections.abc import Iterator

import httpx2


def get_http_client() -> Iterator[httpx2.Client]:
    """FastAPI dependency: an HTTP client for calls to external services."""
    with httpx2.Client() as client:
        yield client
