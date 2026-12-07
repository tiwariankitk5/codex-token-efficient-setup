# Telemetry Schema — v2 (P1)

**Date:** 2026-12-06
**Module:** `agent_optimizer/measurement.py` (`SCHEMA_VERSION = 2`)
**Legacy:** schema v1 (`agent_optimizer/normalized.py`) remains a compatible entry point; new campaigns use v2.

## Field format

Every numeric field is an object:

```json
{"value": 2200, "provenance": "measured"}
{"value": null, "provenance": "unavailable"}
```

Provenance values:

| Provenance | Meaning |
|---|---|
| `measured` | Host-reported counter (e.g. JSONL `input_tokens`) |
| `observed` | Host-reported field that is not a counter |
| `derived` | Computed with a stated formula (uncached input = input − cached; total tokens where the reasoning-inclusion question is answered) |
| `estimated` | Cost from a versioned pricing table only |
| `requested` | A value as requested (effort, model), not as observed |
| `unavailable` | Missing, invalid, or not exposed by the host — never fabricated |

## Fields

| Field | Type | Notes |
|---|---|---|
| `schema_version` | int | 2 |
| `agent` | field | e.g. `codex` |
| `model` | field | Model identifier as reported; unavailable if unknown |
| `agent_version` | field | Host version as reported; unavailable if unknown |
| `repository_revision` | field | Pinned revision of the worktree (e.g. `benchmark-fixture-v1`) |
| `initial_workspace_state` | field | Fingerprint of the starting worktree state; unavailable if not recorded |
| `task_id` | field | e.g. `DEV-01` |
| `experiment_id` | field | e.g. `E00`, `CP-01` |
| `requested_reasoning_effort` | field | Provenance `requested`; `host_native_default` in the control |
| `observed_reasoning_effort` | field | As the host reports it; unavailable if not exposed |
| `input_tokens` | field | Total input tokens (host-reported) |
| `cached_input_tokens` | field | Subset of input; never added to input |
| `uncached_input_tokens` | field | Derived: input − cached, only when cached ≤ input |
| `cache_write_input_tokens` | field | Host-reported; unavailable if not exposed |
| `output_tokens` | field | Host-reported output tokens |
| `reasoning_tokens` | field | Host-reported reasoning tokens; reported separately, never added to a total |
| `total_tokens` | field | Derived only when `reasoning_included_in_output` is explicitly True/False; otherwise unavailable |
| `reasoning_included_in_output` | bool / `"unavailable"` | Must be answered explicitly; never assumed |
| `model_requests` | field | Number of model requests, where reported |
| `turns` | field | Completed turns |
| `tool_calls` | field | Total tool calls |
| `repeated_operations` | field | Repeated reads/searches/commands (redundancy tracker) |
| `failed_operations` | field | Failed commands / failed turns |
| `retries` | field | Retries after failure |
| `agent_execution_time_seconds` | field | Agent wall time; never added to token counts |
| `measurement_overhead_seconds` | field | Time spent measuring (parsing, verification); reported separately from agent time |
| `verified_task_outcome` | field | Bool only when a deterministic verifier ran; otherwise unavailable. Process success is not task outcome. |
| `task_attribution` | string | `single_execution_only` or `unavailable` |
| `actual_billed_cost` | field | Only when a source is supplied with the value; otherwise unavailable |
| `actual_billed_cost_source` | string | Source of the billed cost, when available |
| `estimated_cost` | field | Provenance `estimated`, from a versioned pricing table; otherwise unavailable |
| `estimated_cost_pricing` | string | Pricing version/source/date, or `unavailable` |
| `data_completeness` | object | `{present_fields, required_fields, missing_fields, complete}` |
| `provenance_distinction` | string | Plain-language definition of each provenance label |
| `reasoning_accounting` | string | Reasoning tokens are never added to total_tokens |

## Pricing table (for `estimate_cost`)

A pricing table must contain: `version`, `currency`, `source`, `as_of`, `input_per_million`, `cached_input_per_million`, `output_per_million`. `reasoning_per_million` is required only when reasoning is priced separately; in that case the reasoning-inclusion question must be answered, or the estimate is unavailable.

## De-duplication

`measurement.deduplicate_snapshots(records)` before any aggregation:

- Same `(session_id, turn_index)` twice: keep the first, exclude later duplicates.
- Cumulative records: only the latest snapshot per session counts; earlier snapshots are superseded, never summed.
- A counter reset excludes all earlier records for that session (records at/after the reset, by `turn_index`, are kept).
- Records without a `record_id` are excluded as unattributable.

## Deterministic fixtures

`tests/fixtures/telemetry/`:

| File | Contents |
|---|---|
| `valid.jsonl` | Two complete turns with all token fields |
| `malformed.jsonl` | One valid turn plus malformed lines (counted, never silently dropped) |
| `partial.jsonl` | Turns with missing token fields (missing fields stay unavailable) |
| `duplicated.jsonl` | Two identical turns (visible double observation; record-level de-duplication is the guard) |
| `reset.jsonl` | A second, smaller turn (per-turn values, not cumulative snapshots) |

Load with `measurement.load_jsonl_fixture(path)`; it returns the LiveUsage report, line count, malformed count, and the unified record.
