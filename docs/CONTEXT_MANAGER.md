# Context budget manager

The context manager distinguishes cumulative session usage, latest request usage, and actual host-reported occupancy. Never divide cumulative input or total session tokens by context capacity.

## Commands

`python -m agent_optimizer context` reports unknown occupancy safely.

`python -m agent_optimizer context --capacity 200000 --used 150000 --reserve 20000` evaluates explicitly supplied measurements. This example gives 75% occupancy and 30000 unreserved tokens. Do not use hypothetical numbers as actual host telemetry.

`python -m agent_optimizer context --occupancy 75` accepts an explicit current host percentage. `--thresholds 50 70 85` configures advisory boundaries. The run command accepts `--occupancy` for its policy decision.

`python -m agent_optimizer context --session PATH_TO_LOCAL_JSONL` reads only a bounded tail of the explicitly selected session file. The latest request total divided by its associated capacity is a historical proxy, not current occupancy. Stale measurements and observed subsequent compaction are flagged. A previous session is never automatically substituted for a new one.

## Policy

Default boundaries: below 50% continue; 50% limit optional additions; 70% evaluate compaction; 85% evaluate compaction or checkpoint transition. Exhaustion of explicitly reserved headroom also triggers transition evaluation. These thresholds are heuristics. Preserve essential evidence, user requirements and verification. Prefer stable instruction prefixes and targeted retrieval. Do not compact automatically or abandon a useful cache simply to lower a displayed percentage.

## Evidence and limitations

Upstream Codex token usage and context status implementations distinguish latest request metrics and cumulative session totals:
- https://github.com/openai/codex/blob/main/codex-rs/tui/src/token_usage.rs
- https://github.com/openai/codex/blob/main/codex-rs/app-server-protocol/schema/json/v2/ThreadTokenUsageUpdatedNotification.json
- https://github.com/openai/codex/blob/main/codex-rs/core/src/session/context_window.rs

Live App Server occupancy acquisition and automatic compaction are not implemented. The historical parser and manual policy are regression-tested; current occupancy remains unknown absent explicit measurement. Per-component attribution and token savings remain unverified. No model calls are required.