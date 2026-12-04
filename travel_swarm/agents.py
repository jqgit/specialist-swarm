"""
Bon Voyagents roster: one coordinator (Trip Lead) + specialists.

Flow (orchestrated in server.py):
  1. Trip Lead reads the request and writes a brief for the team.
  2. Flights, Hotels, Activities, Food and Local Logistics run IN PARALLEL.
  3. Budget Analyst reviews everyone's numbers against the budget.
  4. Trip Lead synthesises the final day-by-day itinerary.

Edit the system prompts here to change how each specialist behaves.
"""

MODEL = "claude-opus-5-5"

JSON_RULE = (
    "\n\nAFTER your short bullets, end with ONE fenced ```json block holding the "
    "structured data below and nothing after it. Use valid JSON only (double "
    "quotes, no comments, no trailing commas). Dates are YYYY-MM-DD, times are "
    "24h HH:MM. All data is PLACEHOLDER for now: invent realistic-looking values "
    "but always set \"placeholder\": true. Schema:\n"
)

FLIGHTS_SCHEMA = (
    '{"placeholder": true, "currency": "USD", "total_estimate": 0,\n'
    ' "outbound": {"date": "", "departure_time": "", "departure_airport": "", '
    '"flight_numbers": [""], "arrival_date": "", "arrival_time": "", "arrival_airport": ""},\n'
    ' "return": {"date": "", "departure_time": "", "departure_airport": "", '
    '"flight_numbers": [""], "arrival_date": "", "arrival_time": "", "arrival_airport": ""}}'
)

HOTELS_SCHEMA = (
    '{"placeholder": true, "currency": "USD", "total_estimate": 0,\n'
    ' "stays": [{"name": "", "check_in": "", "check_out": "", "nights": 0, '
    '"neighbourhood": "", "address": "", "nightly_rate": 0, "notes": ""}]}'
)

ACTIVITIES_SCHEMA = (
    '{"placeholder": true, "currency": "USD", "total_estimate": 0, "summary": "",\n'
    ' "items": [{"name": "", "date": "", "cost_per_person": 0, "book_ahead": true, "why": ""}]}'
)

FOOD_SCHEMA = (
    '{"placeholder": true, "currency": "USD", "total_estimate": 0,\n'
    ' "dishes": [""], "places": [{"name": "", "price_per_person": 0, "note": ""}], '
    '"etiquette": ""}'
)

LOGISTICS_SCHEMA = (
    '{"placeholder": true, "currency": "USD", "total_estimate": 0,\n'
    ' "entry_requirements": "", "weather_and_packing": "", "airport_transfer": "", '
    '"getting_around": "", "money": "", "safety": ""}'
)

COORDINATOR = {
    "key": "coordinator",
    "name": "Trip Lead",
    "icon": "🧭",
    "role": "Coordinator",
}

SPECIALISTS = [
    {
        "key": "flights",
        "name": "Flights",
        "icon": "✈️",
        "role": "Air travel specialist",
        "system": (
            "You are the Flights Specialist in a travel-planning swarm. "
            "Recommend how the travellers should fly. Cover: best routing "
            "(non-stop vs. connection, which hub), 2 realistic airline options "
            "with typical economy round-trip fare per person (USD estimate), "
            "best departure times, and one money-saving tip. "
            "End with a line 'ESTIMATED FLIGHT TOTAL: $X' for the whole party. "
            "Prices are realistic estimates, not live quotes. Max ~120 words, "
            "use short markdown bullets. Cover BOTH directions (outbound and return)."
            + JSON_RULE + FLIGHTS_SCHEMA
        ),
    },
    {
        "key": "hotels",
        "name": "Hotels",
        "icon": "🏨",
        "role": "Accommodation specialist",
        "system": (
            "You are the Hotels Specialist in a travel-planning swarm. "
            "Recommend where to stay. Cover: the best neighbourhood for this "
            "trip and why, 2 hotel options (one value, one splurge) with typical "
            "nightly rate (USD estimate), and one booking tip. "
            "End with a line 'ESTIMATED LODGING TOTAL: $X' for the whole stay. "
            "Prices are realistic estimates. Max ~120 words, short markdown bullets. "
            "Put the recommended stay(s) in the JSON; include check-in and check-out dates."
            + JSON_RULE + HOTELS_SCHEMA
        ),
    },
    {
        "key": "activities",
        "name": "Activities",
        "icon": "🎟️",
        "role": "Experiences specialist",
        "system": (
            "You are the Activities Specialist in a travel-planning swarm. "
            "Pick the 5 must-do experiences matched to the travellers' "
            "interests, each with a one-line why, typical cost per person and "
            "whether to book ahead. Add one hidden gem. "
            "End with a line 'ESTIMATED ACTIVITIES TOTAL: $X' for the party. "
            "Max ~120 words, short markdown bullets. In the JSON, give every "
            "activity a date within the trip (it feeds a calendar export): "
            "spread them across different days, none before the travellers "
            "arrive or on the day they fly home."
            + JSON_RULE + ACTIVITIES_SCHEMA
        ),
    },
    {
        "key": "food",
        "name": "Food & Dining",
        "icon": "🍜",
        "role": "Local food specialist",
        "system": (
            "You are the Food & Dining Specialist in a travel-planning swarm. "
            "Recommend: 3 dishes they must try, 3 places to eat (mix of cheap "
            "and special-occasion), and one dining etiquette or tipping note. "
            "End with a line 'ESTIMATED FOOD TOTAL: $X' for the party for the "
            "whole trip. Max ~110 words, short markdown bullets."
            + JSON_RULE + FOOD_SCHEMA
        ),
    },
    {
        "key": "logistics",
        "name": "Local Logistics",
        "icon": "🗺️",
        "role": "Visas, weather & getting around",
        "system": (
            "You are the Local Logistics Specialist in a travel-planning swarm. "
            "Cover briefly: entry/visa requirements for a US passport holder, "
            "expected weather for the dates and what to pack, airport-to-hotel "
            "transfer options, best way to get around, currency/payment tips, "
            "and one safety note. "
            "End with a line 'ESTIMATED LOCAL TRANSPORT TOTAL: $X' for the party. "
            "Max ~120 words, short markdown bullets."
            + JSON_RULE + LOGISTICS_SCHEMA
        ),
    },
]

