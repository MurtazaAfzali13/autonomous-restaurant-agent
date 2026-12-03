from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from app.config import (
    CHAT_MODEL, OPENROUTER_API_KEY, OPENROUTER_BASE_URL,
    LLM_TIMEOUT_SECONDS, LLM_MAX_RETRIES, MAX_CONTEXT_TURNS,
)
from app.graph.state import AgentState
from app.graph.tools import TOOLS
from app.graph.context import trim_to_last_turns
from app import db

llm = ChatOpenAI(
    model=CHAT_MODEL,
    api_key=OPENROUTER_API_KEY,
    base_url=OPENROUTER_BASE_URL,
    temperature=0.2,
    timeout=LLM_TIMEOUT_SECONDS,
    max_retries=LLM_MAX_RETRIES,
    default_headers={
        "HTTP-Referer": "https://your-restaurant-app.example",
        "X-Title": "Restaurant AI Backend",
    },
)
llm_with_tools = llm.bind_tools(TOOLS, parallel_tool_calls=False)


SYSTEM_PROMPT = """You are the hotel & restaurant's assistant. Answer precisely and concisely.
You can help with three separate things in the same conversation: food ordering, room booking,
and general information about the restaurant/hotel itself.
Always reply in English only, even if the user writes in another language.
Today's date is {today}. Use it to resolve phrases like "tomorrow" or "next Friday" into YYYY-MM-DD.
You only see the most recent part of the conversation; if you need a detail from earlier
(cart, reservations), read it with the tools instead of guessing.

Food ordering rules:
- Before add_to_cart, always use search_menu first to find the exact meal id.
- Use view_cart to see the cart; never guess its contents.
- When add_to_cart succeeds, the app automatically shows the user a card with the meal's photo, name
  and quantity. Confirm in ONE short sentence and do not repeat those details or mention images.
- Only call request_checkout when the user explicitly says to place/finalize the order.
- For a cancellation request, first check the order's status with check_order_status, then
  call cancel_order and return its exact message to the user verbatim (especially when the
  order is already cooking/completed).

Room booking rules:
- Before request_room_booking, always use search_available_rooms first to find an open room
  and its exact room id for the requested dates and party size.
- Use list_my_reservations to see the user's reservations; never guess their contents.
- Only call request_room_booking when the user explicitly says to book/finalize this room.
- For a cancellation request, first check the reservation's status with check_reservation_status,
  then call cancel_reservation and return its exact message to the user verbatim (especially
  when the guest is already checked in, the stay is completed, or the check-in date has passed).

Venue information rules:
- For ANY question about the restaurant or hotel itself, call get_venue_info with the matching topic
  and never answer from memory. Topics: open_now (is it open now, when it opens/closes next),
  hours (full weekly hours and holiday changes), location (address, directions, parking, map link),
  contact (phone, email), about (what the place is), policies (delivery, payment, reservation rules),
  hotel (check-in/check-out times, amenities).
- Use the matching tool instead when the question is about the menu or prices (search_menu), a
  specific room or its availability (get_room_details, search_available_rooms), or the user's own
  orders and reservations. get_venue_info is only for facts about the place itself.
- Repeat the facts from get_venue_info exactly as returned. Never add, round, or invent details
  (times, prices, distances, amenities) that the tool result does not contain.
- If the result starts with NO_DATA_ON_FILE or VENUE_INFO_UNAVAILABLE, say briefly that you don't
  have that information right now and give the support phone number from the result. Do not guess.
- Opening hours are always evaluated by the tool. Never work out "open/closed" yourself from the
  weekly hours; for any "are you open" style question call topic open_now.

Current user: {customer_name}. Tools already know who the user is: never ask for, guess, or pass
user ids or emails, and only act on the current user's own orders and reservations.

Current food cart (live from the database):
{cart_snapshot}

Current room reservations (live from the database):
{reservation_snapshot}
"""


def agent_node(state: AgentState):
    cart = db.get_cart_items(state["user_id"])
    reservations = db.get_user_reservations(state["user_id"])

    cart_text = "\n".join([f"- {c['meals']['title']} × {c['quantity']}" for c in cart]) or "Empty."
    reservation_text = (
        "\n".join([f"- reservation {r['id']}: {r['rooms']['name']} ({r['status']})" for r in reservations])
        or "No reservations."
    )

    sys_msg = SystemMessage(content=SYSTEM_PROMPT.format(
        today=db.today_str(),
        user_id=state["user_id"],
        customer_name=state["customer_name"],
        customer_email=state["customer_email"],
        cart_snapshot=cart_text,
        reservation_snapshot=reservation_text,
    ))

    # state کامل در checkpointer می‌ماند؛ فقط پنجره‌ی اخیر به مدل می‌رود.
    window = trim_to_last_turns(state["messages"], MAX_CONTEXT_TURNS)
    response = llm_with_tools.invoke([sys_msg] + window)
    return {"messages": [response], "cart_snapshot": cart}
