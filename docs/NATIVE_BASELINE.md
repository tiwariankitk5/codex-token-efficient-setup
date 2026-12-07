# Native Baseline — E00 (P1)

**Date:** 2026-12-06
**Branch:** `feature/p1-measurement`
**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.1.0, §4 and §7

## What E00 is

The completely native control against which every treatment is compared. One execution per task, in an isolated worktree and a fresh host session, with the task text verbatim, the host's native reasoning setting, and no optimiser content of any kind.

## How to produce it

```bash
# Inspect the control configuration (no model call):
python -m agent_optimizer control codex
python -m agent_optimizer control codex --benchmark-control

# Preview one native run (no model call):
python -m agent_optimizer native codex "implement the next task"

# Authorize one read-only model run (explicitly authorized only):
python -m agent_optimizer native codex "implement the next task" --execute
```

`control_config` (`agent_optimizer/control.py`) returns the configuration: mode, argv, fingerprints, effective host configuration, and the verification checklist. Ordinary native execution and isolated benchmark-control execution are separate modes; do not confuse them.

## Ordinary native vs benchmark-control

| | Ordinary native | Benchmark-control |
|---|---|---|
| Command | `native codex "<task>"` | `native codex "<task>" --benchmark-control` |
| Argv (Codex) | `codex exec --sandbox read-only --json -` | `codex exec --sandbox read-only --json --ephemeral --ignore-user-config --ignore-rules --skip-git-repo-check -` |
| Prompt | Task verbatim | Task verbatim |
| Reasoning | Host native setting | Host native setting |
| Optimizer guidance | None | None |
| Host config loaded | As normal | User `config.toml` and execpolicy `.rules` files are **not** loaded (see below) |
| Session persisted | As normal | No (`--ephemeral`) |
| Use | Ordinary execution; the E00 arm when isolation is not required | The E00 control arm in a campaign |

## What benchmark-control isolates — and what it does not

Verified in the P0 verification gate from `codex exec --help` (codex-cli 0.164.0-alpha.9; help text only, runtime behaviour not verified by a model run):

- **Isolates:** user `config.toml`, execpolicy `.rules` files, session persistence.
- **Does not isolate:** `AGENTS.md`, installed skills, `hooks.json`, project-level config, environment variables, host-configured integrations (RTK hook, Serena MCP, etc.).

For agents with no control flags (currently every agent except Codex), benchmark-control is reported as requested but not effective (`benchmark_control_effective: False`) and the run is ordinary native execution.

## Security

- `--sandbox read-only` is in the argv in both modes. No P1 command loosens the sandbox, and no command uses `--dangerously-bypass-approvals-and-sandbox` or `--dangerously-bypass-hook-trust`.
- Benchmark-control removes the user's `config.toml`, so any security-relevant setting that lived only in that file does not apply in that mode. Benchmark-control runs are therefore restricted to the control arm, and security criteria are verified by the external verifier, not by the optimiser.
- Project instructions: ordinary native execution does not disable any host instruction. Benchmark-control does not claim to remove `AGENTS.md` — `--ignore-rules` removes execpolicy `.rules` files only.

## Effective host configuration

Recorded wherever observable by `control_config`:

- Agent, host binary path and version (from `probe`).
- User config file path and whether it exists (contents are **not** read).
- Host integration state: `unknown; optimizer does not change host configuration`.
- Host skills and hooks state: `unknown`.

Unknown host behaviour remains unknown. It is never assumed to be off, on, or absent.

## Baseline campaign

The first controlled baseline campaign is preregistered as a dry-run manifest only: `benchmark/campaigns/baseline-dry-run.json` (E00, 10 development tasks, 10 model executions maximum, 0 retries, 2-hour maximum). It does **not** launch a model. See `docs/P1_COMPLETION_REPORT.md` for the exact commands, and do not execute it until explicitly authorized.
