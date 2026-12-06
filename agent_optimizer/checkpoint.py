"""Read bounded project checkpoints without exporting content."""
from pathlib import Path
import subprocess
import re

def git_state(root):
    result={"revision":None,"worktree_dirty":None,"repository_verified":False}
    try:
        top=subprocess.run(["git","-C",str(root),"rev-parse","--show-toplevel"],capture_output=True,text=True,timeout=5)
        if top.returncode or Path(top.stdout.strip()).resolve()!=root:
            return result
        r=subprocess.run(["git","-C",str(root),"rev-parse","HEAD"],capture_output=True,text=True,timeout=5)
        if r.returncode or not re.fullmatch(r"[0-9a-f]{40,64}",r.stdout.strip()):
            return result
        result["revision"]=r.stdout.strip()
        result["repository_verified"]=True
        status=subprocess.run(["git","-C",str(root),"status","--porcelain=v1","-z","--untracked-files=normal"],capture_output=True,timeout=5)
        if status.returncode==0:
            result["worktree_dirty"]=bool(status.stdout)
    except (OSError,subprocess.TimeoutExpired,ValueError):
        pass
    return result

def inspect_checkpoint(project, max_words=600):
    if type(max_words) is not int or not 1<=max_words<=5000:
        raise ValueError("Checkpoint budget must be between 1 and 5000 words")
    root = Path(project).resolve(strict=True)
    p = root / "docs" / "PROGRESS.md"
    state=git_state(root)
    report={"word_count":None,"max_words":max_words,"revision_mentioned":None,
            "declared_revision_matches":None,"worktree_dirty":state["worktree_dirty"],
            "repository_verified":state["repository_verified"],"freshness":"unverified"}
    if not p.exists():
        return dict(report,status="missing")
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root) or p.stat().st_size > 65536:
        return dict(report,status="unsafe_or_oversized")
    try:
        with p.open("rb") as stream:
            data=stream.read(65537)
        if len(data)>65536:
            return dict(report,status="unsafe_or_oversized")
        text=data.decode("utf-8-sig")
    except UnicodeError:
        return dict(report,status="invalid_encoding")
    words = len(text.split())
    revision=state["revision"]
    declared=re.findall(r"(?mi)^\s*(?:-\s*)?Revision:\s*`?([0-9a-f]{7,64})`?\s*$",text)
    matches=revision.startswith(declared[0].lower()) if revision and len(declared)==1 else None
    freshness="revision_matches_clean_tree" if matches is True and state["worktree_dirty"] is False else "revision_mismatch" if matches is False else "dirty_worktree_review_required" if state["worktree_dirty"] else "requires_revision_and_fact_verification"
    return dict(report,status="prune" if words>max_words else "review",word_count=words,
                revision_mentioned=revision[:7] in text if revision else None,
                declared_revision_matches=matches,freshness=freshness)