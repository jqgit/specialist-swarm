"""
Scripted outputs for DEMO mode: no API key, no network.
Text is templated on the trip form so it looks tailored. Numbers are
illustrative. Live mode replaces all of this with real Claude output.
"""

import random
import time


def _fmt(t: str, trip: dict) -> str:
    n = int(trip["nights"])
    p = int(trip["travelers"]) if str(trip["travelers"]).isdigit() else 2
    b = int(trip["budget"]) if str(trip["budget"]).isdigit() else 5000
    city = trip["destination"].split(",")[0]
    flights = 780 * p
    lodging = 210 * n
    acts = 95 * p * min(n, 5)
    food = 70 * p * n
    local = 25 * n + 120
    total = flights + lodging + acts + food + local
    diff = b - total
    return t.format(
        city=city, dest=trip["destination"], origin=trip["origin"], n=n, p=p,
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

### Days 4-{n}: Your pace
- Food market crawl and the hidden-gem craft street.
- Final night: chef's tasting menu and the splurge hotel.

## Before you go
- Book flights + refundable hotel this week.
- Reserve the landmark, day trip and tasting menu.
- Check entry rules and passport validity.
- Pack layers and walking shoes.
- Get a transit card on arrival.""",
}


def stream(key: str, trip: dict):
    """Yield the scripted text in small chunks with human-ish pacing."""
    time.sleep(random.uniform(0.3, 1.2))
    text = _fmt(SCRIPTS[key], trip)
    words = text.split(" ")
    for i in range(0, len(words), 3):
        yield " ".join(words[i:i + 3]) + (" " if i + 3 < len(words) else "")
        time.sleep(random.uniform(0.03, 0.09))
