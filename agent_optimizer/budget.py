"""Bounded local Codex quota observations, never billing estimates."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import math

MAX_BYTES = 512 * 1024
MAX_FILES = 8
MAX_AGE = 900

def normalized_budget(observations, now, max_age=MAX_AGE):
    """Normalize explicit resource budgets without mixing billing and subscription units."""
    if not number(now) or not number(max_age) or max_age<=0:
        raise ValueError("Invalid budget clock")
    if not isinstance(observations,list) or len(observations)>100:
        raise ValueError("Expected at most 100 resource observations")
    windows=[]
    rejected=0
    for item in observations:
        if not isinstance(item,dict):
            rejected+=1;continue
        kind=item.get("kind")
        used,limit,stamp,reset=(item.get(k) for k in ("used","limit","observed_at","resets_at"))
        unit=item.get("unit")
        allowed={"subscription_percent":"percent","tokens":"tokens","requests":"requests","api_cost":"USD","estimated_cost":"USD"}
        if kind not in allowed or unit!=allowed[kind] or not all(number(v) for v in (used,limit,stamp)) or not 0<=used or limit<=0 or not 0<=now-stamp<=max_age or (reset is not None and (not number(reset) or reset<=now)):
            rejected+=1;continue
        percent=100*used/limit
        if not math.isfinite(percent):
            rejected+=1;continue
        windows.append({"kind":kind,"unit":unit,"used":used,"limit":limit,"used_percent":round(percent,2),"resets_at_epoch":reset,"provenance":"estimated" if kind=="estimated_cost" else "user_supplied"})
    observed=[w["used_percent"] for w in windows if w["kind"]!="estimated_cost"]
    pressure=max(observed) if observed else None
    return {"windows":windows,"rejected_observations":rejected,"pressure_percent":pressure,"subscription_and_cost_separate":True,"remaining_task_forecast":None}

def number(v):
    return type(v) in (int, float) and math.isfinite(v)

def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return d.timestamp() if d.tzinfo else None
    except (ValueError, OverflowError, OSError):
        return None

def latest_snapshot(lines):
    """Choose a whole snapshot; never combine windows from different events."""
    latest = None
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(event, dict) or event.get("type") != "event_msg":
            continue
        p = event.get("payload")
        if not isinstance(p, dict) or p.get("type") != "token_count":
            continue
        rate = p.get("rate_limits")
        stamp = timestamp(event.get("timestamp"))
        if not isinstance(rate, dict) or stamp is None:
            continue
        if latest is None or stamp >= latest[0]:
            latest = (stamp, rate)
    return latest

def evaluate(snapshot, now, max_age=MAX_AGE):
    result = {"source":"local_codex_session_observation","status":"unavailable",
              "age_seconds":None,"windows":[],"used_percent":None,
              "account_scope_verified":False}
    if snapshot is None:
        return result
    stamp, rate = snapshot
    age = now - stamp
    result["age_seconds"] = round(age, 1)
    if age < 0 or age > max_age:
        result["status"] = "stale_or_future"
        return result
    # Explicit non-Codex buckets must not be used for the Codex policy.
    if rate.get("limit_id") not in (None, "codex"):
        result["status"] = "different_limit_bucket"
        return result
    for name in ("primary","secondary"):
        w = rate.get(name)
        if not isinstance(w, dict):
            continue
        used, minutes, reset = (w.get(k) for k in ("used_percent","window_minutes","resets_at"))
        if not all(number(x) for x in (used,minutes,reset)):
            continue
        if not (0 <= used <= 100 and 0 < minutes <= 525600 and now < reset <= stamp + minutes*60 + 60):
            continue
        result["windows"].append({"slot":name,"window_minutes":minutes,
            "used_percent":used,"remaining_percent":round(100-used,2),"resets_at_epoch":reset})
    if result["windows"]:
        result["used_percent"] = max(w["used_percent"] for w in result["windows"])
        result["status"] = "recent_observation"
    return result

def discover(root=None, now=None):
    """Read only recent bounded tails from today's and yesterday's local logs."""
    now = datetime.now(timezone.utc).timestamp() if now is None else now
    root = Path(root) if root is not None else Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"sessions"
    from datetime import timedelta
    dates = {datetime.fromtimestamp(now, timezone.utc).date(), datetime.fromtimestamp(now).date()}
    dates |= {d-timedelta(days=1) for d in dates}
    candidates = []
    try:
        for day in dates:
            folder = root / day.strftime("%Y") / day.strftime("%m") / day.strftime("%d")
            if not folder.is_dir() or not folder.resolve().is_relative_to(root.resolve()):
                continue
            for p in folder.glob("*.jsonl"):
                if not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root.resolve()):
                    candidates.append((p.stat().st_mtime,p))
        latest = None
        for _,p in sorted(candidates,key=lambda item:item[0],reverse=True)[:MAX_FILES]:
            try:
                with p.open("rb") as stream:
                    size=stream.seek(0,2)
                    stream.seek(max(0,size-MAX_BYTES))
                    if size>MAX_BYTES:
                        stream.readline(MAX_BYTES)
                    lines=stream.read(MAX_BYTES).decode("utf-8",errors="replace").splitlines()
                snapshot=latest_snapshot(lines)
                if snapshot is not None and (latest is None or snapshot[0]>latest[0]):
                    latest=snapshot
            except OSError:
                continue
        return evaluate(latest,now)
    except OSError:
        return evaluate(None,now)