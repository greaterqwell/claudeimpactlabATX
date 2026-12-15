"""The Executive Director's one short update, in Markdown and HTML, plus a portable CSV export."""
import csv
import html
import json

from . import common as c

STAGE_LABEL = {"ready": "Ready for follow-up", "needs_person": "Needs you", "waiting": "Waiting",
               "suppressed": "Suppressed (no outreach)", "watch": "Watching"}


def _q(rec):
    q = rec["quote"]
    return f"{q['note_id']}, {q['at'][:10]}, {q['from_role']}: “{q['text']}”"


def markdown(records, drafts, dups, n_rows, timeline, led, outbox, tk=None):
    L = ["# QWELL update for the Executive Director", "",
         f"Scenario clock for businesses: Monday, December 14, 2026. Everything below is synthetic. Nothing has been sent.", ""]
    ready = [r for r in records if r["stage"] == "ready"]
    person = [r for r in records if r["stage"] == "needs_person"]
    L += ["## Who should hear from QWELL next", ""]
    for r in ready:
        L.append(f"- **{r['business']}** ({r['business_id']}). {r['next_action']}, owner {r['owner']}"
                 + (f", by {c.nice_date(r['due'])}" if r['due'] else "") + f". Draft `{r.get('draft')}` is waiting for approval.")
        L.append(f"  - Why: {_q(r)}")
        for e in r["evidence"]:
            if e[0] != r["quote"]["note_id"]:
                L.append(f"  - Also: {e[0]}, {e[1]}, {e[2]}: “{e[3]}”")
    L += ["", "## Where you need to step in", ""]
    for r in person:
        L.append(f"- **{r['business']}** ({r['business_id']}), owner {r['owner']}. {r['why']}")
        L.append(f"  - Original: {_q(r)}")
    if led.d.get("alex_interest_flagged"):
        L.append("- **Alex Reyes** (D-ALEX), owner CEO. Said on Dec 3 they *might* give more at year end, with no amount. "
                 "Capacity stays 'interest, no stated range'. Alex asked to pause appeals on Dec 8 and said they'd reach out, "
                 "so the next step is a thank-you in a program update, not an ask.")
    if led.d.get("alex_summary"):
        s = led.d["alex_summary"]
        L.append(f"- **Alex's 2026 gift summary** (draft `alex-2026-summary`), owner CFO. {s['gifts_2026']} gifts, "
                 f"${s['total_2026']:.2f} in 2026; the Jan 3 gift belongs to 2027.")
    L += ["", "## Not contacting, and why", ""]
    for r in records:
        if r["stage"] == "suppressed":
            L.append(f"- **{r['business']}** ({r['business_id']}). {r['why']}")
            L.append(f"  - {_q(r)}")
    if led.d.get("appeal_suppressed"):
        L.append("- **Alex Reyes**: the year-end appeal is withheld (fundraising appeals paused Dec 8, AX-14). Program updates continue.")
    waiting = [r for r in records if r["stage"] == "waiting"]
    if waiting:
        L += ["", "## Waiting (not opt-outs)", ""]
        for r in waiting:
            L.append(f"- **{r['business']}**. {r['why']} {r['next_action']}  \n  {_q(r)}")
    if tk and tk[0]:
        notes, alerts, skipped, sent = tk
        ok = sum(1 for x in sent if x[1] < 400)
        L += ["", "## Giving Tuesday thank-yous (routine, pre-approved)", "",
              f"{len(notes) + len(skipped)} Giving Tuesday donors. {ok} got a note saying what their gift made possible, "
              f"recorded in the outbox from a template the CRO approved ahead of time. {len(skipped)} get the platform receipt only.", ""]
        segs = {}
        for n in notes:
            segs.setdefault(n["segment"], []).append(n)
        for sname, ns in segs.items():
            L.append(f"- **{sname}** ({len(ns)}): uses {ns[0]['update_id']}. Example to {ns[0]['donor_id']}, drafted with {ns[0]['drafted_with']}:")
        if notes:
            L += ["", "```\n" + notes[0]["body"] + "\n```", ""]
        if alerts:
            L += ["**Team alerts from this batch**", ""]
            for a in alerts:
                L.append(f"- Owner {a['owner']}: {a['text']}")
        if skipped:
            L += ["", "**Receipt only**", ""]
            for did, why in skipped:
                L.append(f"- {did}: {why}")
    if timeline:
        L += ["", "## Alex's weeks, as the Revenue agent saw them", ""]
        for s in timeline:
            L.append(f"**{s['at'][:10]} · {s['label']}** (appeals: {s['prefs']['fundraising_appeals']}, "
                     f"program updates: {s['prefs']['program_updates']}; capacity: {', '.join(s['capacity'])})")
            for a in s["actions"] or ["Nothing to do."]:
                L.append(f"- {a}")
            L.append("")
    L += ["## Gifts recorded once", "",
          f"{n_rows} export rows checked across ActBlue for Charities and BetterUnite; {len(dups)} were repeats of a gift already listed:", ""]
    for d in dups:
        L.append(f"- {d['platform']} {d['platform_id']} (line {d['file_line']}): {d['why']}")
    L += ["", f"`python tools/score_dedupe.py out/duplicates.csv` checks this against the answer key.", "",
          "## Outbox (recorded, never delivered)", ""]
    for it in outbox.get("items", []):
        L.append(f"- {it['id']} {it['at'][:10]} to {it['to']} ({it['purpose']}): {it['subject']} — {it['status']}")
    for it in outbox.get("suppressed", []):
        L.append(f"- refused {it.get('id')}: {it.get('reason')} — {it.get('detail', '')}")
    L += ["", "## Drafts waiting for approval", ""]
    for d in drafts:
        state = "approved" if d["id"] in led.d["approved"] else f"waiting for the {d['approver']}"
        L.append(f"### `{d['id']}` to {d['to']} ({state})\n\nSubject: {d['subject']}  \nDrafted with: {d['drafted_with']}\n")
        L.append("```\n" + d["body"] + "\n```")
        L.append(f"Edit `out/drafts/{d['id']}.md`, then `python -m agents approve {d['id']}`.\n")
    L += ["", c.cost_line()]
    return "\n".join(L)


