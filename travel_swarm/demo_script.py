"""
Scripted outputs for DEMO mode: no API key, no network.
Text is templated on the trip form so it looks tailored. Numbers are
illustrative. Live mode replaces all of this with real Claude output.
"""

from __future__ import annotations

import json
import random
import time
from datetime import date, timedelta


def _costs(trip: dict) -> dict:
    """Scripted first-draft totals per specialist."""
    n = int(trip["nights"])
    p = int(trip["travelers"]) if str(trip["travelers"]).isdigit() else 2
    return {"flights": 780 * p, "hotels": 210 * n, "activities": 95 * p * min(n, 5),
            "food": 70 * p * n, "logistics": 25 * n + 120}


def _fmt(t: str, trip: dict, costs: dict | None = None) -> str:
    n = int(trip["nights"])
    p = int(trip["travelers"]) if str(trip["travelers"]).isdigit() else 2
    b = int(trip["budget"]) if str(trip["budget"]).isdigit() else 5000
    city = trip["destination"].split(",")[0]
    c = {**_costs(trip), **(costs or {})}  # live loop totals override the script
    flights, lodging, acts = c["flights"], c["hotels"], c["activities"]
    food, local = c["food"], c["logistics"]
    total = flights + lodging + acts + food + local
    diff = b - total
    return t.format(
        city=city, dest=trip["destination"], origin=trip["origin"], n=n, p=p, lastday=n + 1,
        start=trip["start"], end=trip["end"], budget=f"{b:,}",
        interests=trip["interests"] or "a bit of everything",
        flights=f"{flights:,}", lodging=f"{lodging:,}", acts=f"{acts:,}",
        food=f"{food:,}", local=f"{local:,}", total=f"{total:,}",
        diff=f"{abs(diff):,}", verdict="under" if diff >= 0 else "over",
        fare=f"{780:,}",
    )


