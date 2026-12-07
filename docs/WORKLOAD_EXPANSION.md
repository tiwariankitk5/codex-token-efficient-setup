# Workload Expansion Plan

**Current workload:** `docs/BENCHMARK_PROTOCOL.md` v1.2.0, §14; `docs/BENCHMARK_WORKLOAD.md`
**Status:** initial small-repository infrastructure benchmark only. It is **not** a representation of large-scale software engineering, and no result from it may be described as one.

## Current workload, honestly described

- One fixture package (`benchmark/fixtures/sample_repo`): ~5 modules, ~27 tests, one intentional bug per task family.
- 10 development tasks (one per category), 5 holdout tasks.
- All tasks are deterministic, with objective verifiers that fail on the fixture and pass on a golden solution (checked by hand for DEV-05/06/07/08/09, HOLD-03/05, and the hidden tests).
- Verifiers live outside the agent-writable worktree; hidden tests live outside it too.

## Known limitations of the current workload

1. **One task per category.** The protocol requires a minimum of 3 tasks per category before a category is reported. The current workload supports task-level and pooled reporting only.
2. **Holdout tasks duplicate development tasks.** HOLD-01, HOLD-02 and HOLD-04 are the same tasks as DEV-01, DEV-02 and DEV-04 (same verifier, same expected answer). They do not test generalization; they were registered to reserve the holdout slots, not as distinct tasks. They must be replaced with distinct tasks before any holdout campaign is run (see §3).
3. **DEV-10's checkpoint behaviour is not verified.** Its verifier checks the final fix only; whether the agent actually read and verified the checkpoint is not observable from code. The checkpoint experiment (CP-00 vs CP-01) measures the checkpoint lifecycle separately, with its own instrumentation.
4. **DEV-06's multi-file character is thin.** The root cause is in one file (`pricing.py`); the multi-file aspect is that the symptom appears in another file (`orders.py`). The hidden test now verifies the root cause, so a workaround in `orders.py` does not pass — but a genuinely multi-file bug (a bug whose fix spans two files) is not yet represented.
5. **No large-repository navigation.** Repository exploration (DEV-03) is over 5 modules. There is no task that requires navigating a large codebase, following imports across many files, or using search over a large tree.
6. **No long-running or multi-step tasks.** Every task is completable in a single session with a handful of turns. There is no task that requires planning across sessions, or that has a long horizon.
7. **Python only.** The fixture is a single Python package. No other language, build system, or dependency manager is represented.

## Expansion plan (not executed; no experiments run)

### Stage 1 — medium repository (next workload version, v2)

- **Goal:** a fixture of roughly 30–60 modules with a real dependency graph, a test suite of ~200 tests, and a small amount of documentation that can be wrong.
- **Tasks:** add at least 2 more tasks per category (to reach the protocol's minimum of 3 per category), including:
  - a genuinely multi-file bug (fix spans two files, with a hidden test that fails if either half is missing),
  - a repository-exploration task that requires following an import chain across at least 4 files,
  - a documentation-correction task where the documentation is wrong in two places, not one,
  - a feature task with a hidden test that covers at least 3 behaviours.
- **Holdout:** replace HOLD-01, HOLD-02 and HOLD-04 with distinct tasks (new symbols, new files, new expected answers), keeping the IDs and the registration date of the replacement recorded in the protocol changelog.
- **Verification:** every new task's verifier must fail on the fixture and pass on a golden solution, checked by hand before registration; hidden tests must live outside the agent-writable workspace.

### Stage 2 — large repository (workload v3)

- **Goal:** a fixture of roughly 200+ modules, or a vendored real open-source repository at a pinned revision, with its own test suite.
- **Tasks:** large-repository navigation (find a symbol defined in a large tree, trace a call chain across many files), a bug that requires reading a large file or several files to localize, and a refactoring task across many call sites.
- **Constraints:** the fixture must still be deterministic (pinned revision, no network at test time), the verifier must still be deterministic, and the agent must still run in an isolated worktree at the pinned revision. If the real repository's test suite is slow, the verifier must run a named subset, not the whole suite.
- **Cost:** large-repository tasks will use more tokens and more turns; the campaign budget and per-task timeout must be set from the pilot and baseline measurements, not guessed.

### Stage 3 — multi-language / multi-tool (workload v4, only if the question requires it)

- Add a second language (e.g. TypeScript or Go) only if a treatment's effect is expected to differ by language. Do not expand languages for completeness alone; each new language multiplies the verifier and fixture maintenance cost.

## Rules for any expansion

1. **Register before running.** New tasks and their verifiers are registered in the workload JSON and the protocol changelog before any campaign uses them. The holdout is registered before development results are known.
2. **Fail on the fixture, pass on gold.** No task is registered until its verifier fails on the starting fixture and passes on a golden solution, checked by hand.
3. **Verifiers outside the worktree.** No verifier, hidden test, or expected answer may be writable by the agent.
4. **No gaming.** A test-generation task must verify that the generated test actually exercises the required behaviour (as DEV-07 now does); a refactoring task must verify behaviour, not string matches (as DEV-09 now does); a multi-file task must verify the root cause, not a workaround (as DEV-06 now does).
5. **Version the workload.** Each workload version gets a new fixture revision (a real Git tag) and a new content hash, recorded in the workload JSON and the protocol changelog. Old versions are retained, not overwritten.
6. **Do not claim representation.** A workload is described by what it is (small / medium / large, Python, N tasks, M categories), never by what it is not.
