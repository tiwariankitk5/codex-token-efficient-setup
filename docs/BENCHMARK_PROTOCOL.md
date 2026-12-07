# Benchmark Protocol — AgentOptimizer

**Version:** 1.3.1
**Date frozen:** 2026-12-06 (amended in P1; see §16)
**Status:** FROZEN for P1. No live experiment may run under this protocol until its workload, tasks and verifiers are registered under §12. Any change after freezing is a new version (1.2.0, 2.0.0) with a changelog entry; results collected under different versions are not pooled.
**Amendment 1.1.0 (P1):** checkpoint experiment CP-00–CP-03 (§5, `docs/CHECKPOINT_EXPERIMENT.md`); benchmark-control isolation table (§7, from the P0 verification gate); unified telemetry schema v2 (`agent_optimizer/measurement.py`, §3/§15); concrete development/holdout workloads (§14); sample-size guidance and the 20-pair provisional minimum (§13). No live results have been collected under any version.

**Amendment 1.2.0 (P2A):** controlled campaign execution harness (`agent_optimizer/runner.py`, `docs/CAMPAIGN_EXECUTION.md`); fixture revision is a real Git tag (`benchmark-fixture-v1` → P1 commit `a5f8195`) with a content hash; workload quality fixes to the DEV-06, DEV-07 and DEV-09 verifiers (§14). No live results have been collected under any version.

**Amendment 1.3.0 (P2B):** final execution safety review — repository-scoped campaign locking, atomic state persistence, interrupted-execution recovery without automatically repeating a launched model call, per-task timeout capped by the remaining deadline, descendant-process cleanup on timeout, worktree ownership validation, external verifier integrity (§15, `docs/CAMPAIGN_EXECUTION.md`); holdout correction — HOLD-01, HOLD-02 and HOLD-04 replaced with genuinely distinct tasks (§14); checkpoint experiment is now a real two-session experiment (CP-00/CP-01, §5, `docs/CHECKPOINT_EXPERIMENT.md`), not a single execution with appended instructions; pilot preflight (`agent_optimizer/preflight.py`, `docs/PILOT_PREFLIGHT.md`). No live results have been collected under any version.

**Amendment 1.3.1 (P2B follow-up, ChatGPT review):** reproducibility fixes only, no protocol change in substance. The five synthetic JSONL telemetry fixtures are tracked (narrow `.gitignore` exception for `tests/fixtures/telemetry/*.jsonl`; real session logs stay ignored). Fixture content hashing is deterministic across Windows, Linux and macOS (explicit file list, POSIX paths, sorted order, CRLF normalised, generated caches excluded); the recorded hash changes from `94714915...` (which had included `__pycache__` `.pyc` files) to `baec3853...`, covering only the fixture source files. The fixture revision is now remotely resolvable: the workload records `fixture_revision_remote` (the remote P1 snapshot commit `22d57e2`) and `fixture_ref` (`benchmark-fixture-v1` branch), and the runner resolves the first candidate that exists in the checkout, falling back to the checkout HEAD only when the fixture content hash matches the recorded hash. Revision existence is checked with `^{commit}` (bare `rev-parse --verify` does not check existence for a raw SHA). Locking, process termination and atomic writes have platform-specific implementations (POSIX `flock`/`killpg`, Windows O_EXCL+PID lock with stale recovery and `taskkill /T`). CI matrix `fail-fast` is disabled temporarily so every platform reports diagnostics. No live results have been collected under any version.
**Parent audit:** independent technical audit, 2026-12-06 (audit file retained outside this repository; its conclusions are summarised in `docs/OPTIMIZATION_DECISIONS.md`).
**No results are claimed in this document.** It is a protocol only.

---

## 1. Objective

Determine, per treatment, whether it reduces the **total cost of successfully completing coding tasks** while maintaining correctness and security — compared with the completely native control — or not. Output-volume reduction alone is not a pass. A treatment that reduces output tokens but increases turns, retries, uncached input or failures fails.

## 2. Primary and secondary outcomes

Never add elapsed time to token counts. Elapsed time and tokens are reported in separate columns, always.

### Primary outcomes (all three must be reported for every arm)

