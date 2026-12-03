from datetime import date

from langsmith import traceable

from app.db import _execute, sb


@traceable
def get_venue_facts(keys: list[str] | None = None) -> dict[str, str]:
    query = sb().table("venue_info").select("key, value")
    if keys:
        query = query.in_("key", keys)
    return {r["key"]: r["value"] for r in _execute(query).data}


@traceable
def get_weekly_hours() -> list[dict]:
    query = sb().table("opening_hours").select("weekday, opens, closes").order("weekday").order("opens")
    return _execute(query).data


@traceable
def get_special_hours(start: date, end: date) -> list[dict]:
    query = (
        sb().table("special_hours")
        .select("day, is_closed, opens, closes, note")
        .gte("day", start.isoformat())
        .lte("day", end.isoformat())
        .order("day")
    )
    return _execute(query).data
