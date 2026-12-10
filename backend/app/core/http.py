"""Outgoing HTTP requests (Google sign-in, later TMDB). Tests replace the client."""

from collections.abc import Iterator

import httpx


def get_http_client() -> Iterator[httpx.Client]:
    """FastAPI dependency: an HTTP client for calls to external services."""
    with httpx.Client() as client:
        yield client
