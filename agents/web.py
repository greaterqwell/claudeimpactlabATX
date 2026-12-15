"""The director's web page: python -m agents.web  ->  http://127.0.0.1:8800

Run the agents, read the update, edit a draft and approve it, or pause everything.
Standard library only. It runs on the director's own machine and talks to the mock API.
"""
import html
import json
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import common as c

PORT = int(c.os.environ.get("QWELL_WEB_PORT", "8800"))


def drafts():
    out = []
    d = c.OUT / "drafts"
    if d.exists():
        for p in sorted(d.glob("*.md")):
            text = p.read_text()
            meta = json.loads(text.split("<!-- ", 2)[2].split(" -->", 1)[0])
            out.append((p.stem, meta, text.split("\n---\n", 1)[1]))
    return out


def page(msg=""):
    led = c.Ledger()
    rep = (c.OUT / "director_update.html").read_text() if (c.OUT / "director_update.html").exists() else ""
    body = rep.split("<body>", 1)[1].rsplit("</body>", 1)[0] if "<body>" in rep else "<p>No run yet. Press <b>Run the agents</b>.</p>"
    style = rep.split("<style>", 1)[1].split("</style>", 1)[0] if "<style>" in rep else ""
    paused = c.paused()
    cards = []
    for did, meta, text in drafts():
        done = led.d["approved"].get(did)
        state = (f"<span class=ok>Approved, outbox {done.get('outbox_id')}</span>" if done else f"Waiting for the {html.escape(meta.get('approver',''))}")
        cards.append(f"""<div class=card><b>{html.escape(did)}</b> to {html.escape(meta['to'])} · {html.escape(meta['subject'])} · {state}
<form method=post action=/approve><input type=hidden name=id value="{html.escape(did)}">
<textarea name=body rows=12>{html.escape(text)}</textarea>
{'' if done else '<button>Approve into the outbox</button>'}</form></div>""")
    bar = f"""<div class=bar><form method=post action=/run><button name=mode value=demo>Run the agents</button>
<button name=mode value=minimum>Minimum demo only</button></form>
<form method=post action=/{'resume' if paused else 'pause'}><button class={'warn' if not paused else 'ok'}>{'Resume agents' if paused else 'Pause every agent'}</button></form>
<a href=/records.csv>Export records (CSV)</a></div>"""
    note = f"<p class=msg>{html.escape(msg)}</p>" if msg else ""
    pz = "<p class=paused>Agents are paused. Nothing will be drafted, recorded or approved.</p>" if paused else ""
    return f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><title>QWELL agents</title><style>{style}
.bar{{display:flex;gap:1rem;align-items:center;flex-wrap:wrap;position:sticky;top:0;background:#fbfaf7;padding:.6rem 0;border-bottom:1px solid #ddd}}
button{{background:#e85d3f;color:#fff;border:0;border-radius:6px;padding:.5rem .9rem;font:inherit;cursor:pointer}}button.warn{{background:#555}}
.card{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:1rem;margin:1rem 0}}textarea{{width:100%;font:14px/1.4 ui-monospace,monospace;margin:.5rem 0}}
.ok{{color:#1a7f37}}.msg{{background:#fff4e5;padding:.5rem;border-radius:6px}}.paused{{background:#ffe5e5;padding:.5rem;border-radius:6px}}</style><body>
{bar}{pz}{note}<h2>Drafts for a person to approve</h2>{''.join(cards) or '<p>None yet.</p>'}{body}</body></html>"""


class H(BaseHTTPRequestHandler):
    def _send(self, code, text, ctype="text/html; charset=utf-8"):
        b = text.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/records.csv"):
            p = c.OUT / "records.csv"
            return self._send(200, p.read_text() if p.exists() else "", "text/csv")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        self._send(200, page(q.get("msg", [""])[0]))

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        form = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(n).decode()).items()}
        cmd = self.path.strip("/")
        if cmd == "run":
            args = [form.get("mode", "demo")]
        elif cmd == "approve":
            p = c.OUT / "drafts" / f"{form['id']}.md"
            head = p.read_text().split("\n---\n", 1)[0]
            p.write_text(head + "\n---\n" + form["body"].replace("\r\n", "\n").strip() + "\n")
            args = ["approve", form["id"]]
        elif cmd in ("pause", "resume"):
            args = [cmd]
        else:
            return self._send(404, "not found")
        r = subprocess.run([sys.executable, "-m", "agents", *args], cwd=c.ROOT, capture_output=True, text=True)
        msg = (r.stdout.strip().splitlines() or [r.stderr.strip()[-300:]])[-1] if args[0] not in ("demo", "minimum") else "Run finished. " + next((l for l in r.stdout.splitlines() if "Claude" in l), r.stderr[-300:])
        self.send_response(303); self.send_header("Location", "/?msg=" + urllib.parse.quote(msg[:300])); self.end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"QWELL agents page: http://127.0.0.1:{PORT}  (the mock API must be running on {c.API})")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
