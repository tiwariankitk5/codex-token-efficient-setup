# Optimization Decisions — P0 decision log

**Date:** 2026-12-06
**Branch:** `refactor/p0-native-first`
**Basis:** independent technical audit, 2026-12-06, accepted as the basis for P0, with the corrections in the P0 brief (notably: cache invalidation by appended instructions is an experimental question, not an assumption).

Each decision records its status in P0. `ENABLE` means enabled by default in P0. `CONDITIONAL` means available only under the stated condition. `DISABLE` means disabled by default in P0. `INSUFFICIENT_EVIDENCE` means no default either way is justified and the item is not a treatment in the frozen benchmark protocol. Nothing in this log is a savings claim.

## Decisions

| # | Item | P0 status | Evidence / reason |
|---|---|---|---|
| D01 | Native execution as the default | ENABLE | The only path that adds zero optimizer content to the prompt. Implemented in `agent_optimizer/native.py` and `agent_optimizer/launcher.py` (`mode="native"`). |
| D02 | Host native reasoning setting as the default | ENABLE | No verified effort control exists for most hosts; `runtime.py:launch_plan(agent, None)` now returns the native plan. An explicit override is labelled `explicit_override_requested_unverified`. |
| D03 | Bounded checkpoint (300–600 words) | CONDITIONAL | Retained as a file + inspector (`agent_optimizer/checkpoint.py`). It is a treatment (T01) in the benchmark protocol, not a default; its read/write cost is counted when tested. |
| D04 | Targeted exact/AST retrieval | CONDITIONAL | Retained (`agent_optimizer/retrieval.py`). It is treatment T02, not a default. Renamed in documentation from “semantic navigation” — it is exact/AST search with no index. |
| D05 | Reasoning classifier (`policy.recommend`) | DISABLE as a decision-maker; preserved as experimental interface | Keyword regex, no calibration, no evaluation (audit §4.1). Preserved in `agent_optimizer/policy.py`; its output is advisory only and its fields are now separated (§D12). |
| D06 | Tool-selection profiles (9 profiles) | DISABLE as a runtime filter; preserved as experimental advisory | Advisory only; `runtime_tool_filter_applied: False`, schema overhead never measured (audit §4.5). Preserved in `agent_optimizer/tool_selection.py`. |
| D07 | Memory retrieval (L0–L3) | DISABLE by default; preserved as experimental interface | Keyword-overlap scoring, no precision/recall evaluation; up to 4,000 chars injected. Preserved in `agent_optimizer/memory.py`; explicit `--evidence` + `related` only. |
| D08 | RTK output compression | DISABLE by default | Automatic interception never demonstrated; cited literature shows output compression coinciding with increased total cost (audit §3.3, `docs/RESEARCH_FINDINGS.md`). Explicit, controlled comparisons only (treatment T04). |
| D09 | Serena semantic navigation | DISABLE by default | MCP schema + index + activation cost unmeasured; “index/schema overhead unknown” (audit §3.5). Explicit opt-in only (treatment T05). |
| D10 | Caveman / Ponytail | DISABLE as defaults | Verbosity/style skills; neither touches reasoning tokens. Removed from `templates/AGENTS.md`. Explicit user invocation only (treatments T06/T07). |
| D11 | Automatic compaction / session switching | DISABLE | No live occupancy acquisition exists; thresholds (50/70/85%) are heuristics. `session.py`/`context.py` remain advisory only. |
| D12 | Quota pressure, context occupancy, historical token usage | SEPARATED | Previously merged into one `usage` variable in `orchestrator.py`. Now reported as separate fields in `policy.recommend()` and `orchestrator.optimize()` (`quota`, `context_occupancy`, `historical_token_usage`); historical usage is always `unavailable`, never derived from cumulative tokens. |
| D13 | Automatic budget discovery | DISABLE by default | `config.DEFAULTS["auto_budget"]` changed `True` → `False`; `optimize()`/`prepare()`/`run_task()` defaults changed to `False`. Explicit `--auto-budget` only. |
| D14 | Appended guidance (`compact_guidance`, `task_guidance`) | DISABLE in native mode; preserved in experimental mode | Measured 306 chars (~76 est tokens, chars/4) and 201 chars (~50 est tokens) on the samples in `docs/OVERHEAD_AUDIT.md`. The launcher rejects `tool_guidance` in native mode. |
| D15 | Passive measurement (usage analyzer, task measurement, normalised telemetry, cached/uncached accounting, redundancy, checkpoint validation) | ENABLE (offline) | Preserved and labelled: provenance (`measured`/`observed`/`estimated`/`requested`/`unavailable`), task attribution `unavailable` except for a single isolated execution, reasoning tokens never added to totals. See `agent_optimizer/normalized.py`, `tools/usage_analyzer.py`, `tools/task_measure.py`. |
| D16 | Benchmark protocol | FROZEN v1.0.0, 2026-12-06 | `docs/BENCHMARK_PROTOCOL.md`. No live experiment in P0. Three successful pairs = smoke test only; promotion requires ≥20 comparable successful pairs and a preregistered power analysis. |
| D17 | New optimisation techniques, LLM classifiers, semantic indexes, background services | NOT ADDED in P0 | Out of scope for P0 by design; each would add prompt, schema or latency cost before existing costs are measured. |

## Corrections to the audit applied in P0

1. **Cache invalidation:** the audit treated prompt-prefix invalidation as a structural risk. P0 corrects this: whether appended instructions invalidate provider cache (in whole, in part, or not at all) is an experimental question, to be answered under `docs/BENCHMARK_PROTOCOL.md` §3 (prompt-prefix hashes recorded per turn). No code or doc in P0 assumes an answer.
2. **Instruction sizes:** the audit gave approximate sizes from memory of the files. P0 measures them directly (`docs/OVERHEAD_AUDIT.md` §2) and labels token figures as characters ÷ 4 estimates.
3. **Scope:** the audit proposed removing duplicated modules in P0. The P0 brief requires preserving useful modules behind explicit interfaces and not permanently deleting them during P0. P0 therefore preserves the classifier, tool selection, memory retrieval and integrations, and defers consolidation to P3.

## Open questions (for P1, not decided in P0)

- Q1: Does a bounded checkpoint save more re-exploration cost than its read/write cost, on resumed tasks? (Protocol T01.)
- Q2: Does targeted retrieval beat native search on complex navigation once scan cost is counted? (T02.)
- Q3: Does an explicit effort override change *observed* effort, and does it change cost per successful task? (T03.)
- Q4: Is explicit RTK net-positive on verbose, safe, read-only output? (T04.)
- Q5: What is the actual cache effect of appended guidance, by prefix-change size? (Protocol §3.)
