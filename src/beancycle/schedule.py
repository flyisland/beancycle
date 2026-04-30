"""Date calculation for recurring beancount transaction templates."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta

from beancycle.errors import BeanCycleError

WEEKDAYS = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
}


def validate_schedule(freq: str, day: str | None) -> None:
    """Validate a template frequency and optional day override."""
    if freq not in {"w", "m", "y"}:
        raise BeanCycleError(f'Unsupported freq "{freq}". Expected "w", "m", or "y".')
    if day is None:
        return
    if freq == "w":
        if day not in WEEKDAYS:
            raise BeanCycleError(
                f'Invalid day "{day}" for weekly template. Expected mon/tue/wed/thu/fri/sat/sun.'
            )
        return
    if day == "last" or _last_offset(day) is not None:
        return
    raise BeanCycleError(f'Invalid day "{day}" for freq "{freq}". Expected "last" or "last-n".')


def next_date(current: date, freq: str, day: str | None = None) -> date:
    """Return the next scheduled date after ``current``."""
    validate_schedule(freq, day)
    if freq == "w":
        target = current + timedelta(days=7)
        if day is None:
            return target
        return target + timedelta(days=WEEKDAYS[day] - target.weekday())
    if freq == "m":
        year = current.year + (current.month // 12)
        month = (current.month % 12) + 1
        return _date_in_month(year, month, current.day, day)
    return _date_in_month(current.year + 1, current.month, current.day, day)


def period_key(value: date, freq: str, anchor: date) -> tuple[int, int, int] | tuple[int, int]:
    """Return a comparable period key for duplicate detection."""
    if freq == "w":
        delta = (value - anchor).days
        return (anchor.toordinal(), delta // 7, 0)
    if freq == "m":
        return (value.year, value.month)
    return (value.year, 0)


def _date_in_month(year: int, month: int, fallback_day: int, day_override: str | None) -> date:
    last = monthrange(year, month)[1]
    if day_override is None:
        day = min(fallback_day, last)
    elif day_override == "last":
        day = last
    else:
        offset = _last_offset(day_override)
        if offset is None:
            raise BeanCycleError(f'Invalid day override "{day_override}".')
        day = last - offset
        if day < 1:
            raise BeanCycleError(
                f'Invalid day override "{day_override}" for {year:04d}-{month:02d}.'
            )
    return date(year, month, day)


def _last_offset(value: str) -> int | None:
    if not value.startswith("last-"):
        return None
    suffix = value.removeprefix("last-")
    if not suffix.isdigit():
        return None
    return int(suffix)
