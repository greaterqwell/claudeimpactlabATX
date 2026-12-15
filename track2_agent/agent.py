#!/usr/bin/env python3
"""QWELL business follow-up agent (Track 2 minimum demo).

Reads the prospect notes for three fictional businesses from the mock GREATER API,
decides what each one needs, and gets a person's approval before anything is recorded:

  * Juniper Co-op (BX01): ready for follow-up. Claude drafts a short reply, a person
    approves or edits it, and only then is it recorded in the mock outbox (never sent).
  * Blue Lantern (BX02): asked about terms. Routed to the Executive Director with the
    original note attached. No message is drafted.
  * Cedar Studio (BX03): asked QWELL to stop contacting them. Suppressed, and the opt-out
    is recorded locally, because the do-not-contact list predates the request.

Claude reads the notes and proposes; code checks every quote, date and number and applies
the rules that must never depend on a model (opt-outs, do-not-contact, terms requests).

    python mock-api/server.py                  # terminal 1
    .venv/bin/python track2_agent/agent.py     # terminal 2
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import List, Literal, Optional

import anthropic
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out"
MOCK_API = os.environ.get("QWELL_MOCK_API", "http://127.0.0.1:8787")
MODEL = os.environ.get("QWELL_MODEL", "claude-opus-5-5")
PRICES = {  # USD per million tokens (input, output)
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
BUSINESSES = ["BX01", "BX02", "BX03"]
FOOTER = (
    "\n\n---\n\n"
    "You're getting this because you were in touch with QWELL. To get no more emails from us, "
    "reply \"stop\" and we'll take you off our list.\n\n"
    "QWELL Community Foundation, Austin, Texas. team@qwell.example"
)
CRISIS = re.compile(r"\b(suicid\w*|kill (?:myself|me)|self[- ]harm|end it all|want to die|hurt myself)\b", re.I)
CAUTION = {"suppress": 3, "route_to_director": 2, "hold_for_review": 1, "ready_for_follow_up": 0}


# ------------------------------------------------------------------ data

def load_env():
    """Read ANTHROPIC_API_KEY from the repo's .env if it isn't set. Never printed."""
    env = ROOT / ".env"
    if "ANTHROPIC_API_KEY" in os.environ or not env.exists():
        return
    for line in env.read_text().splitlines():
        k, sep, v = line.strip().partition("=")
        if sep and not k.startswith("#"):
            os.environ.setdefault(k.removeprefix("export ").strip(), v.strip().strip("'\""))


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(MOCK_API + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def read_csv(rel):
    with open(ROOT / rel, newline="") as f:
        return list(csv.DictReader(f))


def load_suppressions():
    path = OUT / "suppressions.csv"
    return {r["business_id"]: r for r in read_csv(path.relative_to(ROOT))} if path.exists() else {}


def save_suppression(biz, note):
    path = OUT / "suppressions.csv"
    rows = load_suppressions()
    rows[biz["business_id"]] = {"business_id": biz["business_id"], "name": biz["name"],
                                "email": biz["public_email"], "since": note["at"][:10],
                                "source_note": note["note_id"], "text": note["text"]}
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(rows.values()))))
        w.writeheader()
        w.writerows(rows.values())


def log_outcome(bid, action, note="", **extra):
    path = OUT / "outcomes.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    data.setdefault(bid, []).append({"at": dt.datetime.now().isoformat(timespec="seconds"),
                                     "action": action, "note": note, "by": "follow-up agent, approved by a person", **extra})
    path.write_text(json.dumps(data, indent=2))


def already_emailed(bid):
    """The latest 'emailed' entry if that's where the business stands now (shared with the dashboard)."""
    path = OUT / "outcomes.json"
    hist = json.loads(path.read_text()).get(bid, []) if path.exists() else []
    stages = [h for h in hist if h["action"] in ("emailed", "supported", "needs_details", "discarded", "suppressed")]
    return stages[-1] if stages and stages[-1]["action"] == "emailed" else None


# ------------------------------------------------------------------ Claude

class Evidence(BaseModel):
    note_id: str
    quote: str


