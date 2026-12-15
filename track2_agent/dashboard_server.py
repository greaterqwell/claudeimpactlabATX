#!/usr/bin/env python3
"""Live business outreach dashboard: draft, approve, record and track outcomes.

    python3 mock-api/server.py                                  # terminal 1
    .venv/bin/python track2_agent/dashboard_server.py           # terminal 2, then open http://127.0.0.1:8790

"Send" records the email in the mock outbox (status recorded_not_sent). Nothing is ever delivered.
A person reads and edits each draft before pressing the button, and this server, not the page,
decides who may be emailed. Outcomes (supported, needs more details, discarded) are saved with
their history in track2_agent/out/outcomes.json.

To pause everything: stop this server (Ctrl+C). Nothing is queued, so nothing goes out while
it's stopped, and restarting it can't send anything twice.
"""
import datetime as dt
import json
import re
import sys
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_support_data as bsd  # noqa: E402

try:  # Claude drafting needs the SDK in .venv; without it the server uses a fixed template.
    import agent
    HAVE_CLAUDE = True
except Exception:  # noqa: BLE001
    HAVE_CLAUDE = False
    agent = None

PORT = 8790
OUTCOMES = bsd.OUT / "outcomes.json"
LOCK = threading.Lock()
FOOTER = ("\n\n---\n\nYou're getting this because QWELL saw your public support for the community. "
          "To get no more emails from us, reply \"stop\" and we'll take you off our list.\n\n"
          "QWELL Community Foundation, Austin, Texas. team@qwell.example")
STAGES = {"emailed": "Emailed, waiting for a reply", "supported": "Supported",
          "needs_details": "Needs more details", "discarded": "Discarded", "suppressed": "Outbox refused"}
USAGE = {"calls": 0, "in": 0, "out": 0, "cost": 0.0}

ROWS, EVENTS, META = bsd.compute()
BY_ID = {r["business_id"]: r for r in ROWS}
SOURCES = {s["source_id"]: s for s in bsd.read("data/fundraising/track2/public-sources/index.csv")}
NOTES = {n["note_id"]: n for n in map(json.loads, filter(str.strip, open(
    bsd.ROOT / "data/fundraising/track2/prospect_notes.jsonl")))}


# ------------------------------------------------------------------ outcomes

def load_outcomes():
    return json.loads(OUTCOMES.read_text()) if OUTCOMES.exists() else {}


def add_outcome(bid, action, note="", **extra):
    with LOCK:
        data = load_outcomes()
        data.setdefault(bid, []).append({"at": dt.datetime.now().isoformat(timespec="seconds"),
                                         "action": action, "note": note, **extra})
        bsd.OUT.mkdir(exist_ok=True)
        OUTCOMES.write_text(json.dumps(data, indent=2))


def stage(history):
    acts = [h for h in history if h["action"] in STAGES]
    return acts[-1]["action"] if acts else "not_contacted"


def agent_suppressed():
    path = bsd.OUT / "suppressions.csv"
    return {r["business_id"] for r in bsd.read(path.relative_to(bsd.ROOT))} if path.exists() else set()


# ------------------------------------------------------------------ who may be emailed (the server decides)

def can_email(r, history):
    st = stage(history)
    if r["business_id"] in agent_suppressed():
        return False, "Opted out (recorded by the follow-up agent). Don't contact."
    blocked = {
        "blocked": "Declined or opted out. Don't contact.",
        "closed": "Closed. Remove from the list.",
        "duplicate": "Duplicate entry. Use the merged business.",
        "person": "A person reads its public record first.",
        "partner": "Already a partner. Steward, don't prospect.",
    }
    if r["status"] in blocked:
        return False, blocked[r["status"]]
    if st == "discarded":
        return False, "Discarded by a person."
    if st == "supported":
        return False, "Already supporting. Thank and steward instead."
    if st == "emailed":
        return False, "Waiting for their reply. Record what they said first."
    if st == "suppressed":
        return False, "The outbox refused the last email. A person checks why."
    if r["latest_kind"] == "request_for_terms":
        return False, "Asked about terms: only the Executive Director answers."
    if r["latest_kind"] in ("asks_for_protected_data", "asks_about_data_privacy", "asks_for_perk"):
        return False, "Their question needs a person's answer, not an email from here."
    if r["wait_until"] and r["wait_until"] > META["as_of"]:
        return False, f"Asked us to wait. Not before {r['wait_until']}."
    if st == "needs_details":
        return True, "Follow-up: answer what they asked."
    if r["status"] == "likely" or r["latest_kind"] == "interest":
        return True, "Eligible: approve the draft before it's recorded."
    if r["status"] == "maybe":
        return False, "Maybe: find one more recent source first."
    return False, "Not enough evidence yet."


