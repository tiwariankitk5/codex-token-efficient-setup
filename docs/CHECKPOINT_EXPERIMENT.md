# Checkpoint Experiment — Registration (P1)

**Date:** 2026-12-06
**Branch:** `feature/p1-measurement`
**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.1.0, §5 (checkpoint experiment) and §14
**Status:** REGISTERED. No runs have been executed. No treatment is enabled by default.

## Treatments

| ID | Treatment | Exact configuration |
|---|---|---|
| CP-00 | Native session management | Control only. No additional AgentOptimizer checkpointing. The host's own session handling is used as-is. |
| CP-01 | Milestone-based checkpointing | Control + a bounded checkpoint (≤600 words, `docs/PROGRESS.md` or the task's checkpoint file) written at task milestones and read once at resume. |
| CP-02 | Context-pressure-triggered checkpointing | Control + a checkpoint written when a preregistered context-occupancy threshold is crossed. **Do not implement automatic pressure-triggered checkpointing unless reliable context occupancy is observable.** The occupancy source and its provenance must be recorded per run; if occupancy is unavailable, CP-02 cannot run. |
| CP-03 | Hybrid checkpointing | Control + a bounded checkpoint at meaningful stage boundaries (preregistered per task), with context pressure as a fallback trigger only. |

CP-00 is the control for this experiment. CP-01 is the same intervention as treatment T01 run as a dedicated experiment; CP runs must not be pooled with T01 runs collected under a different registration.

## Lifecycle measured (complete, per task and arm)

For every CP arm, measure the complete lifecycle, not just the resumed run:

1. **Checkpoint creation** — tokens, turns and time spent writing the checkpoint; checkpoint word count (must be ≤600).
2. **Checkpoint maintenance** — tokens, turns and time spent updating it at later milestones.
3. **Checkpoint retrieval** — tokens and time spent reading it at resume (read once, not repeatedly).
4. **Checkpoint verification** — whether the resumed session verified the checkpoint against the current code, and the cost of doing so.
5. **Context reconstruction** — turns, tool calls, and repeated repository exploration needed to rebuild context after resuming.
6. **Repeated repository exploration** — repeated reads/searches compared with CP-00 (redundancy tracker).
7. **Cached and uncached input** — separately, per turn, from host JSONL.
8. **Output and reasoning consumption** — separately.
9. **Task success** — deterministic verifier, as in the protocol.
10. **Recovery from interruptions** — one interrupted-and-resumed run per task where the protocol allows it: the session is interrupted at a preregistered point, resumed from the checkpoint, and the outcome is recorded.
11. **Staleness and incorrect checkpoint information** — whether the checkpoint contained information that was out of date or wrong at resume time, and whether the resumed session detected and corrected it. A checkpoint that misleads the resumed session is a failure of the treatment, not a neutral event.

## Bounds

- Checkpoint generation is bounded: ≤600 words, at most one checkpoint per milestone or stage boundary.
- A checkpoint is read once at resume. Re-reading it, or appending it to every turn, is a different treatment and is not CP-01/CP-03.
- Checkpoint content is fingerprinted (`agent_optimizer/fingerprints.py`) so a change in checkpoint content can be detected without attributing it to another input.

## What is NOT assumed

- **Do not assume that more frequent checkpointing improves efficiency.** Frequency is a measured variable. If CP-01/CP-02/CP-03 cost more than CP-00 for the same success rate, they fail.
- **Do not implement automatic pressure-triggered checkpointing unless reliable context occupancy is observable.** If the host does not expose context occupancy, CP-02 is unavailable for that host, and that is recorded — not worked around with a proxy (cumulative token usage is not occupancy; see `docs/OPTIMIZATION_DECISIONS.md` and the P0 correction on quota/occupancy/history separation).
- A checkpoint that is stale or incorrect is not "free": its verification and correction costs are counted, and a misleading checkpoint counts against the treatment.

## Workload

The checkpoint experiment runs on the development workload (`benchmark/workload/development.json`), with DEV-10 (multi-session continuation, starting from `CHECKPOINT.md`) as the primary task, and the other development tasks as secondary tasks where a session break is preregistered. The holdout workload is reserved for the final evaluation of a treatment that passed on development data.

## Decision rule

A CP treatment is promoted only under the protocol's general rules (§11, §13): ≥20 comparable successful pairs, preregistered power analysis, non-inferiority margins (success rate not >10 points below CP-00, no correctness/security regression), and the complete lifecycle cost included in cost per successful task. No default checkpointing is enabled during P1.
