# P1 Completion Report — Measurement Infrastructure and Native Baseline Preparation

**Date:** 2026-12-06
**Branch:** `feature/p1-measurement`
**Base:** reviewed P0 branch `refactor/p0-native-first` at `69947aa` (P0 at `134484e`, verification fixes at `d52ffe3`, hash recorded at `69947aa`)
**P1 implementation commit:** `a5f81958b5e6fddf71cd725467f1e4ef78162c58` (this report was completed in a follow-up commit on the same branch — see git log for the head commit)
**Status:** P1 complete. Not merged into `main`. No paid model calls were executed. No live benchmark campaign was run. No token savings are claimed.

## 1. P0 verification gate (summary; full report in `docs/P0_VERIFICATION_REPORT.md`)

The P0 implementation was independently re-inspected against the committed diff, direct execution of the code, and `codex exec --help` (codex-cli 0.164.0-alpha.9). Three defects were found and corrected **before** P1 started, on `refactor/p0-native-first` (commit `d52ffe3`):

- **V1 (critical, security):** native execution with an explicit effort lost `--sandbox read-only` and `--json` (it delegated to `launch_plan`, whose argv has neither). Fixed by building the argv from the native template in every case; `launch_plan` effort plans are now labelled `complete_execution_argv: False`.
- **V2 (medium):** benchmark-control isolation was overstated. The flags isolate only the user `config.toml`, execpolicy `.rules` files, and session persistence — not AGENTS.md, skills, `hooks.json`, project config, environment variables, or host integrations. The plan now records the exact isolation table, and Claude (no control flags) reports benchmark-control as requested but not effective.
- **V3 (medium):** integration metadata (`automatic_activation: disabled`) could be read as host-level deactivation. The inventory and native plan now state `host_integration_state: "unknown; optimizer does not change host configuration"`.

Verified after the fixes: native prompt verbatim, no automatic prepare/budget/retrieval/memory/effort override, sandbox preserved, ordinary native execution preserves project instructions (not disabled by the optimiser), breaking changes and rollback behaviour as reported in P0, branch/commit/status confirmed, and the test suite at **155 tests, OK** (148 at P0 head + 7 verification-gate tests).

## 2. Exact files modified (P1)

New files:

- `agent_optimizer/measurement.py` — unified telemetry (P1.1)
- `agent_optimizer/fingerprints.py` — cache-aware instrumentation (P1.2)
- `agent_optimizer/control.py` — native control configuration (P1.3)
- `agent_optimizer/workload.py` — workload loader (P1.4)
- `agent_optimizer/statistics.py` — statistical/economic correctness (P1.6)
- `agent_optimizer/campaign.py` — dry-run campaign planner (P1.7)
- `benchmark/workload/development.json` — 10 development tasks (P1.4)
- `benchmark/workload/holdout.json` — 5 holdout tasks, registered before development results (P1.4)
- `benchmark/fixtures/sample_repo/sample_app/__init__.py`, `pricing.py`, `inventory.py`, `orders.py`, `utils.py`, `README.md`, `CHECKPOINT.md`, `tests/test_sample_app.py` — fixture (P1.4)
- `benchmark/verifiers/check_answer.py`, `check_file_contains.py`, `run_pytest.py` — deterministic verifiers (P1.4)
- `benchmark/verifiers/hidden_tests/test_apply_coupon.py`, `test_cancel_order.py` — hidden tests, outside the agent-writable workspace (P1.4)
- `benchmark/campaigns/baseline-dry-run.json`, `holdout-dry-run.json` — dry-run campaign manifests (P1.7)
- `tests/fixtures/telemetry/valid.jsonl`, `malformed.jsonl`, `partial.jsonl`, `duplicated.jsonl`, `reset.jsonl` — deterministic telemetry fixtures (P1.1)
- `tests/test_optimizer_p1_measurement.py` — P1 tests
- `docs/MEASUREMENT_ARCHITECTURE.md`, `docs/TELEMETRY_SCHEMA.md`, `docs/NATIVE_BASELINE.md`, `docs/BENCHMARK_WORKLOAD.md`, `docs/CHECKPOINT_EXPERIMENT.md`, `docs/P1_COMPLETION_REPORT.md` — this report

Modified files:

