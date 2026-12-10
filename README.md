# band-dark-factory

A four-seat coding factory (planner, builder, checker, packager) for the Dark Factory Hackathon on
BAND. The seats hand work to each other in one BAND room, prove every stage on a clean copy of the
repository, and prove the service starts with no network. How it works: [FACTORY.md](FACTORY.md).

## Layout

| Path | What |
|---|---|
| `mandates/` | one standing instruction per seat (generic: no task detail) |
| `tools/check_mandate.py` | flags task detail in mandates; `--job` also checks overlap with the job text |
| `tools/stage_gate.py` | runs a stage's command on a fresh clone, with regression, and logs it |
| `tools/clean_start.py` | clean checkout, no network, does the service come up |
| `tools/export_room.py` | exports a BAND room's full record to `room-export/` |
| `headless/` | SDK seat runner (band-sdk 9.3.1) and per-seat runtime settings |
| `rehearsal/` | our practice job, its tests, the local room stand-in, and the measured results |
| `tests/` | tests for the tools |

## Run the checks (no account needed)

```bash
python3 tools/check_mandate.py --job rehearsal/job.md mandates/*.md
python3 -m pytest -q tests          # needs pytest
```

## Run the factory in BAND Desktop

1. Install BAND Desktop, sign in, and pass `band doctor`.
2. Turn on the runtime you use in Settings > Integrations (OpenCode for open-weight models).
3. Agents > New agent, four times: Planner, Builder, Checker, Packager. Instructions file =
   the matching `mandates/*.md`; working directory = the service repository; a permission mode
   that does not ask.
4. Home > Assign work: paste the job, lead agent Planner. Record the room from this moment.
5. When the run ends: room menu > Download > Full transcript into `room-export/`, or
   `BAND_API_KEY=... python3 tools/export_room.py <room id>`.

## Run the seats headless (SDK)

```bash
uv venv .venv --python 3.14
uv pip install --python .venv/bin/python "band-sdk[opencode]==9.3.1"
cp headless/agent_config.example.yaml agent_config.yaml   # fill in agent IDs and keys; git-ignored
opencode serve --hostname=127.0.0.1 --port=4096            # in the service repository, separate terminal
.venv/bin/python headless/seats.py planner                  # one process per seat
```

## Clean-start check

```bash
python3 tools/clean_start.py --port 8080 --start "python3 -m app" --wait 30
```

Uses Docker (`--network none` for build and run) when it is installed and the checkout has a
Dockerfile; otherwise `sandbox-exec` (macOS) or `unshare -rn` (Linux), and the report says which.

## Secrets

Agent keys live in `agent_config.yaml` and model keys in the runtime's own config; both stay out
of git (`.gitignore`). Nothing in this repository needs a key to run its tests.

## Licence

MIT, see [LICENSE](LICENSE).
