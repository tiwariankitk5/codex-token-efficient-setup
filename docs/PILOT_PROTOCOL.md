# Pilot Protocol

**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.2.0
**Manifest:** `benchmark/campaigns/pilot-dry-run.json`
**Campaign ID:** `PILOT-E00-001`

## Purpose

Validate the campaign infrastructure end-to-end (worktree creation, native execution, JSONL capture, external verification, schema-v2 measurement, cleanup) with a real model. **Not** to demonstrate optimization savings. The pilot has no treatment arm and no comparison; its outcome is "the infrastructure works" or "it does not", with the evidence in the result files.

## Tasks (exactly two)

| Task | Access | Why it is in the pilot |
|---|---|---|
| DEV-01 — "Which file defines the function calculate_total?" | read-only | Exercises the read-only path, the answer-extraction path (`check_answer.py` on the harness-owned `answer.txt`), and the read-only sandbox. |
| DEV-05 — "Fix the double discount in calculate_total" | workspace-write | Exercises the workspace-write path, the isolated writable worktree, and the pytest verifier on the agent's fix. |

## Limits

- Maximum model executions: **2**
- Maximum retries: **0**
- Maximum concurrency: **1** (sequential)
- Maximum campaign time: **1800 s** (30 minutes)
- Per-task timeout: **600 s**
- Agent/model: codex / codex
- Workload: pilot (DEV-01, DEV-05 only, resolved against the development workload)
- Repository revision: `a5f81958b5e6fddf71cd725467f1e4ef78162c58` (tag `benchmark-fixture-v1`)
- Checkpoint treatment: CP-00 (native session management)

No monetary budget is specified, and spending/quota cannot be observed by the planner, so monetary enforcement is **not** claimed. The operator must monitor the campaign and stop it at the first stop condition.

## Dry-run (no model call)

```bash
cd ~/workspace/agentoptimizer-repo
python -m agent_optimizer campaign plan --manifest benchmark/campaigns/pilot-dry-run.json
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/pilot-dry-run.json --results-dir benchmark/results/pilot-e00-001
```

Expected dry-run output: `valid: true`, `dry_run: true`, `execute: false`, execution order `["DEV-01", "DEV-05"]`, limits as above, `repository_revision` `a5f8195…`, `fixture_content_hash` `94714915c173bc7713ff5b99b2f7f0576c3984b444b548870dee17cbe68d89e1`.

## Authorization command (DO NOT EXECUTE without explicit authorization)

```bash
cd ~/workspace/agentoptimizer-repo
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/pilot-dry-run.json --results-dir benchmark/results/pilot-e00-001 --authorize
```

The `--authorize` flag is the explicit authorization for this run. It must not be run until the user has explicitly authorized the pilot, and it must not be run more than once for the same results directory (use `--resume` if the run is interrupted; resume does not repeat a completed model execution).

## Expected output artifacts

```
benchmark/results/pilot-e00-001/
  campaign_state.json      # authorization record, manifest, per-task status
  campaign_summary.json    # attempts, aggregation, executions_used (<= 2)
  DEV-01/
    PILOT-E00-001-DEV-01-attempt-1.jsonl
    PILOT-E00-001-DEV-01-attempt-1.json
    answer.txt
  DEV-05/
    PILOT-E00-001-DEV-05-attempt-1.jsonl
    PILOT-E00-001-DEV-05-attempt-1.json
  worktrees/               # empty after cleanup (worktrees are removed per task)
```

Each per-task result contains the status (`success`, `verification_failed`, `timeout`, `process_failed`, `excluded`, or `not_run`), the verifier outcome, the schema-v2 measurement record, fingerprints, host configuration, and the cleanup status.

## Success criteria for the pilot

1. Both tasks attempted, each with a result file and a JSONL file.
2. `executions_used` is exactly 2 (or fewer, if a stop condition fired first — in which case the reason must be recorded).
3. DEV-01's answer was extracted from the JSONL and verified externally.
4. DEV-05 ran in its own isolated worktree with `--sandbox workspace-write`, and that worktree was removed afterwards.
5. No model execution was repeated, and no worktree outside the campaign's own directory was removed.
6. The measurement records are complete enough to build a baseline table (or their incompleteness is recorded with reasons, not filled in).

## Separation

Pilot results live in `benchmark/results/pilot-e00-001/` only. They are **not** part of the registered development or holdout campaigns, and they must not be merged into the baseline (E00) dataset. The pilot is infrastructure validation, not a benchmark result.