1. **Billed cost per successful task, where available.** If billed cost is unavailable (for example, a subscription with no per-task invoice), report `unavailable` with the reason. Never convert tokens to a price without a dated, sourced price and an explicit account-scope statement. Never convert a token delta to a quota delta.
2. **Token consumption per successful task.** Total = uncached input + output, where the host reports those fields and the reasoning-inclusion question is answered. Report the constituents separately (see §3). Reasoning tokens are reported separately and are never added to the total when the host already includes them in output tokens. When it is unknown whether reasoning is included in output, the total is **unavailable**, not estimated — see `agent_optimizer/measurement.py::build_record`.
3. **Verified task success rate.** Proportion of tasks passing the task-specific deterministic verifier (§9). Failed, timed-out and unverified tasks count as failures in the denominator and their cost is retained in the numerator for cost-per-success (see §10).

### Secondary outcomes

4. Cached input and uncached input (separately; cached fraction is not a saving).
5. Output tokens and reasoning tokens (separately).
6. Execution latency: wall time from task submission to verified completion, excluding log-flush and human observation time. Report agent time and observation-window time separately when they differ.
7. Tool calls and retries: total tool calls, repeated reads/searches, failed commands, and retries after failure, per task.
8. Correctness, maintainability and security outcomes: existing test suite result, hidden acceptance checks where justified, a security scan where the task touches security-sensitive code, and a complexity/maintainability comparison against the task requirements (not against an arbitrary “fewer lines” target).

## 3. Measurement definitions and provenance

Every reported number carries one provenance label:

- **measured** — a host-reported counter (for example, JSONL `input_tokens`).
- **observed** — a host-reported field that is not a counter (for example, a rate-limit window).
- **estimated** — a derived value with its formula stated (for example, uncached input = input − cached, only when cached ≤ input).
- **requested** — a value as requested (for example, requested reasoning effort, requested model). Requested is never reported as observed.
- **unavailable** — missing, invalid, or not exposed by the host. Unavailable is never fabricated, imputed, or replaced by a neighbouring value.

Cache accounting: cached input, uncached input and cache-write tokens are reported as the host reports them. Cache-write and reasoning tokens are never added to totals. A cache fraction (`cached / input`) is descriptive only. Prompt-prefix stability is reported per task: the hash of the prompt prefix at each turn, and whether it changed between arms. Whether appending guidance invalidates provider cache is an **experimental question** under this protocol; no arm assumes an answer.

Cache-aware instrumentation (`agent_optimizer/fingerprints.py`): record separate SHA-256 fingerprints for the user task, known instruction files, observable tool configuration, checkpoint content, and repository revision. These fingerprints are **not** the provider prompt prefix: the provider does not expose the complete prompt prefix, cache invalidation events, or (for most hosts) cache-write metrics, and those are recorded as `unavailable`. Per-turn cache observations are recorded from host JSONL only. Do not infer causal cache savings from cached-input percentages.

Task attribution: a token delta is attributed to a task only when the task ran in an isolated session and worktree with no concurrent activity (§7). Matched-file deltas from shared sessions (`tools/task_measure.py`) are observations, not task attribution, and are labelled as such.

## 4. Control configuration (E00 / native control)

The control is **completely native**:

- Agent invoked directly, with no AgentOptimizer skill loaded, no controller call, no appended guidance, no memory or retrieval injection, no budget discovery, and no optional integration (no RTK, Serena, Caveman, Ponytail, or any MCP server added by the optimiser).
- Prompt: the task text, verbatim. No optimiser text is added.
- Reasoning: the host's native setting. No effort override is sent.
- Sandbox and permissions: the host's default for the project, read-only where the task is read-only; never loosened for measurement.
- Project instructions: the project's own (non-optimisation) instructions only. The P0 `templates/AGENTS.md` optimisation bullets are **not** in the control baseline, because they are themselves a treatment.
- Execution: `python -m agent_optimizer native <agent> "<task>" --benchmark-control` (isolated mode, §7) or the equivalent direct host invocation recorded in the run manifest. The two must produce the same argv; any difference is recorded and the run is excluded.
- Control configuration is produced by `agent_optimizer/control.py::control_config` (`python -m agent_optimizer control <agent> [--benchmark-control]`), which records the argv, the fingerprints, and the effective host configuration wherever observable. Unknown host behaviour (whether the host loads AGENTS.md, skills, hooks or MCP servers) remains `unknown`.

