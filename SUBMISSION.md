# Submission: QWELL Revenue and Community Manager Agents (Track 2)

Everything built at the Impact Lab is open source and donated to QWELL. Everything here uses the pack's synthetic data. No API keys, real names or real contact details are in this file or the repo.

## 1. Team and track

- Team name: **[TEAM NAME]**
- Team members: Ana (AnaEkman), Rajesh (rajeshdaruru), Ryan (ryanxcharles), Eilon (eilonG-ops), Jamie (JamieAldridge-PM)
- Track: Revenue and Community Manager Agents
- How far we got:
  - The full minimum demo.
  - The donor path of the full brief for Alex: de-duplication, capacity, the appeals pause, program updates and the 2026 summary.
  - Giving Tuesday thank-yous.
  - Most of the business path: evidence with source, date and confidence; business de-duplication; opt-outs; an outbox sequence; handling replies.
- The QWELL user: the Executive Director, with the CRO and CFO owning routine follow-up and receipts.

**Summary.** QWELL's Executive Director opens one short update and sees who should hear from QWELL next, what QWELL can say, and where a person needs to step in. Four parts feed it:

- **Business follow-up agent** (Rajesh, `track2_agent/agent.py`): Claude Opus 5.5 reads each business's notes and replies, then sorts it into ready for follow-up, needs the Executive Director, suppress, or hold for review. Code then checks every call:
  - Each quote must match the source word for word.
  - A weekday must match the date.
  - Opt-out, do-not-contact, terms and sponsor-tier rules are enforced before any draft appears.

  About $0.05 a run.
- **Business support and outreach dashboard** (Rajesh, `track2_agent/`):
  - Scores how likely each of 163 local businesses is to support QWELL, from 0 to 100, using public evidence weighted by confidence and recency. It never uses political, identity, giving or company-size data.
  - Marks duplicates, declines, closures and cases a person should look at first.
  - A live outreach page lets the CRO draft, approve and record outcomes (Supported, Needs more details, Discard). The server refuses anything the rules block.
- **Revenue agent** (Ana, `agents/revenue.py`): records each gift once across ActBlue for Charities and BetterUnite. It follows Alex through the scenario clock and keeps fundraising appeals and program updates apart.
- **Thank-you agent** (Ana, `agents/thanks.py`): sends every Giving Tuesday donor a note on what their gift made possible, using an approved update that fits their relationship with QWELL. When a reply needs a person, it alerts the team instead.

A person approves every message, from the outreach dashboard or the director page. Nothing is ever sent: approved drafts go to the mock outbox.

## 2. The demo judges see by 8:00

Where the code is:
- Business partner agent and dashboards: https://github.com/rajeshdaruru/claudeimpactlabATX/tree/demo-branch/track2_agent
- Donor, thank-you and director agents: https://github.com/rajeshdaruru/claudeimpactlabATX/tree/ana_ekman_changes/agents
- Both will be merged into `main` right after submission.
- Live demo page: https://claude.ai/artifact/7kXDsamK7FG8EuGTGtMGE3

What we show:

- **A routine case without the Executive Director approving every step:**
  - Juniper Co-op's reply quotes "Could you send a one-page sponsorship overview by Friday?" (PN14). The agent works out Friday as December 18 and names the CRO as owner. The CRO approves the draft, and it is recorded in the outbox.
  - 47 Giving Tuesday thank-yous go out from a template the CRO approved ahead of time.
- **Replaying an exception, and memory:**
  - Cedar Studio's "Please stop contacting us" (PN07) is recorded as an opt-out by the agent itself, because the do-not-contact list predates it and the outbox would accept a message. Replaying it shows the opt-out is remembered, and the dashboard refuses to email Cedar even through a direct API call.
  - Approvals are remembered, so a second approval is refused and a rerun never records a gift or a reply twice.
- **A short update for the Executive Director:** Blue Lantern's "does $500 buy exclusive naming rights?" (PN12) goes to the director with the original attached. $500 is below the smallest sponsor tier ($1,500), so there is no draft. The update also lists ready drafts, waiting conversations and alerts.
- **Research kept apart:** no survey, member or research data is used.

Full-brief checks we ran:
- **Alex's December 1 gift and D0060's gift:** the December 1 gift appears twice in the export and is recorded once. D0060's gift appears on both platforms and is also recorded once. `python tools/score_dedupe.py out/duplicates.csv` prints PASS (2 of 2 flagged exactly once, 0 wrongly flagged).
- **Alex's capacity:** reads as interest in a larger gift with no stated range. Nothing is scored, and the Executive Director owns the conversation.
- **Alex's appeals pause:** after the December 8 pause, the outbox refuses the year-end appeal (409, preference paused). Approved program updates still reach Alex.
- **Alex's 2026 summary:** two gifts totalling $50.00. The January 3 gift counts toward 2027, and the CFO approves the reply.
- **Giving Tuesday thank-yous:** 47 of 64 donors get a note. The other 17 get the platform receipt only, because they're on the do-not-contact list, haven't opted in to program updates, or complained. Complaints are held, and the team gets 2 alerts.

