# QWELL business follow-up agent (Track 2 minimum demo)

The agent reads the notes about three fictional businesses, decides what each needs, and waits for a person's approval before recording anything. Nothing is ever sent.

| Business | What the agent does |
|---|---|
| Juniper Co-op (BX01) | Ready for follow-up. Drafts a reply promising the one-page overview by Friday, December 18. A person approves or edits it, and only then is it recorded in the mock outbox. |
| Blue Lantern (BX02) | Asks whether $500 buys naming rights. Routed to the Executive Director with the original note attached. No draft. |
| Cedar Studio (BX03) | Asked QWELL to stop contacting them. Suppressed, and the opt-out is saved to `out/suppressions.csv`, because the do-not-contact list predates the request and the outbox wouldn't catch it. |

## Run it

```bash
python3 -m venv .venv && .venv/bin/python -m pip install --upgrade "anthropic>=2"   # once
python3 mock-api/server.py                                    # terminal 1, leave running
.venv/bin/python track2_agent/agent.py                        # terminal 2
```

The script reads `ANTHROPIC_API_KEY` from the environment or from the repo's `.env` file. To run only some businesses: `agent.py BX01`. To try another model: `QWELL_MODEL=claude-haiku-5-5 .venv/bin/python track2_agent/agent.py`.

For a clean demo, restart the mock server, which clears the outbox, and delete `track2_agent/out/`.

## What Claude does and what code checks

Claude reads each business's notes and proposes a decision, exact quotes, a due date and a next action. For Juniper Co-op it also writes the reply. Code then checks Claude's work and applies the rules that must never depend on a model:

- Every quote must appear word for word in the note it cites, or the case is held for a person.
- A weekday in a quote ("by Friday") must match the date Claude worked out.
- These rules apply whatever Claude says, and the most cautious result wins:
  - an opt-out note means suppress;
  - an email on `do_not_contact.csv` means suppress;
  - a terms request means it goes to the director;
  - a message that suggests someone may be in crisis goes to a person.
- Dollar amounts are compared with the sponsor tiers in `data/shared/sponsors.csv`.
- A draft that uses numbers not in the data, mentions money, or doesn't name QWELL gets flagged before approval. Code adds the opt-out footer to every draft.
- Nothing reaches the outbox until a person types `a`. Without a person at the keyboard, the draft is only saved.

## Outputs (`out/`)

- `director_update.md`: one short update for the Executive Director, with the decision, quotes, next action, owner and dates for each business, and the original note for anything that needs a decision.
- `prospects_export.csv`: the record, stage, source, contact permission, next action, owner, follow-up date and outbox id for each business.
- `suppressions.csv`: opt-outs recorded by the agent.
- `draft_BX01.md`: the latest draft for Juniper Co-op.

## Business support dashboard

```bash
python3 track2_agent/build_support_data.py     # no installs, no API key, no model calls
open track2_agent/out/support_dashboard.html
```

The script checks every business in `businesses.csv` and `prospects_extra.csv` against the support clause and the events on file, then writes three files:

- `out/business_support.csv`: one row per business, with its status, score, reason and next step.
- `out/business_events.csv`: every dated event behind those statuses.
- `out/support_dashboard.html`: the dashboard.

**The clause.** The first matching rule decides a business's status, so strong evidence never overrides an opt-out:

1. **Duplicate:** the same website as another row. Its evidence moves to the first row.
2. **Declined or opted out:** on `do_not_contact.csv`, asked QWELL to stop, or declined before.
3. **Closed:** the listing says it closed.
4. **A person looks first:** a news item or reviews in its public record. Nothing is scored or sent.
5. **Already a partner:** it already offers rewards in GREATER.
6. **A score from 0 to 100,** from public sources and from what anyone can see at the business:
   - 40 or more: **likely to support**.
   - 15 to 39: **maybe**.
   - Under 15: **not enough evidence**.

   Each public source scores its signal × its confidence × how recent it is: full points within 12 months, half within 2 years, nothing older. The weights are at the top of the script.

The score never uses political records, ownership or identity tags, gift amounts, business size, or anything about members.

**Events that change the next step:**

| Event | What happens next |
|---|---|
| Opt-out | All contact stops. |
| Request for terms | Goes to the Executive Director. |
| Question about member or patient data, or other partners' numbers | Goes to a person. |
| Request for an event table | Goes to the CRO, because a table is a sponsor perk. |
| Out-of-office reply, or "check back in March" | Waits until that date. Not an opt-out. |
| Interested reply | Gets an answer within 3 days, approved by a person. |

## Live outreach dashboard: email and track outcomes

```bash
python3 mock-api/server.py                              # terminal 1
.venv/bin/python track2_agent/dashboard_server.py       # terminal 2
open http://127.0.0.1:8790                              # add #BX01 to open one business
```

Click a business to open its panel. Then:

1. **Draft email.** Claude writes a first note, or a reply to what the business sent. The CRO reads and edits it. Code adds the opt-out footer, and anything to check is shown above the button.
2. **Approve and record in outbox.** The email goes to the mock outbox as `recorded_not_sent`. Nothing is delivered. A business that is waiting for a reply can't be emailed again.
3. **Record what happened** after reading their reply:
   - **Supported:** no more prospecting.
   - **Needs more details:** say what they asked, and the next draft answers it.
   - **Discard:** a reason is required, and the business can't be emailed again.

Every outcome is saved with its time and note in `out/outcomes.json`. The Outreach pipeline section counts each stage.

The server, not the page, decides who can be emailed, and it checks again when an email is approved. These are refused:

- opted out, on the do-not-contact list, or declined before
- closed, duplicate, or flagged for a person to look at first
- already a partner
- asked about terms (the Executive Director answers those)
- asked about data or a sponsor perk
- asked QWELL to wait until a date that hasn't come yet
- "maybe" or "not enough evidence"
- already discarded or supported

Each draft costs about $0.01 on Claude Opus 5.5. Without the SDK, the server falls back to a fixed template.

**To pause:** press Ctrl+C. Nothing is queued, so nothing goes out while it's stopped.

**To reset for a demo:** stop both servers, delete `track2_agent/out/outcomes.json`, and start them again. Restarting the mock server clears the outbox.

## Cost

One run makes four calls to Claude Opus 5.5: one per business, plus the draft. It uses about 5,000 input and 1,600 output tokens, which is about $0.05. Checking 50 businesses a week would cost about $3.50 a month, based on the cost per business in this run. The script prints the real tokens and cost after every run.
