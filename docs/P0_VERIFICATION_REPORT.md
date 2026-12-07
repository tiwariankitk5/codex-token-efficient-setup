# P0 Verification Report

**Date:** 2026-12-06
**Branch verified:** `refactor/p0-native-first`
**Head at verification:** `134484ebd98055fe5332176ca83bcbc5baf4b2e4`
**Implementation commit:** `838a7de4aaf61a1062dbc96a245bf2559f48720d`
**Base:** `main` at `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2`
**Method:** independent re-inspection of the committed diff (`git diff main...HEAD`), direct execution of the code (no model calls, no paid benchmarks), and `codex exec --help` on codex-cli 0.164.0-alpha.9. This report does not rely solely on `docs/P0_COMPLETION_REPORT.md`; every claim below was re-checked, and two of its statements were found to be incomplete (see §9).

## 1. Native execution sends the task verbatim

**Verified.** `agent_optimizer/native.py::native_prompt` returns the task unchanged and raises on an empty task. `launcher.run_task(mode="native")` sets `prompt = native_prompt(task)` and `added_prompt_characters = 0`. Direct check:

```
run_task("codex", "fix typo")["prompt"] == "fix typo"   # True
run_task("codex", "fix typo")["added_prompt_characters"] == 0  # True
run_task("codex", "fix typo")["optimizer_guidance_added"] is False  # True
```

Skill size re-measured: `skills/agent-optimizer/SKILL.md` 2,410 characters (2,418 bytes, non-ASCII), `templates/AGENTS.md` 968 characters — matching the P0 report. The skill contains no mandatory `prepare` call.

**Limitation:** verbatim is verified at the optimizer boundary (the prompt handed to the host). What the host does to the prompt afterwards (system instructions, AGENTS.md, skills) is host behaviour and is not observed here.

## 2. No automatic prepare, budget discovery, retrieval, memory injection or effort override

**Verified, with one defect found and fixed (V1, §9).**

- `config.DEFAULTS == {"memory_max_chars": 4000, "auto_budget": False, "tool_guidance": False}` — confirmed by import.
- `workflow.prepare("fix typo")` and `orchestrator.optimize("fix typo")` complete with budget discovery asserted not to run (patched `discover` to raise; it was never called). `budget_discovery` is `False` in both results.
- `run_task` native mode raises `ValueError` for `tool_guidance=True` or `auto_budget=True`; `prepare()` is not called in native mode (verified by the existing P0 tests with `prepare` mocked to raise).
- `native_plan(agent, effort=None)` returns `reasoning_control: host_native_default` and no `--config model_reasoning_effort` flag. An explicit effort is labelled `explicit_override_requested_unverified` and is never implied by the classifier, budget or task text.
- Memory/retrieval: `optimize()` only calls `retrieve_memory()` when `memory=True` is explicitly passed; `prepare()` only when `evidence` is supplied. No automatic injection was found in the native path.
- `__main__.py`: `run` defaults to `--mode native`; `--auto-budget` is opt-in on `run`, `prepare` and `optimize`; `--no-auto-budget` is a deprecated no-op.

## 3. Optimizer-side integration metadata vs actual host-level deactivation

**Corrected (V3, §9).** The P0 code recorded `automatic_activation: disabled` and `enabled_by_optimizer: False` per integration, but nothing in the optimizer changes host configuration. A host-configured RTK hook (`hooks.json`), Serena MCP server (`config.toml`) or installed skill will still run unless the user changes the host configuration themselves. The P0 completion report did not state this distinction clearly.

Fix applied: `integrations.inventory()` now returns `host_integration_state: "unknown; optimizer does not change host configuration"` and `host_integrations_disabled_by_optimizer: False`, and `native_plan()` carries the same `host_integration_state`. The P1 control configuration (`agent_optimizer/control.py`, `docs/NATIVE_BASELINE.md`) records host integration state as unknown unless the host exposes it, and never claims optimizer-side metadata deactivates anything.

