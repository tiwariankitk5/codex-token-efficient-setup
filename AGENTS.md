# AGENTS.md — AgentOptimizer

Working notes for agents (human or AI) contributing to this repository.
Read `README.md`, `docs/ARCHITECTURE.md` and `docs/RELEASE_STATUS.md` first.
The durable handoff for the current work is `docs/HANDOFF.md`.

## What this is

A local-first, standalone coding-agent optimization skill with an optional
deterministic Python controller (`agent_optimizer/`). No database, no
mandatory model API, no MCP gateway, no background service. The legacy
Windows Codex setup guide in `README.md` remains supported.

## Rules

- **Local-first.** The controller makes no network calls itself (guarded by
  `tests/test_optimizer_baseline.py::test_no_network_imports`), no background
  collection, no telemetry export. The controller reads local session data
  only on explicit request. That guard is a regression heuristic, not proof
  of offline execution: a program can reach the network without importing
  the blacklisted modules, and executables resolved from `PATH` and child
  processes remain trust boundaries (see `docs/THREAT_MODEL.md` §6).
- **No live model calls without explicit authorization.** Two code paths
  launch a model, both only when `execute=True` (the default is
  `execute=False`, plan only): `agent_optimizer/launcher.py::run_task` and
  `agent_optimizer/experiment.py::execute_arm` (via `run_experiment`). The
  manifest field `model_calls_authorized` is metadata, not enforcement —
  enforcement is the `execute=False` default plus the native-executable and
  flag checks. Never run a paid benchmark or a live campaign on a guess.
- **No savings claims without paired evidence.** Three pairs are a smoke
  test only; promotion needs >= 20 comparable successful pairs (see
  `docs/BENCHMARK_PROTOCOL.md` on the benchmark branches). Never present a
  test count as production readiness.
- **Preserve user configuration.** Never modify the user's `config.toml`,
  `hooks.json`, skills or host settings. Installs are explicit dry-run or
  apply with exact-copy rollback (`agent_optimizer/install.py`).
- **Keep the baseline reproducible.** The suite is `unittest`-only,
  stdlib-only and deterministic, and runs without network access (no network
  imports in the tree, per the guard above; that guard is a heuristic, not
  proof — see `docs/THREAT_MODEL.md` §6). Do not add a network or
  third-party dependency to the baseline without a recorded decision.

## Commands

```bash
python -B -m unittest discover -s tests -v   # full suite (121 tests at main 6fcf8298)
python -m agent_optimizer --help             # CLI subcommands (offline)
python -B tools/usage_analyzer.py --latest 3 --per-file
```

Python 3.11+ required (CI tests 3.11 and 3.12 on Windows, Linux, macOS).
`pytest` is not required.

## Workflow

- Work on a feature branch off `main`. Never push directly to `main`,
  never force-push, never merge your own PR.
- One PR per issue; link the issue in the PR body.
- Report actual test results and the commit SHA in the PR. Include real CI
  evidence and remaining blockers; do not claim more than CI shows.
- Respond to reviewer comments on the PR; do not dismiss them silently.
- The GitHub App used by automation lacks the `workflows` permission, so
  `.github/workflows/*` cannot be updated through the API — workflow
  changes need the owner to apply them via the GitHub web UI (or grant the
  permission). Say so in the PR when a workflow change is included.

## Files

- `skills/agent-optimizer/SKILL.md` — the standalone skill (start here).
- `agent_optimizer/` — optional deterministic controller (stdlib only).
- `docs/ARCHITECTURE.md` — architecture in one page.
- `docs/RELEASE_STATUS.md` — what is implemented, partial, pending.
- `docs/BASELINE_AUDIT.md` — the reproducible-baseline audit (issue #2).
- `docs/THREAT_MODEL.md` — threat model for telemetry, rollback, untrusted
  inputs and subprocess execution.
- `docs/HANDOFF.md` — current task status, evidence, decisions, next steps.
