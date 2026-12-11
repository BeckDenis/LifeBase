"""A watchlist's own labels. Any member manages them; names are unique in the watchlist,
ignoring letter case. Functions do not commit: the caller does."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LabelColor, WatchlistLabel, WatchlistMember


class LabelNotFoundError(Exception):
    """No such label in this watchlist (or the user is not a member)."""


class LabelDuplicateError(Exception):
    """The watchlist already has a label with this name."""


class LabelLimitError(Exception):
    """The watchlist already has as many labels as the settings allow."""


def list_labels(
    session: Session, watchlist_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[WatchlistLabel], int]:
    """The watchlist's labels in alphabetical order, and how many there are."""
    condition = WatchlistLabel.watchlist_id == watchlist_id
    labels = session.scalars(
        select(WatchlistLabel)
        .where(condition)
        .order_by(func.lower(WatchlistLabel.name), WatchlistLabel.id)
        .limit(limit)
        .offset(offset)
    ).all()
    total = session.scalar(select(func.count()).select_from(WatchlistLabel).where(condition))
    return list(labels), total or 0


def get_label_for_member(
    session: Session, label_id: uuid.UUID, user_id: uuid.UUID
) -> WatchlistLabel | None:
    return session.scalars(
        select(WatchlistLabel)
        .join(
            WatchlistMember,
            (WatchlistMember.watchlist_id == WatchlistLabel.watchlist_id)
            & (WatchlistMember.user_id == user_id),
        )
        .where(WatchlistLabel.id == label_id)
    ).first()


def _check_name_free(
    session: Session, watchlist_id: uuid.UUID, name: str, except_id: uuid.UUID | None = None
) -> None:
    query = select(WatchlistLabel.id).where(
        WatchlistLabel.watchlist_id == watchlist_id,
        func.lower(WatchlistLabel.name) == name.lower(),
    )
    if except_id is not None:
        query = query.where(WatchlistLabel.id != except_id)
    if session.scalar(query) is not None:
        raise LabelDuplicateError


def create_label(
    session: Session,
    watchlist_id: uuid.UUID,
    name: str,
    color: LabelColor,
    *,
    max_labels: int,
) -> WatchlistLabel:
    count = session.scalar(
        select(func.count())
        .select_from(WatchlistLabel)
        .where(WatchlistLabel.watchlist_id == watchlist_id)
    )
    if (count or 0) >= max_labels:
        raise LabelLimitError
    _check_name_free(session, watchlist_id, name)
    label = WatchlistLabel(watchlist_id=watchlist_id, name=name, color=color.value)
    session.add(label)
    session.flush()
    return label


def update_label(
    session: Session, label: WatchlistLabel, name: str | None, color: LabelColor | None
) -> WatchlistLabel:
    if name is not None:
        _check_name_free(session, label.watchlist_id, name, except_id=label.id)
        label.name = name
    if color is not None:
        label.color = color.value
    session.flush()
    return label


def labels_of_watchlist(
    session: Session, watchlist_id: uuid.UUID, label_ids: Sequence[uuid.UUID]
) -> list[WatchlistLabel]:
    """These labels, all of which must belong to the watchlist."""
    wanted = set(label_ids)
    if not wanted:
        return []
    labels = session.scalars(
        select(WatchlistLabel).where(
            WatchlistLabel.id.in_(wanted), WatchlistLabel.watchlist_id == watchlist_id
        )
    ).all()
    if len(labels) != len(wanted):
        raise LabelNotFoundError
    return sorted(labels, key=lambda label: label.name.lower())
