# Scenario Card — Bon Voyagents

*Team **Watson & Bain**.* This folder runs one scenario only: a travel-planning swarm. A coordinator orchestrates, specialists own their lanes, and a reviewer checks the numbers before the final plan goes out.

---

## Card — Travel Planning Swarm

**Coordinator:** 🧭 "Trip Lead"
- Reads the trip request
- Writes a brief for each specialist (the 2-3 priorities that matter most for these travellers)
- Synthesises the specialist outputs into one decisive day-by-day itinerary

**Specialists (run in parallel):**
1. ✈️ **Flights** (air travel specialist): best routing, 2 airline options with fare estimates, best departure times, one money-saving tip. Ends with `ESTIMATED FLIGHT TOTAL`.
2. 🏨 **Hotels** (accommodation specialist): best neighbourhood and why, one value pick and one splurge pick with nightly rates, one booking tip. Ends with `ESTIMATED LODGING TOTAL`.
3. 🎟️ **Activities** (experiences specialist): 5 must-dos matched to the travellers' interests, cost per person and whether to book ahead, plus one hidden gem. Ends with `ESTIMATED ACTIVITIES TOTAL`.
4. 🍜 **Food & Dining** (local food specialist): 3 dishes to try, 3 places to eat (cheap and special-occasion), one etiquette or tipping note. Ends with `ESTIMATED FOOD TOTAL`.
5. 🗺️ **Local Logistics** (visas, weather and getting around): entry requirements for a US passport, weather and packing, airport transfers, getting around, currency tips, one safety note. Ends with `ESTIMATED LOCAL TRANSPORT TOTAL`.

**Reviewer (runs after the specialists):**
- 💰 **Budget Analyst**: builds a cost table by category from the specialists' estimates, compares the grand total to the budget, and gives the 2 least painful cuts if over budget or one upgrade if under. Specialists don't grade their own work.

**The flow:** Brief → parallel fan-out to the 5 specialists → cross-check loop → budget loop → budget check → itinerary.

**Coordination loops:**
- **Cross-check:** each specialist reads its teammates' drafts and revises its own so the plan fits together. It runs in waves: Flights first, then Hotels, then Activities, Food & Dining and Local Logistics in parallel. When two drafts overlap, the specialist whose lane it is keeps it.
- **Budget loop:** the totals are summed in code. If the trip is over budget, the Trip Lead sends the two costliest specialists back with a dollar target, up to 2 rounds.

**The trigger:** A trip request entered in the web page (`static/index.html`): origin, destination, dates, number of travellers, budget (USD), and interests/notes. Default example: New York → Lisbon, 10-15 April 2027, 2 travellers, $5,000, "food, history, a day trip to the coast, not too rushed".

**The deliverable:** A final trip plan streamed live to the page:
- **Trip at a glance:** where to stay, how to fly, total cost vs. budget
- **Day-by-day itinerary:** activities, food spots and logistics woven together
- **Before you go:** checklist of bookings, visas and packing

Prices are AI estimates, not live quotes.

---

## Where the roles are defined

The prompts for every agent above live in [`agents.py`](./agents.py). If you change a role there, update this card to match.
