"""Versioned, allowlisted telemetry contract. No prompts, session IDs or arbitrary metadata."""
import math
import re
import json
from pathlib import Path
PROVENANCE={"observed","derived","estimated","unavailable"}
COUNTS=("input_tokens","cached_input_tokens","uncached_input_tokens","output_tokens","reasoning_output_tokens","cache_write_input_tokens","total_tokens","context_capacity","tool_calls","assistant_turns","failed_commands","retries","compaction_events","session_resumptions")
NUMBERS=("context_occupancy","elapsed_seconds","quota_used_percent")
TEXT=("agent","model","reasoning_effort")
FIELDS=COUNTS+NUMBERS+TEXT+("verified_task_outcome",)
def metric(value=None, provenance="unavailable"):
    return {"value":value,"provenance":provenance}
def validate_value(key,v):
    if key in COUNTS:
        return type(v) is int and v>=0
    if key in NUMBERS:
        return type(v) in (int,float) and math.isfinite(v) and v>=0 and (key=="elapsed_seconds" or v<=100)
    if key in TEXT:
        if key=="agent":
            return v in ("codex","claude","gemini","copilot","cursor","opencode","windsurf","cline","roo","generic")
        if key=="reasoning_effort":
            return v in ("minimal","low","medium","high","extra_high","xhigh","none","max")
        return isinstance(v,str) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}",v)) and not re.fullmatch(r"[0-9a-fA-F-]{24,}",v)
    return type(v) is bool

def normalize(metrics, *, complete=None, counter_reset=False, scope="single_execution"):
    if not isinstance(metrics,dict) or scope not in ("single_execution","single_session_cumulative","unknown"):
        raise ValueError("Invalid telemetry contract")
    if complete is not None and type(complete) is not bool or type(counter_reset) is not bool:
        raise ValueError("Invalid observation flags")
    out={}
    invalid=[]
    for key in FIELDS:
        item=metrics.get(key)
        if item is None:
            out[key]=metric()
            continue
        if not isinstance(item,dict) or item.get("provenance") not in PROVENANCE:
            invalid.append(key);out[key]=metric();continue
        p,v=item["provenance"],item.get("value")
        if (p=="unavailable" and v is None):
            out[key]=metric();continue
        if p=="unavailable" or not validate_value(key,v):
            invalid.append(key);out[key]=metric();continue
        if key in COUNTS and (counter_reset or complete is False):
            out[key]=metric();continue
        out[key]=metric(v,p)
    a,b=out["input_tokens"],out["cached_input_tokens"]
    u=out["uncached_input_tokens"]
    if a["value"] is not None and b["value"] is not None:
        if b["value"]>a["value"] or (u["value"] is not None and u["value"]!=a["value"]-b["value"]):
            invalid.append("uncached_input_tokens");out["uncached_input_tokens"]=metric()
        # Do not re-derive missing counts: source may have detected invalid constituent snapshots.
    return {"schema_version":1,"scope":scope,"complete_observation":complete,"counter_reset":counter_reset,
            "metrics":out,"invalid_fields":sorted(set(invalid)),
            # P0.4: provenance is labelled, never fabricated. Missing values
            # stay unavailable. Reasoning tokens are reported separately
            # and are never added to total_tokens.
            "provenance_distinction":"measured: host-reported counters; observed: host-reported fields; estimated: derived values such as uncached input (input minus cached); requested: effort/model as requested, not as observed; unavailable: missing or invalid, never fabricated.",
            "reasoning_accounting":"reasoning_output_tokens are reported separately and are never added to total_tokens.",
            "task_attribution":"single_execution_only; no attribution to a task beyond the single execution or session in scope.",
            "note":"No cross-session aggregation; cached/reasoning tokens are not added to totals. Process success is not verified task outcome."}

def inspect_normalized(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("Select a regular JSON report")
    with p.open("rb") as f:
        data=f.read(1024*1024+1)
    if len(data)>1024*1024: raise ValueError("Report exceeds 1 MiB")
    r=json.loads(data.decode("utf-8-sig"))
    if not isinstance(r,dict): raise ValueError("Expected report object")
    r=r.get("normalized_telemetry",r)
    if not isinstance(r,dict) or r.get("schema_version")!=1: raise ValueError("Unknown telemetry schema")
    return normalize(r.get("metrics"),complete=r.get("complete_observation"),counter_reset=r.get("counter_reset",False),scope=r.get("scope","unknown"))