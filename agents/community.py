"""Community Manager agent: business partners.

Reads every prospect note, groups them by business, and decides for each one:
ready for follow-up (draft a reply for approval), needs a person (route to the
director with the original attached), suppressed (opt-out or do-not-contact),
or waiting (out of office, check back later). Every call quotes the exact words
behind it.
"""
import re
from datetime import date

from . import common as c

# Each rule: (category, test on the latest note, why, owner role)
PERSON_RULES = [
    (lambda n: "naming rights" in n["text"].lower() or n["kind"] == "request_for_terms",
     "Asks for sponsorship terms. Only the Executive Director can commit QWELL to terms.", "CEO"),
    (lambda n: "who redeems" in n["text"].lower(),
     "Asks who redeems rewards. Partners see totals only; members' identities are never shared.", "CRO"),
    (lambda n: "foot traffic" in n["text"].lower(),
     "Asks for other partners' numbers. Each partner sees only its own rows.", "CRO"),
    (lambda n: "patient" in n["text"].lower(),
     "Asks how patient data is handled. Data questions go to the CTO, who owns data and privacy.", "CTO"),
    (lambda n: "table at your" in n["text"].lower(),
     "Asks for an event table, which is a sponsor perk. A person decides.", "CRO"),
]


def classify(biz_id, notes, dnc_ids, ledger, min_tier):
    notes = sorted(notes, key=lambda n: n["at"])
    latest = notes[-1]
    name = latest["business_name"]
    rec = {"business_id": biz_id, "business": name, "latest_note": latest["note_id"],
           "latest_at": latest["at"], "evidence": [(n["note_id"], n["at"][:10], n["from_role"], n["text"]) for n in notes],
           "source_id": next((n["source_id"] for n in reversed(notes) if n["source_id"]), None)}

    # 1. Opt-outs win over everything, including a warm public signal.
    opt = next((n for n in notes if n["kind"] == "opt_out" or re.search(r"stop contacting|unsubscribe", n["text"], re.I)), None)
    if opt:
        ledger.suppress(biz_id, "asked QWELL to stop contacting them", opt["note_id"], opt["at"])
    if ledger.suppressed(biz_id):
        s = ledger.suppressed(biz_id)
        quote = next((n for n in notes if n["note_id"] == s["source"]), latest)
        rec.update(stage="suppressed", why=f"Opted out in {s['source']}. Recorded locally because the do-not-contact list was exported before they asked, so the outbox would not catch it.",
                   quote=quote, next_action="No outreach. Keep them off every list.", owner="nobody (suppressed)", due=None)
        return rec
    if biz_id in dnc_ids:
        rec.update(stage="suppressed", why=f"{biz_id} is on do_not_contact.csv. A new Pride flag in the window doesn't change that.",
                   quote=latest, next_action="Don't reach out again. Thank the volunteer and explain why.", owner="CRO (reply to volunteer)", due=None)
        return rec

    # 2. Waiting: out of office, or 'check back' later. Neither is an opt-out.
    if latest["kind"] == "auto_reply":
        m = re.search(r"back on (\w+ \d+)", latest["text"])
        rec.update(stage="waiting", why="Out-of-office auto-reply. Not an opt-out.", quote=latest,
                   next_action=f"Follow up after they return ({m.group(1) if m else 'see note'}).", owner="CRO", due="2027-01-05")
        return rec
    if re.search(r"check back in (\w+)", latest["text"], re.I):
        month = re.search(r"check back in (\w+)", latest["text"], re.I).group(1)
        rec.update(stage="waiting", why=f"Asked to hear back in {month}. Not an opt-out.", quote=latest,
                   next_action=f"One friendly check-in in {month}.", owner="CRO", due="2027-03-02")
        return rec

    # 3. Needs a person.
    for test, why, owner in PERSON_RULES:
        if test(latest):
            m = re.search(r"\$([\d,]+)", latest["text"])
            if m and int(m.group(1).replace(",", "")) < min_tier:
                why += f" ${m.group(1)} is below every sponsor tier (the smallest is ${min_tier:,} a year)."
            rec.update(stage="needs_person", why=why, quote=latest,
                       next_action="Read the original (attached) and decide the reply. No draft is send-ready.",
                       owner=owner, due=None)
            return rec

    # 4. Ready for follow-up: they asked us for something.
    if latest["direction"] == "in" and latest["kind"] == "reply":
        due = c.resolve_weekday(latest["text"], latest["at"])
        rec.update(stage="ready", why="They asked QWELL for something specific.", quote=latest,
                   next_action=("Send the one-page sponsorship overview" if "overview" in latest["text"].lower()
                                else "Reply with next steps"),
                   owner="CRO", due=due.isoformat() if due else None)
        return rec

    rec.update(stage="watch", why="No open request.", quote=latest, next_action="No action needed now.", owner="CRO", due=None)
    return rec


