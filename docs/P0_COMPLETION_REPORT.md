# P0 Completion Report — Native-first AgentOptimizer

**Date:** 2026-12-06
**Branch:** `refactor/p0-native-first`
**Base:** `main` at `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2`
**Implementation commit:** `838a7de4aaf61a1062dbc96a245bf2559f48720d` (first commit on this branch; this report was completed in a follow-up commit on the same branch — see git log for the head commit)
**Status:** P0 complete. Not merged into `main`. No live model benchmarks were run in P0. No savings percentages are claimed.

## 1. Exact files modified

New files:

- `agent_optimizer/native.py` — native execution bypass.
- `docs/BENCHMARK_PROTOCOL.md` — frozen protocol v1.0.0, 2026-12-06.
- `docs/OVERHEAD_AUDIT.md` — measured instruction sizes.
- `docs/OPTIMIZATION_DECISIONS.md` — P0 decision log.
- `docs/REVISED_ARCHITECTURE.md` — before/after architecture.
- `docs/P0_COMPLETION_REPORT.md` — this report.
- `tests/test_optimizer_p0_native.py` — P0 regression/safety tests.

Modified files:

- `agent_optimizer/__main__.py` — `native` subcommand; `run --mode native|experimental` (native default), `--effort`, `--benchmark-control`, `--auto-budget` opt-in; `plan <agent> native`; `prepare`/`optimize` auto-budget opt-in.
- `agent_optimizer/config.py` — `DEFAULTS["auto_budget"]`: `True` → `False`.
- `agent_optimizer/integrations.py` — `automatic_activation: disabled`, per-integration `auto_enabled: False`, `activation: explicit_opt_in_only`.
- `agent_optimizer/launcher.py` — `run_task(..., mode="native")` by default; native path sends the task verbatim, no `prepare`, no budget discovery, no guidance; `mode="experimental"` preserves the pre-P0 path.
- `agent_optimizer/live.py` — passive report now labels `task_attribution: single_execution_only` and reasoning accounting.
- `agent_optimizer/normalized.py` — provenance distinction, reasoning accounting, and task-attribution labels in `normalize()`.
- `agent_optimizer/orchestrator.py` — `auto_budget` default `False`; quota, context occupancy, historical usage and resource pressure reported as separate fields, never merged; result labelled `mode: experimental_advisory`.
- `agent_optimizer/policy.py` — separate `quota_*`, `context_occupancy_*`, `historical_token_usage_*` fields; `reasoning_control: host_native_default` by default.
- `agent_optimizer/runtime.py` — `launch_plan(agent, effort=None)`: `None` is the native default; an explicit effort is labelled `experimental_effort_override` / `explicit_override_requested_unverified`.
- `agent_optimizer/tool_selection.py` — `tool_plan()` records `mode: experimental_advisory` and `automatic_activation: disabled`.
- `agent_optimizer/workflow.py` — `prepare()` default `auto_budget=False`; `compact_guidance()` documented as experimental-only.
- `skills/agent-optimizer/SKILL.md` — 4,193 → 2,410 chars; native first, no mandatory `prepare` call.
- `templates/AGENTS.md` — 1,157 → 968 chars; no Caveman/Ponytail/Serena/RTK defaults.
- `tests/test_optimizer_launcher.py` — updated for the native default (see §3).
- `tools/task_measure.py` — task-attribution, reasoning-accounting and elapsed-time labels in `compare()`.
- `tools/usage_analyzer.py` — task-attribution, reasoning-accounting and provenance labels in `summarize()`.
- `README.md` — native-first section at the top; legacy Windows guide preserved below it.

No files were deleted in P0, as required. No module was permanently removed.

## 2. Confirmed defects corrected

