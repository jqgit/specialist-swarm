"""
Bon Voyagents web server (team Watson & Bain).

    cd travel_swarm
    ../.venv/bin/python server.py          # then open http://localhost:8765

Live mode calls Claude (needs ANTHROPIC_API_KEY or `ant auth login`).
Demo mode replays a scripted run, so the class demo works with no key / no wifi.

Stdlib only apart from the `anthropic` SDK. Events go to the browser over
Server-Sent Events (SSE) at /api/run.
"""

from __future__ import annotations

import json
import os
import queue
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import agents
import demo_script

def load_dotenv(path: Path) -> None:
    """Read KEY=value lines from a .env file into the environment.
    A variable that's already set (e.g. via `export`) wins over the file."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


load_dotenv(Path(__file__).parent / ".env")

PORT = int(os.environ.get("PORT", 8765))
STATIC = Path(__file__).parent / "static"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def has_credentials() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return (Path.home() / ".config" / "anthropic").exists()


JSON_FENCE = re.compile(r"```json\s*(.*?)```", re.S)


def extract_json(text: str):
    """Return (parsed_dict_or_None, text_without_json_block)."""
    matches = list(JSON_FENCE.finditer(text))
    prose = JSON_FENCE.sub("", text).strip()
    if not matches:
        return None, prose
    try:
        return json.loads(matches[-1].group(1)), prose
    except json.JSONDecodeError:
        return None, prose


def changes_note(text: str, limit: int = 160) -> str:
    """The specialist's one-line '**Changes:** ...' note, shortened for the log."""
    m = re.search(r"\*\*Changes:\*\*\s*(.+)", text)
    if not m:
        return ""
    note = m.group(1).strip()
    return note if len(note) <= limit else note[:limit].rsplit(" ", 1)[0] + "…"


def to_int(v):
    """'4,500' / 4500.0 / '$4500' -> 4500; anything unparseable -> None."""
    try:
        return int(round(float(str(v).replace(",", "").replace("$", "").strip())))
    except (TypeError, ValueError):
        return None


def cost_by_specialist(data: dict) -> dict:
    """Each specialist's total_estimate from its JSON, skipping missing ones."""
    out = {}
    for key, d in data.items():
        t = to_int((d or {}).get("total_estimate"))
        if t is not None and t >= 0:
            out[key] = t
    return out


