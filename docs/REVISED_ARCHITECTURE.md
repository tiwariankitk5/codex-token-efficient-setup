# Revised Architecture — P0 (native first)

**Date:** 2026-12-06
**Branch:** `refactor/p0-native-first`
**Baseline:** `main` at `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2`

## Before (pre-P0)

```
User task
  → global AGENTS.md (optimisation bullets, always in context if loaded)
  → $agent-optimizer skill (SKILL.md, 4,193 chars, with a mandatory prepare call)
  → python -m agent_optimizer prepare|optimize|run        ← default path
        → orchestrator.optimize()
            → policy.recommend()            # regex classifier
            → tool_selection.tool_plan()    # 9 profiles, advisory only
            → efficiency.execution_policy()
            → context.context_policy()
            → budget.discover()             # ON by default: reads session logs
            → runtime.launch_plan(effort)   # effort override implied
            → workflow.prepare()            # + optional memory / retrieval
        → launcher.run_task()
            → prompt = task + task_guidance + compact_guidance   (when --tool-guidance)
            → codex exec --config model_reasoning_effort=… --sandbox read-only --json -
  → optional integrations: RTK hook, Serena MCP, Caveman, Ponytail
  → measurement (offline): usage_analyzer, task_measure, normalized telemetry
```

Properties of the old architecture: the optimiser was in the prompt path on the default run; budget discovery ran by default; an effort override was implied by the classifier; guidance text was appended in the experimental path and the distinction between “native” and “optimised” execution was not represented in code; quota pressure, context occupancy and historical token usage were merged into a single `usage` value in `orchestrator.py`.

## After (P0)

```
User task
  │
  ├─ DEFAULT ──► NATIVE BYPASS  (agent_optimizer/native.py, launcher mode="native")
  │     prompt = task, verbatim            (added_prompt_characters = 0)
  │     reasoning = host native setting    (no --config effort flag)
  │     argv = codex exec --sandbox read-only --json -
  │            (claude: claude --print)
  │     no skill, no controller, no guidance, no budget discovery,
  │     no memory/retrieval injection, no integrations
  │     telemetry: passive LiveUsage parse of host JSONL only
  │
  ├─ ISOLATED CONTROL ──► native --benchmark-control
  │     native bypass + host isolation flags only
  │     (codex: --ephemeral --ignore-user-config --ignore-rules
  │             --skip-git-repo-check)
  │     no optimizer guidance; this is the E00 arm in the protocol
  │
  ├─ EXPERIMENTAL ──► run --mode experimental / prepare / optimize
  │     preserved pre-P0 path, explicitly gated:
  │     policy.recommend() (regex classifier, advisory only)
  │     tool_selection.tool_plan() (advisory only, no filter applied)
  │     workflow.prepare() (budget discovery off by default,
  │                         memory/retrieval only on explicit --evidence)
  │     launch_plan(agent, effort) — explicit override only,
  │                         labelled explicit_override_requested_unverified
  │     compact_guidance() / task_guidance() — appended only here
  │
  └─ MEASUREMENT (offline, no model calls, no prompt content)
        tools/usage_analyzer.py + tools/task_measure.py
        agent_optimizer/{normalized, cache, live, redundancy, checkpoint}.py
        provenance: measured / observed / estimated / requested / unavailable
        task attribution: unavailable except for a single isolated execution
        reasoning tokens: reported separately, never added to totals
```

## Components

| Component | P0 role |
|---|---|
| `agent_optimizer/native.py` (new) | Native bypass: `native_prompt()`, `native_plan()`, `is_native_prompt()`. Ordinary vs benchmark-control argv. |
| `agent_optimizer/launcher.py` | `run_task(..., mode="native")` by default; `mode="experimental"` preserves the pre-P0 path. Sandbox read-only, stdin as data, stderr inherited — unchanged. |
| `agent_optimizer/runtime.py` | `launch_plan(agent, effort=None)`: `None` = native default; explicit effort = labelled experimental override. |
| `agent_optimizer/config.py` | `DEFAULTS["auto_budget"]`: `True` → `False`. |
| `agent_optimizer/policy.py` | Classifier preserved; adds separate `quota_*`, `context_occupancy_*`, `historical_token_usage_*` fields and `reasoning_control: host_native_default` by default. |
| `agent_optimizer/orchestrator.py` | `auto_budget` default `False`; resource pressure reported separately, never merged into quota; result labelled `mode: experimental_advisory`. |
| `agent_optimizer/workflow.py` | `prepare()` default `auto_budget=False`; `compact_guidance()` documented as experimental-only. |
| `agent_optimizer/tool_selection.py` / `integrations.py` | Advisory/detection only, with `automatic_activation: disabled` recorded explicitly. |
| `agent_optimizer/{normalized,live}.py`, `tools/{usage_analyzer,task_measure}.py` | Passive measurement with provenance, attribution and reasoning-accounting labels (P0.4). |
| `skills/agent-optimizer/SKILL.md` | 4,193 → 2,410 chars. Native first; no mandatory prepare call; references lazy-loaded on explicit request only. |
| `templates/AGENTS.md` | 1,157 → 968 chars. No Caveman/Ponytail/Serena/RTK defaults. |
| `docs/BENCHMARK_PROTOCOL.md` (new, v1.0.0) | Frozen protocol for P1; no live experiments in P0. |
| `docs/OVERHEAD_AUDIT.md`, `docs/OPTIMIZATION_DECISIONS.md` (new) | Measured instruction sizes; decision log. |

## Invariants (enforced by tests in `tests/test_optimizer_p0_native.py`)

1. In native mode, the prompt sent to the host equals the task exactly.
2. Default commands perform no session-budget discovery.
3. Optional integrations are disabled unless explicitly enabled.
4. Experimental features remain accessible behind explicit flags.
5. Sandbox (`--sandbox read-only`) and stdin-as-data are preserved; the task never appears in argv.
6. Missing telemetry is reported `unavailable`, never fabricated.
7. Unverified runtime capabilities are reported as `host_native_default` or `explicit_override_requested_unverified`, never as verified.

## What did not change in P0

- No module was permanently deleted. Consolidation of duplicated modules, docs and CLI subcommands is deferred to P3.
- The legacy Windows setup guide in `README.md` §§1–10 is preserved; P0 adds a native-first section at the top and does not rewrite the guide.
- No host configuration, hook, or MCP server is installed or modified by any P0 command. `install`/`uninstall`/`rollback` still require `--apply` and refuse to overwrite differing files.
