import logging
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from langchain_core.tools import tool

from app import venue, venue_db
from app.config import APP_TIMEZONE, RESTAURANT_SUPPORT_PHONE

logger = logging.getLogger(__name__)
_TZ = ZoneInfo(APP_TIMEZONE)

VenueTopic = Literal["open_now", "hours", "location", "contact", "about", "policies", "hotel"]

# topic -> (venue_info key, label shown to the model). Only these keys can ever be returned.
TOPIC_FIELDS: dict[str, list[tuple[str, str]]] = {
    "location": [("name", "Name"), ("address", "Address"), ("landmark", "Landmark"),
                 ("maps_url", "Map link"), ("parking", "Parking")],
    "contact":  [("phone", "Phone"), ("email", "Email")],
    "about":    [("name", "Name"), ("about", "About")],
    "policies": [("delivery_policy", "Delivery"), ("reservation_policy", "Room reservations"),
                 ("payment_methods", "Payment methods")],
    "hotel":    [("checkin_time", "Check-in time"), ("checkout_time", "Check-out time"),
                 ("amenities", "Amenities")],
}

_NO_DATA = (
    "NO_DATA_ON_FILE for topic '{topic}'. Do not guess or invent anything. "
    "Tell the user you don't have this information and give the support phone: {phone}."
)


def _hours_context(now: datetime):
    weekly = venue.parse_weekly(venue_db.get_weekly_hours())
    specials = venue.parse_specials(
        venue_db.get_special_hours(now.date() - timedelta(days=1), now.date() + timedelta(days=30))
    )
    return weekly, specials


def _answer(topic: str) -> str:
    now = datetime.now(_TZ)

    if topic in ("open_now", "hours"):
        weekly, specials = _hours_context(now)
        if not weekly and not specials:
            return _NO_DATA.format(topic=topic, phone=RESTAURANT_SUPPORT_PHONE)

        status_line = venue.describe_status(venue.compute_status(now, weekly, specials), now)
        header = f"Local time now: {now:%A %H:%M}. {status_line}"
        if topic == "open_now":
            return header

        parts = [header, "Weekly hours:\n" + venue.format_weekly(weekly)]
        upcoming = venue.format_specials(specials, now.date(), now.date() + timedelta(days=30))
        if upcoming:
            parts.append("Special days (override the weekly hours):\n" + upcoming)
        return "\n\n".join(parts)

    fields = TOPIC_FIELDS[topic]
    facts = venue_db.get_venue_facts([k for k, _ in fields])
    lines = [f"{label}: {facts[key]}" for key, label in fields if facts.get(key)]
    if not lines:
        return _NO_DATA.format(topic=topic, phone=RESTAURANT_SUPPORT_PHONE)
    return "\n".join(lines)


@tool
def get_venue_info(topic: VenueTopic) -> str:
    """Look up verified facts about the restaurant/hotel itself. Use it for ANY question that is
    not about the menu, the cart, orders, or room availability.

    topic:
    - "open_now": is it open right now / when does it open or close next
    - "hours": full weekly opening hours plus holiday/special-day changes
    - "location": address, map link, landmark, parking, directions
    - "contact": phone and email
    - "about": what the place is, its description
    - "policies": delivery rules, reservation rules, payment methods
    - "hotel": check-in/check-out times and hotel amenities

    The result is authoritative. Repeat its facts exactly; never add details it does not contain.
    """
    try:
        return _answer(topic)
    except Exception:
        logger.exception("get_venue_info failed (topic=%s)", topic)
        return (
            "VENUE_INFO_UNAVAILABLE. Do not guess. Apologize briefly and tell the user to call "
            f"{RESTAURANT_SUPPORT_PHONE}."
        )
