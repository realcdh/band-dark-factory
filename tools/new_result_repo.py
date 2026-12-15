#!/usr/bin/env python3
"""Start a fresh result repository for a judged run.

Usage:
  python3 tools/new_result_repo.py <path> [--name "Seat Name"] [--email seat@example.test]

Creates <path> (it must not exist or must be empty), copies `mandates/` and `FACTORY.md` from
this factory, writes a README stub that says what goes where, makes empty `review/` notes
folder, initialises git on `main` and commits those files as the person's setup commit.
Nothing under a stage folder is written: stage code is the band's alone.

Exit code 0 on success, 2 when <path> is not empty. Standard library only.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

README = """# {title}

Team: {team}. Built by a four-seat BAND factory (Planner, Builder, Checker, Packager).

| Path | What |
|---|---|
| `FACTORY.md` | the factory: seats, design choices, costs and time, how it catches bad work |
| `mandates/` | one standing instruction per seat, named after the seat |
| `room.json` | the BAND room of the judged run, downloaded unchanged |
| `usage.json` | tokens per model, from the event harness |
| `review/` | the checker's requirement lists, one per stage, written from each stage's spec |
| `stage-N/` | one complete service per finished stage: Dockerfile, RUN.md, source |

Everything under `stage-N/` and `review/` was written by the seats in the room. The person wrote
this README, `FACTORY.md` and the mandates before the run, and dispatched one task per stage.
"""


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--title", default="Four-Seat Factory on BAND")
    ap.add_argument("--team", default="realcdh")
    ap.add_argument("--name", default="Factory Setup")
    ap.add_argument("--email", default="setup@example.test")
    args = ap.parse_args(argv)
    dest = args.path.resolve()
    if dest.exists() and any(dest.iterdir()):
        print(f"{dest} is not empty; a judged run needs a fresh repository", file=sys.stderr)
        return 2
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "mandates", dest / "mandates")
    shutil.copy2(ROOT / "FACTORY.md", dest / "FACTORY.md")
    shutil.copy2(ROOT / "LICENSE", dest / "LICENSE")
    (dest / "README.md").write_text(README.format(title=args.title, team=args.team), encoding="utf-8")
    (dest / "review").mkdir()
    (dest / "review" / ".keep").write_text("", encoding="utf-8")
    (dest / ".gitignore").write_text(".factory/\n__pycache__/\n.venv/\n*.pyc\n.env\n", encoding="utf-8")
    git = ["git", "-C", str(dest)]
    subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["-c", f"user.name={args.name}", "-c", f"user.email={args.email}",
                          "commit", "-qm", "Setup: mandates, FACTORY.md, README (person, before dispatch)"], check=True)
    head = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    print(f"fresh result repository {dest} at {head}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
