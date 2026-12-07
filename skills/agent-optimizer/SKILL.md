---
name: agent-optimizer
description: Reduce avoidable context and execution overhead during coding, debugging, repository exploration and multi-session engineering while preserving correctness, security and verification.
---
# AgentOptimizer — native first (P0)

Run the task natively. Do not invoke this skill, the local controller, or any optional integration automatically. The default is the host's own tools, settings, permissions and verification, with the task sent verbatim.

## Work
State the outcome and acceptance criteria first. Make the smallest complete change that meets them. Reuse existing code. Use targeted native search, read only the ranges you need, and do not repeat a read or search unless state changed or evidence is missing. Run focused checks while editing and broader checks at integration boundaries. Preserve exit status, warnings and diagnostics; never rerun a side-effecting command to recover output. If a command fails twice, change approach; do not just retry it.

## Context
Keep the prompt prefix stable. Do not confuse cumulative input with context occupancy, and do not confuse quota pressure with occupancy or with historical token usage — they are separate, and an unavailable value stays unavailable. When resuming, read the bounded checkpoint (`docs/PROGRESS.md`, 300–600 words) once and verify its revision and working-tree state. Prune stale entries; never persist credentials or raw transcripts. A fresh session does not reset quota.

## Experimental only — never by default
The reasoning classifier, tool-selection profiles, memory retrieval, output compression, semantic navigation and runtime effort overrides are experimental. They stay behind explicit interfaces (`python -m agent_optimizer prepare|optimize|run --mode experimental`, `docs/BENCHMARK_PROTOCOL.md`) and are not enabled by evidence in P0. Treat their output as advisory. Never launch another model to optimise the active session, and never claim savings without a comparable verified outcome.

Load a reference only when you explicitly need it: [reasoning](references/reasoning.md), [context](references/context.md), [tools](references/tools.md), [memory](references/memory.md) or [verification](references/verification.md). References are not part of the native baseline.

Record observed, estimated and unavailable metrics separately. Report actual verification and unresolved limitations.
