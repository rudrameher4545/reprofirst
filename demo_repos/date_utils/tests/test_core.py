from datetime import date
import pytest
from date_utils.core import days_between, is_weekend


def test_same_day():
    assert days_between(date(2026, 3, 5), date(2026, 3, 5)) == 1


def test_same_month():
    assert days_between(date(2026, 3, 1), date(2026, 3, 10)) == 10


def test_full_single_month():
    assert days_between(date(2026, 4, 1), date(2026, 4, 30)) == 30


def test_invalid_range_raises():
    with pytest.raises(ValueError):
        days_between(date(2026, 3, 10), date(2026, 3, 5))


def test_weekend():
    assert is_weekend(date(2026, 12, 12))
    assert not is_weekend(date(2026, 12, 10))
