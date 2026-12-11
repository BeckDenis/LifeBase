"""A rate limit as a value: "30/15m" means at most 30 requests in each 15-minute window.

Kept free of other application imports, so settings can use it.
"""

import re
from dataclasses import dataclass
from datetime import timedelta

_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_PATTERN = re.compile(r"^\s*(\d+)\s*/\s*(\d+)\s*([smhd])\s*$")
# Expired counters are removed once a day, so no window may be longer.
MAX_PERIOD = timedelta(days=1)


@dataclass(frozen=True)
class Limit:
    count: int
    period: timedelta

    def __str__(self) -> str:
        return f"{self.count}/{int(self.period.total_seconds())}s"


def parse_limit(value: object) -> object:
    """Read "<count>/<number><s|m|h|d>", for example "20/1h". Other values pass through."""
    if not isinstance(value, str):
        return value
    match = _PATTERN.match(value)
    if match is None:
        raise ValueError('expected "<count>/<number><s|m|h|d>", for example "20/1h"')
    count, amount, unit = int(match[1]), int(match[2]), match[3]
    period = timedelta(seconds=amount * _UNITS[unit])
    if count < 1 or not timedelta(seconds=1) <= period <= MAX_PERIOD:
        raise ValueError("the count must be at least 1 and the period 1s to 1d")
    return Limit(count, period)
