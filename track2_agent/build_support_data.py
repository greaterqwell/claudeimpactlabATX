#!/usr/bin/env python3
"""Build the business support data and dashboard.

Reads the pack's synthetic business data, applies the support clause and event rules in
SUPPORT_RULES.md, and writes:

    track2_agent/out/business_support.csv   one row per business: status, score, reason, next step
    track2_agent/out/business_events.csv    every dated event behind those statuses
    track2_agent/out/support_dashboard.html a self-contained dashboard (open it in a browser)

No model is called and nothing is sent. Python 3.9+, no installs:

    python3 track2_agent/build_support_data.py
"""
import csv
import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out"
AS_OF = dt.date(2026, 12, 14)  # the evening of the Impact Lab; the latest prospect note is this morning

# ------------------------------------------------------------------ the support clause
# Points for one public source: signal base x confidence x recency. Political records never count.
SIGNAL_BASE = {"lgbtqia_support": 40, "bipoc_support": 25, "community_general": 20, "ambiguous": 5}
CONFIDENCE = {"high": 1.0, "medium": 0.6, "low": 0.25}
# Points for things anyone could see at the business (businesses.csv public_signals).
LISTING_POINTS = {
    "sponsored a Pride event in 2025": 20,
    "listed in a local LGBTQ chamber directory (sample)": 15,
    "hosts a monthly drag brunch": 10,
    "hosted a fundraiser for a local nonprofit this year": 10,
    "carries books or goods from queer authors and makers": 10,
    "has all-gender restrooms": 5,
    "staff wear pronoun pins": 5,
    "offers a sliding-scale price for some services": 5,
    "runs a free community bulletin board": 5,
    "posts 'everyone is welcome here' signage at the door": 2,
    "owner spoke on a small-business panel about inclusive hiring": 2,
}
RED_FLAG = re.compile(r"^(news|reviews) \(\d{4}\)")
CLOSED = re.compile(r"permanently closed", re.I)
LIKELY, MAYBE = 40, 15

STATUSES = [  # order shown on the dashboard
    ("likely", "Likely to support"),
    ("maybe", "Maybe: needs more evidence"),
    ("none", "Not enough evidence"),
    ("partner", "Already a partner"),
    ("person", "A person looks first"),
    ("blocked", "Declined or opted out"),
    ("closed", "Closed"),
    ("duplicate", "Duplicate, merged"),
]
LABEL = dict(STATUSES)


def recency(published):
    months = (AS_OF - published).days / 30.44
    return 1.0 if months <= 12 else 0.5 if months <= 24 else 0.0


# ------------------------------------------------------------------ events
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def next_date(month, day=1):
    d = dt.date(AS_OF.year, month, day)
    return d if d >= AS_OF else dt.date(AS_OF.year + 1, month, day)


def note_event(n):
    """Turn one prospect note into an event with its effect on the business."""
    text, kind = n["text"], n["kind"]
    if kind == "opt_out":
        return "opt_out", "Stop all contact. Recorded even though do_not_contact.csv predates it."
    if kind == "request_for_terms":
        return "request_for_terms", "Route to the Executive Director with the original note. No volunteer reply."
    if re.search(r"patient", text, re.I):
        return "asks_about_data_privacy", ("Route to a person. GREATER never passes patient or member details to a "
                                           "partner or to QWELL through a reward; a person explains and decides.")
    if re.search(r"who redeems|foot traffic", text, re.I):
        return "asks_for_protected_data", ("Route to a person. Partners see totals only; QWELL never shares "
                                           "who redeems or other partners' numbers.")
    if re.search(r"\btable\b", text, re.I):
        return "asks_for_perk", "Route to the CRO: an event table is a sponsor perk."
    m = re.search(r"back on (\w+) (\d{1,2})", text, re.I)
    if kind == "auto_reply" and m and m.group(1).lower() in MONTHS:
        until = next_date(MONTHS[m.group(1).lower()], int(m.group(2)))
        return "snooze", f"Out of office. Not an opt-out. Wait until {until}."
    m = re.search(r"check back in (\w+)", text, re.I)
    if m and m.group(1).lower() in MONTHS:
        until = next_date(MONTHS[m.group(1).lower()])
        return "snooze", f"Not now. Not an opt-out. Check back on {until}."
    if kind == "field_note":
        return "field_note", "A volunteer's idea, not a request from the business. Check the do-not-contact list first."
    if kind in ("reply", "introduction") and n["direction"] == "in":
        return "interest", "Interested. Reply within 3 days, with a person's approval."
    if kind == "introduction":
        return "introduction", "Met in person. Wait for them to write, then reply."
    return kind, "Logged."


