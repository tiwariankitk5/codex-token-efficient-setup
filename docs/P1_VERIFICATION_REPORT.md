# P1 Verification Report

**Date:** 2026-12-06
**Branch verified:** `feature/p1-measurement`
**Head at verification:** `05d227ded8f77352bc21790c99123d04c5a2426c`
**Implementation commit:** `a5f81958b5e6fddf71cd725467f1e4ef78162c58`
**Base:** reviewed P0 branch `refactor/p0-native-first` at `69947aa`
**Method:** independent re-inspection of the P1 diff (`git diff 69947aa..HEAD`), direct execution of the code (no model calls, no paid benchmarks), and hand-checks of the verifiers against the fixture and golden solutions. Every item below was re-checked; five confirmed defects were found and fixed before P2A work began (see §12).

## 1. Native execution does not inject optimizer instructions

**Verified.** P1 added no prompt content: `measurement.py`, `fingerprints.py`, `control.py`, `workload.py`, `statistics.py`, `campaign.py` make no model calls and append nothing to any prompt. `control_config("codex")` returns `optimizer_guidance_added: False`, `added_prompt_characters: 0`, `optimizer_instructions: []`. The P1 CLI subcommands (`measure`, `control`, `campaign`, `workload`) are offline only.

## 2. Effective host configuration is accurately reported

**Verified, with a gap closed in P2A (§12, V-P1-05).** `runtime.probe` returns the binary path, a version parsed from `--version` output, `runtime: version_verified` only when the version command succeeds, and `verified_cli_flags` taken from the actual `--help` output; `reasoning_control` is honestly labelled `cli_override_advertised_model_support_unknown`. `control_config` records the user config file path and existence (contents not read) and host integration state as unknown. What P1 did **not** record was observable hook/MCP configuration: `host_hooks_state` and `host_skills_state` were bare `"unknown"` strings with no observation behind them. P2A records the existence (not contents) of `hooks.json` and the MCP-bearing config file, and labels the rest unknown.

## 3. Native benchmark isolation limitations are explicitly documented

**Verified.** The isolation table (user config.toml, execpolicy `.rules`, session persistence only; not AGENTS.md, skills, `hooks.json`, project config, environment, host integrations) is in `docs/BENCHMARK_PROTOCOL.md` §7 (v1.1.0), `docs/NATIVE_BASELINE.md`, and in the plan itself (`native_plan()["isolation"]` with its help-text basis and version). Claude reports benchmark-control as requested but not effective. No document claims full host isolation.

## 4. Read-only and workspace-write execution preserve sandbox restrictions

**Partially verified — defect found and fixed (V-P1-06).** Read-only execution was correct: the native argv always used `--sandbox read-only`. But **workspace-write tasks could not actually write**: `native_plan` had no sandbox parameter, so a workspace-write task run natively would have run read-only and failed to modify its worktree — or, if an operator worked around it, would have done so outside the recorded plan. Fix (P2A): `native_plan`, `launcher.run_task`, and the `native`/`run` CLI now accept `sandbox="read-only" | "workspace-write"`, defaulting to read-only; `workspace-write` is accepted only for an explicitly authorized workspace-write task in an isolated worktree, and `danger-full-access` is rejected. The campaign runner (§2 of the P2A report) selects the sandbox from the task's `access` field and records it.

## 5. Telemetry: cumulative snapshots, counter resets, duplicates, partial records, failed executions

**Verified, with two defects fixed (V-P1-02, V-P1-03).**

- **Cumulative snapshots:** `tools/usage_analyzer.summarize` sums the latest cumulative snapshot per session and documents that the sum is not unique usage. **Defect V-P1-02:** `measurement.from_usage_analyzer` carried that multi-session sum over as an `observed` token count, which double-counts resumed/duplicated sessions. Fixed: totals are carried over only when exactly one session was scanned with no counter decrease; otherwise the token fields are unavailable.
- **Counter resets:** `usage_analyzer.analyze` counts counter decreases and `summarize` excludes sessions with a decrease; `measurement.deduplicate_snapshots` excludes records preceding a reset (by `turn_index`). Verified by test.
- **Duplicate events:** `LiveUsage` de-duplicates repeated command IDs for redundancy, but **defect V-P1-03:** exact duplicate JSONL lines were summed silently (the duplicated fixture reported `complete_observation: True` with doubled totals and no flag). Fixed: `LiveUsage` now counts `duplicate_lines` and reports them; `from_live_usage` surfaces the count on the record. Duplicates are flagged, not dropped, because two real turns can have identical usage.
- **Partial records:** the partial fixture leaves reasoning/cache-write fields unavailable (verified); `complete_observation` in `LiveUsage.report` means "no malformed/ambiguous/failed/active turn", not "every metric present" — a clarification recorded here, not a defect, because the metrics themselves are `None` with `unavailable` provenance.
- **Failed executions:** failed turns are counted, `complete_observation` is False, and `from_live_usage` records `failed_operations`; the runner retains failed runs as results, never as missing values.

## 6. Reasoning and cached input tokens are not double-counted

