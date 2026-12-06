# Session and checkpoint management

Use `python -m agent_optimizer checkpoint --max-words 600` to inspect the project checkpoint. The inspector checks repository root, HEAD, dirty working-tree status, file bounds, and an explicit `Revision:` field. A matching revision and clean tree do not independently verify the accuracy of saved facts. Historical revision mentions are not treated as a declared current revision.

Use `python -m agent_optimizer session --relationship related --occupancy 75` with actual host-reported occupancy. Related tasks favor continuing useful context; unrelated tasks favor a fresh session without importing irrelevant history. At high occupancy, evaluate compaction or a reviewed checkpoint handoff. Use `--compaction-supported` only after verifying host support. Unknown occupancy remains unknown.

Session plans are advisory. They never resume, compact, fork, or replace a host thread automatically. A fresh session does not reset quotas. Read applicable instructions, verify repository state and relevant facts, preserve decisions, blockers, verification and next action, and prune stale entries. Existing checkpoints are never overwritten by inspection.