EFFECT_RANK = {"opt_out": 6, "request_for_terms": 5, "asks_for_protected_data": 5, "asks_about_data_privacy": 5,
               "asks_for_perk": 4,
               "snooze": 3, "interest": 2}


# ------------------------------------------------------------------ build

def read(rel):
    with open(ROOT / rel, newline="") as f:
        return list(csv.DictReader(f))


def compute():
    """Apply the clause and events to every business. Returns the data the files and the dashboard server use."""
    businesses = read("data/shared/businesses.csv")
    for b in read("data/fundraising/track2/prospects_extra.csv"):
        b.setdefault("public_signals", "")
        b.setdefault("neighborhood", b.get("city", ""))
        businesses.append(b)
    dnc = {r["entity_id"]: r["reason"] for r in read("data/fundraising/do_not_contact.csv") if r["entity_type"] == "business"}
    sources = read("data/fundraising/track2/public-sources/index.csv")
    notes = [json.loads(l) for l in open(ROOT / "data/fundraising/track2/prospect_notes.jsonl") if l.strip()]

    # Duplicates: the same website means the same business. The first row keeps the evidence.
    primary, by_site = {}, {}
    for b in businesses:
        site = b["website"].lower().rstrip("/")
        primary[b["business_id"]] = by_site.setdefault(site, b["business_id"])

    events = {b["business_id"]: [] for b in businesses}
    ignored_political = 0
    for s in sources:
        if s["signal"] == "political_only":
            ignored_political += 1  # never stored, scored or shown
            continue
        pub = dt.date.fromisoformat(s["published"])
        pts = round(SIGNAL_BASE[s["signal"]] * CONFIDENCE[s["confidence"]] * recency(pub))
        age = "" if recency(pub) == 1 else " Older than 12 months: half points." if recency(pub) else " Older than 2 years: no points."
        events[primary[s["business_id"]]].append({
            "date": s["published"], "event": "evidence_published", "source": s["source_id"],
            "detail": f"{s['title']} ({s['source_type']}, {s['signal'].replace('_', ' ')}, {s['confidence']} confidence)",
            "points": pts, "effect": f"+{pts} points.{age}",
        })
    for n in notes:
        ev, effect = note_event(n)
        events[primary[n["business_id"]]].append({
            "date": n["at"][:10], "event": ev, "source": n["note_id"],
            "detail": f"{n['kind'].replace('_', ' ')} from {n['from_role']}: {n['text']}", "points": 0, "effect": effect,
        })
    for bid, reason in dnc.items():
        events[primary[bid]].append({"date": "", "event": "do_not_contact_listed", "source": "do_not_contact.csv",
                                     "detail": reason, "points": 0, "effect": "Stop all contact."})

    rows = []
    for b in businesses:
        bid = b["business_id"]
        signals = [s for s in b.get("public_signals", "").split(";") if s]
        evs = sorted(events[bid], key=lambda e: e["date"] or "0000")
        listing = [(s, LISTING_POINTS[s]) for s in signals if s in LISTING_POINTS]
        score = min(100, sum(e["points"] for e in evs) + sum(p for _, p in listing))
        flags = [s for s in signals if RED_FLAG.match(s)]
        kinds = {e["event"] for e in evs}
        latest = max((e for e in evs if e["event"] in EFFECT_RANK), key=lambda e: (EFFECT_RANK[e["event"]], e["date"]), default=None)

        # The clause: the first rule that matches decides the status.
        if primary[bid] != bid:
            status, reason, step = "duplicate", f"Same website as {primary[bid]}.", f"Merged into {primary[bid]}; its evidence counts there."
        elif bid in dnc or "opt_out" in kinds or b["partner_status"] == "declined":
            status = "blocked"
            reason = ("On do_not_contact.csv." if bid in dnc else "Asked QWELL to stop contacting them."
                      if "opt_out" in kinds else "Declined earlier.")
            step = "Don't contact. Nobody gets an ask they already turned down."
        elif any(CLOSED.search(s) for s in signals):
            status, reason, step = "closed", "Listing says permanently closed.", "Remove from the prospect list."
        elif flags:
            status, reason = "person", "Public record: " + "; ".join(flags) + "."
            step = "A person reads the record and decides. The agent doesn't score or contact this business."
        elif b["partner_status"] == "partner":
            status, reason, step = "partner", "Already offers rewards in GREATER.", "Thank and steward. Don't prospect."
        else:
            status = "likely" if score >= LIKELY else "maybe" if score >= MAYBE else "none"
            reason = f"Score {score}: " + (", ".join(f"{e['source']} +{e['points']}" for e in evs if e["points"])
                                           + ("; " if any(e["points"] for e in evs) and listing else "")
                                           + ", ".join(f"{s} +{p}" for s, p in listing) or "no support evidence on file") + "."
            step = {"likely": "Draft a first note for the CRO to approve.",
                    "maybe": "Find one more recent source before anyone reaches out.",
                    "none": "No outreach yet."}[status]
            if "new owner as of 2026" in signals:
                step += " New owner in 2026: check the evidence still applies."
        if latest and status not in ("blocked", "duplicate", "closed"):
            step = latest["effect"]

        until = re.search(r"\d{4}-\d{2}-\d{2}", latest["effect"]) if latest and latest["event"] == "snooze" else None
        inbound = [n for n in notes if primary[n["business_id"]] == bid and n["direction"] == "in"]
        rows.append({
            "business_id": bid, "name": b["name"], "kind": b["kind"], "neighborhood": b.get("neighborhood") or b.get("city", ""),
            "partner_status": b["partner_status"], "status": status, "status_label": LABEL[status], "score": score,
            "reason": reason, "next_step": step,
            "latest_event": f"{latest['date']} {latest['event']} ({latest['source']})" if latest else "",
            "latest_kind": latest["event"] if latest else "",
            "wait_until": until.group(0) if until else "",
            "last_inbound_note": max(inbound, key=lambda n: n["at"])["note_id"] if inbound else "",
            "email": b["public_email"],
            "evidence_sources": ";".join(e["source"] for e in evs if e["event"] == "evidence_published"),
        })
    events = {bid: sorted(evs, key=lambda e: e["date"] or "0000") for bid, evs in events.items() if evs}
    meta = {"as_of": AS_OF.isoformat(), "statuses": STATUSES, "ignored_political": ignored_political,
            "likely": LIKELY, "maybe": MAYBE, "listing_points": LISTING_POINTS, "signal_base": SIGNAL_BASE,
            "confidence": CONFIDENCE}
    return rows, events, meta


def render_page(data):
    page = (Path(__file__).resolve().parent / "dashboard_template.html").read_text()
    return page.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/"))


def main():
    OUT.mkdir(exist_ok=True)
    rows, events, meta = compute()
    ignored_political = meta["ignored_political"]
    with open(OUT / "business_support.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "business_events.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["business_id", "date", "event", "source", "points", "effect", "detail"])
        for bid, evs in events.items():
            for e in sorted(evs, key=lambda e: e["date"] or "0000"):
                w.writerow([bid, e["date"], e["event"], e["source"], e["points"], e["effect"], e["detail"]])

    (OUT / "support_dashboard.html").write_text(render_page({**meta, "rows": rows, "events": events, "live": False}))

    counts = {k: sum(r["status"] == k for r in rows) for k, _ in STATUSES}
    print(f"{len(rows)} business rows as of {AS_OF}:")
    for k, label in STATUSES:
        print(f"  {counts[k]:4}  {label}")
    print(f"Political records ignored: {ignored_political}")
    for p in ("business_support.csv", "business_events.csv", "support_dashboard.html"):
        print(f"Wrote {(OUT / p).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
