"""Explicit local configuration, validated against an allowlist."""
import json
from pathlib import Path
# P0.3: no automatic budget discovery. Budget discovery reads local
# session logs and must be explicitly requested (--auto-budget), never
# implied by running a task. tool_guidance was already off by default.
DEFAULTS={"memory_max_chars":4000,"auto_budget":False,"tool_guidance":False}
def load_config(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink(): raise ValueError("Select a regular configuration file")
    with p.open("rb") as f: raw=f.read(16385)
    if len(raw)>16384: raise ValueError("Configuration exceeds 16 KiB")
    value=json.loads(raw.decode("utf-8-sig"))
    if not isinstance(value,dict) or set(value)-set(DEFAULTS): raise ValueError("Unknown configuration keys")
    result=dict(DEFAULTS,**value)
    if type(result["memory_max_chars"]) is not int or not 0<=result["memory_max_chars"]<=16000: raise ValueError("Invalid memory budget")
    if any(type(result[k]) is not bool for k in ("auto_budget","tool_guidance")): raise ValueError("Expected boolean setting")
    return result