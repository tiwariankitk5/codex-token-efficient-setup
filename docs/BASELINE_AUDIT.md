# Baseline Audit — Issue #2 (Production readiness P0)

**Date:** 2026-12-07
**Base commit:** `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2` (`main`)
**Scope:** reproducible baseline only. No architecture expansion, no live model
calls, no savings claims. Local-first, optional deterministic controller and
legacy Windows workflow preserved.

## 1. Tests — verified

Command (run 2026-12-07 on this machine, Python 3.12.3, Linux):

```bash
python -B -m unittest discover -s tests
```

Result: **121 tests, OK (0.364 s).** All deterministic, offline, no network,
no model calls.

| Item | Finding |
|---|---|
| Test files | 18 files under `tests/` (`test_optimizer_*.py`, `test_task_measure.py`, `test_usage_analyzer.py`) |
| `docs/RELEASE_STATUS.md` claim | "75 tests pass" (Phase 7 line). **Stale: the actual count at `main` is 121.** The 75 figure predates later phases and was never updated. Fixed in this PR: the release status now records the verified 121 with the commit SHA. |
| Network use | None. No test or `agent_optimizer/` / `tools/` module imports `urllib`, `requests`, `socket` or `http.client` (checked by grep and by `tests/test_optimizer_baseline.py::test_no_network_imports`). |
| Third-party dependencies | None. The runtime imports only the Python standard library plus its own package modules (checked by AST scan in `tests/test_optimizer_baseline.py::test_stdlib_only`). `tomllib` is the newest stdlib import, which requires Python 3.11+. |
| Determinism | `agent_optimizer/policy.py::recommend` returns identical results for identical inputs (checked in `tests/test_optimizer_baseline.py::test_policy_recommend_is_deterministic`). Time-dependent code (`budget.py`, `context.py`, `orchestrator.py`) uses `datetime.now(timezone.utc)` only as a default; `budget.py` accepts an injected `now`. No test depends on wall-clock time, randomness without a seed, or network. |
| `pytest` | Not required. The suite is `unittest`-only; `pytest` is absent in this environment and nothing in the suite needs it. |

## 2. CI — gaps found; workflow repair proposed, not present in remote PR

File: `.github/workflows/optimizer-tests.yml` (the only workflow; not duplicated).

