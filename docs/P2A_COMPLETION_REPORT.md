# P2A Completion Report — Controlled Benchmark Execution Infrastructure and Preflight Verification

**Date:** 2026-12-06
**Branch:** `feature/p2-benchmark-runner`
**Base:** reviewed P1 branch `feature/p1-measurement` at `05d227ded8f77352bc21790c99123d04c5a2426c`
**P2A implementation commit:** `9f1ca9966f7b7192592a4b8421f00f77a220724b` (this report was completed in a follow-up commit on the same branch — see git log for the head commit)
**Status:** P2A complete. Not merged into `main`. No paid model calls were executed. No live benchmark campaign was run. The live pilot is prepared but **not executed**. No token savings are claimed.

## 1. Independent P1 verification (full report: `docs/P1_VERIFICATION_REPORT.md`)

The P1 implementation, committed diff, tests and documentation were independently re-inspected (diff `69947aa..05d227d`, direct execution, hand-checks of the verifiers against the fixture and golden solutions). Seven confirmed defects were found and fixed before P2A work began:

| ID | Severity | Defect | Fix |
|---|---|---|---|
| V-P1-01 | High | Promotion gate hid regressions for pairs with missing token data | `feedback.evaluate_pairs` counts regressions and success rates from the success fields of every pair that passed the control checks, before `compare_runs`; reports both success rates, the gap, and the 10-point non-inferiority margin |
| V-P1-02 | High | `from_usage_analyzer` carried a multi-session cumulative snapshot sum as observed tokens | Totals carried over only for exactly one session with no counter decrease; otherwise unavailable |
| V-P1-03 | Medium | Exact duplicate JSONL lines were summed silently | `LiveUsage.duplicate_lines` counted and surfaced on the record (`duplicate_jsonl_lines`); malformed events surfaced too (`malformed_jsonl_events`) |
| V-P1-04 | Medium | Stdlib verifier fallback returned PASS for a test file with no tests | Empty test file fails; a test requiring parameters (pytest fixture/parametrisation) is refused explicitly instead of being called with no arguments |
| V-P1-05 | Medium | Hook/MCP configuration not observably recorded | Runner records existence and size (never contents) of `hooks.json` and `config.toml`; the rest is labelled unknown |
| V-P1-06 | Medium | Workspace-write tasks had no sandbox path (always read-only) | `sandbox` parameter threaded through `native_plan`, `launcher.run_task`, and the `native`/`run` CLI; default stays read-only; `danger-full-access` is rejected |
| V-P1-07 | Medium | Fixture revision was a label, not a resolvable Git revision | Tag `benchmark-fixture-v1` → P1 commit `a5f81958b5e6fddf71cd725467f1e4ef78162c58`; full hash + content hash (`94714915c173bc7713ff5b99b2f7f0576c3984b444b548870dee17cbe68d89e1`) recorded in the workload JSONs and validated by `workload.validate_workload` |

Verified as correct in P1: native execution injects no optimizer instructions; host configuration is reported from the actual binary/help output; benchmark-control isolation limitations are explicitly documented; reasoning and cached input tokens are not double-counted; verifier outcomes are recorded independently; all failed attempts and timeouts are retained; the statistical promotion gate cannot approve a treatment on successful pairs alone (see V-P1-01); provider prompt-prefix information is never fabricated from local fingerprints; the registered workload and holdout identifiers are valid and disjoint.

## 2. Controlled campaign execution harness (`agent_optimizer/runner.py`)

Extends the P1 campaign infrastructure rather than creating a parallel framework. `run_campaign` / `python -m agent_optimizer run-campaign`:

