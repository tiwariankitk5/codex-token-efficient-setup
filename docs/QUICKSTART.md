# AgentOptimizer quick start
Use `python -m agent_optimizer tools navigation --agent codex --profile repository_navigation` for a task-specific tool plan. `run` includes that plan automatically; `--tool-guidance` optionally sends short advisory instructions during explicit execution. No tool permissions or configuration are modified. See TOOL_SELECTION.md.
Use `python -m agent_optimizer session --relationship related --occupancy 75` to evaluate session continuity with an actual measured occupancy, `python -m agent_optimizer checkpoint` to inspect the current checkpoint, and `python -m agent_optimizer cache --input 50487 --cached 40064` to evaluate example observed token counts. See SESSION_MANAGEMENT.md and CACHE_OPTIMIZATION.md. These commands do not change live threads.
For context management, use `python -m agent_optimizer context --occupancy 75` with an actual host-reported percentage, or inspect an explicitly selected session using `context --session PATH`. See CONTEXT_MANAGER.md for capacity, reserve and historical proxy semantics. No automatic compaction or fresh-session action is taken.
Use `python -m agent_optimizer budget` to inspect recent local Codex quota observations without a model call. `run codex` automatically reads bounded recent session-log tails unless `--no-auto-budget` is supplied. An explicit `--usage` overrides discovery. Observations older than 15 minutes, future timestamps and expired reset windows are rejected. Account scope is unverified; this is advisory pressure, not a direct account quota query. The controller never infers context occupancy from cumulative tokens.
The Windows npm-installed Codex native binary is detected automatically for the verified package layout. Explicit execution streams JSONL, displays agent messages on stderr, and emits an aggregate report on stdout. No raw events are retained by AgentOptimizer; host session persistence is unchanged. Missing fields remain unavailable. Use --usage and --occupancy only for current observed percentages; these are manual inputs, not automatically retrieved. Execution status and requested effort are distinct from independently observed applied effort. The first live non-JSONL run passed; JSONL telemetry is currently synthetic-test verified.
Requires Python 3.11+ for optional controller; skill itself has no runtime dependency.
From the repository root:
    python -m agent_optimizer recommend "fix a typo"
    python -m agent_optimizer recommend "database migration" --usage 95
    python -m agent_optimizer capabilities
    python -m agent_optimizer doctor
    python -m agent_optimizer plan codex high
    python -m agent_optimizer install codex --project .
    python -m agent_optimizer install codex --project . --apply
    python -m agent_optimizer rollback codex --project . --apply
    python -m unittest discover -s tests -v
Install defaults to dry-run; existing differing skill files are never overwritten. Rollback removes only an exact unchanged copy of the distributed skill. For a different host, manually copy skills/agent-optimizer into the host's documented skills location or use its instructions interface.
The runtime plan is inspectable but not executed; it does not adjust a running desktop session. No paid model calls are performed.

Preview a task-specific launch with `python -m agent_optimizer run codex "review architecture"`. To deliberately authorize a single read-only Codex model run, add `--supported medium high --execute` only if the selected model actually supports those levels. This can consume account usage. The launcher checks native executable availability and CLI flags, refuses shell shims, and never disables approval controls. No live execution has been verified in this environment.