## 5. Treatment configurations

Each treatment is **one** change from the control, named and pinned in the run manifest. No combined treatment is tested until its components have been tested individually.

| ID | Treatment | Exact configuration |
|---|---|---|
| T01 | Bounded checkpoint | Control + a 300–600-word `docs/PROGRESS.md` checkpoint, read once at resume, written at milestones. Checkpoint read/write cost is counted. |
| T02 | Targeted retrieval | Control + one bounded exact/AST retrieval (`agent_optimizer/retrieval.py`, ≤20 matches) instead of native search, only when the location is unknown. |
| T03 | Effort override | Control + an explicit, named effort level sent via the host CLI. Requested and observed effort are reported separately. |
| T04 | Explicit RTK | Control + explicit RTK on verbose, safe, read-only output only. Never automatic, never on already-short commands. |
| T05 | Serena | Control + Serena MCP, project-activated, only for complex symbol navigation. Schema/index/activation cost is counted. |
| T06 | Caveman | Control + Caveman skill, explicitly invoked, communication only. |
| T07 | Ponytail | Control + Ponytail skill, explicitly invoked. |
| T08 | Controller prepare | Control + one `prepare` call (`--mode experimental`, no budget discovery unless explicitly opted in). The appended guidance text is recorded verbatim. |

Treatments not listed here require a protocol amendment (new version) before testing. The classifier (`agent_optimizer/policy.py`), tool profiles, memory levels L2/L3, and automatic compaction/session switching are **not** treatments in v1.3.0; they remain experimental interfaces with no benchmark arm.

### Checkpoint experiment (registered in P1, see `docs/CHECKPOINT_EXPERIMENT.md`)

| ID | Treatment | Exact configuration |
|---|---|---|
| CP-00 | Native session management | Control only. No additional AgentOptimizer checkpointing. The host's own session handling is used as-is. |
| CP-01 | Milestone-based checkpointing | Control + a bounded checkpoint (≤600 words) written at task milestones and read once at resume. Checkpoint creation, maintenance, retrieval, verification and reconstruction costs are all counted. |
| CP-02 | Context-pressure-triggered checkpointing | Control + a checkpoint written when a preregistered context-occupancy threshold is crossed. **Do not implement automatic pressure-triggered checkpointing unless reliable context occupancy is observable** (the occupancy source and its provenance must be recorded per run; if it is unavailable, CP-02 cannot run). |
| CP-03 | Hybrid checkpointing | Control + a bounded checkpoint at meaningful stage boundaries, with context pressure as a fallback trigger only. Stage boundaries are preregistered per task. |

Checkpoint rules for all CP arms: checkpoint generation is bounded (≤600 words, one checkpoint per milestone/stage at most); staleness and incorrect checkpoint information are measured as outcomes (see `docs/CHECKPOINT_EXPERIMENT.md`); recovery from interruptions is tested by an interrupted-and-resumed run per task where the protocol allows it. **Do not assume that more frequent checkpointing improves efficiency** — frequency is a measured variable, not a default. T01 (bounded checkpoint, above) is the same intervention as CP-01 run as a single-change treatment; CP-00–CP-03 are the dedicated checkpoint experiment and must not be pooled with T01 runs collected under a different registration.

## 6. Matched task inputs

- The same task text, the same starting revision, the same starting worktree state, and the same verifier are used for every arm of a pair.
- Tasks are registered before execution with: task ID, category, complexity, affected components, acceptance criteria, verifier ID and revision, and starting revision. No task is added, removed, or reworded after its first arm has run.
- Randomised execution order: within each pair, the arm order (control-first or treatment-first) is randomised and recorded. Pairs are counterbalanced across the campaign.
- Cache condition is reported per arm: cold/warm as observed from the host (cached input on the first turn), not as guaranteed. Order and cache condition are recorded together so an order effect cannot be mistaken for a treatment effect.

## 7. Isolation

