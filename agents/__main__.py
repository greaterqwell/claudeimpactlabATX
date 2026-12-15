"""QWELL Revenue and Community Manager agents.

    python -m agents demo        # clean start: minimum demo, then Alex's weeks; writes out/
    python -m agents minimum     # the three businesses only
    python -m agents approve juniper-reply   # a person approves an edited draft into the outbox
    python -m agents pause | resume          # one switch stops every agent action
    python -m agents export      # portable CSV of every record
"""
import csv
import json
import sys

from . import common as c
from . import community, revenue, report, thanks


def save_drafts(drafts):
    d = c.OUT / "drafts"
    d.mkdir(parents=True, exist_ok=True)
    for x in drafts:
        meta = {k: v for k, v in x.items() if k != "body"}
        (d / f"{x['id']}.md").write_text(
            "<!-- Edit the text below the line, then run: python -m agents approve " + x["id"] + " -->\n"
            + "<!-- " + json.dumps(meta) + " -->\n---\n" + x["body"] + "\n")


def approve(draft_id):
    c.guard()
    led = c.Ledger()
    if draft_id in led.d["approved"]:
        print(f"{draft_id} was already approved at {led.d['approved'][draft_id]['at']}. Not recording it twice.")
        return
    p = c.OUT / "drafts" / f"{draft_id}.md"
    text = p.read_text()
    meta = json.loads(text.split("<!-- ", 2)[2].split(" -->", 1)[0])
    body = text.split("\n---\n", 1)[1].strip()
    if "reply \"stop\"" not in body.lower() and "reply stop" not in body.lower():
        body += c.FOOTER
    if led.suppressed(meta.get("business_id", "")):
        print("Refused: that contact has opted out."); return
    s, js = c.api("POST", "/outbox", {"to": meta["to"], "channel": meta["channel"], "purpose": meta["purpose"],
                                       "related_id": meta.get("related_id"), "subject": meta["subject"], "body": body})
    if s >= 400:
        print(f"Outbox refused it ({s}): {js}"); return
    led.d["approved"][draft_id] = {"at": js.get("at"), "outbox_id": js.get("id"), "approver": meta.get("approver")}
    led.log(js.get("at"), f"{meta.get('approver')} approved {draft_id}; outbox {js.get('id')} {js.get('status')}")
    led.save()
    print(f"Approved. Outbox {js.get('id')}: {js.get('status')} (recorded, nothing is delivered).")
    if js.get("warnings"):
        print("Warnings:", js["warnings"])


def demo(minimum=False):
    c.guard()
    c.reset_world()
    c.STATE.mkdir(parents=True, exist_ok=True)
    (c.STATE / "ledger.json").unlink(missing_ok=True)
    led = c.Ledger()
    c.OUT.mkdir(parents=True, exist_ok=True)
    # The business notes are dated up to Dec 14, the event day.
    c.advance_to("event_day")
    records, drafts = community.run(led, minimum=minimum)
    # Alex's weeks run on a fresh clock.
    rows, dups = revenue.dedupe(c.OUT / "duplicates.csv")
    timeline, tnotes, talerts, tskipped, tsent = [], [], [], [], []
    if not minimum:
        # Giving Tuesday thank-yous, two days after the gifts.
        c.api("POST", "/clock/reset", {})
        c.advance_to("2026-12-03T09:00:00-06:00")
        tnotes, talerts, tskipped = thanks.run(led)
        tsent = thanks.send_routine(led, tnotes)
        c.api("POST", "/clock/reset", {})
        timeline = revenue.alex_journey(led)
        if led.d.get("alex_summary"):
            drafts.append(led.d["alex_summary"]["draft"])
    for d in drafts:
        for r in records:
            if r.get("draft") == d["id"]:
                d["business_id"] = r["business_id"]
    save_drafts(drafts)
    led.save()
    outbox = c.get("/outbox")
    report.write(records, drafts, dups, len(rows), timeline, led, outbox, (tnotes, talerts, tskipped, tsent))
    report.export(records, led)
    print(report.text_summary(records, drafts, dups, timeline, led))
    if tnotes:
        print(f"\nTHANK-YOUS: {len(tnotes)} Giving Tuesday notes recorded in the outbox from the pre-approved template, "
              f"{len(tskipped)} donors get the receipt only, {len(talerts)} alerts for the team.")
    print("\n" + c.cost_line())
    print(f"\nDirector's update: {c.OUT / 'director_update.html'}  (also .md)")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "demo"
    if cmd == "demo":
        demo()
    elif cmd == "minimum":
        demo(minimum=True)
    elif cmd == "approve":
        approve(argv[2])
    elif cmd == "pause":
        c.STATE.mkdir(parents=True, exist_ok=True); c.PAUSE_FILE.write_text("paused\n")
        print("Paused. No agent will draft, record or approve anything until `python -m agents resume`.")
    elif cmd == "resume":
        c.PAUSE_FILE.unlink(missing_ok=True); print("Resumed. Approved drafts are remembered and won't be recorded twice.")
    elif cmd == "export":
        print(report.export(None, c.Ledger()))
    else:
        print(__doc__)


main(sys.argv)