def state():
    outcomes = load_outcomes()
    out = []
    for r in ROWS:
        h = outcomes.get(r["business_id"], [])
        ok, why = can_email(r, h)
        out.append({**r, "stage": stage(h), "can_email": ok, "email_note": why, "history": h})
    return {**META, "rows": out, "events": EVENTS, "live": True, "stages": STAGES,
            "claude": HAVE_CLAUDE, "usage": USAGE}


# ------------------------------------------------------------------ drafting

def evidence_text(r):
    lines = []
    for sid in filter(None, r["evidence_sources"].split(";")):
        s = SOURCES.get(sid)
        if s:
            lines.append(f"- {s['published']}: {s['title']} ({s['source_type']}, {s['confidence']} confidence)")
    return "\n".join(lines) or "- No dated public source; the business listing shows community support."


def template_draft(r, follow_up_note):
    if follow_up_note:
        return {"subject": f"Following up: QWELL and {r['name']}",
                "body": (f"Hi there,\n\nThanks for getting back to us. You asked: {follow_up_note}\n\n"
                         "[A person fills in the answer here. Don't promise terms or numbers.]\n\n"
                         "With thanks,\nQWELL's Chief Revenue Officer")}
    return {"subject": f"{r['name']} and GREATER",
            "body": (f"Hi there,\n\nWe noticed what {r['name']} does for Austin's LGBTQIA+ community, and we wanted to say "
                     "thank you.\n\nQWELL is building GREATER, an app that helps people find places where they're "
                     "welcome. Would you be open to a short chat about taking part?\n\n"
                     "With thanks,\nQWELL's Chief Revenue Officer")}


def draft(r, follow_up_note):
    if not HAVE_CLAUDE:
        return template_draft(r, follow_up_note), "template (Claude SDK not installed)"
    try:
        agent.load_env()
        client = agent.anthropic.Anthropic()
        usage = agent.Usage()
        their = NOTES.get(r["last_inbound_note"]) if r["latest_kind"] == "interest" else None
        ask = (f"They replied and need more details. What they asked, as recorded by our team: {follow_up_note}\n"
               "Answer only what you can without promising terms, prices, perks or numbers; say a person will follow "
               "up on anything else." if follow_up_note else
               f"They wrote to us on {their['at'][:10]} ({their['from_role']}): \"{their['text']}\"\n"
               "Reply to exactly that. Say what happens next and when, using only dates they gave; don't promise terms, "
               "prices or perks." if their else
               "This is a first note. Thank them for one specific thing from the evidence, explain GREATER in one "
               "sentence (an app that helps LGBTQIA+ people find places where they're welcome), and ask if they'd be "
               "open to a short chat about taking part. No terms, prices or perks.")
        d = agent.ask(client, usage, agent.DRAFT_SYSTEM,
                      f"Write to {r['name']}, a {r['kind'].replace('_', ' ')} business in {r['neighborhood']}, Austin area.\n"
                      f"Public evidence of community support:\n{evidence_text(r)}\n\n{ask}", agent.Draft)
        USAGE["calls"] += usage.calls
        USAGE["in"] += usage.inp
        USAGE["out"] += usage.out
        USAGE["cost"] += usage.cost()
        if d is None:
            return template_draft(r, follow_up_note), "template (Claude declined)"
        return {"subject": d.subject, "body": d.body}, f"Claude ({agent.MODEL}), about ${usage.cost():.3f}"
    except BaseException as e:  # noqa: BLE001  agent.ask exits on API errors; keep the server up
        return template_draft(r, follow_up_note), f"template (Claude unavailable: {str(e)[:80]})"


