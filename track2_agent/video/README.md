# Animated dashboard video (Remotion)

A 33-second, 1920×1080 animation of the business support dashboard. Every number comes from the same code as the live dashboard, through `make_data.py`; nothing is typed in by hand.

```bash
brew install node                       # once (Node.js 26 was used)
npm install                             # once: remotion, @remotion/cli, react, react-dom
../../.venv/bin/python make_data.py     # export the current numbers to src/data.json
npm run studio                          # preview and scrub in the browser
npm run render                          # writes out/qwell-dashboard.mp4
```

The scenes are the title, the headline tiles, the status bars with the strongest prospects, today's three follow-ups (using the wording in `../voice/ui_text.md`), the outreach pipeline (from `../out/outcomes.json`), and a closing line. To change how long each scene runs, edit `S` at the top of `src/Dashboard.jsx`.