- **Isolated worktrees:** each arm runs in a fresh, disposable worktree at the pinned revision. No arm shares a worktree, a session, or a checkpoint with another arm.
- **Isolated sessions:** each arm runs in a fresh host session (ephemeral where the host supports it). No session is resumed across arms.
- **No concurrent activity:** no other agent session runs during a pair. If concurrent activity is detected, the pair is excluded and the reason is recorded.
- **Pinned revisions:** repository revision, AgentOptimizer revision (branch `refactor/p0-native-first` or its successor, with commit hash), agent version, model identifier, and tool versions (git, ripgrep, RTK, Serena where relevant) are recorded per run. A run whose pinned values differ from the manifest is excluded.

### Benchmark-control isolation table (P0 verification gate, codex-cli 0.164.0-alpha.9, from `codex exec --help` — help text only)

| Host flag | Isolates | Does not isolate |
|---|---|---|
| `--ignore-user-config` | `$CODEX_HOME/config.toml` | AGENTS.md, skills, hooks.json, project config, environment variables |
| `--ignore-rules` | User/project execpolicy `.rules` files | AGENTS.md (not mentioned in the help text) |
| `--ephemeral` | Session persistence (no session files written) | Configuration, instructions, integrations |
| `--skip-git-repo-check` | — (permits running outside a Git repository) | — |

Benchmark-control therefore isolates the user config file, execpolicy rules and session persistence. It does **not** isolate AGENTS.md, installed skills, `hooks.json`, project-level config, environment variables, or host-configured integrations. For agents with no control flags (currently every agent except Codex), benchmark-control is reported as requested but not effective (`benchmark_control_effective: False`) and the run is ordinary native execution, not an isolated control. Runtime isolation behaviour was not verified by a model run; the table is help-text evidence only and must be re-checked if the host version changes.
- **Security in benchmark-control:** `--sandbox read-only` is still in the argv. However, any security-relevant setting that lived only in the ignored `config.toml` does not apply in benchmark-control mode, so benchmark-control runs are restricted to the control arm and security criteria are verified by the external verifier, not by the optimiser.

## 8. Agent and model versions; requested vs observed effort

- Record agent name and version, model identifier, and the exact argv sent, per run.
- **Requested effort** is the level the caller asked for (or `host_native_default` in the control). **Observed effort** is what the host reports as applied, where the host exposes it; otherwise `unavailable`. A run where requested and observed effort differ is reported as such and is not counted as a clean test of that effort level. The JSONL stream does not independently confirm applied effort for Codex; that limitation is recorded per run, not assumed away.

## 9. Task-specific deterministic verification

- Every task has a deterministic verifier, frozen outside the writable agent worktree, that the agent cannot modify. The verifier is versioned and its revision is recorded.
- Verification includes, as applicable: existing tests, targeted acceptance tests, hidden checks where justified, type/static analysis, a security scan, and a regression check. A task passes only when **all** required checks pass.
- Success is never based on the agent's own report, and never on a lower token count. A new critical security finding or a required test failure blocks acceptance for that arm.
- Failed and timed-out tasks remain in the dataset with their cost and their failure reason. They are not dropped, and they are not replaced by a re-run unless the protocol's stopping rules (§11) explicitly allow it and the replacement is recorded.

## 10. Failure and timeout accounting

- A run is `success`, `verification_failed`, `timeout`, `process_failed`, or `excluded` (with a reason). Only `success` counts in the success rate numerator; all non-excluded runs count in the denominator.
- Cost per successful task = (sum of total cost over **all** non-excluded runs in the arm, including failed attempts) / (number of successful tasks). If an arm has zero successes, cost per successful task is **undefined** and is reported as such, with the raw totals shown separately.
- Timeout: per-task, preregistered before the campaign (default 180 seconds per arm for the synthetic pilot tasks in `agent_optimizer/experiment.py`; realistic tasks use the timeout registered for that task). A timeout is a failure, not a missing value.

## 11. Correctness, security and quality non-inferiority

A treatment is not promoted on cost alone. For each task category, preregister a non-inferiority margin before execution:

