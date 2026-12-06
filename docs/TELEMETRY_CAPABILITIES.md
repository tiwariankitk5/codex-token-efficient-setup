# Telemetry capabilities
Read-only schema inspection of up to 600 lines from each of three recent session JSONL files; no raw transcript or IDs exported.
| Metric | Classification | Evidence |
|---|---|---|
| Input/cached/output/reasoning/total | Direct logged fields | last_token_usage and total_token_usage |
| Uncached | Derived if input inclusive | input minus cached |
| Cache write | Field present | cache_write_input_tokens; semantics unverified |
| Reasoning inclusion | Direct flag | last_usage_includes_reasoning |
| Context capacity | Direct | model_context_window |
| Context utilization | Unverified | cumulative totals not occupancy |
| Compaction/invalidation | Not observed | absence not established |
| Cache hit proportion | Derived | cached/input, not request hit rate |
| Cache miss events | Unavailable | uncached volume not miss count |
| Model/effort | Config present; user-reported active turn | verify per run |
| Provider usage | Local reported fields | provenance/reconciliation unverified |
| Provider cost | Unavailable | no invoice evidence |
| Rate limits | Fields present | primary, secondary, credits, plan_type; formula unknown |
| Session identifiers | session_meta present | retain only local pseudonym |
Observed event types include task_started, task_complete, item_completed, thread_settings_applied, token_count, token_usage_record, turn_context, response_item message/reasoning/custom_tool_call/custom_tool_call_output.
Trajectory design: verify call/result IDs and exit schemas before classifying; count turns vs requests separately, commands, failures, retries, normalized repeat searches and file reads, exploration and reconstruction (label heuristic), session links/resumption and elapsed verified completion. Missing outcomes remain unknown. Deduplicate cumulative snapshots and event aliases; never sum cumulative counts. Do not double-count reasoning or cache writes. Validate nonnegative deltas and resets. Allowlisted aggregates only; no prompts, paths, secrets or raw arguments exported.
Subscription rate limits distinct from API-equivalent estimate and actual billing. Dated matching prices required for estimates; unknown prices => unavailable.