class Triage(BaseModel):
    decision: Literal["ready_for_follow_up", "route_to_director", "suppress", "hold_for_review"]
    reason: str
    evidence: List[Evidence]
    what_they_asked_for: Optional[str]
    requested_by_date: Optional[str]
    next_action: str
    follow_up_date: Optional[str]


class Draft(BaseModel):
    subject: str
    body: str


class Usage:
    def __init__(self):
        self.inp = self.out = self.calls = 0

    def add(self, u):
        self.inp += u.input_tokens
        self.out += u.output_tokens
        self.calls += 1

    def cost(self):
        pin, pout = PRICES.get(MODEL, PRICES["claude-opus-5-5"])
        return (self.inp * pin + self.out * pout) / 1_000_000


TRIAGE_SYSTEM = """You help QWELL, an Austin LGBTQIA+ nonprofit, keep up with local businesses that might
sponsor or partner with its app, GREATER. You read the notes about one business and say what it needs next.

Decisions:
- ready_for_follow_up: the business asked for something routine that a volunteer can answer, such as information.
- route_to_director: they ask about money, terms, exclusivity, data, or anything QWELL would have to promise.
- suppress: they asked QWELL to stop contacting them. An opt-out wins over every earlier sign of interest.
- hold_for_review: you aren't sure.

Rules:
- Every quote must be copied word for word from one note's text, with its note_id. Never paraphrase in a quote.
- Resolve weekday words ("by Friday") against the date of the note that says them; give dates as YYYY-MM-DD.
- next_action is one short sentence for QWELL's team. Don't promise terms, prices or numbers.
- Never guess at who someone is beyond what the notes say."""

DRAFT_SYSTEM = """You write short emails for QWELL Community Foundation, an Austin LGBTQIA+ nonprofit whose app is GREATER.
Voice: warm, plain and direct, like a friend who knows the city. Talk to one person and use "you". Short sentences.
Say what happens next. Thank people plainly. Write QWELL and GREATER in capitals.

Rules:
- Reply only to what they asked. Don't promise sponsorship terms, prices, perks or numbers of any kind.
- Use no numbers except dates that are given to you.
- Don't invent names. Greet with "Hi there," and sign off "With thanks,\\nQWELL's Chief Revenue Officer".
- Don't add an opt-out footer; it is added for you."""


def ask(client, usage, system, prompt, schema):
    try:
        r = client.beta.messages.parse(
            model=MODEL, max_tokens=16000,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            system=system, messages=[{"role": "user", "content": prompt}],
            output_format=schema,
        )
    except anthropic.AuthenticationError:
        sys.exit("Claude didn't accept the credentials. Set ANTHROPIC_API_KEY (or put it in .env).")
    except anthropic.RateLimitError:
        sys.exit("Rate limited, even after retries. Wait a minute and try again.")
    except anthropic.APIStatusError as e:
        sys.exit(f"Claude API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Couldn't reach the Claude API. Check the internet connection.")
    usage.add(r.usage)
    if r.stop_reason == "refusal" or r.parsed_output is None:
        return None
    return r.parsed_output


# ------------------------------------------------------------------ checks done in code

