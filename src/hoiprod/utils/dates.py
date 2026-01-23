from __future__ import annotations

from datetime import date, datetime


def parse_date(s: str) -> date:
    """Parse YYYY-MM-DD into a date.

    Raises ValueError if format is invalid.
    """
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def days_between(start: date, end: date) -> int:
    """Inclusive-exclusive day count: number of days from start to end.
    If end <= start, returns 0.
    """
    delta = (end - start).days
    return max(0, delta)


def today_hoi4_epoch() -> date:
    """Convenience for default start if needed (1936-01-01)."""
    return date(1936, 1, 1)
