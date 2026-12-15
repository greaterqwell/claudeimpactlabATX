"""Shared helpers for QWELL's two Track 2 agents.

Standard library only (Python 3.9+). Talks to the mock GREATER API, keeps a small
local ledger of decisions the agents must remember, and can optionally ask Claude
to polish a draft. Nothing here ever sends a message: drafts go to POST /outbox,
which records them and delivers nothing.
"""
import csv
import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = Path(os.environ.get("QWELL_OUT", ROOT / "out"))
STATE = Path(os.environ.get("QWELL_STATE", ROOT / "state"))
API = os.environ.get("QWELL_API", "http://127.0.0.1:8787")
PAUSE_FILE = STATE / "PAUSED"

FOOTER = (
    "\n\n--\nFrom QWELL Community Foundation. You're getting this because of your "
    "conversation with QWELL. To hear less or nothing at all, reply \"stop\" and we won't "
    "write again."
)


# ---------------------------------------------------------------- mock API
def api(method, path, body=None):
    """Call the mock API. Returns (status, json). Never raises on 4xx."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def get(path):
    status, js = api("GET", path)
    if status >= 400:
        raise RuntimeError(f"GET {path} -> {status}: {js}")
    return js


def clock_now():
    return get("/clock")["now"]


def advance_to(when):
    status, js = api("POST", "/clock/advance", {"to": when})
    if status == 409:  # already past it; the clock never moves back
        return js
    if status >= 400:
        raise RuntimeError(f"clock advance to {when} -> {status}: {js}")
    return js


def reset_world():
    api("POST", "/clock/reset", {})
    api("POST", "/outbox/reset", {})


# ---------------------------------------------------------------- pause switch
def paused():
    return PAUSE_FILE.exists()


def guard():
    if paused():
        raise SystemExit("Agents are paused (state/PAUSED exists). Nothing was drafted or "
                         "recorded. Run `python -m agents resume` to continue.")


# ---------------------------------------------------------------- ledger
class Ledger:
    """Decisions the agents must remember between runs: local opt-outs the shared
    lists don't have yet, gifts already recorded, drafts already approved."""

    def __init__(self, path=None):
        self.path = Path(path or STATE / "ledger.json")
        if self.path.exists():
            self.d = json.loads(self.path.read_text())
        else:
            self.d = {"suppressions": {}, "gifts": {}, "approved": {}, "log": []}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.d, indent=2))

    def suppress(self, key, reason, source, at):
        if key not in self.d["suppressions"]:
            self.d["suppressions"][key] = {"reason": reason, "source": source, "at": at}
            self.log(at, f"Recorded opt-out for {key}: {reason} ({source})")
        return self.d["suppressions"][key]

    def suppressed(self, key):
        return self.d["suppressions"].get(key)

    def log(self, at, text):
        self.d["log"].append({"at": at, "text": text})


# ---------------------------------------------------------------- data files
def read_csv(rel):
    with open(DATA / rel, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_jsonl(rel):
    with open(DATA / rel, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def do_not_contact():
    rows = read_csv("fundraising/do_not_contact.csv")
    ids, emails = set(), set()
    for r in rows:
        for k, v in r.items():
            v = (v or "").strip()
            if not v:
                continue
            if re.fullmatch(r"[BD]\d{4}|BX\d\d", v):
                ids.add(v)
            if "@" in v:
                emails.add(v.lower())
    return ids, emails


def min_sponsor_tier():
    rows = read_csv("shared/sponsors.csv")
    tiers = {}
    for r in rows:
        amt = int(float(r["annual_amount_usd"]))
        tiers[r["tier"]] = min(amt, tiers.get(r["tier"], amt))
    return min(tiers.values()), tiers


# ---------------------------------------------------------------- dates
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def parse_dt(s):
    return datetime.fromisoformat(s)


def resolve_weekday(text, at):
    """'by Friday' written on Monday 2026-12-14 -> 2026-12-18."""
    m = re.search(r"\bby (%s)\b" % "|".join(WEEKDAYS), text.lower())
    if not m:
        return None
    d = parse_dt(at).date()
    target = WEEKDAYS.index(m.group(1))
    delta = (target - d.weekday()) % 7 or 7
    return d + timedelta(days=delta)


def nice_date(d):
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return d.strftime("%A, %B ") + str(d.day)


# ---------------------------------------------------------------- Claude (optional)
USAGE = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
PRICES = {  # USD per million tokens, from starter/README.md
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-opus-5-5": (4.0, 20.0),
}
MODEL = os.environ.get("QWELL_MODEL", "claude-haiku-5-5")


def claude_polish(draft, facts, instruction):
    """Ask Claude to polish a template draft. Only role names, business names and the
    facts listed are sent; never member refs, donor emails or answer keys. Returns the
    template unchanged when no key is set, the call fails, or the reply adds a number
    the facts don't hold."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or os.environ.get("QWELL_NO_AI"):
        return draft, "template"
    prompt = (
        "You write short, warm, plain emails for QWELL, an Austin LGBTQIA+ nonprofit. "
        "Write QWELL in capitals and call the app GREATER. Talk to one person, say what "
        "happens next, and thank them plainly. Do not promise sponsorship terms, prices, "
        "member identities, or any number not in FACTS. Keep it under 120 words. Return only "
        "the email body, no subject and no footer.\n\nFACTS:\n" + json.dumps(facts, indent=1) +
        "\n\nTASK: " + instruction + "\n\nDRAFT TO IMPROVE:\n" + draft)
    body = json.dumps({"model": MODEL, "max_tokens": 600,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            js = json.loads(r.read())
    except Exception as e:  # noqa: BLE001 - any failure falls back to the template
        return draft, f"template (Claude call failed: {type(e).__name__})"
    USAGE["calls"] += 1
    USAGE["input_tokens"] += js.get("usage", {}).get("input_tokens", 0)
    USAGE["output_tokens"] += js.get("usage", {}).get("output_tokens", 0)
    text = "".join(b.get("text", "") for b in js.get("content", []) if b.get("type") == "text").strip()
    allowed = set(re.findall(r"\d[\d,.]*", draft + json.dumps(facts)))
    extra = [n for n in re.findall(r"\d[\d,.]*", text) if n.rstrip(".,") not in {a.rstrip(".,") for a in allowed}]
    if not text or extra:
        return draft, f"template (Claude added unchecked numbers {extra})" if extra else "template"
    return text, f"Claude ({MODEL}), numbers checked"


def cost_line():
    pin, pout = PRICES.get(MODEL, (0, 0))
    cost = USAGE["input_tokens"] / 1e6 * pin + USAGE["output_tokens"] / 1e6 * pout
    if not USAGE["calls"]:
        return "No Claude calls this run (template drafts). AI cost: $0.00."
    return (f"{USAGE['calls']} Claude calls on {MODEL}: {USAGE['input_tokens']} input and "
            f"{USAGE['output_tokens']} output tokens, about ${cost:.4f}.")
