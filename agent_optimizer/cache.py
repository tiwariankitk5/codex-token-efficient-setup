"""Provider-reported cache counts and conservative continuity recommendations."""
import json
from pathlib import Path

def cache_summary(input_tokens=None, cached_input_tokens=None, cache_write_tokens=None, *, source="manual"):
    def valid(v):
        return type(v) is int and v >= 0
    state = "unavailable"
    if input_tokens is not None and not valid(input_tokens) or cached_input_tokens is not None and not valid(cached_input_tokens):
        state = "invalid"
    elif valid(input_tokens) and valid(cached_input_tokens):
        state = "observed_counts" if cached_input_tokens <= input_tokens else "invalid"
    usable = state == "observed_counts"
    return {
        "status":state,"source":source,
        "input_tokens":input_tokens if valid(input_tokens) else None,
        "cached_input_tokens":cached_input_tokens if valid(cached_input_tokens) else None,
        "uncached_input_tokens":input_tokens-cached_input_tokens if usable else None,
        "cached_input_percent":round(100*cached_input_tokens/input_tokens,2) if usable and input_tokens else None,
        "cache_write_tokens":cache_write_tokens if valid(cache_write_tokens) else None,
        "request_cache_hit_rate":None,"cache_invalidation_events":None,
        "subscription_savings":None,"provenance":"derived" if usable else "unavailable",
        "note":"Cached input fraction is not a request hit rate, token reduction, billing saving or subscription saving."
    }

def from_report(report):
    if not isinstance(report,dict):
        raise ValueError("Expected a telemetry report object")
    if report.get("complete_observation") is False or report.get("counter_reset") is True:
        return cache_summary(source="incomplete_report")
    if "telemetry" in report:
        return from_report(report["telemetry"])
    metrics=report.get("metrics")
    if not isinstance(metrics,dict):
        raise ValueError("Expected normalized telemetry metrics")
    def field(name):
        item=metrics.get(name)
        return item.get("value") if isinstance(item,dict) and item.get("provenance")=="observed" else None
    return cache_summary(field("input_tokens"),field("cached_input_tokens"),
                         field("cache_write_input_tokens"),source="normalized_telemetry")

def inspect_report(path):
    with Path(path).open("rb") as stream:
        data=stream.read(1024*1024+1)
    if len(data)>1024*1024:
        raise ValueError("Telemetry report exceeds 1 MiB")
    return from_report(json.loads(data.decode("utf-8-sig")))