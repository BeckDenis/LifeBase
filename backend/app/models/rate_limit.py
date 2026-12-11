"""Request counters for rate limiting, kept in the database so that several backend
instances share them (the backend keeps no state in memory)."""

from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.common import UTCDateTime


class RateLimitCounter(Base):
    __tablename__ = "rate_limit_counters"

    # "<bucket>:<subject>", for example "sign_in:ip:<hash>" or "uploads:user:<id>".
    # Client addresses are stored only as keyed hashes (services/rate_limits.py).
    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    # Start of the current fixed window; a request in a later window starts again at 1.
    window_start: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    count: Mapped[int]
