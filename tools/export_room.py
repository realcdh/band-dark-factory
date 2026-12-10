#!/usr/bin/env python3
"""Export every message of a BAND room (text, tool calls, results, errors, tasks) to the repo.

Usage:
  BAND_API_KEY=... python3 tools/export_room.py <room_id> [--out room-export]

Writes <out>/room.jsonl (one message per line, oldest first, as the API returns it) and
<out>/room.md (a readable transcript with per-seat counts and handoff lines). Uses the Human
API (GET /api/v1/me/chats/{chat_id}/messages, header X-API-Key). BAND Desktop's room menu
(Download > Full transcript) gives the same record by hand; commit either one.

The key is read from the environment only and is never written to disk.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

API = os.environ.get("BAND_API_BASE", "https://api.band.ai")
HANDOFF = re.compile(r"^(STAGE|BUILT|PASS|FAIL|BLOCKED|RELEASE|CLEAN-START|DONE)\b", re.M)


def fetch(room: str, key: str) -> list[dict]:
    msgs: list[dict] = []
    cursor = None
    while True:
        q = {"limit": 100}
        if cursor:
            q["cursor"] = cursor
        url = f"{API}/api/v1/me/chats/{urllib.parse.quote(room)}/messages?{urllib.parse.urlencode(q)}"
        req = urllib.request.Request(url, headers={"X-API-Key": key, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
        msgs += body.get("data", [])
        meta = body.get("metadata", {})
        cursor = meta.get("next_cursor")
        if not meta.get("has_more") or not cursor:
            break
    msgs.sort(key=lambda m: m.get("inserted_at", ""))
    return msgs


def to_markdown(room: str, msgs: list[dict]) -> str:
    by_sender = Counter(m.get("sender_name", "?") for m in msgs)
    by_type = Counter(m.get("message_type", "?") for m in msgs)
    handoffs = [(m.get("inserted_at", ""), m.get("sender_name", "?"), h.group(1))
                for m in msgs if m.get("message_type") == "text"
                for h in HANDOFF.finditer(m.get("content") or "")]
    out = [f"# Room export {room}", "", f"{len(msgs)} messages.", "", "| Sender | Messages |", "|---|---|"]
    out += [f"| {s} | {n} |" for s, n in by_sender.most_common()]
    out += ["", "| Type | Messages |", "|---|---|"] + [f"| {t} | {n} |" for t, n in by_type.most_common()]
    out += ["", "## Handoffs", ""] + [f"- {ts} · {who} · {kind}" for ts, who, kind in handoffs]
    out += ["", "## Transcript", ""]
    for m in msgs:
        content = (m.get("content") or "").strip()
        if m.get("message_type") in ("tool_call", "tool_result") and len(content) > 600:
            content = content[:600] + " …"
        out.append(f"**{m.get('sender_name', '?')}** · {m.get('message_type')} · {m.get('inserted_at', '')}")
        out.append("")
        out.append(content)
        out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("room")
    ap.add_argument("--out", default="room-export")
    a = ap.parse_args(argv)
    key = os.environ.get("BAND_API_KEY")
    if not key:
        print("BAND_API_KEY is not set", file=sys.stderr)
        return 2
    msgs = fetch(a.room, key)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "room.jsonl").open("w", encoding="utf-8") as fh:
        for m in msgs:
            fh.write(json.dumps(m, ensure_ascii=False) + "\n")
    (out / "room.md").write_text(to_markdown(a.room, msgs), encoding="utf-8")
    print(f"exported {len(msgs)} messages to {out}/room.jsonl and {out}/room.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