CSS = """body{font:16px/1.5 system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1d1d1f;background:#fbfaf7}
h1{font-size:1.6rem}h2{margin-top:2rem;border-bottom:2px solid #e85d3f;padding-bottom:.2rem;font-size:1.2rem}
pre{white-space:pre-wrap;background:#fff;border:1px solid #ddd;border-radius:8px;padding:1rem}code{background:#f0ede6;padding:0 .2rem;border-radius:4px}
li{margin:.25rem 0}"""


def to_html(md):
    out, in_pre, in_ul = [], False, 0
    def inline(s):
        s = html.escape(s)
        import re
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
        s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
        return s
    for line in md.split("\n"):
        if line.startswith("```"):
            out.append("</pre>" if in_pre else "<pre>"); in_pre = not in_pre; continue
        if in_pre:
            out.append(html.escape(line)); continue
        ind = 1 if line.startswith("  - ") else (0 if line.startswith("- ") else -1)
        while in_ul > ind + 1:
            out.append("</ul>"); in_ul -= 1
        if ind >= 0:
            if in_ul < ind + 1:
                out.append("<ul>"); in_ul += 1
            out.append("<li>" + inline(line.strip()[2:]) + "</li>"); continue
        if line.startswith("### "):
            out.append("<h3>" + inline(line[4:]) + "</h3>")
        elif line.startswith("## "):
            out.append("<h2>" + inline(line[3:]) + "</h2>")
        elif line.startswith("# "):
            out.append("<h1>" + inline(line[2:]) + "</h1>")
        elif line.strip():
            out.append("<p>" + inline(line) + "</p>")
    out.append("</ul>" * in_ul)
    return ("<!DOCTYPE html><html lang=en><meta charset=utf-8><title>QWELL director update</title><style>" + CSS + "</style><body>"
            + "\n".join(out) + "</body></html>")


def write(records, drafts, dups, n_rows, timeline, led, outbox, tk=None):
    md = markdown(records, drafts, dups, n_rows, timeline, led, outbox, tk)
    (c.OUT / "director_update.md").write_text(md)
    (c.OUT / "director_update.html").write_text(to_html(md))
    (c.STATE / "records.json").write_text(json.dumps(records, indent=1, default=str))


def export(records, led):
    if records is None:
        records = json.loads((c.STATE / "records.json").read_text())
    path = c.OUT / "records.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "name", "kind", "stage", "source", "contact_permission", "next_action", "owner", "due", "evidence"])
        for r in records:
            perm = "opted out" if r["stage"] == "suppressed" else "direct replies only (no list consent on file)"
            w.writerow([r["business_id"], r["business"], "business", r["stage"], r.get("source_id") or r["latest_note"],
                        perm, r["next_action"], r["owner"], r["due"] or "", " | ".join(e[0] for e in r["evidence"])])
        if led.d["gifts"]:
            summ = led.d.get("alex_summary", {})
            w.writerow(["D-ALEX", "Alex Reyes", "donor", "monthly donor; appeals paused",
                        "ActBlue for Charities export; story AX-12, AX-14", "fundraising_appeals paused; program_updates opted in",
                        "Thank in program updates; wait for Alex to raise a larger gift", "CEO", "",
                        f"gifts: {', '.join(g['ref'] + ' ' + g['date'] for g in led.d['gifts'].values())}; 2026 total ${summ.get('total_2026', 0):.2f}"])
    return path


def text_summary(records, drafts, dups, timeline, led):
    L = ["", "COMMUNITY MANAGER AGENT (business partners)"]
    for r in records:
        L.append(f"  [{STAGE_LABEL[r['stage']]}] {r['business']}: {r['next_action']}  <- {r['quote']['note_id']}: \"{r['quote']['text'][:90]}\"")
    L.append("\nREVENUE AGENT (donors)")
    L.append(f"  De-duplication: {len(dups)} repeated rows flagged ({', '.join(d['platform_id'] for d in dups)}).")
    for s in timeline:
        for a in s["actions"]:
            L.append(f"  {s['at'][:10]}  {a}")
    L.append(f"\nDrafts waiting for a person: {', '.join(d['id'] for d in drafts)}")
    return "\n".join(L)
