"""Read existing Codex JSONL logs locally; output allowlisted aggregates only."""
import argparse
import json
import os
from pathlib import Path

FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens",
          "reasoning_output_tokens", "total_tokens", "cache_write_input_tokens")
CALL_TYPES = {"function_call", "custom_tool_call", "local_shell_call"}
def count(value):
    return value if type(value) is int and value >= 0 else None

def analyze(path):
    latest = {}
    previous = {}
    resets = 0
    malformed = 0
    snapshots = 0
    calls = set()
    anonymous_calls = 0
    turns = 0
    limits = {}
    reasoning_included = None
    capacity = None
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                malformed += 1
                continue
            if not isinstance(event, dict):
                malformed += 1
                continue
            p = event.get("payload")
            if not isinstance(p, dict):
                continue
            kind = p.get("type")
            if event.get("type") == "response_item" and isinstance(kind, str) and kind in CALL_TYPES:
                key = p.get("call_id") or p.get("id")
                if isinstance(key, str) and key:
                    calls.add(key)
                else:
                    anonymous_calls += 1
            if event.get("type") == "event_msg" and kind == "task_started":
                turns += 1
            if event.get("type") != "event_msg" or kind != "token_count":
                continue
            rate = p.get("rate_limits")
            if isinstance(rate, dict):
                for name in ("primary", "secondary"):
                    window = rate.get(name)
                    if isinstance(window, dict):
                        safe = {}
                        for field in ("used_percent", "window_minutes", "resets_at"):
                            v = window.get(field)
                            if type(v) in (int, float) and 0 <= v < float("inf"):
                                safe[field] = v
                        if safe:
                            limits[name] = safe
            info = p.get("info")
            if not isinstance(info, dict):
                continue
            cap = count(info.get("model_context_window"))
            if cap:
                capacity = cap
            flag = info.get("last_usage_includes_reasoning")
            if type(flag) is bool:
                reasoning_included = flag
            usage = info.get("total_token_usage")
            if not isinstance(usage, dict):
                continue
            values = {k: count(usage.get(k)) for k in FIELDS}
            values = {k: v for k, v in values.items() if v is not None}
            if not values:
                continue
            snapshots += 1
            if any(values[k] < previous[k] for k in values.keys() & previous.keys()):
                resets += 1
            previous.update(values)
            latest = values
    inp, cached = latest.get("input_tokens"), latest.get("cached_input_tokens")
    uncached = inp - cached if inp is not None and cached is not None and cached <= inp else None
    return {
        "usage": {k: latest.get(k) for k in FIELDS},
        "uncached_input_tokens": uncached,
        "cached_input_percent": round(100 * cached / inp, 2) if uncached is not None and inp else None,
        "last_usage_includes_reasoning": reasoning_included,
        "context_window_capacity": capacity,
        "token_snapshots": snapshots,
        "counter_decreases": resets,
        "tool_calls_observed": len(calls) + anonymous_calls,
        "tool_calls_without_id": anonymous_calls,
        "task_start_events": turns,
        "malformed_records": malformed,
        "rate_limit_snapshot": limits,
    }

def summarize(reports):
    result = {}
    for key in FIELDS:
        values = [r["usage"][key] for r in reports if not r["counter_decreases"]]
        result[key] = sum(values) if values and all(v is not None for v in values) else None
    inp, cached = result["input_tokens"], result["cached_input_tokens"]
    eligible = [r for r in reports if not r["counter_decreases"]]
    invalid_cache = sum(r["usage"]["input_tokens"] is not None and r["usage"]["cached_input_tokens"] is not None and r["usage"]["cached_input_tokens"] > r["usage"]["input_tokens"] for r in eligible)
    uncached = inp - cached if not invalid_cache and inp is not None and cached is not None and cached <= inp else None
    return {"sessions_scanned": len(reports),
            "sessions_excluded_for_counter_decrease": sum(bool(r["counter_decreases"]) for r in reports),
            "latest_cumulative_snapshot_sums": result,
            "uncached_input_tokens": uncached,
            "sessions_with_invalid_cache_count": invalid_cache,
            "cached_input_percent": round(100 * cached / inp, 2) if uncached is not None and inp else None,
            "tool_calls_observed": sum(r["tool_calls_observed"] for r in reports),
            "task_start_events": sum(r["task_start_events"] for r in reports),
            "malformed_records": sum(r["malformed_records"] for r in reports),
            "billing_cost": None, "subscription_consumption_delta": None,
            # P0.4: no task attribution from cumulative snapshots.
            "task_attribution": "unavailable",
            "attribution_reason": "Latest cumulative snapshots per file; resumed or duplicated files may overlap and concurrent sessions prevent reliable task attribution.",
            "reasoning_accounting": "reasoning_output_tokens are reported separately and are never added to total_tokens.",
            "provenance_distinction": "measured: host-reported counters; estimated: derived uncached input; unavailable: missing or invalid, never fabricated.",
            "note": "Latest cumulative snapshot per file, not a time-window or task delta. Resumed or duplicated files may overlap; do not interpret sums as unique account usage. Reasoning/cache-write fields are not added to totals. Rate snapshots are not additive."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions", type=Path, default=Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions")
    parser.add_argument("--latest", type=int, default=3, help="Number of most recently modified files")
    parser.add_argument("--per-file", action="store_true", help="Include anonymous per-file aggregates")
    args = parser.parse_args()
    if not 1 <= args.latest <= 100:
        parser.error("--latest must be between 1 and 100")
    if not args.sessions.is_dir():
        parser.error("Session directory not found or inaccessible")
    try:
        paths = sorted(args.sessions.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:args.latest]
    except OSError:
        parser.error("Unable to enumerate session files")
    reports = []
    unreadable = 0
    for path in paths:
        try:
            reports.append(analyze(path))
        except OSError:
            unreadable += 1
    output = summarize(reports)
    output["unreadable_files"] = unreadable
    if args.per_file:
        output["sessions"] = reports
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0 if reports else 1

if __name__ == "__main__":
    raise SystemExit(main())