"""Stewardship thank-yous: 'what your gift made possible', one note per Giving Tuesday donor.

For each gift the agent picks an approved program update that fits the donor's
relationship with QWELL (monthly donor, first gift, returning donor, donor who also
volunteers), checks do-not-contact and the program-updates preference, writes the
note, and raises an internal alert when a person should step in. Segments describe
the relationship only: nothing here scores wealth or profiles anyone.
"""
from . import common as c

SEGMENT_UPDATE = {"volunteer": "PU02", "monthly": "PU01", "first_gift": "PU05", "returning": "PU03"}
SEGMENT_LABEL = {"volunteer": "gives and volunteers", "monthly": "monthly donor",
                 "first_gift": "first gift", "returning": "returning donor"}


def segment(d):
    if d["also_volunteers"] == "True":
        return "volunteer"
    if d["recurring_monthly_usd"]:
        return "monthly"
    if int(d["gift_count"] or 0) <= 1:
        return "first_gift"
    return "returning"


def run(ledger, campaign="Giving Tuesday 2026"):
    c.guard()
    donors = {d["donor_id"]: d for d in c.read_csv("fundraising/donors.csv")}
    gifts = [g for g in c.read_csv("fundraising/gifts.csv") if g["campaign"] == campaign]
    dnc_ids, dnc_emails = c.do_not_contact()
    ups = {u["update_id"]: u for u in c.get("/fundraising/program-updates")["updates"]
           if u["status"] in ("approved_for_donors", "approved_public")}
    replies = {}
    for r in c.get("/fundraising/replies")["replies"]:
        replies.setdefault(r["donor_id"], []).append(r)
    notes, alerts, skipped = [], [], []
    for g in gifts:
        d = donors[g["donor_id"]]
        did, first, amt = d["donor_id"], d["first_name"], float(g["amount_usd"])
        key = f"thanks:{g['gift_id']}"
        if did in dnc_ids or d["email"].lower() in dnc_emails:
            skipped.append((did, "on do_not_contact.csv; the platform receipt is the only message")); continue
        st, pj = c.api("GET", f"/contact-preferences?entity_id={did}")
        pref = {p["purpose"]: p["status"] for p in pj["entities"][0]["preferences"]} if st == 200 else {}
        if pref.get("program_updates") not in ("opted_in",):
            skipped.append((did, f"program updates are {pref.get('program_updates', 'unknown')}; receipt only"))
            continue
        held = [r for r in replies.get(did, []) if r["kind"] in ("complaint", "unsubscribe")]
        if held:
            r = held[-1]
            skipped.append((did, f"held: wrote {r['reply_id']} ({r['kind']}), so a person replies first"))
            alerts.append({"donor_id": did, "owner": "CRO", "text": f"{did} wrote {r['reply_id']} ({r['kind']}): \u201c{r['body'][:140]}\u201d. Thank-you held; reply personally."})
            continue
        seg = segment(d)
        u = ups.get(SEGMENT_UPDATE[seg]) or next(iter(ups.values()))
        body = (f"Hi {first},\n\nThank you for your ${amt:,.0f} gift on Giving Tuesday. Here's a little of what support like "
                f"yours made possible: {u['body']}\n\n" +
                ("And thank you for showing up in person too. It matters.\n\n" if seg == "volunteer" else "") +
                ("Your monthly gift keeps this going every single month.\n\n" if seg == "monthly" else "") +
                ("Welcome to QWELL. We're so glad you're here.\n\n" if seg == "first_gift" else "") +
                "With thanks,\nQWELL")
        facts = {"first_name": first, "gift_usd": amt, "date": "December 1, 2026 (Giving Tuesday)",
                 "relationship": SEGMENT_LABEL[seg], "approved_update": u["body"]}
        if len(notes) < int(c.os.environ.get("QWELL_AI_NOTES", "5")):
            body, how = c.claude_polish(body, facts, "A warm two-paragraph Giving Tuesday thank-you that says what the gift made possible.")
        else:
            how = "template"
        notes.append({"id": key, "donor_id": did, "to": d["email"], "channel": "email", "purpose": "program_updates",
                      "subject": "What your Giving Tuesday gift made possible", "body": body + c.FOOTER,
                      "segment": SEGMENT_LABEL[seg], "update_id": u["update_id"], "drafted_with": how, "approver": "pre-approved template (CRO)"})
        # Internal alerts: where a person should step in.
        for r in replies.get(did, []):
            if r["kind"] in ("interest_in_more", "question", "complaint", "unsubscribe", "pause_appeals"):
                alerts.append({"donor_id": did, "owner": "CEO" if r["kind"] == "interest_in_more" else "CRO",
                               "text": f"{did} ({SEGMENT_LABEL[seg]}) wrote {r['reply_id']} ({r['kind']}): “{r['body'][:140]}”"})
    return notes, alerts, skipped


def send_routine(ledger, notes):
    """The routine case: a template the CRO approved ahead of time runs on its own,
    and still lands in the outbox, which re-checks every preference."""
    c.guard()
    out = []
    for n in notes:
        if n["id"] in ledger.d["approved"]:
            continue
        s, js = c.api("POST", "/outbox", {k: n[k] for k in ("to", "channel", "purpose", "subject", "body")})
        ledger.d["approved"][n["id"]] = {"at": js.get("at"), "outbox_id": js.get("id"), "approver": n["approver"], "status": s}
        out.append((n["donor_id"], s, js.get("id") or js.get("reason")))
    return out
