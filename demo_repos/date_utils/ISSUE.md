# days_between gives wrong count across months

`days_between(date(2026, 1, 30), date(2026, 2, 2))` returns `3`.
Expected `4` (Jan 30, Jan 31, Feb 1, Feb 2 — inclusive, same as how it behaves inside a single month).