- `agent_optimizer/__main__.py` — new `measure`, `control`, `campaign`, `workload` subcommands (no model calls in any of them)
- `agent_optimizer/feedback.py` — `CONDITIONAL` now requires ≥20 comparable successful pairs (was ≥3); 3–19 pairs are a smoke test only
- `docs/BENCHMARK_PROTOCOL.md` — amended to **v1.1.0** (checkpoint experiment CP-00–CP-03, benchmark-control isolation table, unified telemetry schema v2, concrete workloads, sample-size guidance, 20 pairs as a provisional minimum, total-tokens rule corrected)
- `tests/test_optimizer_p0_native.py` — protocol version assertion updated from 1.0.0 to 1.1.0 (with the 1.0.0 history retained)

No files were deleted. No module was removed.

## 3. What was built

- **P1.1 Unified telemetry:** `measurement.build_record` (schema v2) with agent/model/version, repository revision, initial workspace state, task/experiment IDs, requested vs observed effort, input/cached/uncached/cache-write/output/reasoning tokens, model requests, turns, tool calls, repeated/failed operations, retries, agent time, measurement overhead, verified outcome, billed and estimated cost, and data completeness/provenance. Missing values are never invented. Reasoning tokens are never added to totals; total tokens are derived only when the reasoning-inclusion question is answered. Cumulative snapshots are never summed (`deduplicate_snapshots`). Cost estimates require an explicit, versioned pricing table.
- **P1.2 Cache-aware instrumentation:** separate SHA-256 fingerprints for the user task, instruction files, tool configuration, checkpoint content, and repository revision; per-turn cache observations from host JSONL only. The provider prompt prefix, cache invalidation events, and (for most hosts) cache-write metrics are recorded as `unavailable` — fingerprints are never labelled as the provider prefix, and no causal cache saving is inferred from cached-input percentages.
- **P1.3 Native control configuration:** `control_config` returns the E00 configuration for ordinary native, benchmark-control, and experimental modes, with the argv, fingerprints, and effective host configuration wherever observable. Unknown host behaviour remains unknown.
- **P1.4 Realistic benchmark workload:** 10 development tasks (one per required category) and 5 holdout tasks (disjoint, registered 2026-12-06, `holdout_not_used`), with a deterministic fixture, deterministic verifiers that fail on the starting fixture and pass on a golden solution, hidden tests outside the agent-writable workspace, and read-only vs workspace-write access rules.
- **P1.5 Checkpoint experiment registration:** protocol v1.1.0 registers CP-00 (native session management), CP-01 (milestone-based), CP-02 (context-pressure-triggered — only when reliable occupancy is observable), and CP-03 (hybrid). The complete lifecycle is measured (creation, maintenance, retrieval, verification, reconstruction, repeated exploration, cached/uncached input, output/reasoning, success, recovery from interruptions, staleness/incorrect information). Checkpoint generation is bounded (≤600 words). More frequent checkpointing is not assumed to help.
- **P1.6 Statistical and economic correctness:** all attempts retained (failures and timeouts included in cost per successful task, which is undefined at zero successes); paired differences with a task-clustered bootstrap CI (deterministic seed); quality non-inferiority (success rate not >10 points below control, no correctness/security regression); sample-size guidance from variability, clustering, and practical effect size. Three pairs are a smoke test; twenty pairs are a provisional minimum, not automatic sufficient evidence.
- **P1.7 Budget protection:** a dry-run campaign planner that validates a manifest (max executions, monetary budget where measurable, max time, max retries, allowed models, allowed task IDs, stop conditions), returns `dry_run: True, execute: False`, and never launches a model. Where spending/quota cannot be observed, it states that limitation rather than promising enforcement. Manifests must be inspected before any live execution.
- **P1.8 Deliverables:** all eight documents listed in §2, deterministic tests, dry-run campaign manifests, task fixtures, and benchmark verification scripts.

## 4. Tests executed and actual results

Command: `python3 -B -m unittest discover -s tests`

- **Before P1 (reviewed P0 branch): 155 tests, OK.**
- **After P1: 192 tests, OK** (0.80 s). The increase is 37 new P1 tests in `tests/test_optimizer_p1_measurement.py`, covering unified telemetry, de-duplication, pricing, fingerprints, per-turn cache, control configuration, workload validity and verifier pass/fail, statistics, the feedback threshold, and the campaign planner.
- No model calls, no network calls, and no paid benchmarks were executed. All tests are deterministic unit tests, most with synthetic fixtures or a temporary copy of the benchmark fixture.
- Verifiers were additionally checked by hand: `run_pytest.py` fails on the starting fixture for `test_pricing_discount` and passes on a golden pricing fix (and for `test_orders_total`); the hidden `test_apply_coupon.py` fails on the fixture and passes after implementing `apply_coupon`; `check_answer.py` passes for the correct file and fails for a wrong one.