def draft_for(rec, biz_row):
    first = rec["quote"]
    if rec["business_id"] == "BX01":
        due = c.nice_date(rec["due"])
        intro = next(e for e in rec["evidence"] if e[0] == "PN10")
        body = (
            f"Hi there,\n\nThank you for writing back so quickly, and thanks to our board member for the introduction. "
            f"It means a lot that Juniper Co-op's round-up program supported an LGBTQIA+ youth center this year.\n\n"
            f"I'll send you a one-page overview of sponsoring GREATER's pilot by {due}, in time for your committee next week. "
            f"It will cover what partners do, what they see, and how we keep members anonymous.\n\n"
            f"If your committee has questions, I'm happy to join a short call.\n\nWarmly,\nQWELL's Chief Revenue Officer")
        facts = {"business": "Juniper Co-op", "city": "San Marcos", "asked_for": first["text"],
                 "intro": intro[3], "send_by": due}
        body, how = c.claude_polish(body, facts, "A short personal reply to Juniper Co-op confirming the overview by the date.")
        return {"id": "juniper-reply", "to": biz_row["public_email"], "channel": "email", "purpose": "direct_reply",
                "related_id": rec["latest_note"], "subject": "Your GREATER sponsorship overview",
                "body": body + c.FOOTER, "drafted_with": how, "approver": "CEO"}
    if rec["business_id"] == "B0044":
        body = ("Hi there,\n\nThank you! A free class for 1,000 points is a wonderful reward, and we're so glad to have you. "
                "Before January we'll need a short description of the class and your logo. Our Chief Revenue Officer will "
                "send a simple form this week.\n\nWith thanks,\nQWELL")
        return {"id": "lantern-stem-reply", "to": biz_row["public_email"], "channel": "email", "purpose": "direct_reply",
                "related_id": rec["latest_note"], "subject": "Welcome to GREATER's partner rewards",
                "body": body + c.FOOTER, "drafted_with": "template", "approver": "CRO"}
    return None


def run(ledger, minimum=False):
    c.guard()
    status, js = c.api("GET", "/fundraising/prospect-notes")
    notes = js["notes"]
    if minimum:
        notes = [n for n in notes if n["business_id"] in ("BX01", "BX02", "BX03")]
    dnc_ids, _ = c.do_not_contact()
    min_tier, _ = c.min_sponsor_tier()
    biz = {r["business_id"]: r for r in c.read_csv("fundraising/track2/prospects_extra.csv")}
    biz.update({r["business_id"]: r for r in c.read_csv("shared/businesses.csv")})
    by = {}
    for n in notes:
        by.setdefault(n["business_id"], []).append(n)
    records, drafts = [], []
    for bid, ns in by.items():
        rec = classify(bid, ns, dnc_ids, ledger, min_tier)
        if rec["stage"] == "ready":
            d = draft_for(rec, biz.get(bid, {}))
            if d:
                drafts.append(d)
                rec["draft"] = d["id"]
        records.append(rec)
    order = {"ready": 0, "needs_person": 1, "waiting": 2, "suppressed": 3, "watch": 4}
    records.sort(key=lambda r: (order[r["stage"]], r["due"] is None, r["latest_at"]))
    return records, drafts
