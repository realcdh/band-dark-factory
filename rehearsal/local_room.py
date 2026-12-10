#!/usr/bin/env python3
"""A file-backed stand-in for a BAND room, used to rehearse the factory without an account.

It keeps BAND's one routing rule: a message reaches a seat only when it @mentions that seat.
Everything else (who runs next, what they say) comes from the seats themselves.

Usage:
  python3 rehearsal/local_room.py --room ROOM.jsonl post <sender> <message-file>
  python3 rehearsal/local_room.py --room ROOM.jsonl inbox <seat>      # prints and marks delivered
  python3 rehearsal/local_room.py --room ROOM.jsonl next               # seat with the oldest undelivered mention
  python3 rehearsal/local_room.py --room ROOM.jsonl transcript

Seat names are single words written as @Planner, @Builder, @Checker, @Packager, @Driver.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

SEATS = ["Planner", "Builder", "Checker", "Packager", "Driver"]
MENTION = re.compile(r"@(" + "|".join(SEATS) + r")\b")


def load(room: Path) -> list[dict]:
    if not room.exists():
        return []
    return [json.loads(l) for l in room.read_text(encoding="utf-8").splitlines() if l.strip()]


def save(room: Path, rows: list[dict]) -> None:
    room.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--room", type=Path, required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("post")
    p.add_argument("sender")
    p.add_argument("file", type=Path)
    i = sub.add_parser("inbox")
    i.add_argument("seat")
    sub.add_parser("next")
    sub.add_parser("transcript")
    a = ap.parse_args(argv)
    rows = load(a.room)

    if a.cmd == "post":
        text = a.file.read_text(encoding="utf-8").strip()
        mentions = sorted(set(MENTION.findall(text)) - {a.sender})
        rows.append({"n": len(rows) + 1, "ts": time.strftime("%H:%M:%S"), "sender": a.sender,
                     "mentions": mentions, "delivered": [], "content": text})
        save(a.room, rows)
        print(f"#{len(rows)} {a.sender} -> {', '.join(mentions) or '(nobody)'}")
        return 0
    if a.cmd == "inbox":
        out = []
        for r in rows:
            if a.seat in r["mentions"] and a.seat not in r["delivered"]:
                r["delivered"].append(a.seat)
                out.append(f"[#{r['n']} from @{r['sender']}]\n{r['content']}")
        save(a.room, rows)
        print("\n\n".join(out) if out else "(no new messages)")
        return 0
    if a.cmd == "next":
        for r in rows:
            for s in r["mentions"]:
                if s not in r["delivered"]:
                    print(s)
                    return 0
        print("(idle)")
        return 0
    for r in rows:
        print(f"--- #{r['n']} {r['ts']} @{r['sender']} -> {', '.join(r['mentions']) or '(nobody)'}")
        print(r["content"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