## 5. Backward compatibility impact

- **Preserved:** all P0 entry points (`native`, `run`, `prepare`, `optimize`, `plan`, `usage`, `telemetry`, `feedback`, `compare`, `benchmark-run`, etc.) keep their previous signatures and defaults. The legacy normalised telemetry schema v1 remains a compatible entry point.
- **Changed (intentional, P1-required):** `feedback.evaluate_pairs` no longer returns `CONDITIONAL` for 3–19 comparable successful pairs; it returns `INSUFFICIENT_EVIDENCE` with "Smoke test only" until ≥20 pairs. This aligns the code with the protocol (v1.0.0 already said 3 pairs are a smoke test only; the code did not enforce it).
- **Added (non-breaking):** `measure`, `control`, `campaign`, `workload` CLI subcommands; `agent_optimizer/measurement.py`, `fingerprints.py`, `control.py`, `workload.py`, `statistics.py`, `campaign.py`.

## 6. Remaining limitations

- No live benchmark has been run; no treatment has evidence for or against it. The protocol, workloads, and manifests are plans, not results.
- The development workload has exactly one task per category, below the protocol's "minimum 3 tasks per category before a category is reported". Category-level reporting requires more tasks; the current workload supports task-level and pooled reporting only.
- The fixture is small (one package, ~5 modules). Large-repository navigation (protocol category 10) is not represented.
- The holdout workload has 5 tasks, not 10; it is a registration, not yet a full mirror of the development workload.
- Billed cost is unmeasurable from the host JSONL alone; cost per successful task will be `unavailable` unless a billing source is supplied, and estimated cost requires a versioned pricing table that has not been supplied.
- Context occupancy is not observable from the host JSONL observed here; CP-02 cannot run until a reliable occupancy source is recorded.
- `run_pytest.py` falls back to a stdlib test runner when pytest is not installed; the fallback runs `test_*` functions directly and does not support pytest fixtures or parametrisation.
- Windows and macOS native execution were not re-verified in P1; the Codex version checked was codex-cli 0.164.0-alpha.9 on Linux.

## 7. First controlled baseline campaign — precise commands (DO NOT EXECUTE without explicit authorization)

These commands prepare and inspect the campaign only. They make no model calls.

```bash
cd ~/workspace/agentoptimizer-repo
git checkout feature/p1-measurement

# 1. Inspect the control configuration (no model call):
python -m agent_optimizer control codex --benchmark-control

# 2. Inspect the workload (no model call):
python -m agent_optimizer workload development
python -m agent_optimizer workload holdout

# 3. Dry-run plan the baseline campaign (no model call, never launches):
python -m agent_optimizer campaign plan --manifest benchmark/campaigns/baseline-dry-run.json
```

**To execute the campaign (requires separate, explicit authorization):** for each task DEV-01–DEV-10, in randomised order, create an isolated worktree at `benchmark-fixture-v1`, run `python -m agent_optimizer native codex "<task text>" --benchmark-control --execute` once per task (read-only tasks with the read-only sandbox; workspace-write tasks in the isolated worktree only), capture the Codex exec JSONL, run the task's verifier from outside the worktree, then build the record with `python -m agent_optimizer measure --jsonl <session.jsonl> --task-id <DEV-xx> --repository-revision benchmark-fixture-v1`. Maximum 10 model executions, 0 retries, 2 hours. Stop at the first stop condition. Do not run the holdout campaign until the development campaign is complete and the holdout campaign is preregistered.

## 8. Proposed P2 acceptance criteria (not started)

P2 is the first controlled baseline campaign (E00) under the frozen protocol v1.1.0, after explicit authorization. Do not start it in this turn.

1. **Baseline table:** all 10 development tasks attempted once in benchmark-control mode, each with a run manifest, JSONL, verifier outcome, and a schema-v2 measurement record; failures retained.
2. **Prefix-stability instrumentation:** per-turn cache observations and prompt-prefix fingerprints recorded for every baseline task.
3. **No treatment enabled:** no CP or T treatment runs in the baseline campaign; the holdout workload is not touched.
4. **Budget compliance:** ≤10 model executions, ≤2 hours, 0 retries, stop conditions recorded.
5. **Completeness:** data-completeness report per task; missing billed cost reported as `unavailable` with the reason, not estimated.