## 4. Benchmark-control flags genuinely isolate — narrowly

**Verified against `codex exec --help` (codex-cli 0.164.0-alpha.9); claim narrowed (V2, §9).**

| Flag | Help text | Effect |
|---|---|---|
| `--ignore-user-config` | "Do not load `$CODEX_HOME/config.toml`; auth still uses `CODEX_HOME`" | Isolates user config.toml only |
| `--ignore-rules` | "Do not load user or project execpolicy `.rules` files" | Isolates execpolicy rules only; it does **not** say it ignores `AGENTS.md` |
| `--ephemeral` | "Run without persisting session files to disk" | Isolates session persistence |
| `--skip-git-repo-check` | "Allow running Codex outside a Git repository" | Permits non-repo runs; not isolation |

Benchmark-control therefore isolates: user config.toml, execpolicy rules, session persistence. It does **not** isolate: `AGENTS.md`, installed skills, `hooks.json`, project-level config, environment variables, or host-configured integrations. Those remain unknown/host-controlled. This is now recorded in the plan itself (`native_plan()["isolation"]`, with `isolation_basis` naming the help text and version, and a note that runtime behaviour was not verified by a model run).

Two further corrections:

- For agents with no control flags (currently every agent except Codex, e.g. Claude), benchmark-control was previously reported as mode `benchmark_control` with an unchanged argv. It now reports `benchmark_control_requested: True`, `benchmark_control_effective: False`, mode `native`, and a note that the run is ordinary native execution, not an isolated control.
- The P0 protocol (§7) itself does not overstate the flags — it requires isolated worktrees and fresh sessions, with ephemeral "where the host supports it". The narrowing is recorded here and in the P1 protocol amendment (v1.1.0), which adds the isolation table to §7.

## 5. Security controls, authorization and sandbox restrictions

**Verified, with one critical defect found and fixed (V1, §9).**

- No occurrence of `--dangerously-bypass-approvals-and-sandbox`, `--dangerously-bypass-hook-trust`, `danger-full-access` or `workspace-write` in `agent_optimizer/launcher.py`, `native.py` or `runtime.py` (grep).
- Ordinary native execution: argv `["codex", "exec", "--sandbox", "read-only", "--json", "-"]` — confirmed.
- **Defect V1 (critical):** `native_plan("codex", "high")` previously delegated to `launch_plan`, whose argv is `["codex", "exec", "--config", "model_reasoning_effort=high", "-"]` — no `--sandbox`, no `--json`. A native run with an explicit `--effort` would therefore have executed **without the read-only sandbox and without JSON telemetry**. The same defect applied to `native_plan(..., benchmark_control=True)` with an effort, where the isolation flags were also dropped. This was not disclosed in the P0 completion report, which showed only the `effort=None` argv.
- **Fix:** `native.py::_native_argv` now builds the argv from the native template in every case (effort and/or benchmark-control), inserting `--config` before the trailing `-`. `runtime.launch_plan` effort plans are now labelled `complete_execution_argv: False` so no caller can mistake the plan fragment for a complete execution argv. Seven regression tests pin this (`VerificationGateTests`).
- Benchmark-control does not bypass safety policy: it still uses `--sandbox read-only`, and `--ignore-rules` removes execpolicy `.rules` files only — it does not remove the sandbox. However, because it also removes the user's `config.toml`, any security-relevant setting that lived only in that file (e.g. a stricter sandbox or an approval policy) would not apply in benchmark-control mode. The protocol therefore restricts benchmark-control to the control arm, with security criteria verified by the external verifier, and the P1 native baseline (`docs/NATIVE_BASELINE.md`) requires the effective host configuration to be recorded wherever observable.

## 6. Ordinary native execution preserves appropriate project instructions

**Verified as "not disabled by the optimizer".** Ordinary native argv contains no `--ignore-user-config` and no `--ignore-rules`, so the host loads its normal user and project configuration and instructions (including `AGENTS.md`) as it would for a direct invocation. The optimizer adds no instruction of its own. Whether the host actually loads a given `AGENTS.md` depends on host behaviour and is not independently observed; the plan records `project_instructions_disabled: False`, not a claim that the host loaded them.

