# Submission

Everything built at the Impact Lab is open source and donated to QWELL. Everything here uses the pack's synthetic data. No API keys, real names or real contact details are in this file or the repo.

## 1. Team and track

- Team name: **[TEAM NAME]**
- Team members (as you'd like to be credited; first names or GitHub handles are enough): **[NAMES OR HANDLES]**
- Track: Revenue and Community Manager Agents
- How far you got: the full minimum demo, and most of the business path in the full brief. Not built: the donor path (Alex's gifts, capacity) and the gift de-duplication scorer.
- The QWELL user named in the brief: the Executive Director, with the CRO approving routine replies.

**Summary.** A follow-up agent and an outreach dashboard for QWELL's business partnerships. The agent reads the notes about each business, quotes their exact words and drafts a reply for a person to approve. It sends questions about terms to the Executive Director and suppresses anyone who asked QWELL to stop. The dashboard checks all 163 businesses against a written support clause and shows who is likely to support QWELL and why, with dated sources. From the dashboard the CRO can draft, approve and record an email, then record whether the business supported QWELL, needs more details or should be discarded. The Executive Director gets a one-page update instead of a pile of notes. Nothing is ever sent: approved emails go to the mock outbox.

## 2. The demo judges see by 8:00

- **A routine case without the Executive Director approving every step:** Juniper Co-op asked for a one-page overview "by Friday". The agent works out that Friday is December 18, drafts a reply, and the CRO approves it. It is recorded as OB-0001.
- **Replaying an exception, and memory:** Cedar Studio asked QWELL to stop (PN07), but isn't on `do_not_contact.csv`. The agent saves the opt-out, and replaying it shows "Opt-out already recorded locally". The dashboard refuses to email Cedar, even through a direct API call. A rerun skips Juniper because QWELL already replied and is waiting for their answer.
- **A short update for the Executive Director:** `out/director_update.md` lists each business with its quotes, next action, owner and dates. Blue Lantern's "$500 for exclusive naming rights?" (PN12) is attached for a decision, with the note that $500 is below the lowest sponsor tier ($1,500).
- **Research kept apart:** the prototype uses no survey or member data.

Fill in:

- Starting point: the scenario clock is not moved. Notes run to 2026-12-14. Files: `data/fundraising/track2/` (prospect notes, `prospects_extra.csv`, `public-sources/index.csv`), `data/shared/businesses.csv`, `data/shared/sponsors.csv`, `data/fundraising/do_not_contact.csv`. Endpoints: `GET /fundraising/prospect-notes`, `POST /outbox`, `GET /outbox`.
- Steps in the demo:
  1. `bash track2_agent/reset_demo.sh` for a clean start.
  2. Run `agent.py`: handle the three businesses and approve Juniper's reply.
  3. Run `agent.py BX03` to show the agent remembers the opt-out.
  4. Open `director_update.md`.
  5. Open the dashboard at http://127.0.0.1:8790. Show the support clause, then draft and approve an email to a likely supporter. Try Cedar Studio and see it refused. Record an outcome.
- Planted cases handled:
  - Cedar Studio's opt-out that isn't on the list.
  - Blue Lantern's terms request below the lowest tier.
  - Nopal & Bloom on `do_not_contact.csv` (PN04 suggests retrying them).
  - The duplicate Fern Theater (same website).
  - The closed Indigo Bakery.
  - The political-only record (ignored).
  - The June-only rainbow logo and the 2019 post (score almost nothing).
  - Three businesses with a public record a person should read first.
  - The out-of-office reply (wait until January 4) and "check back in March": neither is an opt-out.
  - Questions about who redeems rewards, foot traffic and patient data go to a person.
  - An event-table request goes to the CRO.
- Scorer output: none. Our track's scorer, `score_dedupe.py`, checks gift de-duplication, and we didn't build the donor path.
- What is simulated: sending (the mock outbox records and never delivers), the business data and notes, and "today", fixed at 2026-12-14.

## 3. How another volunteer runs it

- What they need: Python 3.10 or newer, the `anthropic` package (version 2 or later) and a Claude API key. The dashboard data and the support clause need only Python 3.9 and no key.
- Setup from a fresh clone:
  ```bash
  python3 -m venv .venv && .venv/bin/python -m pip install --upgrade "anthropic>=2"
  export ANTHROPIC_API_KEY=...        # or put it in .env, which git ignores
  bash track2_agent/reset_demo.sh     # starts the mock API and the dashboard
  .venv/bin/python track2_agent/agent.py
  open http://127.0.0.1:8790
  ```
- Where settings live:
  - Model: the `QWELL_MODEL` environment variable (default `claude-opus-5-5`).
  - Support weights and thresholds: the top of `track2_agent/build_support_data.py`.
  - "Today": `AS_OF` in the same file.
  - Drafting prompts and footer: `DRAFT_SYSTEM` and `FOOTER` in `agent.py`, and `FOOTER` in `dashboard_server.py`.
  - Voice rules and examples for the next version: `track2_agent/voice/`.

  A volunteer may change the model, the weights and the wording. The rules in `can_email()` and `check()` should change only with the Executive Director's agreement.
- How long setup takes: about 10 minutes.
- How to run the test cases, and what a passing run looks like: run `agent.py`.
  - Juniper Co-op is "ready for follow up", with a reply promising the overview by 2026-12-18.
  - Blue Lantern goes to the director.
  - Cedar Studio is suppressed.

  On the dashboard, 16 businesses are likely to support, 3 are for a person to look at first and 9 are declined or opted out. Drafting an email to Cedar Studio is refused.
- **How to pause it:** press Ctrl+C in the dashboard terminal and stop running `agent.py`. Nothing is queued: every email needs a person to press Approve, so nothing goes out while it's paused. Restarting can't send anything twice, because outcomes are saved in `out/outcomes.json` and a business waiting for a reply can't be emailed again.

## 4. What it costs after the free credits

- Example monthly volume: 30 businesses with new notes, 40 drafted emails, and the support data rebuilt weekly.
- Models used: Claude Opus 5.5 for reading notes and drafting, because the quotes and dates must be exact. The support clause and the dashboard use no model.
- Tokens per run, measured from the demo:
  - Agent run on 3 businesses: 4 calls, about 4,900 input and 1,500 output tokens, about $0.05.
  - One dashboard draft: about $0.01.
- AI cost per month: about $1.40 on Opus 5.5 (30 business reviews at about $0.015, plus 40 drafts at about $0.01). This is a planning estimate. Claude Haiku 5.5 would cost about 40 times less, but we haven't tested whether its quotes and drafts hold up.
- Hosting and software per month: $0. It runs on a volunteer's laptop with Python and no paid services.
- Volunteer minutes per month: about 60 (an estimate): about one minute to read and approve each draft, plus recording outcomes.
- What still works if the AI budget is zero: the support clause, the dashboard, every block and suppression, outcome tracking and the exports. Drafts fall back to a fixed template that a person finishes.

## 5. Decisions that stay with a person

- Sending any email / the CRO / a draft that answers their request, with the footer added and warnings about numbers, money or a missing "QWELL" shown before approval.
- Terms, prices, naming rights or exclusivity (Blue Lantern) / the Executive Director / the original note, the relevant sponsor tier and one line on why it needs a person. No draft is written.
- Questions about member, patient or redemption data, or other partners' numbers / the CRO or the Executive Director / the note and the rule (partners see totals only). No draft is written.
- Sponsor perks such as an event table / the CRO / the note. No draft is written.
- Businesses whose public record raises concerns (a 2024 campaign donation against the nondiscrimination ordinance, reviews describing misgendering) / the CRO / the record. Nothing is scored or sent.
- A first email to a business with no consent on record / the CRO / the outbox's "no consent on record" warning, shown in the business's history.
- Whether a business supported, needs more details or is discarded / the CRO, after reading the reply / the business's history. Discarding requires a reason.
- Someone who may be in crisis / a person on the team at once / the agent routes any inbound note with crisis language to a person. It never replies itself. The dashboard has no such check yet.
- Anything the agent isn't sure about, or any quote it can't match word for word / the CRO / the case is held for review with the reason.

## 6. Owner and backup

- Proposed owner at QWELL: the CRO.
- Backup: the General Operations Lead.
- Who on our team can answer questions in January: **[GitHub handle(s)]** at https://github.com/rajeshdaruru/claudeimpactlabATX
- What the owner does each week: add new prospect notes, run `agent.py`, read the director update, approve or edit drafts on the dashboard, and record each reply's outcome. About 15 minutes.

## 7. Portable export

- Format: CSV and JSON.
- What it contains:
  - `out/business_support.csv`: one row per business with its status, score, reason, next step, latest event and evidence sources.
  - `out/business_events.csv`: every dated event, with its source, points and effect.
  - `out/prospects_export.csv`: the record, stage, source, contact permission, next action, owner, follow-up date and outbox id.
  - `out/outcomes.json`: each business's outreach history.
  - `out/suppressions.csv`: opt-outs recorded by the agent.
- The command that produces them: `python3 track2_agent/build_support_data.py` and `.venv/bin/python track2_agent/agent.py`.
- How to load it into another tool: open the CSVs in any spreadsheet, or import them into Attio or another CRM, using `business_id` as the key. Before any mailing tool sees the list, add `suppressions.csv` to its do-not-contact list.
- Anything that lives only inside a paid or third-party service: nothing.

## 8. The January measure

- Measure: relevant replies and qualified conversations (outcomes of "supported" or "needs more details"), emails blocked for opted-out or paused contacts, days from a business's reply to QWELL's answer, and volunteer minutes per relationship advanced.
- How it's collected without extra volunteer work: the timestamps in `outcomes.json` and the mock or real outbox log, counted by a short script.
- Baseline (a planning estimate): about 20 minutes of volunteer time to read the notes, decide and write each business follow-up by hand. Replies sometimes wait more than a week. Measure the real baseline in the first week of the pilot.
- What would count as success after four weeks:
  - Every business reply answered within 3 days.
  - No email to anyone who opted out.
  - Under 5 volunteer minutes per relationship advanced.
  - At least 3 qualified conversations from the "likely to support" list.

## 9. Data and privacy

- Pack files and mock API endpoints used: see section 2. No member, donor, survey or redemption data is used.
- Which fields are sent to Claude, and which stay on the machine:
  - **Sent to Claude:** each business's name, kind, city or neighborhood and partner status; its prospect notes (dates, kinds, roles, text); the titles, dates and confidence of its public sources; the lowest sponsor tier; and any "needs more details" note the CRO types.
  - **Never sent:** email addresses, phone numbers, websites, Instagram handles, and anything about members or donors.
  - The support clause and the dashboard data are built without any model.
- How contact preferences and opt-outs are honored for each purpose:
  - Before anyone can draft, the server blocks a business that is on `do_not_contact.csv`, asked QWELL to stop in a note, declined before, was discarded, or asked QWELL to wait. It checks again when an email is approved.
  - The outbox then checks `contact_preferences.csv` for that purpose.
  - Replies use `direct_reply` and first notes use `fundraising_appeals`, so a pause on appeals is enforced by purpose.
  - We don't send program updates, so they are never blocked by an appeals pause.
- How research or survey data is kept apart: none is used.
- Answer keys: no answer-key file was read or put in a prompt. We didn't run the scorer, because it covers gift de-duplication, which we didn't build.
- What would need review before this touched real data:
  - A real sending path with consent records and unsubscribe handling.
  - The support weights, reviewed by QWELL.
  - A crisis and complaint check in the dashboard.
  - A data-retention plan for `outcomes.json`.
  - A check that no real person's details go to Claude.

## 10. Repo

- Repo URL: https://github.com/rajeshdaruru/claudeimpactlabATX
- MIT License in the repo's root: yes (`LICENSE`)
- Commit or tag to judge: **[commit hash after pushing; branch `demo-branch`]**
- Screenshots or a short video (optional): **[link, if recorded]**
