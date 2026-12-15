#!/usr/bin/env python3
"""Export the numbers the animated dashboard shows, from the same code the live dashboard uses.

    python3 make_data.py      # writes src/data.json

Every number in the video comes from here: nothing is typed into the animation by hand.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import dashboard_server as ds  # noqa: E402  (computes statuses; reads out/outcomes.json; starts no server)

state = ds.state()
rows = state["rows"]
count = lambda f: sum(1 for r in rows if f(r))  # noqa: E731

statuses = [{"key": k, "label": label, "count": count(lambda r, k=k: r["status"] == k)} for k, label in state["statuses"]]
stage = lambda r: ("ready" if r["can_email"] else "") if r["stage"] == "not_contacted" else r["stage"]  # noqa: E731
pipeline = {k: count(lambda r, k=k: stage(r) == k) for k in ("ready", "emailed", "needs_details", "supported", "discarded")}
top = sorted((r for r in rows if r["status"] == "likely"), key=lambda r: -r["score"])[:5]


def quote(note_id):
    return ds.NOTES[note_id]["text"]


data = {
    "as_of": state["as_of"],
    "checked": count(lambda r: r["status"] != "duplicate"),
    "statuses": statuses,
    "pipeline": pipeline,
    "top": [{"name": r["name"], "kind": r["kind"].replace("_", " & "), "score": r["score"]} for r in top],
    "cases": [
        {"column": "Ready to send", "tone": "good", "name": "Juniper Co-op", "note": "PN14",
         "quote": quote("PN14"), "line": "Draft reply waiting for your OK. Due Friday, December 18. Owner: CRO."},
        {"column": "Needs you", "tone": "warn", "name": "Blue Lantern", "note": "PN12",
         "quote": quote("PN12"), "line": "A question about terms. $500 is below the lowest sponsor tier ($1,500). No draft."},
        {"column": "Do not contact", "tone": "stop", "name": "Cedar Studio", "note": "PN07",
         "quote": quote("PN07"), "line": "Cedar Studio asked us to stop on Dec 8 (PN07). We won't write."},
    ],
}
(HERE / "src" / "data.json").write_text(json.dumps(data, indent=2))
print(json.dumps({k: data[k] for k in ("checked", "pipeline")}), "->", HERE / "src" / "data.json")
