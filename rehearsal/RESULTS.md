# Rehearsal results (before kick-off, 10–12 December 2026)

The real task is secret until about two days before kick-off, so we rehearsed on a job we wrote
ourselves (`job.md`): a four-stage HTTP service with visible stage tests (`starter/tests/`) and
eight held-out checks (`judge_tests/test_judge.py`) that no seat ever saw.

## Setup

- Room: `local_room.py`, a file-backed stand-in that keeps BAND's one routing rule (a message
  reaches a seat only when it mentions that seat). The router only delivered messages; it never
  wrote one, edited one, or picked a seat out of turn.
- Seats: one model for every seat, a small hosted Claude model (Haiku), because no open-weight
  key was available on rehearsal day. Each seat turn started fresh and got its brief from
  `seat_brief.py` (mandate + its slice of the room + new messages), the way a BAND seat is
  rehydrated from the room.
- Baseline: the same model as a single coding agent, given the same job in one prompt.
- Measured on the final commit of each run: the four stage commands (3 repeats), the held-out
  checks, and `tools/clean_start.py` with outbound network denied.

## Numbers

| Run | Mandates | Seat turns | Seat time | Visible stages | Held-out checks | Clean start | End state |
|---|---|---|---|---|---|---|---|
| Single agent | none | 1 | 45 s | 4 / 4 | 8 / 8 | ok | done |
| Factory run 1 | v1 | 17 | 548 s | 4 / 4 | 7 / 8 | ok | RELEASE posted, DONE not reached (stopped) |
| Factory run 2 | v2 | 18 | 827 s | 4 / 4 (+ stage 5 built) | 8 / 8 | ok when PORT is set; the packager's call left it unset | stuck before RELEASE (stopped) |
| Factory run 3 | v3 | 22 | 885 s | 4 / 4 (split into 5 stages) | 8 / 8 | ok at every PASS and at RELEASE | DONE posted, nobody touched the run |

Seat time is the sum of the seat turns' wall time. Run 3 (12 December) used a fresh workspace and
the same job; one planner turn took 162 s because the rehearsal seat spent time on tools a BAND
seat does not have, so 885 s is an upper bound for that run. Run 1's failed held-out check was a non-JSON
501 for an unsupported method. In run 2 the checker's PROBES line found the same gap at stage 1,
the planner turned it into stage 5, and the held-out check passed.

## What this says

- Run 3 is the protocol result we wanted from the v3 fixes: STAGE → BUILT → PASS → CLEAN-START
  for every stage, RELEASE from the planner, DONE from the packager, with no stalls. The silence
  rule held (no acknowledgement-only messages), and the packager's start check passed at every
  PASS once the tool exported PORT. The planner split the job's last stage into two smaller ones on
  its own (stages 4 and 5 run the two halves of the stage-4 test file).

- On a task this size, with visible tests and a capable model, the factory did not beat a single
  agent on stages passed; it cost 12–18 times the seat time. The factory's value has to come from
  what a single agent skips: independent re-runs on a clean copy, probes outside the tests, and a
  start check with no network. Run 2 shows the probe path working end to end.
- Most lost turns were protocol defects, not coding defects. Each one became a mandate or tool fix:

| # | Run | What happened | Fix |
|---|---|---|---|
| 1 | 1 | Builder's BUILT had no commit hash; checker failed it by its own rule | `COMMIT:` line in the BUILT envelope (v2) |
| 2 | 1 | Packager waited for a PASS that the checker never addressed to it | Checker mentions the packager on PASS (v2) |
| 3 | 1, 2 | Seats woke other seats by writing @names inside notes | Mention rule in every mandate (v2) |
| 4 | 1 | Checker told the builder to start the next stage | Checker never assigns work (v2) |
| 5 | 1 | Builder started stage 4 on the checker's hint, then got the planner's STAGE 4 | Builder starts only on STAGE; repeat STAGE gets a re-sent BUILT (v2) |
| 6 | 1 | Run 1 passed a non-JSON 501 the tests never touched | Checker PROBES; planner turns a broken probe into a stage (v2) |
| 7 | 2 | Builder posted "no action" notes, costing two extra turns | Silence rule: no reply when no action is needed (v3) |
| 8 | 2 | Checker and packager called the clean-start tool without PORT, so the ready check failed three times and blocked RELEASE | Tool always exports PORT=<port> (v3); checker never runs the start check (v3) |
| 9 | 3 | A builder stopped its probe server with a stop-by-name command that could have hit another seat's server | Builder and checker stop only the process ids they started (v3.1) |

## Not yet measured

- v3.1 mandates (one line added after run 3) in a full run.
- Open-weight small models (the prize track): needs a provider key or a local model server.
- A real BAND room: needs a BAND account; the SDK seat runner (`headless/seats.py`) and the
  mandates are ready for it.
- Docker mode of `clean_start.py`: Docker is not installed on the rehearsal machine; the sandbox
  mode (macOS `sandbox-exec`, outbound denied) was used instead.

Raw records: `results/run1_*`, `results/run2_factory_v2/`, `results/run3_factory_v3/` (room transcript, room JSON, stage
ledger, git log) and the mandate versions in `results/mandates_v1/`, `results/mandates_v2/`, `results/mandates_v3/`.
