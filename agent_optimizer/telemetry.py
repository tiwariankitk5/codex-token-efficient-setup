"""Normalized allowlisted metrics; missing values remain unavailable."""
from pathlib import Path
from tools.usage_analyzer import analyze
from .normalized import normalize,metric

def codex_usage(path):
    r = analyze(Path(path))
    metrics = {}
    reset = r["counter_decreases"] > 0
    for k,v in r["usage"].items():
        metrics[k] = {"value":None if reset else v,"provenance":"observed" if v is not None and not reset else "unavailable"}
    v = None if reset else r["uncached_input_tokens"]
    metrics["uncached_input_tokens"] = {"value":v,"provenance":"derived" if v is not None else "unavailable"}
    for k in ("context_occupancy","subscription_cost"):
        metrics[k] = {"value":None,"provenance":"unavailable"}
    metrics["context_capacity"] = {"value":r["context_window_capacity"],"provenance":"observed" if r["context_window_capacity"] else "unavailable"}
    normalized=normalize(dict(metrics,agent=metric("codex","observed")),counter_reset=reset,scope="single_session_cumulative")
    return {"agent":"codex","metrics":metrics,"counter_reset":reset,"malformed_records":r["malformed_records"],"normalized_telemetry":normalized}