SCRIPTS = {
    "coordinator": """**Trip:** {p} travellers, {origin} → {dest}, {start} to {end} ({n} nights), ${budget} total.

**Priorities:** stay within budget, a walkable base, and time for {interests}.

- **Flights:** cheapest sensible routing from {origin}; avoid red-eyes if the price gap is small.
- **Hotels:** central, walkable neighbourhood; give one value and one splurge option.
- **Activities:** 5 must-dos matched to {interests}, flag anything that must be booked ahead.
- **Food & Dining:** signature dishes and a mix of cheap and special-night spots.
- **Local Logistics:** entry rules, weather/packing, airport transfer, getting around.
- **Budget Analyst:** total it all up against ${budget} and tell me where to cut.""",

    "flights": """- **Routing:** one connection is usually cheapest; non-stop worth it if within ~$150.
- **Option A:** major carrier via its hub, ~${fare} pp round trip, decent schedule.
- **Option B:** non-stop, ~$950 pp, saves ~4 hours each way.
- **Timing:** depart evening, arrive morning, so day 1 isn't lost.
- **Tip:** book 6-8 weeks out and set a fare alert; Tuesday/Wednesday departures run cheaper.

ESTIMATED FLIGHT TOTAL: ${flights}""",

    "hotels": """- **Where:** stay central in {city}: walkable to the sights, good transit, lots of food.
- **Value pick:** boutique 3★ guesthouse, ~$165/night, breakfast included.
- **Splurge pick:** design hotel with rooftop bar, ~$290/night.
- **Recommendation:** the value pick plus one splurge night at the end.
- **Tip:** book refundable now and re-check prices two weeks before.

ESTIMATED LODGING TOTAL: ${lodging}""",

    "activities": """1. **Old-town walking tour:** best intro to {city}, ~$25 pp, book ahead.
2. **Signature museum / landmark:** skip-the-line ticket, ~$20 pp, book ahead.
3. **Food market crawl:** fits "{interests}", ~$60 pp.
4. **Day trip out of the city:** scenery and a change of pace, ~$90 pp, book ahead.
5. **Sunset viewpoint:** free; bring snacks.

- **Hidden gem:** a neighbourhood design/craft street locals actually shop on.

ESTIMATED ACTIVITIES TOTAL: ${acts}""",

    "food": """- **Must-try:** the city's signature street snack, a slow-cooked local stew, and the classic pastry with coffee.
- **Cheap:** the central covered market's food hall, ~$15 pp.
- **Mid:** family-run neighbourhood tavern, ~$35 pp.
- **Special night:** chef's tasting menu, ~$120 pp (reserve now).
- **Etiquette:** dinner runs late; tipping 5-10% is plenty.

ESTIMATED FOOD TOTAL: ${food}""",

    "logistics": """- **Entry:** check visa / e-travel authorisation rules for US passports before booking; passport valid 6+ months.
- **Weather:** check the forecast a week out; pack layers and good walking shoes.
- **Airport → hotel:** metro/train ~$5, or taxi/ride-share ~$30.
- **Getting around:** walk + metro; buy a reloadable transit card.
- **Money:** cards widely accepted; carry a little cash for markets.
- **Safety:** low risk; watch for pickpockets on busy trams.

ESTIMATED LOCAL TRANSPORT TOTAL: ${local}""",

    "budget": """| Category | Estimate |
|---|---|
| Flights | ${flights} |
| Lodging | ${lodging} |
| Activities | ${acts} |
| Food | ${food} |
| Local transport | ${local} |
| **Total** | **${total}** |

**Verdict:** ${diff} **{verdict}** the ${budget} budget.

- If over: drop the splurge hotel night and swap the tasting menu for a second tavern night.
- If under: upgrade to the non-stop flight; it buys back a full day of energy.""",

    "final": """## Trip at a glance
- **Stay:** central {city}, value boutique hotel + one splurge night.
- **Fly:** one-stop from {origin}, evening departure.
- **Cost:** ~${total} vs ${budget} budget (${diff} {verdict}).

## Day-by-day itinerary
### Day 1: Arrive
- Metro to the hotel, drop bags, coffee and pastry.
- Old-town walking tour in the afternoon.
- Easy dinner at the market food hall.

### Day 2: The big sights
- Skip-the-line landmark first thing.
- Lunch at the neighbourhood tavern.
- Sunset viewpoint.

### Day 3: Day trip
- Full-day excursion out of the city.
- Late, relaxed dinner back in town.

### Days 4-{lastday}: Your pace
- Food market crawl and the hidden-gem craft street.
- Final night: chef's tasting menu and the splurge hotel.

## Before you go
- Book flights + refundable hotel this week.
- Reserve the landmark, day trip and tasting menu.
- Check entry rules and passport validity.
- Pack layers and walking shoes.
- Get a transit card on arrival.""",
}


