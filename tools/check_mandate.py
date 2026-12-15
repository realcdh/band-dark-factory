#!/usr/bin/env python3
"""Flag task-specific detail in seat mandates.

Usage:
  python3 tools/check_mandate.py mandates/*.md
  python3 tools/check_mandate.py --job job.md mandates/*.md

Without --job it reports the five kinds of detail the hackathon rules name or imply:
endpoint paths, HTTP status codes, field names in code, superlatives, and missing sections.

With --job it also runs the "mandate test" from the event page mechanically: every
identifier, path, number, quoted literal and repeated domain word in the job is a term
that must not appear in any mandate. A mandate that shares such a term with the job is
a script for this job, not a factory.

With --vocab it also scans every line for the identifier shapes an event checker uses
(paths, snake_case identifiers, hyphenated ids) and reports any that appear in the given
JSON list of forbidden terms, such as a challenge's published vocabulary file.

Exit code: 0 when there are no findings, 1 otherwise. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

SECTIONS = ["## Owns", "## Picks up work", "## Passes work on", "## Says no when"]

ENDPOINT = re.compile(r"(?<![\w.])/(?:[a-z0-9_.-]+|\{[^}]+\})(?:/(?:[a-z0-9_.-]+|\{[^}]+\}))+/?", re.I)
ENDPOINT_PARAM = re.compile(r"/\{[^}]+\}|/:[a-z_]+", re.I)
STATUS = re.compile(r"\b(?:HTTP\s*[1-5]\d\d|[1-5]\d\d\s+(?:error|status)|status\s*(?:code)?\s*[1-5]\d\d)\b", re.I)
CODE_SPAN = re.compile(r"`([^`]+)`")
FIELD = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$|^[a-z]+(?:[A-Z][a-z0-9]+)+$")
SUPERLATIVE = re.compile(
    r"\b(?:best|worst|fastest|slowest|cheapest|greatest|largest|smallest|simplest|"
    r"cleanest|strongest|most|least|perfect|flawless|world-class|ultimate)\b",
    re.I,
)

# Words that describe how a team works, not what it builds. They may appear in both
# the job and a mandate without making the mandate task-specific.
PROCESS_WORDS = set(
    """
    about above after again against agent agents allowed always another answer before being
    below build builder built change changes check checker checks clean command commands
    commit container could create definition deliver depends describe does done during each
    either every exactly example except files first follow given handle having however input
    inside itself message messages network nothing number other output owns packager passes
    person planner should stage stages start starts state stops system tests their there these
    thing those three through times under until using value values where which while within
    without would write written string strings service services return returns server request
    requests response responses error errors test tested testing local local-only unknown known
    folder folders result results repository specification specifications requirement requirements
    """.split()
)

IDENT = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|\b[a-z]+(?:[A-Z][a-z0-9]+)+\b")
QUOTED = re.compile(r"[\"“']([^\"”'\n]{3,40})[\"”']")
NUMBER = re.compile(r"(?<![\w.])\d{2,}(?![\w.])")
WORD = re.compile(r"[A-Za-z][A-Za-z-]{4,}")


def job_terms(text: str) -> set[str]:
    """Terms that tie a mandate to this job."""
    terms: set[str] = set()
    for m in ENDPOINT.finditer(text):
        terms.add(m.group(0).rstrip("/").lower())
    for m in IDENT.finditer(text):
        terms.add(m.group(0).lower())
    for m in QUOTED.finditer(text):
        q = m.group(1).strip().lower()
        if len(q.split()) <= 4:
            terms.add(q)
    for m in NUMBER.finditer(text):
        terms.add(m.group(0))
    counts = Counter(w.lower().strip("-") for w in WORD.findall(text))
    for w, n in counts.items():
        if n >= 3 and w not in PROCESS_WORDS:
            terms.add(w)
    return terms


# Identifier shapes, lowercased: a path starts a token, then snake_case, then hyphenated ids.
VOCAB_SHAPES = (
    ("endpoint", re.compile(r"(?<![a-z0-9_])/[a-z][a-z0-9_]*(?:[/-][a-z0-9_{}]+)*")),
    ("identifier", re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")),
    ("test id", re.compile(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b")),
)


def vocab_findings(name: str, text: str, vocab: set[str]) -> list[str]:
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        for kind, pat in VOCAB_SHAPES:
            for term in pat.findall(low):
                if term in vocab:
                    out.append(f"{name}:{no}: forbidden {kind}: {term}")
    return out


def check_text(name: str, text: str, terms: set[str]) -> list[str]:
    findings: list[str] = []
    for heading in SECTIONS:
        if not re.search(rf"^{re.escape(heading)}\s*$", text, re.M):
            findings.append(f"{name}:0: missing section: {heading}")
    for no, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        for m in ENDPOINT.finditer(line):
            findings.append(f"{name}:{no}: endpoint path: {m.group(0)}")
        for m in ENDPOINT_PARAM.finditer(line):
            if not ENDPOINT.search(line):
                findings.append(f"{name}:{no}: endpoint parameter: {m.group(0)}")
        for m in STATUS.finditer(line):
            findings.append(f"{name}:{no}: status code: {m.group(0)}")
        for m in CODE_SPAN.finditer(line):
            if FIELD.match(m.group(1).strip()):
                findings.append(f"{name}:{no}: field name in code: {m.group(1)}")
        for m in SUPERLATIVE.finditer(line):
            findings.append(f"{name}:{no}: superlative: {m.group(0)}")
        for t in sorted(terms):
            if re.fullmatch(r"\d+", t):
                hit = re.search(rf"(?<![\w.]){t}(?![\w.])", line)
            elif re.fullmatch(r"[\w-]+", t):
                hit = re.search(rf"\b{re.escape(t)}\b", low)
            else:
                hit = t in low
            if hit:
                findings.append(f"{name}:{no}: term from the job: {t}")
    return findings


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--job", type=Path, help="job message; its specific terms must not appear in mandates")
    ap.add_argument("--vocab", type=Path, help="JSON list of forbidden identifiers (e.g. a challenge vocabulary)")
    args = ap.parse_args(argv)
    vocab = {str(t).lower() for t in json.loads(args.vocab.read_text(encoding="utf-8"))} if args.vocab else set()
    terms = job_terms(args.job.read_text(encoding="utf-8")) if args.job else set()
    findings: list[str] = []
    for f in args.files:
        text = f.read_text(encoding="utf-8")
        findings += check_text(str(f), text, terms)
        if vocab:
            findings += vocab_findings(str(f), text, vocab)
    for line in findings:
        print(line)
    extra = (f", {len(terms)} job terms" if args.job else "") + (f", {len(vocab)} vocabulary terms" if vocab else "")
    print(f"checked {len(args.files)} files{extra}, {len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
