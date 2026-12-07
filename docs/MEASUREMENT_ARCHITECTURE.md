# Measurement Architecture — P1

**Date:** 2026-12-06
**Branch:** `feature/p1-measurement`
**Base:** reviewed P0 branch `refactor/p0-native-first` at `69947aa` (P0 + verification fixes)

## Principle

Measurement is offline, passive, and independent of the agent's prompt. No measurement step makes a model call, appends guidance, or changes the host configuration. A measurement record is a fact about a run that already happened; it never invents a value it did not observe.

## Unified interface

`agent_optimizer/measurement.py` is the single normalized interface. Existing entry points are preserved and feed into it; none was deleted.

| Source | Entry point | How it feeds the unified record |
|---|---|---|
| Codex exec JSONL, per turn | `agent_optimizer/live.py::LiveUsage` | `measurement.from_live_usage(report)` |
| Session summaries (cumulative) | `tools/usage_analyzer.py::summarize` | `measurement.from_usage_analyzer(summary)` — task attribution always `unavailable` |
| Matched-file deltas | `tools/task_measure.py::compare` | Observations only, not task attribution; see §3 |
| Normalised telemetry v1 | `agent_optimizer/normalized.py::normalize` | Compatible entry point; new campaigns use schema v2 |
| CLI | `python -m agent_optimizer measure --jsonl FILE --task-id DEV-01` | `measurement.load_jsonl_fixture` + `build_record` |

## Record shape

`measurement.build_record(...)` returns a schema-v2 dict (see `docs/TELEMETRY_SCHEMA.md`). Every numeric field is `{"value": ... | None, "provenance": ...}` with provenance in `measured / observed / derived / estimated / requested / unavailable`. Missing values stay `unavailable`. `data_completeness` lists exactly which required fields are missing.

## Accounting rules (enforced in code, not just documented)

1. **Uncached input** = input − cached, only when both are present and cached ≤ input; otherwise unavailable.
2. **Reasoning tokens** are reported separately and are never added to any total. `total_tokens` is derived only when the caller states explicitly whether reasoning is included in output tokens; otherwise it is unavailable.
3. **Cached input** is a subset of input; it is never added to input.
4. **Elapsed time** is never added to token counts.
5. **Cumulative snapshots are never summed.** `deduplicate_snapshots` de-duplicates per-turn records by `(session_id, turn_index)`, keeps only the latest cumulative snapshot per session, and excludes records preceding a counter reset.
6. **Task attribution** is `single_execution_only` only for one isolated execution in one worktree with no concurrent activity; otherwise `unavailable`.
7. **Cost:** actual billed cost only when a source is supplied with the value. Estimated cost only from an explicit, versioned pricing table (`measurement.estimate_cost`); an incomplete table, a missing token count, or an unanswered reasoning-inclusion question returns unavailable.

## Cache-aware instrumentation

`agent_optimizer/fingerprints.py` records separate SHA-256 fingerprints for the user task, known instruction files, observable tool configuration, checkpoint content, and repository revision, plus per-turn cache observations from host JSONL (`per_turn_cache`). Fingerprints are **not** the provider prompt prefix: the provider does not expose the complete prompt prefix, cache invalidation events, or (for most hosts) cache-write metrics, and those are recorded as `unavailable`. Cached-input percentages are observed ratios only; no causal cache saving is inferred from them.

## Native control

`agent_optimizer/control.py::control_config` (`python -m agent_optimizer control <agent> [--benchmark-control]`) returns the E00 configuration: mode, argv, what the optimiser adds (nothing), what it disables (nothing — host state is unknown), fingerprints, and the effective host configuration wherever observable. See `docs/NATIVE_BASELINE.md`.

## Statistics

`agent_optimizer/statistics.py` summarises all attempts (failures and timeouts retained), computes cost/tokens per successful task (total over all attempts ÷ successes; undefined at zero successes), paired differences, a task-clustered bootstrap CI (deterministic seed), and quality non-inferiority. Three pairs are a smoke test only; twenty pairs are a provisional minimum, not automatic sufficient evidence. `agent_optimizer/feedback.py::evaluate_pairs` was aligned to the same threshold: `CONDITIONAL` now requires ≥20 comparable successful pairs.

## Budget protection

`agent_optimizer/campaign.py` is a dry-run planner only. It validates a campaign manifest, computes the worst case the manifest allows, and returns `dry_run: True, execute: False`. It never launches a model and never promises strict spending enforcement where billing is not observable. Campaign manifests live in `benchmark/campaigns/`.

## What measurement does not do

- It does not run a model, a benchmark campaign, or a treatment.
- It does not change the host configuration, hooks, MCP servers, or skills.
- It does not attribute tokens to a task from a shared or resumed session.
- It does not convert tokens to a price without a dated, versioned pricing table.
- It does not claim a saving. No treatment is enabled by default during P1.