## 7. Breaking changes, regression coverage and rollback behaviour

- **Breaking changes (intentional, P0-required):** `run`/`prepare`/`optimize`/`run_task` default to native with no budget discovery; `run_task(..., execute=True)` no longer fails for lack of a supported effort level; `DEFAULTS["auto_budget"]` changed `True` → `False`. These match the P0 completion report.
- **Regression coverage:** full suite `python3 -B -m unittest discover -s tests` — **155 tests, OK** (148 at P0 head + 7 new verification-gate tests). The canonical command is `discover -s tests`; invoking individual `tests.test_optimizer_p0_native` modules directly fails on `tools.task_measure` imports because `tools/` is not on `sys.path` under that invocation — a pre-existing invocation artifact, not a test failure.
- **Rollback:** `install`/`uninstall`/`rollback` still require `--apply` and refuse to overwrite differing files; `upgrade`/`restore` (tested in `test_optimizer_workflow_upgrade.py`) still pass as part of the suite. No P0 command installs or modifies host configuration, hooks or MCP servers.

## 8. Branch, commit hash, working-tree status and test results

- Branch at verification: `refactor/p0-native-first`; `main` at `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2`; head `134484ebd98055fe5332176ca83bcbc5baf4b2e4`; implementation commit `838a7de4aaf61a1062dbc96a245bf2559f48720d`.
- Working tree was clean at verification (`git status --short` empty). No remote `refactor/p0-native-first` branch exists — the P0 branch was not pushed.
- Diff `main...HEAD`: 24 files, 1,259 insertions, 69 deletions — matches the P0 report.
- Tests at P0 head: 148, OK. Tests after the §9 fixes: 155, OK.

## 9. Defects found, corrected before P1

| ID | Severity | Defect | Fix | Test |
|---|---|---|---|---|
| V1 | Critical (security) | Native execution with an explicit effort lost `--sandbox read-only` and `--json`; benchmark-control + effort lost the isolation flags too | `native.py::_native_argv` builds argv from the native template in every case; `launch_plan` effort plans labelled `complete_execution_argv: False` | `test_native_effort_keeps_sandbox_and_json`, `test_native_effort_plus_benchmark_control_keeps_both`, `test_native_effort_run_preview_keeps_sandbox_and_json`, `test_launch_plan_effort_argv_is_not_complete_execution_argv` |
| V2 | Medium | Benchmark-control isolation was described as if the flags isolated the whole host configuration; for Claude it was reported as effective with an unchanged argv | Plan now records the exact isolation table, basis and `benchmark_control_requested` vs `benchmark_control_effective`; Claude reports requested but not effective | `test_benchmark_control_isolation_is_narrow_and_recorded`, `test_benchmark_control_ineffective_for_claude` |
| V3 | Medium | Integration metadata (`automatic_activation: disabled`) could be read as host-level deactivation | `inventory()` and `native_plan()` now state `host_integration_state: "unknown; optimizer does not change host configuration"` and `host_integrations_disabled_by_optimizer: False` | `test_integration_metadata_is_not_host_deactivation` |

All three fixes are committed on `refactor/p0-native-first` (see §10). No other P0 defects were found. The P0 completion report's other statements were re-checked and confirmed (sizes, test counts, no files deleted, no live benchmarks, no savings claimed).

## 10. Verification-gate fixes commit

The fixes in §9 are committed on `refactor/p0-native-first` as a separate commit on top of the P0 head, before the P1 branch was created:

- **Verification fixes commit:** `d52ffe3a1703214a261c4e49b679d07331ccf8fe`
- **P1 branch base:** `feature/p1-measurement`, branched from the reviewed (fixed) P0 branch.

P0 is accepted as the basis for P1 only with the §9 fixes applied.
