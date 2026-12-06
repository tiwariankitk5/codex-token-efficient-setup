"""Context policy. Explicit session measurements only; never use cumulative usage as occupancy."""
from pathlib import Path
import json
import math
from datetime import datetime, timezone
from .budget import timestamp

MAX_BYTES = 512 * 1024

def numeric(value):
    return type(value) in (int,float) and math.isfinite(value)

def integer(value):
    return type(value) is int and value >= 0

def context_policy(occupancy=None, *, capacity=None, used=None, reserve=0,
                   thresholds=(50,70,85), provenance="manual"):
    if len(thresholds)!=3 or not all(numeric(x) for x in thresholds) or not 0<thresholds[0]<thresholds[1]<thresholds[2]<100:
        raise ValueError("Expected three increasing context thresholds between 0 and 100")
    if not integer(reserve):
        raise ValueError("Reserve must be a nonnegative integer")
    if capacity is not None and (not integer(capacity) or capacity==0):
        raise ValueError("Capacity must be a positive integer")
    if used is not None and (not integer(used) or capacity is None or used>capacity):
        raise ValueError("Used tokens require a valid capacity and must not exceed it")
    if occupancy is not None and (not numeric(occupancy) or not 0<=occupancy<=100):
        raise ValueError("Occupancy must be between 0 and 100")
    if used is not None:
        derived=100*used/capacity
        if occupancy is not None and abs(occupancy-derived)>0.1:
            raise ValueError("Conflicting occupancy measurements")
        occupancy=derived
    available=None if used is None else max(0,capacity-used)
    headroom=None if available is None else max(0,available-reserve)
    if occupancy is None:
        strategy="unknown: inspect host occupancy"
    elif occupancy>=thresholds[2] or (headroom==0 and reserve>0):
        strategy="evaluate compaction or checkpoint transition"
    elif occupancy>=thresholds[1]:
        strategy="evaluate compaction"
    elif occupancy>=thresholds[0]:
        strategy="limit optional additions"
    else:
        strategy="continue"
    return {"occupancy_percent":None if occupancy is None else round(occupancy,2),
            "capacity_tokens":capacity,"used_tokens":used,"available_tokens":available,
            "reserved_tokens":reserve,"unreserved_headroom_tokens":headroom,
            "strategy":strategy,"provenance":provenance if occupancy is not None else "unavailable",
            "automatic_compaction":False,"automatic_session_transition":False,
            "thresholds_percent":list(thresholds),
            "note":"Advisory only. Preserve relevant evidence and verification; fresh sessions do not reset quota."}

def inspect_lines(lines, now=None, max_age=900):
    """Read an explicitly selected session; use latest request total as historical proxy."""
    if now is None:
        now=datetime.now(timezone.utc).timestamp()
    latest=None
    compacted=False
    for line in lines:
        try:
            event=json.loads(line)
        except (TypeError,ValueError):
            continue
        if not isinstance(event,dict):
            continue
        p=event.get("payload")
        if not isinstance(p,dict):
            continue
        if event.get("type")=="compacted" or (event.get("type")=="event_msg" and p.get("type") in ("context_compacted","compacted")):
            compacted=True
        if event.get("type")!="event_msg" or p.get("type")!="token_count":
            continue
        info=p.get("info")
        if not isinstance(info,dict):
            continue
        stamp=timestamp(event.get("timestamp"))
        if stamp is None:
            continue
        if latest is None or stamp>=latest[0]:
            latest=(stamp,info)
            compacted=False
    result={"source":"explicit_codex_session","status":"unavailable","historical_request":None,
            "current_occupancy_percent":None,"age_seconds":None}
    if latest is None:
        return result
    stamp,info=latest
    age=now-stamp
    result["age_seconds"]=round(age,1)
    cap=info.get("model_context_window")
    last=info.get("last_token_usage")
    if isinstance(last,dict):
        used=last.get("total_tokens")
        if integer(cap) and cap>0 and integer(used) and used<=cap:
            result["historical_request"]=context_policy(capacity=cap,used=used,provenance="derived_last_request_proxy")
    if compacted:
        result["status"]="compacted_since_measurement"
    elif not 0<=age<=max_age:
        result["status"]="stale_or_future"
    elif result["historical_request"] is not None:
        result["status"]="recent_historical_proxy"
    return result

def inspect_session(path):
    path=Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Select a regular local session file")
    with path.open("rb") as stream:
        size=stream.seek(0,2)
        stream.seek(max(0,size-MAX_BYTES))
        if size>MAX_BYTES:
            stream.readline(MAX_BYTES)
        return inspect_lines(stream.read(MAX_BYTES).decode("utf-8",errors="replace").splitlines())