def cut_targets(costs: dict, over: int, n: int = 2) -> dict:
    """Pick the n costliest parts and split the overspend between them in
    proportion to their cost, plus 5% headroom. Returns {key: new_target}."""
    top = sorted(costs, key=costs.get, reverse=True)[:n]
    pool = sum(costs[k] for k in top) or 1
    need = over * 1.05
    return {k: max(0, int(costs[k] - need * costs[k] / pool)) // 10 * 10 for k in top}


def trip_text(trip: dict) -> str:
    return (
        f"Travellers: {trip['travelers']} from {trip['origin']}\n"
        f"Destination: {trip['destination']}\n"
        f"Dates: {trip['start']} to {trip['end']} ({trip['nights']} nights)\n"
        f"Total budget: ${trip['budget']} USD for the whole party\n"
        f"Interests / notes: {trip['interests'] or 'none given'}"
    )


class Swarm:
    """Runs one trip through the swarm and pushes UI events onto a queue."""

    def __init__(self, trip: dict, mode: str):
        self.trip = trip
        self.mode = mode
        self.q: queue.Queue = queue.Queue()
        self.structured: dict = {}
        self.client = None
        if mode == "live":
            from anthropic import Anthropic
            self.client = Anthropic()

    # ---- events -------------------------------------------------------
    def emit(self, **event):
        event["t"] = time.time()
        self.q.put(event)

    def log(self, msg: str, agent: str = ""):
        self.emit(type="log", msg=msg, agent=agent)

    # ---- one agent call -----------------------------------------------
    def call(self, key: str, system: str, user: str, effort: str, max_tokens=4000,
             demo: dict | None = None) -> str:
        self.emit(type="status", agent=key, state="working")
        text = ""
        try:
            if self.mode == "demo":
                for chunk in demo_script.stream(key, self.trip, **(demo or {})):
                    text += chunk
                    self.emit(type="delta", agent=key, text=chunk)
            else:
                with self.client.beta.messages.stream(
                    model=agents.MODEL,
                    max_tokens=max_tokens,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                    output_config={"effort": effort},
                    betas=[FALLBACK_BETA],
                    fallbacks="default",
                ) as stream:
                    for chunk in stream.text_stream:
                        text += chunk
                        self.emit(type="delta", agent=key, text=chunk)
                    final = stream.get_final_message()
                    if final.stop_reason == "refusal":
                        raise RuntimeError("model declined this request")
            self.emit(type="status", agent=key, state="done")
        except Exception as e:  # show the failure on the card, keep the swarm going
            self.emit(type="status", agent=key, state="error")
            self.emit(type="delta", agent=key, text=f"\n\n**Error:** {e}")
            self.log(f"{key} failed: {e}", key)
        return text

    def publish(self, data: dict):
        """Send the latest structured trip data to the UI."""
        self.structured.update({
            "trip": self.trip,
            "flights": data.get("flights"),
            "hotels": data.get("hotels"),
            "activities": data.get("activities"),
            "additional_info": {
                "food": data.get("food"),
                "logistics": data.get("logistics"),
            },
        })
        self.emit(type="structured", data=self.structured)

    # ---- orchestration ------------------------------------------------
    def run(self):
        try:
            self._run()
        finally:
            self.emit(type="finished")

    def _run(self):
        trip = trip_text(self.trip)
        names = {a["key"]: a["name"] for a in agents.roster_for_ui()}

        # 1. Coordinator writes the team brief
        self.emit(type="phase", phase=1, label="Trip Lead is briefing the team")
        self.log("Trip request received → Trip Lead", "coordinator")
        brief = self.call(
            "coordinator", agents.COORDINATOR_BRIEF_SYSTEM,
            f"Traveller request:\n{trip}", effort="low",
        )

        specs = {s["key"]: s for s in agents.SPECIALISTS}
        data: dict = {}   # key -> parsed JSON (or None)
        prose: dict = {}  # key -> reply text without the JSON block

        def report(key: str) -> str:
            d = data.get(key)
            return (f"### {specs[key]['name']}\n{prose.get(key, '')}\n"
                    + (f"Data: {json.dumps(d)}" if d else ""))

        def run_round(keys, task_for, label: str):
            """Run the given specialists in parallel. A revision that fails or
            loses its JSON keeps the specialist's previous draft."""
            def one(key):
                spec = specs[key]
                user, demo = task_for(key)
                if key in prose:  # a revision: start the card afresh
                    self.emit(type="clear", agent=key)
                out = self.call(key, spec["system"], user, effort="low", demo=demo)
                self.emit(type="handoff", src=key, dst="coordinator")
                note = changes_note(out)
                self.log(f"{spec['name']} → Trip Lead: {label}"
                         + (f": {note}" if note else ""), key)
                return key, out
            with ThreadPoolExecutor(max_workers=len(keys)) as pool:
                for key, out in pool.map(one, keys):
                    d, p = extract_json(out)
                    if d is None and key in prose:
                        self.log(f"{specs[key]['name']}: revision unusable, keeping first draft", key)
                        continue
                    if d is None:
                        self.log(f"{specs[key]['name']}: no valid JSON block found", key)
                    data[key], prose[key] = d, p
            self.publish(data)

        # 2a. First drafts, in parallel
        self.emit(type="phase", phase=2, label="Specialists working in parallel")
        for s in agents.SPECIALISTS:
            self.emit(type="handoff", src="coordinator", dst=s["key"])
            self.log(f"Trip Lead → {s['name']}: delegated", s["key"])
        run_round(list(specs), lambda key: (
            f"Traveller request:\n{trip}\n\n"
            f"Brief from the Trip Lead:\n{brief}\n\n"
            f"Do your part as the {specs[key]['name']} specialist.", None,
        ), "first draft delivered")

        # 2b. Loop 1: cross-check. Each specialist reads its teammates' drafts
        # and revises its own so the plan hangs together. Runs in waves
        # (agents.CROSS_CHECK_WAVES) so later waves build on settled drafts.
        self.emit(type="phase", phase=2, label="Specialists cross-checking each other's drafts")
        self.log("Trip Lead → all specialists: share drafts, align your plans", "coordinator")
        settled: set = set()
        for wave in agents.CROSS_CHECK_WAVES:
            for k in wave:
                self.emit(type="handoff", src="coordinator", dst=k)
            drafts = {k: report(k) for k in specs}  # snapshot: the wave sees the same drafts
            run_round(wave, lambda key: (
                f"Traveller request:\n{trip}\n\n"
                f"Brief from the Trip Lead:\n{brief}\n\n"
                f"Your draft:\n{drafts[key]}\n\n"
                "Your teammates' drafts:\n"
                + "\n\n".join((drafts[k].replace("### ", "### SETTLED: ", 1) if k in settled else drafts[k])
                              for k in specs if k != key)
                + f"\n\n{agents.CROSS_CHECK_TASK}",
                {"stage": "cross_check"},
            ), "revised after cross-check")
            settled.update(wave)

        # 3. Loop 2: budget. Totals are summed in Python, never by the model.
        self.emit(type="phase", phase=3, label="Budget loop: checking the exact totals")
        cap = to_int(self.trip["budget"])
        rounds = []
        for rnd in range(agents.MAX_BUDGET_ROUNDS + 1):
            costs = cost_by_specialist(data)
            total = sum(costs.values())
            rounds.append({"round": rnd, "total": total, "costs": costs})
            if cap is None or len(costs) < len(specs):
                self.log("Budget loop skipped: missing a budget or a specialist's total", "budget")
                break
            if total <= cap:
                self.log(f"Total ${total:,} is within the ${cap:,} budget ✔", "budget")
                break
            if rnd == agents.MAX_BUDGET_ROUNDS:
                self.log(f"Still ${total - cap:,} over after {rnd} rounds; "
                         "Budget Analyst will suggest the final cuts", "budget")
                break
            targets = cut_targets(costs, total - cap)
            self.log(f"Round {rnd + 1}: ${total:,} is ${total - cap:,} over the "
                     f"${cap:,} budget, sending back "
                     + ", ".join(specs[k]["name"] for k in targets), "coordinator")
            for k, t in targets.items():
                self.emit(type="handoff", src="coordinator", dst=k)
                self.log(f"Trip Lead → {specs[k]['name']}: cut from ${costs[k]:,} to ${t:,}", k)
            team = {k: report(k) for k in specs}
            run_round(list(targets), lambda key: (
                f"Traveller request:\n{trip}\n\n"
                f"Your current draft:\n{team[key]}\n\n"
                "The rest of the team's plan:\n"
                + "\n\n".join(team[k] for k in specs if k != key) + "\n\n"
                + agents.BUDGET_CUT_TASK.format(target=targets[key], current=costs[key]),
                {"stage": "budget_cut", "target": targets[key]},
            ), "trimmed to budget")
        self.structured["budget_loop"] = {"budget": cap, "rounds": rounds}
        self.emit(type="structured", data=self.structured)

        reports = "\n\n".join(report(k) for k in specs)
        final_costs = rounds[-1]["costs"]
        exact = "\n".join(f"- {specs[k]['name']}: ${v:,}" for k, v in final_costs.items())
        exact += f"\n- Total: ${sum(final_costs.values()):,} (budget ${cap or 0:,})"

        self.emit(type="handoff", src="coordinator", dst="budget")
        self.log("Trip Lead → Budget Analyst: final reports + exact totals", "budget")
        budget = self.call(
            "budget", agents.BUDGET["system"],
            f"Traveller request:\n{trip}\n\nSpecialist reports:\n{reports}\n\n"
            f"Exact totals (computed, use these):\n{exact}",
            effort="low", demo={"costs": final_costs},
        )
        self.emit(type="handoff", src="budget", dst="coordinator")
        self.log("Budget Analyst → Trip Lead: budget verdict", "budget")

        # 4. Final itinerary
        self.emit(type="phase", phase=4, label="Trip Lead assembling the itinerary")
        self.emit(type="status", agent="final", state="working")
        final = self.call(
            "final", agents.COORDINATOR_FINAL_SYSTEM,
            f"Traveller request:\n{trip}\n\nSpecialist reports:\n{reports}\n\n"
            f"### Budget Analyst\n{budget}",
            effort="medium", max_tokens=8000, demo={"costs": final_costs},
        )
        self.structured["budget_summary_markdown"] = budget
        self.structured["itinerary_markdown"] = final
        self.emit(type="structured", data=self.structured)
        self.emit(type="status", agent="coordinator", state="done")
        self.log(f"Itinerary ready ✔ ({len(final.split())} words)", "coordinator")


def parse_trip(qs: dict) -> dict:
    g = lambda k, d="": (qs.get(k, [d])[0] or d).strip()[:300]
    trip = {
        "origin": g("origin", "New York"),
        "destination": g("destination", "Lisbon, Portugal"),
        "start": g("start", "2027-04-10"),
        "end": g("end", "2027-04-15"),
        "travelers": g("travelers", "2"),
        "budget": g("budget", "5000"),
        "interests": g("interests", ""),
    }
    try:
        from datetime import date
        n = (date.fromisoformat(trip["end"]) - date.fromisoformat(trip["start"])).days
        trip["nights"] = max(n, 1)
    except ValueError:
        trip["nights"] = 5
    return trip


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # keep the terminal quiet
        pass

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/config":
            return self._json({"has_credentials": has_credentials(),
                               "model": agents.MODEL,
                               "roster": agents.roster_for_ui()})
        if url.path == "/api/run":
            return self._run(parse_qs(url.query))
        path = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        f = (STATIC / path).resolve()
        if not str(f).startswith(str(STATIC.resolve())) or not f.is_file():
            self.send_error(404)
            return
        ctype = {".html": "text/html", ".js": "text/javascript",
                 ".css": "text/css"}.get(f.suffix, "application/octet-stream")
        body = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _run(self, qs):
        mode = qs.get("mode", ["demo"])[0]
        trip = parse_trip(qs)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            swarm = Swarm(trip, "live" if mode == "live" else "demo")
        except Exception as e:
            self.wfile.write(f"data: {json.dumps({'type': 'fatal', 'msg': str(e)})}\n\n".encode())
            return
        threading.Thread(target=swarm.run, daemon=True).start()
        try:
            while True:
                ev = swarm.q.get()
                self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                self.wfile.flush()
                if ev["type"] == "finished":
                    break
        except (BrokenPipeError, ConnectionResetError):
            pass


if __name__ == "__main__":
    random.seed()
    print(f"Bon Voyagents running → http://localhost:{PORT}")
    print("Live mode:", "available" if has_credentials() else
          "no credentials found (set ANTHROPIC_API_KEY) — demo mode only")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