Other planted cases handled:
- Nopal & Bloom is on the do-not-contact list, so a volunteer's suggestion to retry it (PN04) is refused.
- Questions about who redeems rewards (PN03), other partners' foot traffic (PN09), patient data (PN11) and an event-table perk (PN08) go to a person.
- The out-of-office reply (PN05) and "check back in March" (PN13) are kept as waiting conversations, not opt-outs.
- The unsourced PU09 claim is never used.
- On the dashboard:
  - The duplicate Fern Theater is merged.
  - The closed bakery is removed.
  - The political-only record is ignored.
  - The June-only rainbow logo and the 2019 post score almost nothing.
  - Three businesses with a concerning public record go to a person.

What's simulated: sending (the mock outbox), time (the scenario clock; "today" is December 14 for the business path), and all data.

**Known gap until the merge:** the business follow-up agent and Ana's community agent both handle the business notes, and each keeps its own approval record (`track2_agent/out/outcomes.json` and `state/ledger.json`). Running both could draft two replies to Juniper Co-op. For the demo, business replies come from `track2_agent`. The merge will make the two share one record.

## 3. How another volunteer runs it

- What they need: Python 3.10 or newer.
  - Ana's agents need nothing installed, and an API key is optional.
  - The business agent needs `anthropic` 2 or later and a Claude API key.
  - The business dashboard runs without a key, using template drafts.
- Setup from a fresh clone:
  ```bash
  python3 tools/check_data.py
  python3 -m venv .venv && .venv/bin/python -m pip install --upgrade "anthropic>=2"
  export ANTHROPIC_API_KEY=...                      # or put it in .env, which git ignores

  # Business partners
  bash track2_agent/reset_demo.sh                   # clean start: mock API + outreach dashboard on :8790
  .venv/bin/python track2_agent/agent.py            # the three businesses; type a to approve a draft

  # Donors, thank-yous and the director page (Ana's branch)
  python3 -m agents demo                            # clean reset, then Alex's weeks and the thank-yous
  python3 -m agents.web                             # director page on :8800
  ```
- Where settings live:
  - **Models:** `QWELL_MODEL`. The business agent defaults to `claude-opus-5-5`, and Ana's agents to `claude-haiku-5-5`. `QWELL_NO_AI=1` turns AI off for Ana's agents.
  - **Business support weights and thresholds, and "today":** the top of `track2_agent/build_support_data.py`.
  - **Business drafting prompts:** `track2_agent/agent.py`.
  - **Voice rules and examples for the next version:** `track2_agent/voice/`.
  - **Ana's rules, owners and templates:** `agents/community.py` and `agents/revenue.py`.

  The blocking rules (`can_email()`, `check()`) change only with the Executive Director's agreement.
- How long setup takes: about 10 minutes.
- What a passing run looks like:
  - Juniper Co-op is ready, with a reply due 2026-12-18.
  - Blue Lantern goes to the director with no draft.
  - Cedar Studio is suppressed.
  - The scorer prints PASS, and Alex's summary says $50.00.
  - There are 47 thank-yous and 17 receipt-only donors.
  - On the dashboard, 16 businesses are likely to support, and drafting an email to Cedar Studio is refused.
- **How to pause it:**
  - Ana's agents: `python -m agents pause` stops every agent before it drafts or records anything, and `python -m agents resume` continues.
  - The business agent and dashboard: stop them with Ctrl+C. Nothing is queued, because every email needs a person to press Approve.

  Both remember approvals (`state/ledger.json`, `track2_agent/out/outcomes.json`), so resuming never records anything twice.

## 4. What it costs after the free credits

- Example monthly volume (estimate): 60 gifts, 40 prospect notes, 30 business reviews, 40 business emails and 8 personal donor replies.
- Models used:
  - Claude Opus 5.5 for business triage and drafts, where quotes and dates must be exact.
  - Claude Haiku 5.5, optionally, to polish personal donor notes. A note is rejected if Claude adds a number that isn't in the data.
  - De-duplication, preferences, summaries, thank-yous and the support score are plain code.
- Tokens per run, measured:
  - Business agent on 3 businesses: about 4,900 input and 1,500 output tokens, about $0.05.
  - One dashboard draft: about $0.01.
  - A polished donor reply: about 600 input and 250 output tokens (estimate).
- AI cost per month: about $1.40 for the business part on Opus 5.5, and under $0.01 for the donor part on Haiku 5.5. Both are planning estimates. Haiku hasn't been tested for the business drafts.
- Hosting and software: $0. It runs on a laptop.
- Volunteer minutes: about 15 a week to read the update, approve drafts and record outcomes (an estimate).
- If the AI budget is zero:
  - Still works: de-duplication, preferences, thank-yous, the support dashboard, every block and suppression, and the exports.
  - Changes: drafts come from templates that a person finishes.

## 5. Decisions that stay with a person