def draft_checks(r, d):
    issues = []
    allowed = set(re.findall(r"\d+", json.dumps([evidence_text(r), r])))
    extra = set(re.findall(r"\d+", d["subject"] + " " + d["body"])) - allowed
    if extra:
        issues.append(f"Numbers not in the data: {', '.join(sorted(extra))}")
    if "$" in d["body"]:
        issues.append("Mentions money. Don't promise terms or prices.")
    if "QWELL" not in d["body"]:
        issues.append("Doesn't say it's from QWELL.")
    if "[" in d["body"]:
        issues.append("Has a placeholder a person must fill in.")
    return issues


# ------------------------------------------------------------------ HTTP

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self.reply(200, bsd.render_page(state()), "text/html")
        if self.path == "/api/state":
            return self.reply(200, state())
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except json.JSONDecodeError:
            return self.reply(400, {"error": "bad json"})
        r = BY_ID.get(body.get("business_id", ""))
        if not r:
            return self.reply(404, {"error": "unknown business"})
        history = load_outcomes().get(r["business_id"], [])
        ok, why = can_email(r, history)

        if self.path == "/api/draft":
            if not ok:
                return self.reply(409, {"error": why})
            note = next((h["note"] for h in reversed(history) if h["action"] == "needs_details"), "") \
                if stage(history) == "needs_details" else ""
            d, how = draft(r, note)
            return self.reply(200, {**d, "made_by": how, "checks": draft_checks(r, d), "footer": FOOTER})

        if self.path == "/api/send":
            if not ok:  # checked again here: the page can't override it
                return self.reply(409, {"error": why})
            subject, text = (body.get("subject") or "").strip(), (body.get("body") or "").strip()
            if not subject or not text:
                return self.reply(400, {"error": "Subject and body are needed."})
            if "[" in text:
                return self.reply(400, {"error": "Fill in the placeholder before approving."})
            reply_to = r["last_inbound_note"] if (r["latest_kind"] == "interest" or stage(history) == "needs_details") else ""
            msg = {"to": r["email"], "channel": "email", "subject": subject, "body": text + FOOTER,
                   "purpose": "direct_reply" if reply_to else "fundraising_appeals"}
            if reply_to:
                msg["related_id"] = reply_to
            try:
                code, res = agent_api("POST", "/outbox", msg)
            except urllib.error.URLError:
                return self.reply(502, {"error": "The mock API isn't running. Start it with: python3 mock-api/server.py"})
            if code == 201:
                add_outcome(r["business_id"], "emailed", subject, outbox_id=res["id"], warnings=res.get("warnings", []))
                return self.reply(200, {"recorded": res["id"], "warnings": res.get("warnings", [])})
            if code == 409:
                add_outcome(r["business_id"], "suppressed", res.get("detail", ""), outbox_id=res.get("id"))
                return self.reply(200, {"suppressed": res.get("reason"), "detail": res.get("detail")})
            return self.reply(400, {"error": res})

        if self.path == "/api/outcome":
            action = body.get("action")
            if action not in ("supported", "needs_details", "discarded"):
                return self.reply(400, {"error": "action must be supported, needs_details or discarded"})
            note = (body.get("note") or "").strip()
            if action != "discarded" and stage(history) not in ("emailed", "needs_details", "suppressed"):
                return self.reply(409, {"error": "Record a reply only after the business has been emailed."})
            if action in ("needs_details", "discarded") and not note:
                return self.reply(400, {"error": "Say what they asked for, or why it's discarded."})
            add_outcome(r["business_id"], action, note)
            return self.reply(200, {"ok": True})

        self.reply(404, {"error": "not found"})


def agent_api(method, path, body):
    import urllib.request
    req = urllib.request.Request("http://127.0.0.1:8787" + path, data=json.dumps(body).encode(), method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


if __name__ == "__main__":
    print(f"Dashboard on http://127.0.0.1:{PORT}  (Claude drafting: {'on' if HAVE_CLAUDE else 'off, using a template'})")
    print("Emails are recorded in the mock outbox and never sent. Ctrl+C pauses everything.")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
