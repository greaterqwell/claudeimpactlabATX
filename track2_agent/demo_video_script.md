# Demo video script (2 minutes)

A screen recording with voice-over, about 280 spoken words. **Bold** lines are what you say; the line under each is what's on screen. Claude writes each draft fresh, so read whatever it shows rather than the wording here.

## Before you record

1. Record the business part first, then the donor part. `python -m agents demo` resets the mock API's clock, which would also clear the business outbox.
2. Run `bash track2_agent/reset_demo.sh` for a clean start.
3. After scene 4, run `python3 -m agents demo`, then `python3 tools/score_dedupe.py out/duplicates.csv`, and cut the wait in editing. Their output is what scene 5 shows.
4. Open three windows:
   - **Terminal A** at the repo root.
   - **Browser tab 1:** http://127.0.0.1:8790, the outreach dashboard.
   - **Browser tab 2:** http://127.0.0.1:8800, the director page.
5. Set the screen to 1280×800, the terminal font to 18 pt or larger, and the browser zoom to 110%. Turn on "Show mouse clicks" (Cmd+Shift+5 on a Mac).
6. Cut the time Claude spends working. Each run takes a few seconds.

---

## 1. Opening (0:00–0:10)

**"QWELL's revenue team is volunteers. Replies sit unanswered, and nobody wants to email someone who asked to be left alone. Our agents keep follow-up moving, while a person makes every decision."**

On screen: the dashboard header and the banner "Nothing on this page is sent to anyone."

## 2. The three businesses (0:10–0:45)

**"The agent reads each business's notes. Code checks every quote and date it gives back."**

On screen: in Terminal A, run
```
.venv/bin/python track2_agent/agent.py
```

**"Juniper Co-op asked for an overview by Friday. That's December 18. I read the draft and approve it, and it goes to the outbox. Nothing is ever sent."**

On screen: Juniper's PN14 quote and the draft. Type `a`. The line "Outbox: OB-0001 (recorded, never sent)" appears.

**"Blue Lantern asked if $500 buys naming rights. That's below our smallest tier, so it goes to the Executive Director, with no draft. Cedar Studio asked us to stop. They aren't on the do-not-contact list yet, so the agent records the opt-out itself. About five cents a run."**

On screen: Blue Lantern "route to director", Cedar Studio "suppress", and the cost line.

## 3. Memory and the director's update (0:45–1:00)

**"Run Cedar again, and the agent already knows. The Executive Director gets one short page: what needs a decision, what's ready, and who owns it."**

On screen: run `.venv/bin/python track2_agent/agent.py BX03` and show "Opt-out already recorded locally". Then open `track2_agent/out/director_update.md` and scroll once.

## 4. Who could support QWELL (1:00–1:30)

**"We checked 163 local businesses against a written clause. Opt-outs come first, then public evidence scored by confidence and recency. No political or identity data."**

On screen: tab 1. Point at the tiles: 16 likely to support, 9 declined or opted out.

**"Plum & Stem is our strongest prospect. Claude drafts a note, I edit it and approve it, and it's recorded, not sent. Cedar Studio has no draft button at all. When a business replies, we record supported, needs more details, or discard."**

On screen: open Plum & Stem, click **Draft email**, edit one word, then click **Approve and record in outbox**. The pipeline shows "Emailed". Open Cedar Studio's row and show there's no button. Hover over the outcome buttons.

## 5. Donors (1:30–1:50)

**"Ana's agents handle donors. Alex's gift listed twice is recorded once, and the scorer passes. After Alex paused appeals, the year-end ask is refused, but program updates still go. Forty-seven Giving Tuesday donors get a thank-you, and complaints alert the team."**

On screen: the `score_dedupe.py` PASS line, the line "Year-end appeal… withheld… 409 preference_paused", the THANK-YOUS line, and tab 2 with its **Pause every agent** button.

## 6. Close (1:50–2:00)

**"Synthetic data, nothing sent, a person approves everything, and anyone who said stop stays stopped. It runs on a laptop for pennies, and it's open source for QWELL."**

On screen: the GitHub repo.

---

## If something goes wrong

- If a Claude call fails, the dashboard drafts from a template. Say "drafted from a template" and keep going.
- If a number on screen differs from this script, say the number on screen.
- To start over: `bash track2_agent/reset_demo.sh`.