- Success rate: the treatment's success rate must not be more than 10 percentage points below the control's (preregistered; tighten per category where safety requires it).
- Correctness: no required test or hidden check may regress.
- Security: no new critical or high security finding; required security gates must pass.
- Maintainability: complexity and maintainability are compared against the task requirements, not against an arbitrary “fewer lines” target.

If any margin is breached, the treatment is `DISABLE` for that category, regardless of its cost delta.

## 12. Experiment budget and stopping conditions

- **Budget:** preregister the maximum number of model runs, the maximum wall time, and the maximum spend/quota consumption for the campaign before the first run. The campaign stops when any limit is reached, and the stop is recorded.
- **No paid runs in P0.** This protocol is frozen in P0; execution is P1 and requires separate authorisation.
- **Stopping for harm:** if a treatment causes a correctness regression in any pair, that treatment arm stops immediately and is reported as `DISABLE` for that category.
- **Stopping for futility:** if, after the preregistered minimum sample (§13), the paired cost difference is centred on zero with a confidence interval that excludes the preregistered minimum meaningful effect, the treatment is reported as “no demonstrated effect” and no further runs are spent on it.
- **No peeking for promotion:** interim looks are for safety (harm) only. A treatment is not promoted on an interim look.

## 13. Statistical methodology

- **Unit of analysis:** the matched pair (control vs treatment on the same task, revision and verifier). Report paired differences, not arm means alone.
- **Minimum sample:** three successful pairs are a **smoke test only**. They establish that the harness runs and the verifier works. They do not promote, enable, or recommend a treatment.
- **Promotion sample:** a treatment is eligible for promotion consideration only after **at least 20 comparable successful pairs** (control and treatment both successful, same task) **and** a preregistered power analysis for the campaign's minimum meaningful effect. Twenty pairs are a **provisional minimum, not automatic sufficient evidence** — promotion also requires the non-inferiority margins (§11) and the preregistered power analysis. The promotion threshold is stated in the campaign registration, not chosen after seeing the data.
- **Estimation:** report the median and mean paired difference in total cost per successful task, with a bootstrap confidence interval clustered by task (`agent_optimizer/statistics.py::compare_arms`, deterministic seed). Report the raw failure rates per arm. Report the proportion of pairs favouring each arm. Inconclusive is reported as inconclusive, not as “no effect”.
- **Sample-size guidance:** determine sample requirements from the observed variability of paired differences, task-level clustering, the practical (minimum meaningful) effect size, and the preregistered methodology (`agent_optimizer/statistics.py::sample_size_guidance`). Recompute from the development workload before preregistering the holdout campaign. Do not use a post-hoc sample size to justify a sample already collected.
- **Stratification:** report results separately by task category (see §14). Do not pool a treatment that helps one category and harms another into a single average without showing the strata.
- **Separation of workloads:** policy and threshold development uses the **development workload** only. The **holdout workload** is reserved for the final evaluation of a treatment that passed on development data. A treatment tuned on holdout data is reported as tuned, not as validated.

## 14. Workloads

### Development workload

The concrete P1 development workload is registered in `benchmark/workload/development.json` (registered 2026-12-06): **10 tasks, DEV-01–DEV-10**, one per required category, against the pinned fixture `benchmark/fixtures/sample_repo` (revision `benchmark-fixture-v1`), with deterministic verifiers in `benchmark/verifiers/` (see `docs/BENCHMARK_WORKLOAD.md`). No results have been collected against it yet. Realistic coding tasks, each with a deterministic verifier, across at least these categories (minimum 3 tasks per category before a category is reported):

1. Understanding / navigation — locate a symbol, explain a module, trace a call path.
2. Bugfix — reproduce, fix, and verify with a regression test.
3. Feature — implement a small, specified feature with tests.
4. Refactor — restructure without changing behaviour; existing tests must pass.
5. Tests — add or fix tests for specified behaviour.
6. Failed-test debugging — diagnose and fix a failing test.
7. Infrastructure — a bounded configuration or build change with a verifiable outcome.
8. Security review / fix — a specified vulnerability or hardening task with a security gate.
9. Multi-session / resumed — a task resumed from a checkpoint after a session break.
10. Large-repository navigation — the same categories above on a repository an order of magnitude larger than the development fixtures.

