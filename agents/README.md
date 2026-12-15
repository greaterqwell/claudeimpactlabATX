# QWELL Revenue and Community Manager Agents (Track 2)

Two small agents that give QWELL's Executive Director one short update: who should hear from QWELL next, what QWELL can say, and where a person needs to step in. Nothing is ever sent. Drafts go to the mock API's outbox, which records them and delivers nothing, and a person approves every message.

- **Community Manager agent** (`agents/community.py`): reads every prospect note, groups it by business and sorts each one into *ready for follow-up*, *needs you*, *waiting* or *suppressed*, quoting the exact words behind each call. It records opt-outs the shared lists don't have yet (Cedar Studio), honors `do_not_contact.csv` (Nopal & Bloom), and routes terms, data and identity questions to the right person with the original attached (Blue Lantern's $500 is below every sponsor tier).
- **Revenue agent** (`agents/revenue.py`): de-duplicates the ActBlue for Charities and BetterUnite exports, then walks Alex Reyes (`D-ALEX`) through the scenario clock: each gift recorded once, capacity kept as evidence with no score, the year-end appeal withheld after the Dec 8 pause while program updates continue, only approved updates used (never `PU09`), and the Jan 12 request answered with two 2026 gifts totalling $50.

- **Thank-you agent** (`agents/thanks.py`): for every Giving Tuesday 2026 gift, writes a note saying what the gift made possible, using an approved program update that fits the donor's relationship with QWELL (monthly, first gift, returning, also volunteers). It skips anyone on do-not-contact or not opted in to program updates (receipt only), and raises an alert for the team when a donor's reply needs a person. A template the CRO approved ahead of time lets this routine batch run on its own; every note still goes through the outbox.

## The director's web page

```bash
python mock-api/server.py          # terminal 1
python -m agents.web               # terminal 2, then open http://127.0.0.1:8800
```

Buttons: **Run the agents**, **Minimum demo only**, edit any draft and **Approve into the outbox**, **Pause every agent**, and **Export records (CSV)**.

## Run it from the command line (Python 3.9+, nothing to install)

```bash
python mock-api/server.py          # terminal 1, leave it running
python -m agents minimum           # terminal 2: the three businesses only (Juniper, Blue Lantern, Cedar Studio)
python -m agents demo              # clean start: all prospect notes, de-duplication and Alex's weeks
open out/director_update.html      # the Executive Director's update (also out/director_update.md)
python tools/score_dedupe.py out/duplicates.csv   # PASS
```

A person approves a draft after editing it:

```bash
$EDITOR out/drafts/juniper-reply.md
python -m agents approve juniper-reply   # into the outbox as recorded_not_sent; a second approve is refused
```

- **Pause everything:** `python -m agents pause` creates `state/PAUSED`; no agent drafts, records or approves anything. Drafts stay in `out/drafts/`. `python -m agents resume` continues, and approved drafts are remembered in `state/ledger.json`, so nothing is recorded twice.
- **Portable export:** `python -m agents export` writes `out/records.csv` (record, stage, source, contact permission, next action, owner, due date, evidence).
- **Claude (optional):** with `ANTHROPIC_API_KEY` set, the Juniper reply is polished by `claude-haiku-5-5` (change with `QWELL_MODEL`). Only the business name, city, the note text and the due date are sent. If Claude adds any number that isn't in those facts, the template is kept. Without a key, or with `QWELL_NO_AI=1`, every draft comes from a template and the run costs $0. Each run prints tokens and cost.

## What's simulated

Sending (the outbox), time (the mock's scenario clock) and every record (the pack's synthetic data). No live QWELL system, website or account is touched, and no `answer-keys/` file is read; the scorer does that.