**Correction (2026-12-07, review of PR #3):** earlier wording in this
document said the repair was "fixed in this PR". That was wrong. The repair
is **proposed only** — it is not in the remote PR branch, because the
workflow file cannot be pushed through the API (blocker below). The exact
proposed patch is attached as a non-executable document,
`docs/CI_WORKFLOW_PATCH.md`, so the owner can apply it by hand. The blocker
is tracked separately in `docs/HANDOFF.md` ("Blockers").

| Gap | Status |
|---|---|
| No `permissions:` block. The default `GITHUB_TOKEN` permissions depend on repository/org settings and are not necessarily broad write; without an explicit block, though, the job may receive broader permissions than it needs. | **Proposed, not present in remote PR:** `permissions: contents: read` at job level (least privilege). See `docs/CI_WORKFLOW_PATCH.md`. |
| Matrix `fail-fast` unset (defaults to `true`): one platform's failure cancels the others and hides their diagnostics. This already hid Windows diagnostics during the P2B review cycle. | **Proposed, not present in remote PR:** `fail-fast: false`, with a comment that it stays off until CI is green on all platforms. See `docs/CI_WORKFLOW_PATCH.md`. |
| Actions pinned only by major-version tags (`actions/checkout@v4`, `actions/setup-python@v5`). | **Remaining gap (not fixed here):** pinning to commit SHAs needs the SHAs resolving from the tags; recorded as a follow-up, not silently skipped. |
| No concurrency cancellation for superseded PR runs. | Not added: out of scope for the baseline; recorded as a follow-up. |

**Blocker (tracked separately in `docs/HANDOFF.md`):** the Muse GitHub App
installation for this repository lacks the `workflows` permission, so the
workflow file cannot be updated through the GitHub API at all (verified:
`create_or_update_file` on `.github/workflows/optimizer-tests.yml` returns
403 "refusing to allow a GitHub App to create or update workflow ... without
`workflows` permission"). The workflow change in this PR is therefore
**not live until the owner applies it via the GitHub web UI or grants the App
the Workflows permission**. All CI evidence in this PR is from the workflow
as it currently exists on `main`; the repaired workflow has **not** been
tested.

## 3. Packaging

| Item | Finding |
|---|---|
| `setup.py` / `setup.cfg` / `pyproject.toml` / `requirements*.txt` / `MANIFEST.in` | **None exist.** The project is not packaged: it is run from a source checkout (`python -m agent_optimizer ...`). There is nothing to install from PyPI and no dependency list to pin, because the runtime is stdlib-only. |
| Versioning | No package version is declared anywhere. `agent_optimizer/__init__.py` carries no `__version__`. |
| Entry points | CLI is `python -m agent_optimizer` (see `agent_optimizer/__main__.py`, ~35 subcommands). No console-script entry point. |
| Gap | Adding packaging (`pyproject.toml`, version, entry point) is an architecture decision, not a baseline repair. Recorded as a follow-up; not done in this PR. |

## 4. Supported Python versions

| Source | Statement |
|---|---|
| `docs/QUICKSTART.md` | "Requires Python 3.11+ for optional controller" |
| `docs/INSTALLATION.md` | "The optional source CLI requires Python 3.11 or newer" |
| CI matrix | `['3.11', '3.12']` |
| Code | Uses `tomllib` (3.11+) and `X \| Y` annotations; no 3.12-only or 3.13-only syntax observed. |

Consistent: **3.11 is the minimum, 3.11 and 3.12 are tested.** Python 3.13 is
not in the matrix (follow-up, not a baseline defect). The local verification
used Python 3.12.3.

## 5. Runtime adapters

| Item | Finding |
|---|---|
| `agent_optimizer/runtime.py::probe` | Inspects executables for 9 agents (`codex`, `claude`, `gemini`, `copilot`, `opencode`, `cursor-agent`, `windsurf`, `cline`, `roo`). Runs only `--version` / `--help`; no authentication, no model calls. |
| `agent_optimizer/runtime.py::native_executable` | Resolves a native binary and refuses shell shims (`.cmd`/`.bat`/`.ps1`), except the Windows npm Codex package, which is resolved to the vendored `codex.exe` under a path-containment check. |
| `agent_optimizer/runtime.py::launch_plan` | Returns a documented argv or `recommendation_only`; never executes. |
| `agent_optimizer/launcher.py::run_task` | **Does launch a model when `execute=True`** (verified against `main`): runs `codex exec --help` to verify required flags, then `subprocess.Popen` with the prompt on stdin. Gates: `execute=False` by default (returns the plan only); execution requires agent `codex`, a plan argv, explicitly confirmed host effort support, a native executable (shell shims refused), and the `--config`/`--sandbox`/`--json` flags present in `--help`; `--sandbox read-only` is forced; cwd is the validated project root; the child is terminated on exception. |
| `agent_optimizer/adapters.py` | Adapter registry (see file for the current list). |
| `agent_optimizer/experiment.py::execute_arm` / `run_experiment` | A model is launched here when `run_experiment(..., execute=True)` is called. Fixed argv, `--sandbox read-only`, `--ephemeral`, `--ignore-user-config`, `--ignore-rules`, prompt on stdin, bounded timeout, model identifier validated by regex, effort allowlisted. The manifest records `model_calls_authorized: False`; that field is **metadata, not enforcement** — the enforcement is the `execute=False` default plus the native-executable and flag checks, and `run_experiment` sets the field to `True` only inside the `execute=True` path. No live benchmark has been executed under this baseline. |

## 6. Gaps summary

Done in this PR:

- `docs/RELEASE_STATUS.md` stale "75 tests" claim → verified 121 at `6fcf8298`.
- Root `AGENTS.md` added (was absent).
- `docs/HANDOFF.md` added (was absent).
- `docs/THREAT_MODEL.md` added (was absent; `docs/PRIVACY.md` covered only part of it).
- `tests/test_optimizer_baseline.py` added: offline guard, stdlib-only guard, determinism guard, CLI offline smoke test. These are regression heuristics, not proof of offline execution (see `docs/THREAT_MODEL.md` §7).

Proposed, not present in the remote PR (see §2 and `docs/CI_WORKFLOW_PATCH.md`):

- CI `permissions: contents: read` (least privilege).
- CI `fail-fast: false` (full diagnostics per platform).

Remaining (not fixed here, by design):

- Workflow file cannot be pushed via the API (Workflows permission) — owner action required; see §2.
- Actions not pinned to commit SHAs.
- No packaging (`pyproject.toml`, version, entry point).
- Python 3.13 not in the CI matrix.
- No concurrency cancellation for superseded PR runs.
- Live runtime behaviour (actual Codex/Claude execution, host resume, cache effects) remains unverified; the baseline is offline only.
- Production readiness is **not** claimed from the test count alone.
