# Campaign Execution

**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.2.0
**Runner:** `agent_optimizer/runner.py` (extends `agent_optimizer/campaign.py`, the P1 dry-run planner)

## Principles

- **Dry-run is the default.** `run_campaign` with `authorize=False` (and the CLI without `--authorize`) returns a plan and executes nothing: no model call, no worktree, no file writes outside the results directory.
- **Explicit authorization.** Live execution requires `authorize=True` from the caller. The authorization, the manifest hash, and the caller-supplied adapter are recorded in `campaign_state.json`. There is no implicit "execute" path.
- **No arbitrary commands from manifests.** The manifest may only contain the fields in `RUNNER_MANIFEST_FIELDS`. Unknown fields are rejected. The agent command is never taken from a manifest: the real adapter builds its argv from `native_plan`; the test adapter is a Python parameter.
- **Host-native, no prompt injection.** The prompt is the task text, verbatim (CP-01 appends a recorded checkpoint instruction, see `docs/CHECKPOINT_EXPERIMENT.md`). No optimizer guidance, no memory injection, no budget discovery.
**Safety (P2B, v1.3.0).** One campaign at a time per repository: a repository-scoped lock (`<repo>/.git/agentoptimizer-campaign.lock`, held for the whole live execution, released on process exit) refuses a second campaign against the same repository. Campaign state is persisted atomically (temp file + fsync + `os.replace`), so an interruption can never leave a truncated state file. A "started" marker is persisted **before** a model is launched; on resume, a task in state `started` is recorded as `interrupted` and is never automatically re-run (it may already have run and billed) — an operator decision is required. The per-task timeout is capped by the remaining campaign deadline. On timeout, the agent's whole process group is killed, so descendants are cleaned up too. Worktree removal validates ownership three ways (path inside the campaign worktree root, marker naming this campaign, path listed by `git worktree list`). Verifier integrity is checked by hash before each verification.

- **One slot per model execution, reserved before launch.** A worktree-creation failure before launch consumes no slot. A timeout, a failed verification, or a failed telemetry collection consumes its slot and is recorded — never silently re-run. A checkpoint experiment needs 2 slots per task (one per session).

## Running a campaign

Dry-run (no model call):

```bash
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/baseline-dry-run.json --results-dir benchmark/results/baseline-e00-001
```

Authorized execution (requires separate, explicit authorization; do not run without it):

```bash
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/baseline-dry-run.json --results-dir benchmark/results/baseline-e00-001 --authorize
```

Resume (does not repeat a completed model execution):

```bash
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/baseline-dry-run.json --results-dir benchmark/results/baseline-e00-001 --authorize --resume
```

## What happens per task

1. The task is looked up in the workload by ID; an ID not in the workload is rejected before any execution.
2. The manifest's `repository_revision` must match the workload's `fixture_revision`, and the fixture content hash must match the files on disk.
3. Tasks run in a deterministic randomized order (`random.Random(seed).shuffle`).
4. An isolated disposable Git worktree is created at the resolved fixture revision (`git worktree add --detach <dir> <revision>`). The agent works only inside `<worktree>/benchmark/fixtures/sample_repo`. If worktree creation fails, the task is recorded as `excluded` with the reason, and no model execution is launched.

    **Fixture revision resolution (v1.3.1).** The snapshot connector does not preserve local commit history, so the local P1 commit recorded as `fixture_revision` does not exist in a remote checkout, and the remote snapshot commit (`fixture_revision_remote`) does not exist in a local-only checkout. The runner resolves the first candidate that exists in the checkout (`fixture_revision`, then `fixture_revision_remote`, then `fixture_ref`, the `benchmark-fixture-v1` branch), checking existence with `^{commit}` — bare `rev-parse --verify` does not check existence for a raw SHA. If none resolves, the checkout HEAD is used only when the fixture content hash of the files on disk matches the recorded hash; otherwise the task is excluded. The recorded source is stored on the result as `fixture_revision_source`.
5. Fingerprints are recorded (task, instruction files, checkpoint content, repository revision) and the starting workspace state; the sandbox is chosen from the task's `access` (`read_only` → `--sandbox read-only`, `workspace_write` → `--sandbox workspace-write`). Read-only is the default and is never loosened for measurement.
6. The adapter runs the agent with the task on stdin, a per-task timeout, and JSONL stdout captured to `<results>/<task>/<execution_id>.jsonl`. On timeout the process is killed and the task is recorded as `timeout`.
7. JSONL is ingested with `measurement.load_jsonl_fixture` (duplicate lines and malformed events are counted on the record). If telemetry is missing or empty, that is recorded as `telemetry_error` — it does not trigger a second run.
8. The external deterministic verifier is run from outside the worktree. For read-only tasks the agent's answer is extracted from the JSONL (final `agent_message`) into a harness-owned `answer.txt`; the verifier reads that file, never the agent's own report.
9. A schema-v2 measurement record is built, with the verified outcome, agent/model versions, requested vs observed effort, and a data-completeness report.
10. The result is written to `<results>/<task>/<execution_id>.json` and the campaign state is updated. The worktree is then removed (`git worktree remove --force`); only paths carrying the campaign marker file are removed, and a cleanup failure is recorded on the result instead of deleting anything else.

## Budget enforcement

| Limit | Enforcement |
|---|---|
| Maximum model executions | A slot is reserved before launch; the campaign stops when the budget is exhausted. Remaining tasks are recorded as `not_run` with reason `execution budget exhausted`. |
| Maximum retries | Default 0. A retry would consume a new slot; the runner does not retry on telemetry or verification failure. |
| Campaign deadline | Checked before each task; remaining tasks are recorded as `not_run` with reason `campaign deadline reached`. |
| Per-task timeout | The agent process is killed at the timeout and the task is recorded as `timeout`. |
| Allowed models | The manifest model must be in `allowed_models`; anything else is rejected before execution. |
| Allowed task identifiers | Only IDs in `allowed_task_ids` that exist in the workload run; unknown IDs are rejected. |
| Allowed workspace paths | Worktrees are created only under `<results_dir>/worktrees`; the agent's cwd is the fixture directory inside its worktree. |
| Maximum concurrency | 1 (sequential). A manifest requesting more is rejected. |

**Not enforceable by the runner:** monetary spending and quota, because neither is observable from the host JSONL. The campaign planner states this explicitly; the operator must monitor spending and stop the campaign at the first stop condition. Do not claim monetary or quota enforcement where it cannot be observed.

## Results

```
benchmark/results/<campaign_id>/
  campaign_state.json      # authorization, manifest, per-task status, resume state
  campaign_summary.json    # attempts, aggregation (summarize_attempts), executions_used
  <task_id>/
    <execution_id>.jsonl   # captured agent JSONL
    <execution_id>.json    # result: status, verifier, measurement record, fingerprints, cleanup
    answer.txt             # extracted agent answer (read-only tasks)
  worktrees/               # removed after each task; only campaign-owned paths are removed
```

Statuses: `success`, `verification_failed`, `timeout`, `process_failed`, `excluded`, `not_run`. Failures and timeouts are retained in the aggregation; `summarize_attempts` computes cost per successful task over **all** attempts, and it is undefined at zero successes.

## Concurrency

Do not run two campaigns against the same repository at the same time. The runner enforces this with a repository-scoped lock (see above); a second campaign is refused rather than allowed to contend. Git worktree operations on one repository contend with each other (worktree locks), and a concurrent run was observed to produce transient failures in the test suite. Run campaigns sequentially.
