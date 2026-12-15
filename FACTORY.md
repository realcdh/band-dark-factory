# FACTORY.md

A four-seat software factory for BAND Desktop. One task per stage goes in; the seats build each stage in its
own folder, review it against the whole specification on a fresh copy, prove it starts in a clean container,
and only then open the next stage. Nobody steers the run.

## Seats

| Seat | Mandate | Owns | Never does |
|---|---|---|---|
| Planner | `mandates/planner.md` | the stage file, the handoffs, the order of stages, RELEASE | writes code, edits tests, says a stage passed |
| Builder | `mandates/builder.md` | the code of the current stage folder, committed | edits the job's checks, starts work without a STAGE handoff, touches a final folder |
| Checker | `mandates/checker.md` | a numbered requirement list written from the spec, and PASS or FAIL from its own run on a fresh copy | trusts the builder's report, writes product code, assigns work |
| Packager | `mandates/packager.md` | the container recipe and run notes of every stage folder, and the clean-start result | changes product code |

Every mandate starts with the `Harness:`, `Model:` and `Effort:` lines the seat runs. The mandates are
generic: what the task needs (paths, fields, codes, commands) reaches the seats only in the handoff the person
dispatches and in the stage file the planner writes from it. `tools/check_mandate.py` checks that
mechanically: `--job <task>` flags any term the task and a mandate share, and `--vocab <file>` flags the
identifiers in a challenge's published vocabulary list.

## How work moves

```
person --task--> Planner --STAGE (full spec)--> Builder, Checker, Packager
                                                  |         |          |
                    Checker writes the requirement list from the spec while the Builder builds
                                                  |
Builder --BUILT (commit)--> Checker  (fresh copy: shipped checks + every earlier stage + requirement list)
                       \--> Packager (clean container build and start of that commit)
Checker --PASS / FAIL--> Planner / Builder        Packager --CLEAN-START ok / fail--> Planner, Builder
Planner: PASS + CLEAN-START ok on the same commit = stage final -> copy folder forward -> next STAGE
Planner --RELEASE--> Packager --DONE (final folders and commits)--> Planner, person
```

Every handoff is a fixed envelope (STAGE, BUILT, PASS, FAIL, BLOCKED, CLEAN-START, RELEASE, DONE), so a
reader of the room, and the export script, can follow the run by its first words. A message mentions only the
seats that must act next; a message that needs no action gets no reply. The STAGE handoff carries the stage's
complete specification, pasted, split into numbered parts when long, because a seat that is pointed at an
earlier message or a file works from a different text than the others.

## How it catches bad work

- **Fresh copy.** `tools/stage_gate.py` clones the builder's commit into a temporary folder and runs the
  stage's command there, then reruns every stage that already passed. Uncommitted files cannot make a stage
  pass, and a later change that breaks an earlier stage is caught on the next BUILT.
- **Spec, not tests.** The shipped checks cover a small part of what is judged. The checker writes its
  requirement list from the specification before it has seen any code, then shows each requirement against
  the running service. An unmet requirement is a FAIL with the sentence quoted, the request sent and the
  answer that came back, so the fix comes back through the room.
- **Clean start.** The packager builds and starts each committed folder the way it will be judged (no
  network while it runs) in parallel with the checker's review. A folder that does not start never becomes
  final, so the next stage is never built on top of it.
- **Folders freeze.** A stage is final only with PASS and CLEAN-START ok for the same commit. Only then does
  the planner open the next specification, and no earlier folder changes after that.
- **Stop rules.** Three failures on one stage go back to the planner, who narrows the handoff to the unmet
  requirements or records the stage as the outcome. A seat that cannot go on posts BLOCKED with the reason; no
  seat asks the person anything after dispatch.

## Design choices and what they cost

| Choice | Why | Cost |
|---|---|---|
| Four seats, one per kind of evidence | plan, code, review and container start are different failures; one seat per failure keeps each verdict independent | more turns than one agent: 22 seat turns against 1 in rehearsal run 3 |
| Checker writes requirements before seeing code | a reviewer who reads the code first tends to check what the code does, not what the spec asks | one extra checker turn per stage, run while the builder works |
| Packager checks every BUILT, not only the last | a folder that does not start counts for nothing, and everything above it is lost | one container build per BUILT |
| Full spec in every handoff | each seat works from the same text; no seat has to search the room | longer messages |
| Fixed envelopes and the silence rule | rehearsal runs 1 and 2 lost turns to acknowledgements and missed mentions | none measurable |
| Stop processes by id only | rehearsal run 3: a stop-by-name could kill another seat's server | none |
| One check at a time | parallel container checks on one machine time out on load | reviews wait for each other |

## Runtimes and models

- BAND Desktop: four seats made with **New agent**, named Planner, Builder, Checker and Packager, each with its
  mandate linked as the Instructions file, the Claude Code runtime, the model on the `Model:` line, a
  permission mode that does not ask, and the result repository as the working directory.
- Open-weight option: the same mandates run on the OpenCode runtime with an open-weight coding model
  (`headless/seats.toml` holds the settings, `headless/seats.py` the band-sdk 9.3.1 runner). A seat on that
  runtime is not counted by the event's usage tool, so its model, tokens and spend go in the table below.
- Every seat runs the same model, so the run measures the factory's design, not a mix of models.

## Stand it up

1. `python3 tools/new_result_repo.py <absolute path>` makes a fresh result repository with these mandates and
   this file, and nothing under any stage folder.
2. Create the four seats in BAND Desktop as above, add them to one new room, and confirm each seat answers a
   direct `@handle` message.
3. Dispatch one task message to the Planner that names: the result repository path, the specification of
   each stage in order, the command that checks a stage, the command that checks a clean start, and the
   review notes folder. From then on send nothing until DONE.
4. Download the full room as `room.json`, write `usage.json` with the event's usage tool, and push.

## What we tried that failed

Rehearsal on a four-stage job we wrote ourselves, before kick-off (`rehearsal/RESULTS.md`, raw logs in
`rehearsal/results/`). Same small model in every seat, local stand-in room.

| Run | Seat turns | Seat time | Held-out checks | End | What it taught |
|---|---|---|---|---|---|
| single agent | 1 | 45 s | 8 / 8 | done | the baseline to beat on time |
| v1 | 17 | 548 s | 7 / 8 | stopped before DONE | BUILT needs a commit; checker must mention the packager |
| v2 | 18 | 827 s | 8 / 8 | stuck before RELEASE | silence rule; start tool must export the port |
| v3 | 22 | 885 s | 8 / 8 | DONE, untouched | stop processes by id only (v3.1) |

v4 (these mandates) follows the published event guide: one folder per stage copied forward, the full spec in
every handoff, the checker's requirement list from the spec, and a stage final only after review and clean
start agree on one commit. Token spend was not measured in rehearsal; the judged run reports it below.

## The judged run

Filled in from the judged room and `usage.json` after the run: stages reached, seat turns and time per stage,
tokens and spend per model, each FAIL the checker raised and what changed after it.

## What we reused

Built before the run: the four mandates, `tools/` (mandate check, stage gate, clean start, room export, fresh
result repository), `headless/seats.py`, and the rehearsal kit in `rehearsal/`. Reused: BAND Desktop and
band-sdk (BAND), Claude Code, OpenCode, Python's standard library, pytest. The rehearsal job and its tests are
ours and are not part of any submitted service.

## What breaks without the room

The seats share nothing but the room and the repository. Without the room there is no STAGE for the builder
to start on, no BUILT for the checker and packager to verify, no PASS or CLEAN-START for the planner to advance
on, and no record a judge can replay.
