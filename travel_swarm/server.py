"""
Bon Voyagents web server (team Watson & Bain).

    cd travel_swarm
    ../.venv/bin/python server.py          # then open http://localhost:8765

Live mode calls Claude (needs ANTHROPIC_API_KEY or `ant auth login`).
Demo mode replays a scripted run, so the class demo works with no key / no wifi.

Stdlib only apart from the `anthropic` SDK. Events go to the browser over
Server-Sent Events (SSE) at /api/run.
"""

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
    def call(self, key: str, system: str, user: str, effort: str, max_tokens=4000) -> str:
        self.emit(type="status", agent=key, state="working")
        text = ""
        try:
            if self.mode == "demo":
                for chunk in demo_script.stream(key, self.trip):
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

        # 2. Specialists in parallel
        self.emit(type="phase", phase=2, label="Specialists working in parallel")
        for s in agents.SPECIALISTS:
            self.emit(type="handoff", src="coordinator", dst=s["key"])
            self.log(f"Trip Lead → {s['name']}: delegated", s["key"])

        def run_specialist(spec):
            user = (
                f"Traveller request:\n{trip}\n\n"
                f"Brief from the Trip Lead:\n{brief}\n\n"
                f"Do your part as the {spec['name']} specialist."
            )
            out = self.call(spec["key"], spec["system"], user, effort="low")
            self.emit(type="handoff", src=spec["key"], dst="coordinator")
            self.log(f"{spec['name']} → Trip Lead: report delivered", spec["key"])
            return spec, out

        with ThreadPoolExecutor(max_workers=len(agents.SPECIALISTS)) as pool:
            results = list(pool.map(run_specialist, agents.SPECIALISTS))

        # Pull each specialist's structured JSON out of its reply
        data, prose = {}, {}
        for s, out in results:
            data[s["key"]], prose[s["key"]] = extract_json(out)
            if data[s["key"]] is None:
                self.log(f"{s['name']}: no valid JSON block found", s["key"])
        self.structured = {
            "trip": self.trip,
            "flights": data.get("flights"),
            "hotels": data.get("hotels"),
            "activities": data.get("activities"),
            "additional_info": {
                "food": data.get("food"),
                "logistics": data.get("logistics"),
            },
        }
        self.emit(type="structured", data=self.structured)
        self.log("Structured trip data assembled", "coordinator")
        # Downstream agents read the prose plus compact JSON
        reports = "\n\n".join(
            f"### {s['name']}\n{prose[s['key']]}\n"
            + (f"Data: {json.dumps(data[s['key']])}" if data[s["key"]] else "")
            for s, _ in results
        )

        # 3. Budget check
        self.emit(type="phase", phase=3, label="Budget Analyst checking the numbers")
        self.emit(type="handoff", src="coordinator", dst="budget")
        self.log("Trip Lead → Budget Analyst: all reports", "budget")
        budget = self.call(
            "budget", agents.BUDGET["system"],
            f"Traveller request:\n{trip}\n\nSpecialist reports:\n{reports}",
            effort="low",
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
            effort="medium", max_tokens=8000,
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