**Verified.** `build_record`: uncached = input − cached only when cached ≤ input; `total_tokens` is derived only when `reasoning_included_in_output` is explicitly True/False, otherwise unavailable; `estimate_cost` refuses to price reasoning separately when inclusion is unknown. Tests cover all three branches.

## 7. Verifier outcomes are independently recorded

**Verified, with one defect fixed (V-P1-04).** Verifiers live outside the agent-writable worktree (`benchmark/verifiers/`), hidden tests live outside it too, and the runner records the verifier's exit code and output separately from the agent's own report. **Defect V-P1-04:** the stdlib fallback in `run_pytest.py` returned PASS (exit 0) for a test file containing no `test_*` functions (0 failures). Fixed: an empty test file now fails explicitly. A test requiring parameters (pytest fixture/parametrisation) is now also refused explicitly instead of being called with no arguments, which could have produced a false success from defaulted parameters.

## 8. All failed attempts and timeouts are retained

**Verified in the P1 code, enforced in the P2A runner.** `statistics.summarize_attempts` retains every attempt; cost per successful task is total cost over all attempts ÷ successes, undefined at zero successes. The P2A runner records every execution as `success`, `verification_failed`, `timeout`, `process_failed`, or `excluded` (with a reason), and aggregation never drops a non-excluded attempt.

## 9. Successful-pair filtering and the statistical promotion gate

**Verified, with one defect fixed (V-P1-01).** `statistics.compare_arms` reports all attempts and checks quality non-inferiority (success gap, correctness/security regressions) separately from the paired CI, so a treatment is not judged on successful pairs alone. **Defect V-P1-01 in `feedback.evaluate_pairs`:** regressions were counted only among pairs that passed `compare_runs`. A pair whose token data was missing was rejected and invisible to the regression check, so a treatment that failed and lacked token data could hide its regressions and be promoted on its successful pairs alone. Fixed: regressions and success rates are now counted from the success fields of every pair that passed the control checks, before `compare_runs`; the result now also reports both success rates, the gap, and the 10-point non-inferiority margin explicitly. Verified by hand: 20 successful pairs with lower tokens plus 80 treatment failures without token data now returns `DISABLE` (80 regressions, success gap 80 points).

## 10. Provider prompt-prefix information is never fabricated from local fingerprints

**Verified.** `fingerprints.fingerprint_inputs` and `per_turn_cache` return `provider_prompt_prefix: "unavailable"` with the reason that the provider does not expose it. No code path converts a local fingerprint into a prefix, a cache hit, or a saving. The P1 tests assert this.

## 11. Benchmark fixture revision is a real, resolvable, immutable Git revision

**Defect found and fixed (V-P1-07).** P1 recorded `repository_revision: "benchmark-fixture-v1"` — a label, not a Git revision; `git rev-parse --verify benchmark-fixture-v1` failed. Fixed in P2A: the tag `benchmark-fixture-v1` now points at the P1 implementation commit `a5f81958b5e6fddf71cd725467f1e4ef78162c58` (resolvable), the workload JSONs record that full commit hash as `fixture_revision`, and a `fixture_content_hash` (SHA-256 over sorted fixture files, path + content) is recorded and checked by `workload.validate_workload`. The fixture content hash on this branch is `94714915c173bc7713ff5b99b2f7f0576c3984b444b548870dee17cbe68d89e1`.

## 12. Registered workload and holdout identifiers are valid and disjoint

**Verified.** Development: 10 tasks, one per required category, IDs DEV-01–DEV-10, all valid under `workload.validate_workload`. Holdout: 5 tasks, IDs HOLD-01–HOLD-05, registered 2026-12-06, status `holdout_not_used`. `verify_no_overlap` returns valid with no overlap. Re-checked in P2A; the workload quality inspection is in `docs/P2A_COMPLETION_REPORT.md` §6.

## 13. Defects corrected (summary)

| ID | Severity | Defect | Fix |
|---|---|---|---|
| V-P1-01 | High | Promotion gate hid regressions for pairs with missing token data | `feedback.evaluate_pairs` counts regressions/success rates before `compare_runs`; reports both rates and the 10-point margin |
| V-P1-02 | High | `from_usage_analyzer` carried a multi-session cumulative sum as observed tokens | Totals carried over only for exactly one session with no counter decrease; otherwise unavailable |
| V-P1-03 | Medium | Exact duplicate JSONL lines summed silently | `LiveUsage.duplicate_lines` counted and surfaced on the record |
| V-P1-04 | Medium | Stdlib verifier fallback returned PASS for a test file with no tests | Empty test file fails; parameterised/fixture tests refused explicitly |
| V-P1-05 | Medium | Hook/MCP configuration not observably recorded | Runner/control record existence (not contents) of `hooks.json` and config; rest labelled unknown |
| V-P1-06 | Medium | Workspace-write tasks had no sandbox path (always read-only) | `sandbox` parameter threaded through native plan, launcher and CLI; default stays read-only |
| V-P1-07 | Medium | Fixture revision was a label, not a resolvable Git revision | Tag `benchmark-fixture-v1` → P1 commit `a5f8195`; full hash + content hash recorded and validated |

P1 is accepted as the basis for P2A only with these fixes applied. No live benchmark was run during verification.
