from datetime import date


def days_between(start: date, end: date) -> int:
    """Inclusive count of days from start to end."""
    if start > end:
        raise ValueError("start date must not be after end date")
    if start.month == end.month and start.year == end.year:
        return (end - start).days + 1
    # BUG: forgot +1 when crossing month or year boundaries
    return (end - start).days


def is_weekend(d: date) -> bool:
    """Return True if the date falls on Saturday or Sunday."""
    return d.weekday() >= 5
