"""Days and wall-clock times in the household's time zone. Storage stays UTC."""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta
from datetime import time as wall
from zoneinfo import ZoneInfo


def now_minute() -> int:
    """The one place that reads the wall clock; tests replace it."""
    return int(time.time()) // 60 * 60


def local_date(at: int, tz: ZoneInfo) -> date:
    return datetime.fromtimestamp(at, tz).date()


def to_epoch(day: date, clock: wall, tz: ZoneInfo) -> int:
    return int(datetime.combine(day, clock.replace(second=0, microsecond=0), tz).timestamp())


def day_bounds(day: date, tz: ZoneInfo) -> tuple[int, int]:
    """[00:00, next 00:00). 23 or 25 hours long on the days the clocks change."""
    return to_epoch(day, wall(), tz), to_epoch(day + timedelta(days=1), wall(), tz)