1. **Optimizer in the prompt path (default).** Pre-P0, `run` called `prepare()` and could append `compact_guidance()` + `task_guidance()`. P0: native mode sends the task verbatim (`added_prompt_characters: 0`, verified by test). The experimental path is preserved behind `--mode experimental`.
2. **Budget discovery on by default.** `config.DEFAULTS["auto_budget"]` was `True` and `optimize()`/`prepare()`/`run_task()` defaulted to `True`. P0: all default to `False`; discovery requires explicit `--auto-budget`.
3. **Effort override implied by the classifier.** Pre-P0, `launch_plan(agent, recommended_effort)` implied an override. P0: `launch_plan(agent, None)` is the native default; an explicit effort is labelled as an unverified override.
4. **Quota / occupancy / historical usage conflated.** `orchestrator.py` merged resource pressure into `usage` with `max()`. P0: `quota`, `context_occupancy`, `historical_token_usage` (always `unavailable`) and `resource_pressure_percent` are separate fields in `policy.recommend()` and `orchestrator.optimize()`.
5. **Instruction duplication and mandatory prepare.** `SKILL.md` (4,193 chars) mandated a `prepare` call and repeated `templates/AGENTS.md`; the template listed Serena/Caveman/Ponytail/RTK as defaults. P0: skill 2,410 chars (−42.5%), template 968 chars (−16.3%), no mandatory call, no integration defaults. Measured sizes are in `docs/OVERHEAD_AUDIT.md`.
6. **Optional integrations not explicitly disabled.** Detection was the only signal. P0: `integrations.inventory()` and `tool_plan()` record `automatic_activation: disabled` and `enabled_by_optimizer: False` for every integration.
7. **Measurement without provenance/attribution labels.** `normalize()`, `LiveUsage.report()`, `usage_analyzer.summarize()` and `task_measure.compare()` now label provenance (`measured`/`observed`/`estimated`/`requested`/`unavailable`), task attribution (`unavailable` except for a single isolated execution), and reasoning accounting (reasoning tokens reported separately, never added to totals). Elapsed time is never added to token counts.
8. **No frozen benchmark protocol.** P0 freezes `docs/BENCHMARK_PROTOCOL.md` v1.0.0 (2026-12-06), including the native control, eight single-change treatments, matched inputs, pinned revisions, requested vs observed effort, isolated worktrees/sessions, randomised order, cache-condition reporting, deterministic verification, failure/timeout accounting, non-inferiority margins, budget/stopping rules, and the statistical methodology (3 pairs = smoke test only; promotion requires ≥20 comparable successful pairs).

## 3. Before-and-after architecture

See `docs/REVISED_ARCHITECTURE.md` for the full diagrams. In short:

- **Before:** task → global instructions → skill (mandatory prepare) → controller (`prepare`/`optimize`, budget discovery on, effort override implied) → launcher (guidance appended) → host.
- **After:** task → **native bypass** (default; task verbatim, host native setting, no controller, no guidance, no budget discovery, no integrations) → host; with **benchmark-control** as a separate, explicitly flagged mode (host isolation flags only); **experimental** as a preserved, explicitly gated path; and **measurement** offline, passive, and labelled.

## 4. Default execution behaviour

```
python -m agent_optimizer native codex "implement the next task"
# → mode: native, prompt == task, added_prompt_characters: 0,
#   optimizer_guidance_added: false, budget_discovery: false,
#   integrations_activated: [], reasoning_control: host_native_default,
#   argv: ["codex", "exec", "--sandbox", "read-only", "--json", "-"], executed: false

python -m agent_optimizer native codex "implement the next task" --execute
# → same, with one read-only model run; task sent on stdin, never in argv.

python -m agent_optimizer native codex "task" --benchmark-control
# → mode: benchmark_control, argv adds --ephemeral --ignore-user-config
#   --ignore-rules --skip-git-repo-check; still no optimizer guidance.

python -m agent_optimizer run codex "task" --mode experimental --execute
# → preserved pre-P0 advisory path; requires explicit --mode.
```

The host's native reasoning setting is used unless `--effort` is explicitly supplied. When runtime control is unavailable or unverified, the plan reports `reasoning_control: host_native_default` (native) or `explicit_override_requested_unverified` (explicit override) — never a verified applied effort. Project instructions, permissions, security policies and host-native verification are preserved; no unrelated user configuration is modified by any P0 command.

## 5. Tests executed and actual results

Command: `python3 -B -m unittest discover -s tests`

- **Baseline (main `6fcf8298`, before P0): 121 tests, OK** (0.371 s).
- **P0 branch, final run: 148 tests, OK** (0.362 s). The increase is 1 updated launcher test (native preview) + 26 new P0 tests in `tests/test_optimizer_p0_native.py`.
- No model calls, no network calls, and no paid benchmarks were executed. All tests are deterministic unit tests, most with mocks or synthetic fixtures.
- One pre-existing test was intentionally updated: `tests/test_optimizer_launcher.py::test_unknown_effort`. The old behaviour (execution fails without a supported effort level) no longer exists, because native execution uses the host's native setting. The test now asserts execution fails when no native executable is available, and a new `test_native_preview_is_native_default` test pins the native preview. The experimental path is covered by the new P0 tests.

