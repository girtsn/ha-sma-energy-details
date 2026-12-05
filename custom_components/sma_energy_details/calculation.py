"""Pure date-range and energy reconciliation helpers; no HA dependency."""
from datetime import date, datetime, time, timedelta
from math import isfinite

def date_range(start, end, zone, today):
    """Inclusive civil dates, converted to complete local-day Recorder bounds."""
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last or (last-first).days >= 3660:
        raise ValueError("Select dates in ascending order (maximum 3660 days).")
    if last >= today:
        raise ValueError("Select completed days only: the last day must be yesterday or earlier.")
    return datetime.combine(first, time.min, zone), datetime.combine(last + timedelta(days=1), time.min, zone)

def _timestamp(value):
    if isinstance(value, (int, float)):
        return float(value)
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Timezone missing")
    return dt.timestamp()

def daily_total(rows, first, last, source):
    """Sum Recorder changes only when all requested local days are present."""
    expected = {}
    day = first.date()
    while day < last.date():
        a = datetime.combine(day, time.min, first.tzinfo)
        b = datetime.combine(day + timedelta(days=1), time.min, first.tzinfo)
        expected[a.timestamp()] = b.timestamp()
        day += timedelta(days=1)
    seen = {}
    for row in rows or []:
        try:
            a = _timestamp(row["start"])
            b = _timestamp(row["end"])
            if a not in expected:
                continue
            if b != expected[a] or a in seen:
                raise ValueError("Unexpected or duplicate day")
            change = row["change"]
            if isinstance(change, bool) or not isinstance(change, (float, int)) or not isfinite(change) or change < -1e-8:
                raise ValueError("Invalid daily energy change")
            seen[a] = max(0, change)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{source}: invalid daily statistics ({exc})") from exc
    if len(seen) != len(expected):
        raise ValueError(f"{source}: daily statistics available for {len(seen)} of {len(expected)} days; no complete estimate.")
    return sum(seen.values())

def net_energy(pv, charge, discharge):
    """Estimate net AC contribution; not a certified physical meter reading."""
    return pv - charge + discharge

def household_balance(household, grid_import, grid_export):
    return household - grid_import + grid_export

def export_date_range(start, end_inclusive, zone, now):
    """Civil calendar dates, including the last day; cap observed time at now."""
    first, last = date.fromisoformat(start), date.fromisoformat(end_inclusive)
    if first > last or last > now.astimezone(zone).date() or (last-first).days > 1098:
        raise ValueError("Select an ascending date range of up to three years, no later than today.")
    a = datetime.combine(first, time.min, zone)
    b = datetime.combine(last + timedelta(days=1), time.min, zone)
    observed = min(b, now.astimezone(zone))
    if a >= observed:
        raise ValueError("No elapsed time in the selected period.")
    return a, b, observed
