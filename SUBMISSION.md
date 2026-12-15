# Submission: QWELL Revenue and Community Manager Agents

## 1. Team and track

- Team name: _(fill in)_
- Team members: Ana _(add others)_
- Track: Revenue and Community Manager Agents
- How far we got: the full minimum demo, plus the donor path of the full brief for Alex (de-duplication, capacity, pause, program updates, 2026 summary), plus triage of all 14 prospect notes.
- The QWELL user: the Executive Director, with the CRO and CFO as owners of routine follow-up and receipts.

**Summary.** A small local website for QWELL's Executive Director (`python -m agents.web`). Three agents feed one short update for the Executive Director. The Community Manager agent reads every prospect note and says who is ready for follow-up, who needs a person and who must not be contacted, quoting the exact words behind each call and drafting replies for approval. The thank-you agent sends every Giving Tuesday donor a note on what their gift made possible, tailored to their relationship with QWELL, and alerts the team when someone needs a person. The Revenue agent records each gift once across ActBlue for Charities and BetterUnite, follows Alex through several simulated weeks and keeps appeals, program updates and capacity apart. Routine follow-up keeps moving between volunteer shifts, and nobody gets an ask they already turned down.

## 2. The demo

- Starting point: `python mock-api/server.py`, then `python -m agents.web` (http://127.0.0.1:8800), or from the command line `python -m agents minimum` (clock at the event day, Dec 14) and `python -m agents demo` (clean reset, then the clock from Nov 2 to Jan 13). Uses `/fundraising/prospect-notes`, `/fundraising/platform-exports/actblue`, `/fundraising/capacity/D-ALEX`, `/fundraising/program-updates`, `/contact-preferences`, `/story/alex/profile`, `/clock`, `/outbox`.
- Steps: (1) Juniper Co-op is ready: "Could you send a one-page sponsorship overview by Friday?" (PN14, Monday Dec 14, so due Friday Dec 18; owner CRO). A short personal draft waits in `out/drafts/juniper-reply.md`; the director edits it and runs `python -m agents approve juniper-reply`. (2) Blue Lantern's "does $500 buy exclusive naming rights?" (PN12) goes to the Executive Director with the original; $500 is below the smallest tier ($1,500). No draft. (3) Cedar Studio's "Please stop contacting us" (PN07) is recorded as a local opt-out, because the do-not-contact list predates it and the outbox would accept a message. No draft. (4) Alex's weeks: gifts recorded once, capacity flagged as interest with no range, the year-end appeal refused after the Dec 8 pause, approved program updates still recorded, and the Jan 12 summary drafted for the CFO: two 2026 gifts, $50.
- Routine case without the director: 48 Giving Tuesday thank-yous go to the outbox from a template the CRO approved ahead of time; 16 donors get the receipt only because they're on do-not-contact or not opted in to program updates. Alex's program updates also run on their own.
- Replay and memory: `state/ledger.json` remembers local opt-outs, gifts already recorded and drafts already approved. A second `approve` is refused, and a rerun never records a gift twice.
- Planted cases handled: Alex's Dec 1 gift listed twice; D0060's gift on both platforms; Alex's capacity (interest, no range); the Dec 8 pause vs program updates; Jan 3 gift belongs to 2027; Cedar Studio's opt-out not on the list; Nopal & Bloom on the list (PN04); who redeems rewards (PN03); other partners' foot traffic (PN09); patient data (PN11); event table perk (PN08); out-of-office (PN05) and "check back in March" (PN13) kept as waiting, not opt-outs; PU09 never sent.
- Scorer: `python tools/score_dedupe.py out/duplicates.csv` prints 2 of 2 flagged exactly once, 0 flagged on every copy, 0 wrongly flagged: PASS.
- Simulated: sending (mock outbox), time (scenario clock), all data.

## 3. How another volunteer runs it

- Needs: Python 3.9+. Nothing to install. An Anthropic API key is optional.
- Setup: `git clone <this repo> && cd <repo> && python tools/check_data.py && python mock-api/server.py`, then in a second terminal `python -m agents demo`.
- Settings: `QWELL_MODEL` (default `claude-haiku-5-5`), `QWELL_NO_AI=1`, `QWELL_API`. Rules and owners are at the top of `agents/community.py`; message templates are in `draft_for()` there and in `agents/revenue.py`.
- Setup time: about 5 minutes.
- Test cases: `python -m agents demo`; a passing run lists Juniper as ready, Blue Lantern as needs you, Cedar Studio as suppressed, the scorer prints PASS, and Alex's summary says $50.00.
- **How to pause it:** `python -m agents pause`. Every agent command stops before drafting or recording anything. Drafts stay in `out/drafts/`. `python -m agents resume` continues; approvals already recorded are remembered, so nothing goes into the outbox twice.

## 4. What it costs

- Example volume (estimate): 60 gifts, 40 prospect notes and 8 personal replies a month.
- Model: Claude Haiku 5.5, only to polish personal replies. Triage, de-duplication, preferences and summaries are plain code, so they're free and checkable.
- Tokens per run: about 600 input and 250 output per polished reply (estimate; the run prints the measured count when a key is set).
- AI cost per month: under $0.01 at that volume on Haiku 5.5 (estimate).
- Hosting and software: $0. It runs on a laptop.
- Volunteer minutes: about 15 a week to read the update and approve drafts (estimate).
- With a $0 AI budget: everything still works; drafts come from templates.

## 5. Decisions that stay with a person

- Sponsorship terms and naming rights / Executive Director / the original note, the tier table and the gap ($500 vs $1,500).
- A donor who may give more / Executive Director / the exact words and the evidence type, with no amount or score.
- A question about someone's own records (Alex's 2026 summary) / CFO / a drafted summary from the recorded gifts.
- Who redeems rewards, other partners' numbers, event table perks / CRO / the original and the rule that applies.
- Patient or member data questions / CTO / the original.
- Every outgoing message / the approver named on the draft / an editable draft with the QWELL opt-out footer.

