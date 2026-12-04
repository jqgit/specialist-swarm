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
            "Prices are realistic estimates, not live quotes. Max ~180 words, "
            "use short markdown bullets."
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
            "Prices are realistic estimates. Max ~180 words, short markdown bullets."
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
            "Max ~180 words, short markdown bullets."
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
            "whole trip. Max ~160 words, short markdown bullets."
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
            "Max ~180 words, short markdown bullets."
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
        "Local transport) using the specialists' estimates, the grand total, "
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
    "## Day-by-day itinerary  (one ### heading per day, 2-4 bullets each, "
    "weaving in the activities, food spots and logistics)\n"
    "## Before you go  (4-5 bullet checklist: bookings, visas, packing)\n"
    "Be decisive: pick one option where specialists gave two. Don't repeat "
    "every detail; the specialists' reports are shown alongside yours. "
    "If the trip is long, group later days. Max ~450 words."
)


def roster_for_ui() -> list[dict]:
    return [
        {k: a[k] for k in ("key", "name", "icon", "role")}
        for a in [COORDINATOR, *SPECIALISTS, BUDGET]
    ]