def _structured(key: str, trip: dict):
    """Placeholder structured data for the specialists that emit JSON."""
    n = int(trip["nights"])
    p = int(trip["travelers"]) if str(trip["travelers"]).isdigit() else 2
    city = trip["destination"].split(",")[0]
    start, end = trip["start"], trip["end"]
    base = {"placeholder": True, "currency": "USD"}
    if key == "flights":
        def next_day(d):
            try:
                return (date.fromisoformat(d) + timedelta(days=1)).isoformat()
            except ValueError:
                return d

        def leg(d, dep, dep_ap, fn, arr, arr_ap, overnight=False):
            return {"date": d, "departure_time": dep, "departure_airport": dep_ap,
                    "flight_numbers": [fn],
                    "arrival_date": next_day(d) if overnight else d,
                    "arrival_time": arr, "arrival_airport": arr_ap}
        return {**base, "total_estimate": 780 * p,
                "outbound": leg(start, "18:30", f"{trip['origin']} Intl (placeholder)",
                                "XX 101", "07:15", f"{city} Intl (placeholder)", overnight=True),
                "return": leg(end, "11:00", f"{city} Intl (placeholder)",
                              "XX 102", "14:20", f"{trip['origin']} Intl (placeholder)")}
    if key == "hotels":
        return {**base, "total_estimate": 210 * n, "stays": [{
            "name": f"Boutique Hotel {city} (placeholder)", "check_in": start,
            "check_out": end, "nights": n, "neighbourhood": f"Central {city}",
            "address": "1 Placeholder Street", "nightly_rate": 165,
            "notes": "Breakfast included; refundable rate"}]}
    if key == "activities":
        def day(k):  # trip day k (1 = departure day), matching the demo itinerary
            try:
                return (date.fromisoformat(start) + timedelta(days=min(k, n) - 1)).isoformat()
            except ValueError:
                return start
        return {**base, "total_estimate": 95 * p * min(n, 5),
                "summary": f"Five must-dos in and around {city}, matched to the travellers' interests.",
                "items": [
                    {"name": "Old-town walking tour", "date": day(2), "cost_per_person": 25, "book_ahead": True, "why": "Best intro to the city"},
                    {"name": "Landmark skip-the-line visit", "date": day(3), "cost_per_person": 20, "book_ahead": True, "why": "Signature sight"},
                    {"name": "Sunset viewpoint", "date": day(3), "cost_per_person": 0, "book_ahead": False, "why": "Free and memorable"},
                    {"name": "Day trip out of the city", "date": day(4), "cost_per_person": 90, "book_ahead": True, "why": "Change of pace"},
                    {"name": "Food market crawl", "date": day(5), "cost_per_person": 60, "book_ahead": False, "why": "Matches food interest"}]}
    if key == "food":
        return {**base, "total_estimate": 70 * p * n,
                "dishes": ["Signature street snack", "Slow-cooked local stew", "Classic pastry and coffee"],
                "places": [
                    {"name": "Central market food hall", "price_per_person": 15, "note": "Cheap and lively"},
                    {"name": "Neighbourhood tavern", "price_per_person": 35, "note": "Family-run"},
                    {"name": "Chef's tasting menu", "price_per_person": 120, "note": "Reserve ahead"}],
                "etiquette": "Dinner runs late; tipping 5-10% is plenty."}
    if key == "logistics":
        return {**base, "total_estimate": 25 * n + 120,
                "entry_requirements": "Check visa / e-travel rules for US passports; passport valid 6+ months.",
                "weather_and_packing": "Check forecast a week out; pack layers and walking shoes.",
                "airport_transfer": "Metro ~$5 or taxi ~$30.",
                "getting_around": "Walk plus metro; buy a transit card.",
                "money": "Cards widely accepted; some cash for markets.",
                "safety": "Low risk; watch for pickpockets on busy trams."}
    return None


# One-line notes for the scripted cross-check round
CROSS_CHECK_NOTES = {
    "flights": "**Changes:** none. Flights land mid-morning, so Activities kept day 1 light.",
    "hotels": "**Changes:** none. Confirmed the central base the team is now planning around.",
    "activities": "**Changes:** walking tour now starts from the Hotels pick, and the day trip moved off the arrival day after reading Flights.",
    "food": "**Changes:** swapped the tavern for one five minutes from the Hotels pick, and put the market food hall on arrival night.",
    "logistics": "**Changes:** the airport transfer now goes to the Hotels pick, and the transit card covers the Activities day-trip train.",
}


def stream(key: str, trip: dict, stage: str | None = None,
           target: int | None = None, costs: dict | None = None):
    """Yield the scripted text in small chunks with human-ish pacing.
    stage="cross_check" or "budget_cut" scripts the two coordination loops."""
    time.sleep(random.uniform(0.3, 1.2) if stage is None else random.uniform(0.2, 0.5))
    if stage == "budget_cut" and target is not None:
        costs = {key: target}
    text = _fmt(SCRIPTS[key], trip, costs)
    block = _structured(key, trip)
    if block and costs and key in costs:
        block["total_estimate"] = costs[key]
    if stage == "cross_check":
        text = CROSS_CHECK_NOTES.get(key, "**Changes:** none.") + "\n\n" + text
    elif stage == "budget_cut" and target is not None:
        saved = _costs(trip)[key] - target
        text = (f"**Changes:** swapped to the value options and dropped one paid extra, "
                f"saving ${saved:,}.\n\n" + text)
    if block:
        text += "\n\n```json\n" + json.dumps(block, indent=2) + "\n```"
    # Revisions stream faster so the whole demo stays short
    step, pause = (3, (0.03, 0.09)) if stage is None else (8, (0.01, 0.03))
    words = text.split(" ")
    for i in range(0, len(words), step):
        yield " ".join(words[i:i + step]) + (" " if i + step < len(words) else "")
        time.sleep(random.uniform(*pause))