- Every outgoing message / the approver named on the draft (usually the CRO) / an editable draft with the QWELL opt-out footer, plus warnings about unsupported numbers or money.
- Sponsorship terms and naming rights / the Executive Director / the original note, the tier table and the gap ($500 vs $1,500). No draft.
- A donor who may give more / the Executive Director / their exact words and the evidence type, with no amount or score.
- A question about someone's own records (Alex's 2026 summary) / the CFO / a summary drafted from the recorded gifts.
- Who redeems rewards, other partners' numbers, event-table perks / the CRO / the original note and the rule that applies.
- Patient or member data questions / the CTO / the original note.
- Businesses with a concerning public record / the CRO / the record. Nothing is scored or sent.
- A first email to a business with no consent on record / the CRO / the outbox's warning, shown in the business's history.
- Whether a business supported, needs more details or is discarded / the CRO, after reading the reply / the history. A discard needs a reason.
- A donor complaint, or a reply that needs a person / the CRO / an alert, with the note held.
- Someone who may be in crisis / a person on the team, at once / the business agent sends crisis language to a person and never replies itself. (The outreach dashboard has no crisis check yet.)
- Anything the agent isn't sure about, or a quote it can't match word for word / the CRO / held for review, with the reason.

## 6. Owner and backup

- Proposed owner at QWELL: the CRO.
- Backup: the CFO.
- January contacts on GitHub: `AnaEkman` (donor, thank-you and director agents) and `rajeshdaruru` (business agent and dashboards).
- Weekly upkeep: start the agents, read the director update, approve or edit drafts, and record each business reply's outcome. About 15 minutes.

## 7. Portable export

- Format: CSV and JSON, plus Markdown and HTML for the director update.
- What it contains:
  - `out/records.csv` (`python -m agents export`): each record's id, stage, source, contact permission, next action, owner, due date and evidence.
  - `out/duplicates.csv`: the gift rows flagged as duplicates.
  - `track2_agent/out/business_support.csv` and `business_events.csv` (`python3 track2_agent/build_support_data.py`): each business's status, score, reason and dated evidence.
  - `track2_agent/out/prospects_export.csv` and `outcomes.json`: business stage, contact permission and outreach history.
  - `track2_agent/out/suppressions.csv`: opt-outs recorded by the agent.
- How to load it into another tool: any spreadsheet, or import the CSVs into Mailchimp, Attio or another CRM, using the record id as the key. Load the suppressions into the tool's do-not-contact list first.
- Anything that lives only in a paid or third-party service: nothing.

## 8. The January measure

- Measure: relevant replies, qualified conversations (businesses marked Supported or Needs more details), suppressed duplicates, and volunteer minutes per relationship advanced.
- How it's collected without extra volunteer work: counts come from `state/ledger.json`, `track2_agent/out/outcomes.json` and the outbox log. The approver logs minutes per approval.
- Baseline (a planning estimate): 15 to 20 minutes per prospect for the director today.
- What would count as success after four weeks:
  - Under 5 minutes per prospect.
  - Every business reply answered within 3 days.
  - No asks to anyone who opted out or paused, and no double-recorded gifts.
  - At least 3 qualified business conversations.

## 9. Data and privacy

- Pack files and mock API endpoints used:
  - Files: `data/fundraising/track2/` (prospect notes, `prospects_extra.csv`, `public-sources/`, platform exports, program updates, capacity evidence), `data/shared/businesses.csv`, `data/shared/sponsors.csv`, `data/shared/contact_preferences.csv` and `data/fundraising/do_not_contact.csv`.
  - Endpoints: `/fundraising/*`, `/contact-preferences`, `/story/alex`, `/clock` and `/outbox`.
- Exactly which fields are sent to Claude, and which stay on the machine:
  - **Business agent:** each business's name, kind, city or neighborhood and partner status, its prospect notes, its public source titles, dates and confidence, the lowest sponsor tier, and any "needs more details" note the CRO types.
  - **Ana's agents** (only with a key): the business name, city, note text and due date for one reply.
  - **Never sent:** email addresses, phone numbers, websites, Instagram handles, donor emails, gift rows and preferences.
- How opt-outs and preferences are honored for each purpose:
  - Each agent checks the purpose before drafting, and the outbox is a second lock.
  - Fundraising appeals and program updates are separate: Alex's appeals pause blocks the year-end appeal, and program updates still go.
  - Business replies use `direct_reply` and first notes use `fundraising_appeals`.
  - Opt-outs that aren't on the shared list yet (Cedar Studio) are recorded by the agents themselves.
- Research or survey data: not used.
- No answer-key file went into a prompt. We used `tools/score_dedupe.py`, which prints PASS.
- What would need review before this touched real data:
  - The templates and role owners.
  - A real sending path with consent records and unsubscribe handling.
  - QWELL's review of the support weights.
  - A crisis and complaint check in the outreach dashboard.
  - Where the ledgers are stored.
  - One shared approval record across all agents.

## 10. Repo

- Repo URL: https://github.com/rajeshdaruru/claudeimpactlabATX
- MIT License in the repo's root: yes (`LICENSE`)
- Commit or tag to judge: **[commit hashes for `demo-branch` and `ana_ekman_changes` after pushing]**
- Screenshots or a short video (optional): the live demo page above.
