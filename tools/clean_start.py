#!/usr/bin/env python3
"""Prove a service starts from a clean checkout with no network.

Usage:
  python3 tools/clean_start.py --port PORT [--start CMD] [--ready CMD] [--wait SEC]
                               [--repo DIR] [--commit REV] [--mode auto|docker|sandbox|unshare]

Steps:
  1. Clone <repo> at <commit> into a temporary folder, so only committed files count.
  2. docker mode (default when docker is on PATH and the checkout has a Dockerfile):
     `docker build --network none`, then `docker run --network none`; readiness is checked
     inside the container. This is the check the hackathon page describes.
     sandbox mode (macOS without docker): run <start> under sandbox-exec with all outbound
     network denied except loopback, then check readiness from the host.
     unshare mode (Linux without docker): run <start> under `unshare -rn` (no network at all),
     readiness checked inside the same namespace.
  The service always gets PORT=<port> in its environment, so a start command that reads PORT
  and the readiness check agree on the port without the caller repeating it.
  3. Ready = <ready> exits 0, or, without --ready, the port accepts a TCP connection and the
     process is still alive after --wait seconds.

Prints a CLEAN-START block in the packager's message shape. Exit 0 = ok, 1 = fail, 3 = this
machine cannot run the check (reported as BLOCKED, never as ok). Standard library only.
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SANDBOX_PROFILE = """(version 1)
(allow default)
(deny network-outbound)
(allow network-outbound (remote ip "localhost:*"))
(allow network-outbound (remote unix-socket))
"""


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def report(state: str, ran: list[str], build_net: str, run_net: str, log: str) -> None:
    print(f"CLEAN-START {state}")
    for r in ran:
        print(f"RAN: {r}")
    print(f"BUILD-NETWORK: {build_net}")
    print(f"RUN-NETWORK: {run_net}")
    print("LOG:")
    print("\n".join(log.rstrip().splitlines()[-20:]) or "(empty)")


def wait_ready(check, wait: int, alive) -> bool:
    deadline = time.time() + wait
    while time.time() < deadline:
        if not alive():
            return False
        if check():
            return True
        time.sleep(1)
    return False


def docker_mode(src: Path, a) -> int:
    tag = "factory-clean-start:latest"
    name = f"factory-clean-start-{int(time.time())}"
    ran = []
    b = subprocess.run(["docker", "build", "--network", "none", "-t", tag, str(src)], capture_output=True, text=True)
    ran.append(f"docker build --network none -> exit {b.returncode}")
    if b.returncode != 0:
        report("fail", ran, "none", "none", b.stdout + b.stderr)
        return 1
    r = subprocess.run(["docker", "run", "-d", "--network", "none", "-e", f"PORT={a.port}", "--name", name, tag],
                       capture_output=True, text=True)
    ran.append(f"docker run -d --network none -> exit {r.returncode}")
    try:
        def alive() -> bool:
            st = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name], capture_output=True, text=True)
            return st.stdout.strip() == "true"

        probe = a.ready or (
            f"python3 -c \"import socket;socket.create_connection(('127.0.0.1',{a.port}),2)\" 2>/dev/null"
            f" || (command -v nc >/dev/null && nc -z 127.0.0.1 {a.port})"
        )

        def check() -> bool:
            return subprocess.run(["docker", "exec", name, "sh", "-c", probe], capture_output=True).returncode == 0

        ok = wait_ready(check, a.wait, alive) if r.returncode == 0 else False
        ran.append(f"ready check inside container -> {'ok' if ok else 'fail'}")
        logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
        report("ok" if ok else "fail", ran, "none", "none", logs.stdout + logs.stderr)
        return 0 if ok else 1
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def process_mode(src: Path, a, wrapper: list[str], label: str) -> int:
    if not a.start:
        report("BLOCKED", [], "n/a", "none", f"{label} mode needs --start")
        return 3
    log_path = src.parent / "service.log"
    with log_path.open("w") as log:
        env = dict(os.environ, PORT=str(a.port))
        proc = subprocess.Popen(wrapper + ["sh", "-c", a.start], cwd=src, stdout=log, stderr=subprocess.STDOUT, env=env)
    ran = [f"{label}: {a.start} (pid {proc.pid})"]
    try:
        if a.ready:
            def check() -> bool:
                return subprocess.run(["sh", "-c", a.ready], cwd=src, capture_output=True).returncode == 0
        else:
            def check() -> bool:
                return port_open(a.port)
        ok = wait_ready(check, a.wait, lambda: proc.poll() is None)
        if ok and not a.ready:
            time.sleep(min(5, a.wait))
            ok = proc.poll() is None
        ran.append(f"ready check -> {'ok' if ok else 'fail'}")
        report("ok" if ok else "fail", ran, "n/a (no image build in this mode)", "outbound denied, loopback only",
               log_path.read_text(errors="replace"))
        return 0 if ok else 1
    finally:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()


def unshare_mode(src: Path, a) -> int:
    """Linux: start and probe inside one network namespace that has loopback only."""
    if not a.start:
        report("BLOCKED", [], "n/a", "none", "unshare mode needs --start")
        return 3
    probe = a.ready or f"python3 -c \"import socket;socket.create_connection(('127.0.0.1',{a.port}),2)\""
    script = (
        "ip link set lo up 2>/dev/null || true\n"
        f"( PORT={a.port} {a.start} ) > service.log 2>&1 &\n"
        "pid=$!\n"
        f"for i in $(seq {a.wait}); do\n"
        "  kill -0 $pid 2>/dev/null || { echo NOT-ALIVE; exit 1; }\n"
        f"  if {probe} >/dev/null 2>&1; then sleep 5; kill -0 $pid 2>/dev/null && {{ echo READY; kill $pid; exit 0; }}; exit 1; fi\n"
        "  sleep 1\n"
        "done\n"
        "kill $pid 2>/dev/null; exit 1\n"
    )
    p = subprocess.run(["unshare", "-rn", "sh", "-c", script], cwd=src, capture_output=True, text=True)
    log = (src / "service.log").read_text(errors="replace") if (src / "service.log").exists() else ""
    ok = p.returncode == 0
    report("ok" if ok else "fail", [f"unshare -rn: {a.start} -> {p.stdout.strip() or p.returncode}"],
           "n/a (no image build in this mode)", "none (loopback only)", log + p.stderr)
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--start", help="start command (process modes; docker mode uses the image CMD)")
    ap.add_argument("--ready", help="readiness command; exit 0 = ready")
    ap.add_argument("--wait", type=int, default=30)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--mode", default="auto", choices=["auto", "docker", "sandbox", "unshare"])
    a = ap.parse_args(argv)

    work = Path(tempfile.mkdtemp(prefix="clean-start-"))
    try:
        src = work / "src"
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(Path(a.repo).resolve()), str(src)], check=True)
        subprocess.run(["git", "-C", str(src), "checkout", "-q", a.commit], check=True)
        mode = a.mode
        if mode == "auto":
            if shutil.which("docker") and (src / "Dockerfile").exists():
                mode = "docker"
            elif shutil.which("sandbox-exec"):
                mode = "sandbox"
            elif shutil.which("unshare"):
                mode = "unshare"
            else:
                report("BLOCKED", [], "n/a", "n/a", "no docker, sandbox-exec or unshare on this machine")
                return 3
        if mode == "docker":
            return docker_mode(src, a)
        if mode == "sandbox":
            prof = work / "deny-net.sb"
            prof.write_text(SANDBOX_PROFILE)
            return process_mode(src, a, ["sandbox-exec", "-f", str(prof)], "sandbox-exec")
        return unshare_mode(src, a)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