- Manifest validation, including rejection of unknown fields — no arbitrary commands are ever taken from a manifest.
- Dry-run is the default; live execution requires explicit `authorize=True` (CLI `--authorize`), and the authorization, manifest, and adapter are recorded in `campaign_state.json`.
- Deterministic randomized execution order (seeded shuffle).
- Pinned repository revision (manifest revision must match the workload fixture revision; fixture content hash checked).
- Isolated disposable Git worktrees at the pinned revision, one per task; only campaign-owned worktrees (marker file) are removed, and cleanup failures are recorded instead of deleting user files.
- Read-only and workspace-write tasks routed by the task's `access`, with the sandbox recorded per execution.
- Host-native execution without optimizer prompt injection (the prompt is the task text, verbatim; CP-01 appends a recorded checkpoint instruction).
- Model and agent version recording (`runtime.probe`), unique experiment/task/execution identifiers.
- JSONL telemetry capture, external deterministic verifier execution outside the worktree (the agent's answer is extracted from the JSONL into a harness-owned `answer.txt` for read-only tasks), schema-v2 measurement generation, per-task data-completeness reports.
- Failure and timeout accounting (statuses `success`, `verification_failed`, `timeout`, `process_failed`, `excluded`, `not_run`); failures are retained in the aggregation and never silently re-run.
- Campaign-level result aggregation (`statistics.summarize_attempts`).
- Resume support (`--resume`): completed executions are not repeated; only remaining tasks run.
- User files, existing worktrees, and repository state are preserved (only the campaign's own worktrees are created and removed).

## 3. Budget enforcement

- Maximum model executions: a slot is reserved before launch; the campaign stops when the budget is exhausted. A worktree-creation failure before launch consumes **no** slot.
- Maximum retries: 0 by default; a retry would consume a new slot, and the runner does not retry on telemetry or verification failure.
- Campaign deadline: checked before each task.
- Per-task timeout: the agent process is killed at the timeout.
- Allowed models, allowed task identifiers, allowed workspace paths (worktrees only under `<results_dir>/worktrees`), and maximum concurrency (1, sequential; anything else is rejected) are all enforced by manifest validation.
- No silent second model execution when telemetry collection or verification fails.
- Where spending or quota cannot be observed, no monetary or quota enforcement is claimed; the planner and the runner state this explicitly.

## 4. Benchmark isolation and fingerprints

Recorded per execution, with provenance (requested / observed / verified / unavailable): user-task fingerprint, known instruction-file fingerprints, observable hook configuration (existence/size only, contents never read), observable MCP configuration (existence/size only), agent and model versions, repository revision, starting workspace state, requested reasoning effort (`host_native_default`), observed reasoning effort (`unavailable` for Codex JSONL), and checkpoint fingerprint when applicable. Local fingerprints are never described as provider prompt-prefix hashes. See `docs/BENCHMARK_ISOLATION.md`. Mandatory host security and organizational policies are not bypassed.

## 5. Deterministic end-to-end tests

`tests/test_optimizer_p2_runner.py` (26 tests) uses `tests/fake_agent.py` — a fake coding-agent executable invoked as a real subprocess, with the task on stdin and JSONL on stdout, in a real isolated Git worktree. No network, no real model calls. Covered: successful read-only execution, successful workspace-write execution, incorrect output (verification failure retained), failed verification, agent timeout, nonzero exit code, missing telemetry, malformed JSONL, counter resets, duplicate telemetry, interrupted/resumed campaigns, exhausted execution budgets, unauthorized task identifiers, failed worktree creation, cleanup failure (user files preserved), campaign resume without duplicate execution, deterministic execution order, reproducible measurement records, and fingerprints/isolation recording. The tests verify the actual process lifecycle, telemetry ingestion, external verification, and result persistence.

## 6. Workload quality

All 10 development tasks and 5 holdout tasks were inspected (see `docs/BENCHMARK_WORKLOAD.md` and `docs/WORKLOAD_EXPANSION.md`). Three verifiers were strengthened in P2A (protocol v1.2.0):

- **DEV-06:** now a hidden test asserting the root cause (`calculate_total` and `order_total` both 27.0); a workaround in `orders.py` does not pass.
- **DEV-07:** now `verify_test_generation.py`, which requires the agent's test file to call `format_price(12.5)` and assert `'$12.50'` before running it; a trivially passing test fails.
- **DEV-09:** now a hidden test checking `price_with_tax` behaviour and that `calculate_total` is unchanged; string matching alone was not enough.

Each strengthened verifier was checked by hand: it fails on the fixture and passes on a golden solution, and fails on the corresponding gaming attempt. Known limitations are documented: one task per category (below the protocol's minimum of 3 for category-level reporting); holdout tasks HOLD-01/02/04 duplicate development tasks and must be replaced with distinct tasks before any holdout campaign; DEV-10's checkpoint-reading behaviour is not observable from code; DEV-06's multi-file character is thin; the fixture is small and Python-only. The workload is documented as an initial small-repository **infrastructure** benchmark, not a representation of large-scale software engineering. A later expansion plan for medium and large repositories is in `docs/WORKLOAD_EXPANSION.md`; no expansion experiments were run.

## 7. Live pilot (prepared, NOT executed)

Manifest: `benchmark/campaigns/pilot-dry-run.json`, campaign `PILOT-E00-001`. Exactly two tasks: DEV-01 (read-only navigation) and DEV-05 (workspace-write bug fixing). Maximum model executions: 2. Maximum retries: 0. Maximum concurrency: 1. Purpose: validate infrastructure, not demonstrate optimization savings. Pilot results are kept separate (`benchmark/results/pilot-e00-001/`), not merged into the baseline dataset.

Dry-run verified:

```bash
cd ~/workspace/agentoptimizer-repo
python -m agent_optimizer campaign plan --manifest benchmark/campaigns/pilot-dry-run.json
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/pilot-dry-run.json --results-dir benchmark/results/pilot-e00-001
```

Expected dry-run output: `valid: true`, `dry_run: true`, `execute: false`, execution order `["DEV-01", "DEV-05"]`, limits as above.

**Authorization command (DO NOT EXECUTE without explicit authorization):**

```bash
cd ~/workspace/agentoptimizer-repo
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/pilot-dry-run.json --results-dir benchmark/results/pilot-e00-001 --authorize
```

Expected artifacts: `campaign_state.json`, `campaign_summary.json`, `DEV-01/<execution>.jsonl` + `<execution>.json` + `answer.txt`, `DEV-05/<execution>.jsonl` + `<execution>.json`, and an empty `worktrees/` directory after cleanup. See `docs/PILOT_PROTOCOL.md`.

## 8. Checkpoint experiments (prepared, NOT executed)

CP-00 (native continuation, control) and CP-01 (milestone-based checkpointing) are prepared in the runner (`checkpoint_treatment: "CP-00" | "CP-01"` in a campaign manifest) and in `docs/CHECKPOINT_EXPERIMENT.md`: both arms receive equivalent interruption conditions, task requirements, repository state, and verification criteria; the native host's resume mechanisms are preserved in the control arm; all model calls involved in checkpoint creation, retrieval, verification, and context reconstruction are in the same execution and the same schema-v2 record. CP-02 (context-pressure-triggered) and CP-03 (hybrid) are **not** implemented in P2A and are rejected by the runner, because reliable live context occupancy is not available. No checkpointing experiments were executed.

## 9. Exact files modified

New files:

- `agent_optimizer/runner.py` — controlled campaign execution harness
- `tests/fake_agent.py` — fake coding-agent executable for deterministic e2e tests
- `tests/test_optimizer_p2_runner.py` — P2A tests (26 tests, including P1-fix regression tests)
- `benchmark/campaigns/pilot-dry-run.json` — two-task live pilot manifest (dry-run only)
- `benchmark/verifiers/verify_test_generation.py` — DEV-07 verifier (anti-gaming)
- `benchmark/verifiers/hidden_tests/test_multi_file.py` — DEV-06 hidden test (root cause)
- `benchmark/verifiers/hidden_tests/test_price_with_tax.py` — DEV-09 hidden test (behaviour)
- `docs/P1_VERIFICATION_REPORT.md`, `docs/CAMPAIGN_EXECUTION.md`, `docs/BENCHMARK_ISOLATION.md`, `docs/PILOT_PROTOCOL.md`, `docs/WORKLOAD_EXPANSION.md`, `docs/P2A_COMPLETION_REPORT.md` — this report

Modified files:

- `agent_optimizer/feedback.py` — promotion gate counts regressions/success rates before `compare_runs`
- `agent_optimizer/live.py` — duplicate JSONL lines counted (`duplicate_lines`)
- `agent_optimizer/measurement.py` — `from_usage_analyzer` refuses multi-session sums; `from_live_usage` surfaces duplicate/malformed counts
- `agent_optimizer/native.py`, `agent_optimizer/launcher.py`, `agent_optimizer/__main__.py` — `sandbox` parameter (read-only default, workspace-write only for authorized workspace-write tasks); new `run-campaign` CLI subcommand
- `agent_optimizer/statistics.py` — `summarize_attempts` counts `timed_out` as a timeout
- `agent_optimizer/workload.py` — `fixture_content_hash()` and validation of the fixture revision/content hash
- `benchmark/verifiers/run_pytest.py` — stdlib fallback fails on an empty test file and refuses parameterised/fixture tests
- `benchmark/workload/development.json` — DEV-06/07/09 verifiers strengthened; fixture revision is the full P1 commit hash with a content hash
- `benchmark/workload/holdout.json` — fixture revision is the full P1 commit hash with a content hash
- `docs/BENCHMARK_PROTOCOL.md` — amended to **v1.2.0** (runner, fixture revision, workload quality fixes)
- `docs/BENCHMARK_WORKLOAD.md` — P2A quality inspection and limitations
- `docs/CHECKPOINT_EXPERIMENT.md` — CP-00/CP-01 controlled preparation
- `tests/test_optimizer_p0_native.py` — protocol version assertion updated to 1.2.0

No files were deleted. The Git tag `benchmark-fixture-v1` was created, pointing at the P1 implementation commit `a5f81958b5e6fddf71cd725467f1e4ef78162c58`.

## 10. Tests executed and actual results

Command: `python3 -B -m unittest discover -s tests`

- **Before P2A (reviewed P1 branch): 192 tests, OK.**
- **After P2A: 218 tests, OK** (two consecutive runs, 5.8 s and 5.7 s). The increase is 26 new P2A tests. All deterministic, no network, no model calls.
- One earlier run in this session reported 2 failures; the same suite then passed three consecutive times. The failures occurred while two `unittest discover` invocations overlapped on the same repository (concurrent Git worktree operations contend on worktree locks). This is a test-environment concurrency artefact, not a defect in the runner's sequential behaviour, and it is documented in `docs/CAMPAIGN_EXECUTION.md`: do not run two campaigns against the same repository at the same time.

## 11. Backward compatibility impact

- **Preserved:** all P0/P1 entry points keep their signatures and defaults. The `sandbox` parameter defaults to `read-only` everywhere it was added. `run_campaign` defaults to a dry-run.
- **Changed (intentional):** `feedback.evaluate_pairs` now reports `baseline_success_rate_percent`, `optimized_success_rate_percent`, `success_rate_gap_points`, and `non_inferiority_margin_points`, and can return `DISABLE` for a success-rate gap even when no token-data regression was visible before (this is the V-P1-01 fix, not a behaviour change for well-formed pairs). `from_usage_analyzer` now returns unavailable token fields for multi-session summaries (V-P1-02). The protocol version is 1.2.0.
- **Added (non-breaking):** `run-campaign` CLI subcommand, `agent_optimizer/runner.py`, the fake agent, and the new verifiers.

## 12. Remaining limitations

- No live benchmark has been run; no treatment has evidence for or against it. The pilot is prepared, not executed.
- The workload has exactly one task per category, below the protocol's minimum of 3 per category for category-level reporting.
- Holdout tasks HOLD-01/02/04 duplicate development tasks; they must be replaced with distinct tasks before any holdout campaign.
- Billed cost and quota are unmeasurable from the host JSONL; the runner does not claim monetary or quota enforcement.
- Context occupancy is not observable from the host JSONL here; CP-02 and CP-03 cannot run until a reliable occupancy source is recorded.
- The runner executes sequentially (concurrency 1); concurrent campaigns against the same repository contend on Git worktree operations.
- The real Codex adapter has not been exercised against a live model (that is the pilot's purpose); the end-to-end tests use the fake agent.
- Windows and macOS native execution were not re-verified in P2A; the Codex version checked was codex-cli 0.164.0-alpha.9 on Linux.

## 13. Final acceptance criteria (P2A §10)

- [x] The actual P1 implementation was reviewed (`docs/P1_VERIFICATION_REPORT.md`); 7 confirmed defects were corrected.
- [x] A complete campaign executes against a fake agent without network access (`tests/test_optimizer_p2_runner.py`).
- [x] Execution budgets and authorization gates are tested (dry-run default, unknown-field rejection, unauthorized task IDs, exhausted budgets, reserved slots).
- [x] Failures and timeouts are preserved (statuses retained in the aggregation; cost per successful task is undefined at zero successes).
- [x] External verification works (verifiers outside the worktree; answer extraction from JSONL for read-only tasks).
- [x] Measurement records are reproducible (two independent runs produce identical token records for the same fake agent).
- [x] Isolated worktrees are safely managed (marker-guarded removal; cleanup failures recorded; user files preserved).
- [x] A two-execution live pilot is prepared but not executed (`benchmark/campaigns/pilot-dry-run.json`, `docs/PILOT_PROTOCOL.md`).
- [x] The complete regression suite passes (218 tests, OK).
