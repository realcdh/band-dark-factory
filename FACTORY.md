# FACTORY.md

A four-seat software factory for BAND. One job goes in; the seats plan it into stages, build each
stage, prove it on a clean copy, and prove the service starts with no network. Nobody steers the run.

## Seats

| Seat | Mandate | Owns | Never does |
|---|---|---|---|
| Planner | `mandates/planner.md` | the stage file: one line per stage with its acceptance command | writes code, edits tests, says a stage passed |
| Builder | `mandates/builder.md` | the code change for one stage, committed | edits the job's tests, starts work without a STAGE message |
| Checker | `mandates/checker.md` | PASS or FAIL, from its own run of the stage gate on a fresh clone | trusts the builder's report, assigns work |
| Packager | `mandates/packager.md` | the container recipe and the clean-start result | changes product code |

Seats can share a runtime and a model. The mandates are generic: task detail (paths, fields,
codes, commands) lives only in the job message and in the stage file the planner writes from it.
`tools/check_mandate.py --job <job> mandates/*.md` checks that mechanically before each run.

## How work moves

```
person --job--> Planner --STAGE--> Builder --BUILT--> Checker --PASS--> Planner (next STAGE)
                   ^                  ^                  |   \--PASS--> Packager (early start check)
                   |                  +------FAIL--------+
                   +--------- FAIL x3 / BLOCKED ---------+
Planner --RELEASE--> Packager --CLEAN-START ok / DONE--> Planner, person
```

Every handoff is a fixed envelope (STAGE, BUILT, PASS, FAIL, BLOCKED, RELEASE, CLEAN-START,
DONE), so a reader of the room, and the export script, can follow the run by its first words.
A message mentions only the seat that must act next; a message that needs no action gets no reply.

## Gates

- Stage gate (`tools/stage_gate.py`): clones the commit into a temporary folder, runs the stage's
  command, reruns every stage that already passed, appends to `.factory/ledger.jsonl`. Uncommitted
  files cannot make a stage pass.
- Probes: after a green gate the checker sends one request per new entry point that the tests do
  not cover and reports what came back. The planner turns a broken one into a stage.
- Clean start (`tools/clean_start.py`): clones the commit, `docker build --network none` and
  `docker run --network none`, readiness checked inside the container. Without Docker it falls
  back to `sandbox-exec` (macOS) or `unshare -rn` (Linux) and says so in its report.

## Stop rules

- Three failures on one stage go back to the planner, who splits or reorders it.
- A seat that cannot go on without a person posts BLOCKED with the reason; it never waits.
- The run ends when the packager posts DONE after RELEASE, or when the planner lists what is left
  under KNOWN GAPS.

## Runtimes and models

- BAND Desktop: four agents made with **New agent**, each with its mandate linked as the
  Instructions file, runtime OpenCode (open-weight models) or Claude Code, permission mode that
  does not ask, so nobody has to approve during the run.
- Headless (`headless/seats.py`, band-sdk 9.3.1): the same mandates passed as `custom_section`,
  OpencodeAdapter with `approval_mode="auto_accept"` and `question_mode="auto_reject"`.
- Model per seat: the same open-weight coding model for every seat (default in
  `headless/seats.toml`: Qwen3-Coder through OpenRouter; Qwen3-Coder 30B-A3B as the cheaper
  fallback). One model everywhere keeps the run about the factory's design, not a model mix.

## What we built before kick-off, and what we reused

The event allows designing the band before kick-off and reusing earlier tools if declared.
Built before kick-off: the four mandates, `tools/` (mandate check, stage gate, clean start, room
export), `headless/seats.py`, and the rehearsal kit in `rehearsal/`. Reused: band-sdk (BAND),
OpenCode, Python's standard library, pytest. The rehearsal job and its tests are ours and are not
part of the submitted service.

## Evidence so far

Three rehearsal runs and a single-agent baseline on our own four-stage job: see
`rehearsal/RESULTS.md`. Short version: the single agent matched the factory on stages and was
much faster; the factory's checker probes found a gap the tests missed in run 2. Run 3, with the
v3 mandates, was the first to go from the job to DONE with nobody touching it: 22 seat turns,
all visible stages and all eight held-out checks green, clean start ok. Nine defects found in the
runs are fixed in the current mandates and tools.

## What breaks without the room

The seats share nothing but the room and the repository. Without the room there is no STAGE for
the builder to start on, no BUILT for the checker to verify, no PASS for the planner to advance
on, and no record a judge can replay. The room export (`room-export/`) is that record.
