#!/usr/bin/env python3
"""Print a seat's turn brief for the local rehearsal room, and mark its inbox delivered.

The brief is what a BAND seat would have: its mandate (the Instructions file), the room's
routing rules, its own slice of the room (messages that mentioned it and messages it sent),
and the new messages for this turn. The seat writes its reply to --out; the router posts it.

Usage:
  python3 rehearsal/seat_brief.py --room ROOM.jsonl --seat Builder --workspace DIR --out FILE
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANDATE = {"Planner": "planner.md", "Builder": "builder.md", "Checker": "checker.md", "Packager": "packager.md"}

RULES = """Room rules
- Your reply is posted to the room as one message. Put the @mention of every seat that must act
  next in it: @Planner, @Builder, @Checker, @Packager, or @Driver (the person who posted the job).
  A seat that is not mentioned never sees the message.
- Nobody steers this run. Never ask a question and wait; follow your mandate's "Says no when".
- All seats share one git repository, the working directory below. Commit with
  `git -c user.email=seat@factory -c user.name=<your seat> commit`.
"""


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", type=Path, required=True)
    ap.add_argument("--seat", required=True, choices=list(MANDATE))
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = [json.loads(l) for l in a.room.read_text(encoding="utf-8").splitlines() if l.strip()]
    history, new = [], []
    for r in rows:
        mine = r["sender"] == a.seat
        to_me = a.seat in r["mentions"]
        if to_me and a.seat not in r["delivered"]:
            new.append(r)
            r["delivered"].append(a.seat)
        elif mine or to_me:
            history.append(r)
    a.room.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    def fmt(rs):
        return "\n\n".join(f"[#{r['n']} from @{r['sender']}]\n{r['content']}" for r in rs) or "(none)"

    print(f"You are the {a.seat} seat of a software factory.\n")
    print("Your mandate (standing instruction):\n")
    print((ROOT / "mandates" / MANDATE[a.seat]).read_text(encoding="utf-8"))
    print(RULES)
    print("Your environment")
    print(f"- Working directory: {a.workspace}")
    print(f"- Stage-gate tool: python3 {ROOT}/tools/stage_gate.py run <stage id>   |   status")
    print(f"- Clean-start tool: python3 {ROOT}/tools/clean_start.py --port <port> --start \"<command>\" [--wait <seconds>]")
    print("  (run both from the working directory)\n")
    print("Your earlier slice of the room:\n")
    print(fmt(history))
    print("\nNew messages for you this turn:\n")
    print(fmt(new))
    print(f"\nDo your turn now. Then write your room message, and nothing else, to the file {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