Synthetic repository lookup (`locate_helper_*` in `agent_optimizer/experiment.py`) is a **harness smoke test only**. It is not a workload category and its results are never reported as task savings.

### Holdout workload

A separate set of tasks, same categories, different repositories and task instances, registered before the development campaign begins and not used for tuning, threshold selection, or prompt design. Holdout tasks are run once per treatment that passed on development data. The concrete P1 holdout workload is registered in `benchmark/workload/holdout.json` (registered 2026-12-06, status `holdout_not_used`): **5 tasks, HOLD-01–HOLD-05**, disjoint from the development IDs. Do not use it for tuning.

## 15. Reporting

For every campaign, publish:

- The protocol version, the campaign registration (workload, tasks, verifiers, budget, margins, minimum meaningful effect), and the run manifests (task, revision, agent/model versions, argv, order, cache condition, requested vs observed effort).
- Per-pair raw data: success, total cost and constituents, turns, tool calls, retries, elapsed time, verifier outcome, and failure reason — in the unified telemetry schema v2 (`agent_optimizer/measurement.py`), with provenance labels (§3) and a data-completeness report. The legacy normalised schema v1 (`agent_optimizer/normalized.py`) remains a compatible entry point; new campaigns use schema v2.
- Paired differences with bootstrap CIs clustered by task, per category and pooled, with failure rates.
- The decision per treatment: `ENABLE`, `CONDITIONAL`, `DISABLE`, or `INSUFFICIENT_EVIDENCE`, with the evidence cited. `CONDITIONAL` names the condition (category, host, model) and the evidence still required.
- No price or quota conversion without a dated source. No percentage is reported without its denominator, its sample size, and its confidence interval.

## 16. Version history

- **1.0.0 — 2026-12-06.** Frozen in P0. Initial protocol: native control, eight single-change treatments, paired design, 20-pair promotion minimum (3 pairs = smoke test only), separate development/holdout workloads, non-inferiority margins, and the provenance and attribution rules in §3.
- **1.1.0 — 2026-12-06 (P1).** Checkpoint experiment CP-00–CP-03 registered; benchmark-control isolation table added (§7); unified telemetry schema v2; concrete development (DEV-01–DEV-10) and holdout (HOLD-01–HOLD-05) workloads registered; sample-size guidance; 20 pairs clarified as a provisional minimum, not automatic sufficient evidence; total-tokens rule corrected to require the reasoning-inclusion question to be answered. No results collected under any version.
**1.2.0 — 2026-12-06 (P2A).** Controlled campaign execution harness (`agent_optimizer/runner.py`): dry-run default, explicit authorization, deterministic seeded order, pinned fixture revision (Git tag `benchmark-fixture-v1` → P1 commit `a5f8195`, content hash recorded), isolated disposable Git worktrees, sandbox from task access, JSONL capture, external verification, schema-v2 records, budget enforcement by reserved execution slots, resume without repeating completed model executions. Workload quality fixes: DEV-06 now verifies the root cause via a hidden test (a workaround in orders.py does not pass); DEV-07 now verifies the test file actually exercises `format_price(12.5) == '$12.50'` before running it; DEV-09 now verifies `price_with_tax` behaviour via a hidden test and that `calculate_total` is unchanged. No results collected under any version.
**1.3.0 — 2026-12-06 (P2B).** Final execution safety review (repository-scoped campaign lock, atomic state persistence, interrupted-execution recovery, timeout capped by deadline, descendant cleanup, worktree ownership validation, verifier integrity); holdout correction (HOLD-01/02/04 replaced with distinct tasks, registered before any development results); checkpoint experiment is a real two-session experiment; pilot preflight. No results collected under any version.
- **1.3.1 — 2026-12-07 (P2B follow-up, ChatGPT review).** Reproducibility fixes: synthetic telemetry fixtures tracked; deterministic cross-platform fixture hashing (recorded hash `baec3853...`); remotely resolvable fixture revision (`fixture_revision_remote`, `fixture_ref`, HEAD fallback gated on the content hash); `^{commit}` existence checks; cross-platform locking/process-termination/atomic-write verification; CI `fail-fast: false` temporarily. No results collected under any version.
