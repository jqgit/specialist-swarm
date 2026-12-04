# ✈️ Bon Voyagents

*A travel-planning agent swarm by team **Watson & Bain**.*

A coordinator agent briefs five specialist agents, which run **in parallel**. A Budget Analyst then checks their numbers, and the coordinator turns everything into one day-by-day itinerary. All of it streams live into a web page you can put on the projector.

| Agent | Job |
|---|---|
| 🧭 Trip Lead (coordinator) | Reads the request, briefs the team, writes the final itinerary |
| ✈️ Flights | Routing, airline options, fare estimates |
| 🏨 Hotels | Neighbourhood, value and splurge picks |
| 🎟️ Activities | 5 must-dos matched to interests, plus a hidden gem |
| 🍜 Food & Dining | Dishes to try, where to eat, etiquette |
| 🗺️ Local Logistics | Visas, weather and packing, transfers, getting around |
| 💰 Budget Analyst | Cost table vs. budget and where to cut |

## Run it (2 minutes)

```bash
git clone https://github.com/jqgit/specialist-swarm.git
cd specialist-swarm
python3 -m venv .venv && .venv/bin/pip install anthropic
cp travel_swarm/.env.example travel_swarm/.env   # then paste the class key into travel_swarm/.env
.venv/bin/python travel_swarm/server.py
```

Open **http://localhost:8765**, fill in the trip, and hit **Launch the swarm**.

- **Live (Claude):** real calls to `claude-opus-5-5`. The full run takes about 1-2 minutes.
- **Demo (scripted):** plays back a recorded-style run in about 20 seconds. It needs no API key and no wifi, so it's a good backup for the demo.

## Two-minute demo script

1. **The problem (15s):** "Planning a trip means juggling flights, hotels, activities, food, visas and budget. That's a team's worth of work."
2. **Launch (15s):** Type a destination (try one a classmate shouts out) and hit Launch.
3. **Narrate the phases (60s):** These are the pills at the top of the page.
   - **Brief:** the Trip Lead writes a brief for each specialist.
   - **Parallel:** watch all five cards go amber at once and the dots fly down the wires. That's the swarm: five specialists working simultaneously, each in its own lane.
   - **Cross-check:** the specialists read each other's drafts and fix the seams: restaurants near the chosen hotel, the airport transfer timed to the flight. Flights go first, then Hotels, then the rest, so nobody plans around a stale draft. Each "Changes:" note shows up in *Behind the scenes*.
   - **Budget loop:** the totals are added up in code, not by the model. If the trip is over budget, the Trip Lead sends the two costliest specialists back with a dollar target (up to 2 rounds). Set a tight budget (e.g. $3,000 for Lisbon) to show it.
   - **Budget check:** one agent reviews everyone else's numbers. Specialists don't grade their own work.
   - **Itinerary:** the coordinator synthesises it all into one decisive plan.
4. **Payoff (30s):** Scroll to the final plan. "Seven agents, one itinerary, in under two minutes."

## Where things live

- `agents.py`: every agent's prompt. Edit these to change the behaviour, or add an agent to `SPECIALISTS`.
- `server.py`: the orchestration (brief → parallel fan-out → budget → synthesis) and the event stream.
- `demo_script.py`: the scripted output for Demo mode.
- `static/index.html`: the whole interface.

Prices are AI estimates, not live quotes.