Verified by hand in addition to the suite:

- `python -m agent_optimizer native codex "fix typo"` returns `mode: native`, `prompt == task`, `added_prompt_characters: 0`, `budget_discovery: false`, `reasoning_control: host_native_default`.
- `python -m agent_optimizer plan codex native` returns the native argv with no `--config model_reasoning_effort` flag; `plan codex high` returns the labelled experimental override.

## 6. Backward compatibility impact

- **Breaking (intentional, P0-required):** the default of `run`/`prepare`/`optimize`/`run_task` changed from advisory-with-budget-discovery to native. Code that relied on `run_task(..., execute=True)` failing without a `supported` effort level will now proceed to the native executable check instead. Code that relied on `DEFAULTS["auto_budget"] == True` will now get `False`. The `run` CLI `--no-auto-budget` flag is retained as a deprecated no-op; `--auto-budget` is the new opt-in.
- **Preserved:** `prepare()`, `optimize()`, `recommend()`, `tool_plan()`, `retrieve_memory()`, `compact_guidance()`, `task_guidance()`, `launch_plan(agent, effort)`, `install`/`uninstall`/`rollback`, `track-install`/`upgrade`/`restore`, the usage analyzer, task measurement, normalised telemetry, redundancy detection and checkpoint validation all remain callable with their previous signatures (with the new defaults noted above). No module was deleted.
- **CLI additions (non-breaking):** `native` subcommand, `run --mode`, `run --effort`, `run --benchmark-control`, `run --auto-budget`, `plan <agent> native`.

## 7. Remaining limitations

- No live benchmark has been run; no treatment has evidence for or against it. The frozen protocol is a plan, not a result.
- The synthetic `locate_helper` experiment in `agent_optimizer/experiment.py` is unchanged and remains a harness smoke test only; it is not a workload under the protocol.
- `launch_plan` for an explicit effort is still “documented, not locally verified”; applied effort is not independently observed from JSONL.
- Live context occupancy, automatic compaction, session resume and tool filtering remain unimplemented/unverified, as before.
- The CLI still exposes ~30 subcommands and the repository still has ~30 docs and duplicated policy/telemetry/install modules. Consolidation is deferred to P3 by design.
- Cache effects of appended guidance are unknown (experimental question, protocol §3); P0 makes no claim in either direction.
- The Windows npm Codex shim resolution and the `codex` binary availability were verified only in this Linux environment (a `codex` binary was present on PATH); Windows and macOS native execution were not re-verified in P0.

## 8. Proposed P1 acceptance criteria

P1 is the measurement phase under the frozen protocol. Do not start it until the P0 branch is reviewed. Each criterion must be met with the raw data retained; a criterion met only by unit tests or a single observation does not count.

1. **E00 baseline:** at least 5 ordinary, necessary tasks (development workload, protocol §14) run in native bypass mode in isolated worktrees/sessions, each with a frozen verifier, `measure start/finish` records, and failures retained. Acceptance: a baseline table exists with task, revision, agent/model versions, input/cached/uncached/output/reasoning, turns, tool calls, elapsed time, and verified outcome for every task.
2. **Prefix-stability instrumentation:** prompt-prefix hashes recorded per turn for every baseline task, with cached/uncached input per turn. Acceptance: the report shows, per task, whether the prefix changed and what the uncached delta was.
3. **No treatment enabled by default** until it passes the protocol's promotion bar (≥20 comparable successful pairs, bootstrap CI clustered by task, non-inferiority margins met). Acceptance: any treatment proposed for default enablement cites its campaign registration and paired data.
4. **Holdout separation:** the holdout workload is registered before the development campaign begins and is not used for tuning. Acceptance: holdout task IDs are listed in the campaign registration before any development run.
5. **Budget and stopping:** the P1 campaign budget (maximum model runs, wall time, quota) is preregistered and the campaign stops at the first limit reached. Acceptance: the budget and the stop condition are recorded before the first paid run.