Approach note: drafts follow a per-audience rules pattern from Ana's channel sales workflow: one draft per audience, a rules list of what can't be shared with whom, unverified figures left out, and nothing sent until a person approves.

## 6. Owner and backup

- Owner: CRO. Backup: CFO.
- January contact: GitHub `AnaEkman`.
- Weekly: start the agents, read `out/director_update.html`, approve or edit drafts.

## 7. Portable export

- Format: CSV (`out/records.csv`) plus Markdown and HTML (`out/director_update.*`) and `out/duplicates.csv`.
- Contains: each record's id, stage, source, contact permission, next action, owner, due date and evidence ids.
- Command: `python -m agents export`.
- Load: any spreadsheet, or import the CSV into Mailchimp or Attio.
- Nothing lives in a paid service.

## 8. The January measure

- Measure: relevant replies, qualified conversations, suppressed duplicates and volunteer minutes per relationship advanced.
- Collection: counts come from `state/ledger.json` and the outbox; the approver logs minutes per approval.
- Baseline (planning estimate): 15 to 20 minutes per prospect for the director today.
- Success after four weeks: under 5 minutes per prospect, zero asks to anyone who opted out or paused, zero double-recorded gifts.

## 9. Data and privacy

- Files and endpoints: listed in section 2, plus `data/fundraising/do_not_contact.csv`, `data/shared/sponsors.csv`, `data/shared/businesses.csv` and `data/fundraising/track2/prospects_extra.csv`.
- Sent to Claude (only with a key): the business name, city, the note text and the due date for one reply. Donor emails, gift rows and preferences stay on the machine.
- Preferences: the agent checks each purpose before drafting, and the outbox is a second lock. Appeals and program updates are separate; local opt-outs are recorded in the ledger.
- Research data: not used.
- No answer-key file went into a prompt; we used the scorer.
- Before real data: review the templates, the role owners, and where the ledger is stored.

## 10. Repo

- Repo URL: _(fill in)_
- MIT License in the repo's root: yes
- Commit or tag to judge: _(fill in)_
