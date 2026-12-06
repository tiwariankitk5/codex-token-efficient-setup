# Phase 5 — Bounded persistent context

Purpose: minimize repeated repository discovery across sessions while retaining correctness. This is a proposed workflow, not measured savings.

## Session lifecycle

- New unrelated task: use the relevant project instructions and targeted files; do not load unrelated checkpoints.
- Resuming work: read the relevant checkpoint once, verify revision and dirty state, reconcile stale claims, and start from the next concrete action. Do not assume a matching commit implies identical uncommitted files.
- During work: retain verified path/symbol references; update only when a milestone, decision, failure or next action materially changes.
- Handoff: replace obsolete state; record actual tests, remaining work and important constraints. Keep 300–600 words or less where practical; reference durable architecture/decision docs rather than embedding them. Do not omit essential safety constraints to meet the budget.
- Review at meaningful milestones and periodically (e.g. weekly for active projects). Preserve useful history in Git or decision records, not an append-only progress file. No credentials, raw transcripts, session IDs or full logs.

## Verification plan

Compare similar resumed tasks with and without a bounded checkpoint in isolated sessions, using equivalent prompts, model/effort, starting revision and independent quality gates. Track task completion, elapsed time, repeated exploration, checkpoint size and task-level usage deltas. Include the cost of writing/reading the checkpoint and failed attempts. Observe normal work first; no paid campaign authorized.

## Rollout

The reusable template is updated. This guide's own checkpoint records the implementation state. No changes to other projects or global settings; apply the template to other repositories only after preserving their existing progress and decisions.