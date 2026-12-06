"""Reusable exploration sequence, independent of host."""
from .checkpoint import git_state
from .retrieval import safe_path
from pathlib import Path

def exploration_plan(project=".",*,path=None,symbol=None,broad=False):
    root=Path(project).resolve(strict=True)
    if path:
        safe_path(root,path)
    return {"scope":path or ".","symbol_supplied":bool(symbol),"broad_requested":bool(broad),
            "git":{k:v for k,v in git_state(root).items() if k!="revision"},
            "steps":["Understand requirements and acceptance criteria","Read applicable project and nested instructions","Verify repository state","Reuse known paths and symbols","Search targeted scope","Read relevant source ranges","Inspect callers and dependencies","Expand scope when evidence requires","Make smallest complete change","Verify correctness"],
            "preferred_strategy":"path" if path else "definition" if symbol else "text",
            "fallback":"Native search or authorized ripgrep; use host-confirmed symbol navigation for resolved relationships.",
            "broad_allowed_when_required":True,"automatic_edits":False}