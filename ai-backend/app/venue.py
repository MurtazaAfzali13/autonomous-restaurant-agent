"""
Pure opening-hours logic: no I/O, no LLM. Everything here is unit-testable.
The LLM never computes "are we open?"; it only rephrases the text produced here.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

Weekly = dict[int, list[tuple[time, time]]]
Specials = dict[date, dict]


def _to_time(value) -> time:
    if isinstance(value, time):
        return value
    return time.fromisoformat(str(value))  # accepts "11:00" and "11:00:00"


def parse_weekly(rows: list[dict]) -> Weekly:
    weekly: Weekly = {}
    for r in rows:
        weekly.setdefault(int(r["weekday"]), []).append((_to_time(r["opens"]), _to_time(r["closes"])))
    for ranges in weekly.values():
        ranges.sort()
    return weekly


def parse_specials(rows: list[dict]) -> Specials:
    out: Specials = {}
    for r in rows:
        closed = bool(r["is_closed"])
        out[date.fromisoformat(str(r["day"]))] = {
            "is_closed": closed,
            "opens": None if closed else _to_time(r["opens"]),
            "closes": None if closed else _to_time(r["closes"]),
            "note": r.get("note") or "",
        }
    return out


def _intervals_for(day: date, weekly: Weekly, specials: Specials, tz) -> list[tuple[datetime, datetime]]:
    """Open intervals that START on `day`. An overnight range ends on the next calendar day."""
    special = specials.get(day)
    if special is not None:
        ranges = [] if special["is_closed"] else [(special["opens"], special["closes"])]
    else:
        ranges = weekly.get(day.weekday(), [])

    out = []
    for opens, closes in ranges:
        start = datetime.combine(day, opens, tzinfo=tz)
        end = datetime.combine(day, closes, tzinfo=tz)
        if end <= start:
            end += timedelta(days=1)
        out.append((start, end))
    return out


def compute_status(now: datetime, weekly: Weekly, specials: Specials, lookahead_days: int = 8) -> dict:
    """
    now must be timezone-aware (venue timezone).
    Returns {"is_open": bool, "closes_at": datetime|None, "next_open": datetime|None}.
    Intervals starting yesterday are checked too, so overnight hours work after midnight.
    The end of an interval is exclusive: at exactly 23:00 a venue closing at 23:00 is closed.
    """
    tz = now.tzinfo
    today = now.date()

    for offset in (-1, 0):
        for start, end in _intervals_for(today + timedelta(days=offset), weekly, specials, tz):
            if start <= now < end:
                return {"is_open": True, "closes_at": end, "next_open": None}

    upcoming = [
        start
        for offset in range(0, lookahead_days)
        for start, _ in _intervals_for(today + timedelta(days=offset), weekly, specials, tz)
        if start > now
    ]
    return {"is_open": False, "closes_at": None, "next_open": min(upcoming) if upcoming else None}


def _when(dt: datetime, now: datetime) -> str:
    delta = (dt.date() - now.date()).days
    if delta == 0:
        day = "today"
    elif delta == 1:
        day = "tomorrow"
    else:
        day = f"on {DAY_NAMES[dt.weekday()]}"
    return f"{day} at {dt:%H:%M}"


def describe_status(status: dict, now: datetime) -> str:
    if status["is_open"]:
        end = status["closes_at"]
        suffix = " (after midnight)" if end.date() > now.date() else ""
        return f"OPEN right now. Closes at {end:%H:%M}{suffix}."
    if status["next_open"] is None:
        return "CLOSED right now. No upcoming opening time is on file."
    return f"CLOSED right now. Opens {_when(status['next_open'], now)}."


def format_weekly(weekly: Weekly) -> str:
    lines = []
    for d in range(7):
        ranges = weekly.get(d)
        if not ranges:
            lines.append(f"{DAY_NAMES[d]}: Closed")
        else:
            lines.append(f"{DAY_NAMES[d]}: " + ", ".join(f"{o:%H:%M}-{c:%H:%M}" for o, c in ranges))
    return "\n".join(lines)


def format_specials(specials: Specials, from_day: date, to_day: date) -> str:
    lines = []
    for day in sorted(specials):
        if not (from_day <= day <= to_day):
            continue
        s = specials[day]
        label = f"{day.isoformat()} ({DAY_NAMES[day.weekday()]})"
        hours = "Closed" if s["is_closed"] else f"{s['opens']:%H:%M}-{s['closes']:%H:%M}"
        lines.append(f"{label}: {hours}" + (f" - {s['note']}" if s["note"] else ""))
    return "\n".join(lines)
