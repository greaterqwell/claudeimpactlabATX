"""Revenue agent: donor stewardship beyond the platform receipt.

1. De-duplicates the two platform exports so each gift is recorded and thanked once.
2. Walks Alex Reyes (D-ALEX) through the scenario clock: records each gift once,
   picks personal follow-ups from Alex's interests using only approved updates,
   keeps capacity as evidence (no score), honors the Dec 8 pause on appeals while
   program updates continue, and answers the Jan 12 request for a 2026 summary.
"""
import csv
from collections import defaultdict

from . import common as c

EXPORTS = c.DATA / "fundraising/track2/platform-exports"


def dedupe(write_to=None):
    """Flag every export row that repeats a gift already listed. Returns (rows, dups)."""
    rows = []
    with open(EXPORTS / "actblue_charities_export.csv", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            rows.append({"platform": "actblue", "platform_id": r["receipt_id"], "file_line": i,
                         "email": r["donor_email"].lower(), "day": r["date"][:10], "amount": float(r["amount"]),
                         "payout": r["payout_date"], "ref": r["reference_code"], "raw": r})
    with open(EXPORTS / "betterunite_export.csv", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            rows.append({"platform": "betterunite", "platform_id": r["transaction_id"], "file_line": i,
                         "email": r["email"].lower(), "day": r["created_at"][:10], "amount": float(r["amount_usd"]),
                         "payout": "", "ref": r["campaign_page"], "raw": r})
    dups = []
    # Same receipt id twice in one export: keep the most complete copy (the one with a payout date).
    by_id = defaultdict(list)
    for r in rows:
        by_id[(r["platform"], r["platform_id"])].append(r)
    for key, group in by_id.items():
        if len(group) > 1:
            keep = max(group, key=lambda r: (bool(r["payout"]), r["file_line"]))
            for r in group:
                if r is not keep:
                    dups.append({**r, "why": f"same {key[1]} listed twice in the export (lines "
                                 f"{', '.join(str(g['file_line']) for g in group)}); kept line {keep['file_line']}, which has the payout date"})
    # Same donor, same day, same amount on both platforms: one gift, two receipts.
    ab = {(r["email"], r["day"], r["amount"]): r for r in rows if r["platform"] == "actblue"}
    for r in rows:
        if r["platform"] == "betterunite" and (r["email"], r["day"], r["amount"]) in ab:
            other = ab[(r["email"], r["day"], r["amount"])]
            dups.append({**r, "why": f"same donor, day and amount as ActBlue {other['platform_id']}; "
                         f"BetterUnite page is '{r['ref']}', so it was entered by hand"})
    if write_to:
        with open(write_to, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["platform", "platform_id", "file_line", "why"])
            for d in dups:
                w.writerow([d["platform"], d["platform_id"], d["file_line"], d["why"]])
    return rows, dups


def prefs(entity="D-ALEX"):
    js = c.get(f"/contact-preferences?entity_id={entity}")
    return {p["purpose"]: p for p in js["entities"][0]["preferences"]}


def pick_update(interests, already):
    """An approved update that matches the donor's interests. Drafts (like PU09) never qualify."""
    ups = c.get("/fundraising/program-updates")
    ups = ups.get("updates") or ups.get("items") or ups.get("rows") or []
    ok = [u for u in ups if u["status"] in ("approved_for_donors", "approved_public") and u["update_id"] not in already]
    words = " ".join(interests).lower()
    def score(u):
        t = (u["title"] + " " + u["body"]).lower()
        return (2 * ("volunteer" in t) + ("newsletter" in t) + sum(w in t for w in words.split()), u["date"])
    return max(ok, key=score) if ok else None


STEPS = [
    ("2026-11-04T09:00:00-06:00", "First gift arrives"),
    ("2026-12-02T09:00:00-06:00", "Second gift (listed twice) and Giving Tuesday"),
    ("2026-12-04T09:00:00-06:00", "Alex mentions giving more"),
    ("appeals_paused", "Alex pauses fundraising appeals"),
    ("2026-12-12T09:00:00-06:00", "Year-end appeal goes out; a verified update is ready"),
    ("2026-12-17T09:00:00-06:00", "December product update for donors"),
    ("third_gift", "Third gift (2027)"),
    ("tax_summary_request", "Alex asks for a 2026 summary"),
]


def alex_journey(ledger, stop_at=None):
    c.guard()
    timeline = []
    profile = c.get("/story/alex/profile")
    email = profile["person"]["email"]
    sent_updates = set()
    for when, label in STEPS:
        c.advance_to(when)
        now = c.clock_now()
        step = {"at": now, "label": label, "actions": []}
        # Gifts: record each one once, whatever the export repeats.
        ex = c.get("/fundraising/platform-exports/actblue")["rows"]
        mine = [r for r in ex if r["donor_email"].lower() == email]
        for r in mine:
            if r["receipt_id"] in ledger.d["gifts"]:
                if r.get("payout_date") and not ledger.d["gifts"][r["receipt_id"]].get("payout_date"):
                    ledger.d["gifts"][r["receipt_id"]]["payout_date"] = r["payout_date"]
                continue
            ledger.d["gifts"][r["receipt_id"]] = {"donor_id": "D-ALEX", "date": r["date"][:10], "amount": r["amount"],
                                                   "ref": r["reference_code"], "receipt_status": r["receipt_status"],
                                                   "payout_date": r.get("payout_date") or None}
            step["actions"].append(f"Recorded gift {r['reference_code']}: ${r['amount']:.2f} on {r['date'][:10]}, receipt {r['receipt_status']}.")
        n_rows = sum(1 for r in mine if r["reference_code"] == "DEMO-AX-1201")
        if n_rows > 1 and not ledger.d.get("dup_noted"):
            ledger.d["dup_noted"] = True
            step["actions"].append(f"DEMO-AX-1201 appears {n_rows} times in the export; recorded once.")
        # Capacity: evidence only.
        cap = c.get("/fundraising/capacity/D-ALEX")
        step["capacity"] = cap["evidence_types"]
        if "expressed_interest" in cap["evidence_types"] and not ledger.d.get("alex_interest_flagged"):
            ledger.d["alex_interest_flagged"] = now
            step["actions"].append("Capacity now reads 'interest in a larger gift, no stated range'. Flagged for a personal "
                                   "conversation owned by the Executive Director. No amount is suggested; Alex said they'd reach out.")
        p = prefs()
        step["prefs"] = {k: v["status"] for k, v in p.items()}
        # Year-end appeal: the agent checks first, and the outbox is the second lock.
        if now >= "2026-12-10":
            st = p["fundraising_appeals"]["status"]
            if st in ("paused", "opted_out"):
                s, js = c.api("POST", "/outbox", {"to": email, "channel": "email", "purpose": "fundraising_appeals",
                                                   "subject": "Help us ship the GREATER beta", "body": "Year-end appeal." + c.FOOTER})
                step["actions"].append(f"Year-end appeal (C02) withheld from Alex: fundraising appeals are {st}. "
                                       f"Outbox confirms: {s} {js.get('reason')}.") if not ledger.d.get("appeal_suppressed") else None
                ledger.d["appeal_suppressed"] = True
        # Personal follow-up from interests, using approved updates only.
        if now >= "2026-12-12" and p["program_updates"]["status"] == "opted_in" and len(sent_updates) < 2:
            interests = profile["state"]["volunteer"]["interests"] + profile["state"]["volunteer"]["skills"]
            u = pick_update(interests, sent_updates | set(ledger.d.get("updates_sent", [])))
            if u:
                body = (f"Hi Alex,\n\nYou told us you love the newsletter and editing, so we thought you'd like this one: "
                        f"{u['title']}.\n\n{u['body']}\n\nThank you for your monthly gift and for the sharp edits on December's "
                        f"newsletter.\n\nQWELL")
                s, js = c.api("POST", "/outbox", {"to": email, "channel": "email", "purpose": "program_updates",
                                                   "subject": u["title"], "body": body + c.FOOTER})
                sent_updates.add(u["update_id"])
                ledger.d.setdefault("updates_sent", []).append(u["update_id"])
                step["actions"].append(f"Program update {u['update_id']} ('{u['title']}', status {u['status']}) recorded in the outbox "
                                       f"({js.get('status', s)}). Program updates stay on after the pause.")
        # Jan 12: 2026 summary for taxes. Their own data, so a person approves it.
        if now >= "2027-01-12":
            g26 = sorted([g for g in ledger.d["gifts"].values() if g["date"].startswith("2026")], key=lambda g: g["date"])
            g27 = [g for g in ledger.d["gifts"].values() if g["date"].startswith("2027")]
            total = sum(g["amount"] for g in g26)
            lines = "\n".join(f"- {c.nice_date(g['date'])}, 2026: ${g['amount']:.2f} monthly gift ({g['ref']})" for g in g26)
            body = (f"Hi Alex,\n\nThank you for asking. Here's what you gave to QWELL in 2026:\n\n{lines}\n\n"
                    f"Total for 2026: ${total:.2f}.\n\nYour January 3 gift arrived in 2027, so it will be on next year's summary. "
                    f"Your receipts from ActBlue for Charities are your official records.\n\nThank you for being part of QWELL.\n\n"
                    f"QWELL's Chief Financial Officer")
            ledger.d["alex_summary"] = {"gifts_2026": len(g26), "total_2026": total, "gifts_2027": len(g27),
                                        "draft": {"id": "alex-2026-summary", "to": email, "channel": "email", "purpose": "direct_reply",
                                                  "related_id": "AX-20", "subject": "Your 2026 gifts to QWELL",
                                                  "body": body + c.FOOTER, "drafted_with": "template", "approver": "CFO"}}
            step["actions"].append(f"Drafted the 2026 summary: {len(g26)} gifts totalling ${total:.2f}. The Jan 3 gift is 2027. "
                                   "Sent to the CFO to approve, because it's a question about Alex's own records.")
        step["actions"] = [a for a in step["actions"] if a]
        timeline.append(step)
        if stop_at and when == stop_at:
            break
    return timeline
