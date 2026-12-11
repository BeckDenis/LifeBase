"""Paginated lists: every list endpoint takes `limit` and `offset` and reports `total`.

Offset pagination is the simplest for every client (web, mobile, the assistant) and,
with indexes on the sorted columns, fast at the expected sizes. Each list has its own
page model (`WatchlistPage`), so generated clients get clear type names.
"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel, Field

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class PageParams:
    limit: int
    offset: int


def _page_params(
    limit: Annotated[
        int, Query(ge=1, le=MAX_PAGE_SIZE, description="How many items to return.")
    ] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0, description="How many items to skip.")] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)


# Endpoint parameter type: `def handler(page: Pagination)`.
Pagination = Annotated[PageParams, Depends(_page_params)]


class PageInfo(BaseModel):
    total: int = Field(description="How many items there are in all pages together.")
    limit: int
    offset: int
