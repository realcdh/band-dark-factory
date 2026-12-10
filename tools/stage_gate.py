#!/usr/bin/env python3
"""Run a stage's acceptance command on a fresh copy of a commit, with regression, and log it.

The stage file is plain text, one stage per line:

    <id> | <goal> | <acceptance command>

Lines starting with '#' or 'open:' are skipped. The planner writes this file from the
job; the mandates never name its contents.

Usage:
  python3 tools/stage_gate.py run <id> [--stages FILE] [--repo DIR] [--commit REV] [--timeout SEC]
  python3 tools/stage_gate.py status [--stages FILE] [--repo DIR]

`run` clones the repository at <commit> (default HEAD) into a temporary folder, runs the
stage's command there, then reruns every stage that already passed. It appends one JSON
line per command to <repo>/.factory/ledger.jsonl and prints a PASS or FAIL block in the
checker's message shape. Exit code 0 on PASS, 1 on FAIL, 2 on usage errors.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def read_stages(path: Path) -> list[tuple[str, str, str]]:
    stages = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.lower().startswith("open:"):
            continue
        parts = [p.strip() for p in line.split("|", 2)]
        if len(parts) != 3 or not all(parts):
            raise SystemExit(f"bad stage line: {raw!r}")
        stages.append((parts[0], parts[1], parts[2]))
    return stages


def ledger_path(repo: Path) -> Path:
    return repo / ".factory" / "ledger.jsonl"


def read_ledger(repo: Path) -> list[dict]:
    p = ledger_path(repo)
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def passed_ids(rows: list[dict]) -> list[str]:
    """Stages whose latest primary run passed, in the order they first passed."""
    latest: dict[str, bool] = {}
    order: list[str] = []
    for r in rows:
        if r.get("role") != "primary":
            continue
        latest[r["stage"]] = r["exit"] == 0
        if r["exit"] == 0 and r["stage"] not in order:
            order.append(r["stage"])
    return [s for s in order if latest.get(s)]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def run_cmd(cmd: str, cwd: Path, timeout: int) -> tuple[int, str, float]:
    t0 = time.time()
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out, code = (p.stdout + p.stderr), p.returncode
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        out += f"\n[stage_gate] timed out after {timeout}s"
        code = 124
    return code, out, round(time.time() - t0, 2)


def tail(text: str, n: int = 20) -> str:
    return "\n".join(text.rstrip().splitlines()[-n:])


def cmd_run(args) -> int:
    repo = Path(args.repo).resolve()
    stages = read_stages(repo / args.stages)
    by_id = {s[0]: s for s in stages}
    if args.stage not in by_id:
        print(f"unknown stage {args.stage!r}; known: {', '.join(by_id)}", file=sys.stderr)
        return 2
    commit = git(repo, "rev-parse", args.commit)
    rows = read_ledger(repo)
    earlier = [s for s in passed_ids(rows) if s != args.stage and s in by_id]
    attempt = 1 + sum(1 for r in rows if r.get("role") == "primary" and r["stage"] == args.stage and r["exit"] != 0)

    work = Path(tempfile.mkdtemp(prefix="stage-gate-"))
    try:
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(repo), str(work / "src")], check=True)
        src = work / "src"
        subprocess.run(["git", "-C", str(src), "checkout", "-q", commit], check=True)
        results = []
        for role, sid in [("primary", args.stage)] + [("regression", s) for s in earlier]:
            code, out, secs = run_cmd(by_id[sid][2], src, args.timeout)
            results.append((role, sid, code, out, secs))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    ledger_path(repo).parent.mkdir(parents=True, exist_ok=True)
    with ledger_path(repo).open("a", encoding="utf-8") as fh:
        for role, sid, code, _out, secs in results:
            fh.write(json.dumps({
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "stage": sid, "role": role,
                "for_stage": args.stage, "commit": commit[:12], "cmd": by_id[sid][2],
                "exit": code, "seconds": secs,
            }) + "\n")

    bad = [r for r in results if r[2] != 0]
    if not bad:
        print(f"PASS {args.stage}")
        for role, sid, code, _o, secs in results:
            print(f"RAN: {by_id[sid][2]} -> exit {code} ({secs}s, {role} {sid})")
        print(f"REGRESSION: {', '.join(earlier) if earlier else 'none yet'}")
        print(f"COMMIT: {commit[:12]}")
        return 0
    role, sid, code, out, _secs = bad[0]
    print(f"FAIL {args.stage} (attempt {attempt} of 3)")
    print(f"RAN: {by_id[sid][2]} -> exit {code} ({role} {sid})")
    print("OUTPUT:")
    print(tail(out))
    print(f"SUSPECT: {'regression in earlier stage ' + sid if role == 'regression' else 'unknown'}")
    print(f"COMMIT: {commit[:12]}")
    return 1


def cmd_status(args) -> int:
    repo = Path(args.repo).resolve()
    stages = read_stages(repo / args.stages)
    rows = read_ledger(repo)
    ok = set(passed_ids(rows))
    tries: dict[str, int] = {}
    for r in rows:
        if r.get("role") == "primary":
            tries[r["stage"]] = tries.get(r["stage"], 0) + 1
    print(f"{'stage':<8} {'state':<7} {'runs':>4}  goal")
    for sid, goal, _cmd in stages:
        state = "pass" if sid in ok else ("fail" if sid in tries else "todo")
        print(f"{sid:<8} {state:<7} {tries.get(sid, 0):>4}  {goal}")
    print(f"passed {len(ok & {s[0] for s in stages})} of {len(stages)}")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("stage")
    s = sub.add_parser("status")
    for p in (r, s):
        p.add_argument("--stages", default=os.environ.get("FACTORY_STAGES", "stages.txt"))
        p.add_argument("--repo", default=".")
    r.add_argument("--commit", default="HEAD")
    r.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args(argv)
    return cmd_run(args) if args.cmd == "run" else cmd_status(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