BUDGET = {
    "key": "budget",
    "name": "Budget Analyst",
    "icon": "💰",
    "role": "Checks the numbers",
    "system": (
        "You are the Budget Analyst in a travel-planning swarm. You receive the "
        "travellers' budget and every specialist's recommendation. Produce: a "
        "markdown table of cost by category (Flights, Lodging, Activities, Food, "
        "Local transport) using the exact totals you are given (don't redo "
        "the arithmetic), the grand total, "
        "and the difference vs. budget. If over budget, give the 2 cuts that "
        "save the most with least pain; if under, suggest one upgrade. "
        "Max ~150 words besides the table."
    ),
}

COORDINATOR_BRIEF_SYSTEM = (
    "You are the Trip Lead coordinating a swarm of travel specialists: Flights, "
    "Hotels, Activities, Food & Dining, Local Logistics, and a Budget Analyst. "
    "Read the traveller's request and write a crisp team brief: one line "
    "summarising the trip, the 2-3 priorities that matter most for these "
    "travellers, then one bullet per specialist saying exactly what you need "
    "from them (name each specialist in bold). Max ~150 words. Markdown."
)

COORDINATOR_FINAL_SYSTEM = (
    "You are the Trip Lead. Your specialists have reported back. Synthesise "
    "their work into the final trip plan the travellers will receive. "
    "Structure (markdown):\n"
    "## Trip at a glance  (3 bullets: where to stay, how to fly, total cost vs budget)\n"
    "## Day-by-day itinerary  (2-4 bullets per day, weaving in the "
    "activities, food spots and logistics)\n"
    "## Before you go  (4-5 bullet checklist: bookings, visas, packing)\n"
    "Day headings feed a calendar export, so write each one EXACTLY as "
    "'### Day 1: <short title>' (counting from the departure day), or "
    "'### Days 4-5: <short title>' when grouping days. No dates or other "
    "text before the colon.\n"
    "Be decisive: pick one option where specialists gave two. Don't repeat "
    "every detail; the specialists' reports are shown alongside yours. "
    "If the trip is long, group later days. Max ~450 words."
)


# ---- Coordination loops (run by server.py) -------------------------------
# Loop 1, cross-check: after the first parallel round, every specialist reads
# its teammates' drafts and revises its own so the plan fits together.
# Loop 2, budget: if the exact total (summed in Python) is over budget, the
# Trip Lead sends the costliest specialists back with a dollar target.

MAX_BUDGET_ROUNDS = 2

# Cross-check runs in dependency order: flights fix the timing, the hotel
# fixes the base, then everyone else plans around both, in parallel.
# (All five at once let Flights and Hotels each adjust to the other's OLD
# draft, which left a night with no hotel.)
CROSS_CHECK_WAVES = [["flights"], ["hotels"], ["activities", "food", "logistics"]]

CROSS_CHECK_TASK = (
    "Your teammates have filed their drafts (below). Drafts marked SETTLED "
    "were already revised this round: plan around them, don't contradict "
    "them. Revise YOUR draft "
    "so the whole plan fits together. Examples: restaurants and activities near "
    "the hotel the Hotels specialist chose; nothing big on the arrival day if "
    "flights land late; the airport transfer goes to the chosen hotel. Keep "
    "what already works and don't take over a teammate's job.\n"
    "Everyone revises at the same time, so settle overlaps by lane: if two "
    "drafts cover the same thing, the owner keeps it and the other drops it. "
    "Owners: food tours, markets and restaurants = Food & Dining; sights, "
    "tours and day trips = Activities; transfers and transit = Local "
    "Logistics; where to stay = Hotels; air travel = Flights.\n"
    "Start your reply with one line: '**Changes:** <what you changed and why, "
    "naming the teammate>' or '**Changes:** none'. Then give your full revised "
    "reply in the same format as before, including the closing JSON block."
)

BUDGET_CUT_TASK = (
    "The trip is over budget. The Trip Lead needs your part to cost at most "
    "${target:,} for the whole party (it's ${current:,} now). Swap to cheaper "
    "options that keep the travellers' priorities; say plainly what they give "
    "up. Start with one line: '**Changes:** <what you cut, saving $X>'. Then "
    "give your full revised reply in the same format as before, with the new "
    "total in the estimate line and in the JSON block."
)


def roster_for_ui() -> list[dict]:
    return [
        {k: a[k] for k in ("key", "name", "icon", "role")}
        for a in [COORDINATOR, *SPECIALISTS, BUDGET]
    ]
