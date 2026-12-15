"""Tests for the factory's own tools. Run: python3 -m pytest -q tests"""
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(*args, cwd=None):
    return subprocess.run([PY, *args], cwd=cwd, capture_output=True, text=True)


def test_mandates_are_generic_against_the_rehearsal_job():
    mandates = sorted(str(p) for p in (ROOT / "mandates").glob("*.md"))
    r = run(str(ROOT / "tools/check_mandate.py"), "--job", str(ROOT / "rehearsal/job.md"), *mandates)
    assert r.returncode == 0, r.stdout
    assert ", 0 findings" in r.stdout


def test_bad_mandate_is_flagged_with_each_kind():
    r = run(str(ROOT / "tools/check_mandate.py"), str(ROOT / "docs/examples/task-specific.md"))
    assert r.returncode == 1
    for kind in ("endpoint path", "field name in code", "status code", "superlative"):
        assert kind in r.stdout, kind


def _repo(tmp_path, ok_stage2: bool):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "stages.txt").write_text(textwrap.dedent(f"""\
        # id | goal | command
        A | first | {PY} -c "import sys; sys.exit(0)"
        B | second | {PY} -c "import pathlib,sys; sys.exit(0 if pathlib.Path('ok').exists() else 1)"
        open: later work
        """))
    (repo / ".gitignore").write_text(".factory/\n")
    if ok_stage2:
        (repo / "ok").write_text("1")
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
        subprocess.run(["git", *cmd], cwd=repo, check=True)
    return repo


def test_stage_gate_pass_then_regression(tmp_path):
    repo = _repo(tmp_path, ok_stage2=True)
    gate = str(ROOT / "tools/stage_gate.py")
    a = run(gate, "run", "A", cwd=repo)
    assert a.returncode == 0 and a.stdout.startswith("PASS A")
    b = run(gate, "run", "B", cwd=repo)
    assert b.returncode == 0 and "REGRESSION: A" in b.stdout
    s = run(gate, "status", cwd=repo)
    assert "passed 2 of 2" in s.stdout


def test_stage_gate_fail_counts_attempts(tmp_path):
    repo = _repo(tmp_path, ok_stage2=False)
    gate = str(ROOT / "tools/stage_gate.py")
    first = run(gate, "run", "B", cwd=repo)
    second = run(gate, "run", "B", cwd=repo)
    assert first.returncode == 1 and "attempt 1 of 3" in first.stdout
    assert "attempt 2 of 3" in second.stdout


def test_stage_gate_uses_committed_files_only(tmp_path):
    repo = _repo(tmp_path, ok_stage2=False)
    (repo / "ok").write_text("uncommitted")
    r = run(str(ROOT / "tools/stage_gate.py"), "run", "B", cwd=repo)
    assert r.returncode == 1, "an uncommitted file must not make a stage pass"


def test_clean_start_ok_and_fail(tmp_path):
    repo = tmp_path / "svc"
    repo.mkdir()
    (repo / "serve.py").write_text(
        "import os, http.server\n"
        "http.server.ThreadingHTTPServer(('127.0.0.1', int(os.environ['PORT'])),"
        " http.server.SimpleHTTPRequestHandler).serve_forever()\n")
    (repo / "crash.py").write_text("raise SystemExit('boom')\n")
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
        subprocess.run(["git", *cmd], cwd=repo, check=True)
    tool = str(ROOT / "tools/clean_start.py")
    ok = run(tool, "--port", "18765", "--start", f"{PY} serve.py", "--wait", "8", "--mode", "auto", cwd=repo)
    if ok.returncode == 3:
        return  # no isolation mechanism on this machine; the tool says BLOCKED instead of ok
    assert ok.returncode == 0 and ok.stdout.startswith("CLEAN-START ok"), ok.stdout
    bad = run(tool, "--port", "18766", "--start", f"{PY} crash.py", "--wait", "5", cwd=repo)
    assert bad.returncode == 1 and bad.stdout.startswith("CLEAN-START fail")


def test_vocab_scan_flags_a_forbidden_identifier(tmp_path):
    vocab = tmp_path / "vocab.json"
    vocab.write_text('["/widgets", "widget_id", "widget-open"]')
    bad = tmp_path / "bad.md"
    bad.write_text("Harness: x\nModel: y\n## Owns\nReturns widget_id from /widgets.\n## Picks up work\n## Passes work on\n## Says no when\n")
    r = run(str(ROOT / "tools/check_mandate.py"), "--vocab", str(vocab), str(bad))
    assert r.returncode == 1
    assert "forbidden identifier: widget_id" in r.stdout and "forbidden endpoint: /widgets" in r.stdout


def test_mandates_name_harness_and_model():
    import re
    for m in (ROOT / "mandates").glob("*.md"):
        text = m.read_text()
        for field in ("Harness", "Model"):
            assert re.search(rf"(?im)^{field}:\s*\S", text), (m.name, field)


def test_new_result_repo_is_fresh_and_has_no_stage_code(tmp_path):
    dest = tmp_path / "result"
    r = run(str(ROOT / "tools/new_result_repo.py"), str(dest))
    assert r.returncode == 0, r.stderr
    assert (dest / "FACTORY.md").is_file() and len(list((dest / "mandates").glob("*.md"))) == 4
    assert not any(p.name.startswith("stage-") for p in dest.iterdir())
    again = run(str(ROOT / "tools/new_result_repo.py"), str(dest))
    assert again.returncode == 2