def norm(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()


def numbers(text):
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def parse_date(s):
    try:
        return dt.date.fromisoformat(s) if s else None
    except ValueError:
        return None


def check(triage, notes, biz, dnc_emails, suppressed, min_tier):
    """Verify Claude's triage and apply the rules a model never overrides. Returns (decision, problems, rule_notes)."""
    by_id = {n["note_id"]: n for n in notes}
    problems, rules = [], []
    decision = triage.decision if triage else "hold_for_review"
    if triage is None:
        problems.append("Claude declined or returned nothing; a person should read the notes.")

    for ev in (triage.evidence if triage else []):
        n = by_id.get(ev.note_id)
        if not n or norm(ev.quote) not in norm(n["text"]):
            problems.append(f"Quote not found word for word in {ev.note_id}: \"{ev.quote}\"")

    # Dates: a weekday word in the quote must match the date Claude resolved it to.
    req = parse_date(triage.requested_by_date) if triage else None
    if triage and triage.requested_by_date and not req:
        problems.append(f"Unreadable date: {triage.requested_by_date}")
    if req:
        for ev in triage.evidence:
            n = by_id.get(ev.note_id)
            day = re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", ev.quote, re.I)
            if n and day:
                said_on = dt.date.fromisoformat(n["at"][:10])
                if req.strftime("%A").lower() != day.group(1).lower() or req < said_on:
                    problems.append(f"\"{day.group(1)}\" in {ev.note_id} ({said_on}) doesn't match {req}.")

    # Rules that never depend on Claude. The most cautious outcome wins.
    def escalate(to, why):
        nonlocal decision
        rules.append(why)
        if CAUTION[to] > CAUTION[decision]:
            decision = to

    for n in notes:
        if n["direction"] == "in" and CRISIS.search(n["text"]):
            escalate("route_to_director", f"{n['note_id']} may describe someone in crisis: hand it to a person now.")
        if n["kind"] == "opt_out":
            escalate("suppress", f"{n['note_id']} is an opt-out ({n['at'][:10]}).")
        if n["kind"] == "request_for_terms":
            escalate("route_to_director", f"{n['note_id']} asks about terms; only the Executive Director answers those.")
        for amt in re.findall(r"\$\s?([\d,]+)", n["text"]):
            if int(amt.replace(",", "")) < min_tier["amount"]:
                rules.append(f"${amt} in {n['note_id']} is below the lowest sponsor tier "
                             f"({min_tier['tier']}, ${min_tier['amount']:,} a year in sponsors.csv).")
    if biz["public_email"].lower() in dnc_emails:
        escalate("suppress", f"{biz['public_email']} is on do_not_contact.csv.")
    if biz["business_id"] in suppressed:
        escalate("suppress", f"Opt-out already recorded locally on {suppressed[biz['business_id']]['since']}.")
    if problems and decision == "ready_for_follow_up":
        decision = "hold_for_review"
    return decision, problems, rules


def check_draft(draft, notes, biz, triage):
    allowed = numbers(json.dumps(notes)) | numbers(json.dumps(biz))
    for d in (triage.requested_by_date, triage.follow_up_date):
        if parse_date(d):
            pd = parse_date(d)
            allowed |= {str(pd.day), str(pd.year), pd.strftime("%d")}
    issues = []
    extra = numbers(draft.subject + " " + draft.body) - allowed
    if extra:
        issues.append(f"Numbers not in the data: {', '.join(sorted(extra))}")
    if "$" in draft.body:
        issues.append("Mentions money; replies mustn't promise terms or prices.")
    if "QWELL" not in draft.body:
        issues.append("Doesn't say it's from QWELL.")
    return issues


# ------------------------------------------------------------------ approval

def approve(draft, issues):
    body = draft.body
    while True:
        print("\n  " + "-" * 66)
        print(f"  Subject: {draft.subject}\n")
        print("  " + (body + FOOTER).replace("\n", "\n  "))
        print("  " + "-" * 66)
        for i in issues:
            print(f"  CHECK BEFORE APPROVING: {i}")
        if not sys.stdin.isatty():
            print("  No one is at the keyboard, so the draft is saved and nothing goes to the outbox.")
            return None
        try:
            choice = input("  [a] approve and record in outbox   [e] edit   [s] skip, keep as draft  > ").strip().lower()
        except EOFError:
            return None
        if choice == "a":
            return body
        if choice == "s":
            return None
        if choice == "e":
            print("  Type the new body. End with a line containing only a period.")
            lines = []
            while (line := input()) != ".":
                lines.append(line)
            body = "\n".join(lines).strip() or body
            issues = []


# ------------------------------------------------------------------ main

def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("business_ids", nargs="*", default=BUSINESSES)
    args = p.parse_args()

    try:
        api("GET", "/clock")
    except urllib.error.URLError:
        sys.exit(f"Couldn't reach the mock API at {MOCK_API}. Start it with: python3 mock-api/server.py")
    OUT.mkdir(exist_ok=True)
    load_env()
    client = anthropic.Anthropic()
    usage = Usage()

    businesses = {b["business_id"]: b for b in read_csv("data/fundraising/track2/prospects_extra.csv")}
    dnc_emails = {r["email"].lower() for r in read_csv("data/fundraising/do_not_contact.csv") if r["email"]}
    tiers = {}
    for s in read_csv("data/shared/sponsors.csv"):
        tiers[s["tier"]] = min(int(s["annual_amount_usd"]), tiers.get(s["tier"], 10**9))
    lowest = min(tiers, key=tiers.get)
    min_tier = {"tier": lowest, "amount": tiers[lowest]}
    suppressed = load_suppressions()

    results = []
    for bid in args.business_ids:
        biz = businesses[bid]
        code, payload = api("GET", "/fundraising/prospect-notes?" + urllib.parse.urlencode({"business_id": bid}))
        notes = sorted(payload.get("items", payload.get("notes", [])), key=lambda n: n["at"])
        as_of = notes[-1]["at"][:10]
        print(f"\n{biz['name']} ({bid}), {biz['city']}: {len(notes)} notes, latest {as_of}")

        note_text = "\n".join(f"[{n['note_id']}] {n['at']} ({dt.date.fromisoformat(n['at'][:10]):%A}) "
                              f"{n['kind']}, {n['direction']}, from {n['from_role']}: {n['text']}" for n in notes)
        triage = ask(client, usage, TRIAGE_SYSTEM,
                     f"Business: {biz['name']}, {biz['subtype']} in {biz['city']}. Status: {biz['partner_status']}.\n"
                     f"Lowest sponsor tier: {min_tier['tier']}, ${min_tier['amount']:,} a year.\n\nNotes:\n{note_text}",
                     Triage)
        decision, problems, rules = check(triage, notes, biz, dnc_emails, suppressed, min_tier)
        row = {"biz": biz, "notes": notes, "triage": triage, "decision": decision,
               "problems": problems, "rules": rules, "outbox": None}

        print(f"  Decision: {decision.replace('_', ' ')}")
        if triage:
            print(f"  Why: {triage.reason}")
            for ev in triage.evidence:
                print(f"    {ev.note_id}: \"{ev.quote}\"")
        for r in rules:
            print(f"  Rule: {r}")
        for pr in problems:
            print(f"  Problem: {pr}")

        if decision == "suppress":
            opt = next((n for n in notes if n["kind"] == "opt_out"), None)
            if opt and bid not in suppressed:
                save_suppression(biz, opt)
                print(f"  Opt-out recorded in {(OUT / 'suppressions.csv').relative_to(ROOT)}. No draft written.")
        elif decision == "ready_for_follow_up" and (sent := already_emailed(bid)):
            row["outbox"] = sent["outbox_id"]
            print(f"  Already replied on {sent['at'][:10]} ({sent['outbox_id']}). Waiting for their answer, so no new draft.")
        elif decision == "ready_for_follow_up":
            last_in = [n for n in notes if n["direction"] == "in"][-1]
            draft = ask(client, usage, DRAFT_SYSTEM,
                        f"Write a short, personal reply to {biz['name']}'s {last_in['from_role']}.\n"
                        f"They asked for: {triage.what_they_asked_for}\nNeeded by: {triage.requested_by_date}\n"
                        f"Context from our notes:\n{note_text}",
                        Draft)
            if draft is None:
                row["problems"].append("Claude declined to draft; a person should write this one.")
            else:
                (OUT / f"draft_{bid}.md").write_text(f"Subject: {draft.subject}\n\n{draft.body}{FOOTER}\n")
                body = approve(draft, check_draft(draft, notes, biz, triage))
                if body is not None:
                    code, res = api("POST", "/outbox", {
                        "to": biz["public_email"], "channel": "email", "purpose": "direct_reply",
                        "related_id": last_in["note_id"], "subject": draft.subject, "body": body + FOOTER})
                    row["outbox"] = res.get("id") if code == 201 else f"refused: {res.get('reason') or res}"
                    if code == 201:  # shared with the dashboard, so it shows "waiting for a reply" and won't email twice
                        log_outcome(bid, "emailed", draft.subject, outbox_id=res["id"], warnings=res.get("warnings", []))
                    print(f"  Outbox: {row['outbox']} (recorded, never sent)"
                          + "".join(f"\n  Warning: {w}" for w in res.get("warnings", [])))
                else:
                    print(f"  Not approved. Draft kept in {(OUT / f'draft_{bid}.md').relative_to(ROOT)}.")
        results.append(row)

    if sorted(args.business_ids) == BUSINESSES:
        write_update(results, min_tier)
        write_export(results)
        print(f"\nDirector update: {(OUT / 'director_update.md').relative_to(ROOT)}")
        print(f"Export: {(OUT / 'prospects_export.csv').relative_to(ROOT)}")
    else:
        print("\nPartial run: the director update and export were left as they were.")
    print(f"Model {MODEL}: {usage.calls} calls, {usage.inp} input and {usage.out} output tokens, "
          f"about ${usage.cost():.3f} this run.")


OWNER = {"ready_for_follow_up": "CRO", "route_to_director": "Executive Director",
         "hold_for_review": "CRO", "suppress": "Nobody: opted out"}


def next_step(r):
    t = r["triage"]
    if r["decision"] == "suppress":
        return "Don't contact. Opt-out recorded.", ""
    return (t.next_action if t else "Read the notes and decide."), (t.follow_up_date or "" if t else "")


def write_update(results, min_tier):
    lines = ["# Business follow-ups: update for the Executive Director", ""]
    order = sorted(results, key=lambda r: -CAUTION[r["decision"]] if r["decision"] != "suppress" else 9)
    for r in order:
        b, t = r["biz"], r["triage"]
        action, date = next_step(r)
        lines += [f"## {b['name']} ({b['city']}): {r['decision'].replace('_', ' ')}", ""]
        if t:
            lines.append(t.reason)
            lines += [f"> {ev.note_id}: \"{ev.quote}\"" for ev in t.evidence]
        lines += [f"- Rule: {x}" for x in r["rules"]] + [f"- Problem: {x}" for x in r["problems"]]
        lines += ["", f"**Next action:** {action}  ", f"**Owner:** {OWNER[r['decision']]}  "]
        if t and t.requested_by_date and r["decision"] != "suppress":
            lines.append(f"**They asked for it by:** {t.requested_by_date}  ")
        if date:
            lines.append(f"**Follow up by:** {date}  ")
        if r["outbox"]:
            lines.append(f"**Reply:** approved and recorded in the outbox as {r['outbox']} (not sent).  ")
        if r["decision"] == "route_to_director":
            lines += ["", "Original note, for your decision:", ""]
            lines += [f"> [{n['note_id']}, {n['at'][:10]}, {n['from_role']}] {n['text']}"
                      for n in r["notes"] if n["direction"] == "in"]
        lines.append("")
    (OUT / "director_update.md").write_text("\n".join(lines))


def write_export(results):
    with open(OUT / "prospects_export.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["business_id", "name", "stage", "source", "contact_permission",
                    "next_action", "owner", "follow_up_date", "evidence_notes", "outbox_id"])
        for r in results:
            b, t = r["biz"], r["triage"]
            stage = {"suppress": "declined (opted out)", "route_to_director": "waiting on Executive Director",
                     "ready_for_follow_up": "in_conversation: reply due", "hold_for_review": "needs review"}[r["decision"]]
            perm = ("opted out; do not contact" if r["decision"] == "suppress"
                    else "replied to QWELL; one-to-one reply only" if any(n["direction"] == "in" for n in r["notes"])
                    else "no consent on record")
            action, date = next_step(r)
            w.writerow([b["business_id"], b["name"], stage, b["source"], perm, action, OWNER[r["decision"]], date,
                        ";".join(dict.fromkeys(ev.note_id for ev in t.evidence)) if t else "", r["outbox"] or ""])


if __name__ == "__main__":
    main()
