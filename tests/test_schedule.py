from datetime import date

import pytest

from beancycle.errors import BeanCycleError
from beancycle.schedule import next_date


def test_monthly_clamps_to_last_day() -> None:
    assert next_date(date(2026, 1, 31), "m") == date(2026, 2, 28)


def test_monthly_last_recomputes_target_month() -> None:
    assert next_date(date(2026, 1, 31), "m", "last") == date(2026, 2, 28)
    assert next_date(date(2026, 2, 28), "m", "last") == date(2026, 3, 31)


def test_weekly_day_override() -> None:
    assert next_date(date(2026, 5, 5), "w", "mon") == date(2026, 5, 11)


def test_invalid_day_for_weekly() -> None:
    with pytest.raises(BeanCycleError):
        next_date(date(2026, 5, 5), "w", "last")
