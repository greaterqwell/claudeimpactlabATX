# Connecting Claude to the follow-up agent

One page for QWELL's Executive Director, or whoever owns the tool. About 10 minutes, once.

## 1. Create QWELL's key (in the browser)

1. Sign in at [console.anthropic.com](https://console.anthropic.com) with **QWELL's** account, not a volunteer's personal one. The key and the bill then belong to QWELL.
2. Go to **Settings → API keys → Create key**. Name it `QWELL follow-up agent`.
3. Copy the key. The Console shows it only once.
4. Set a monthly spend limit under **Settings → Limits**, so the cost can never surprise anyone.

## 2. Give the key to the tool (on the computer that runs it)

In the project folder, create a file named `.env` containing one line:

```
ANTHROPIC_API_KEY=paste-the-key-here
```

- The tool reads the key from this file and never prints it.
- `.env` is never uploaded to GitHub; the repo's `.gitignore` skips it.
- Never paste the key into code, a chat or an email.

## 3. Start it

First time only:

```
python3 -m venv .venv && .venv/bin/python -m pip install --upgrade "anthropic>=2"
```

Every time, one line per terminal window:

```
python3 mock-api/server.py
.venv/bin/python track2_agent/agent.py
.venv/bin/python track2_agent/dashboard_server.py
```

Then open http://127.0.0.1:8790 in a browser.

## 4. What it costs

- About **$0.01 per draft** on Claude Opus 5.5 (measured by the team).
- To spend less, run with a cheaper model: `QWELL_MODEL=claude-haiku-5-5`.
- Without the Claude library installed, the dashboard falls back to a fixed template, so the work doesn't stop.

## 5. Pause, replace or remove the key

- **Pause:** press Ctrl+C in each terminal. That stops every agent action.
- **A volunteer leaves or a laptop is lost:** in the Console, go to **Settings → API keys**, disable the key, create a new one and replace the line in `.env`.

## What the key can and can't do

It only lets the tool ask Claude to read notes and write drafts. It can't send email, and it never touches QWELL's Gmail. A person approves every draft, and approved drafts go to the mock outbox.
