"""Explicit project-scoped, conflict-safe skill installation."""
from pathlib import Path
import hashlib
import shutil
import os
import tempfile

SKILL = Path(__file__).resolve().parent.parent / "skills" / "agent-optimizer"
LOCATIONS = {"codex":".agents/skills","claude":".claude/skills","gemini":".gemini/skills","copilot":".github/skills","generic":".agents/skills","opencode":".opencode/skills","cursor":".cursor/skills"}

def manifest(root):
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Invalid skill directory")
    result = {}
    for p in root.rglob("*"):
        if p.is_symlink():
            raise ValueError("Symlink in skill directory")
        if p.is_file():
            result[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result

def manage(project, agent, action, apply=False):
    if agent not in LOCATIONS:
        raise ValueError("Unsupported installation target; use manual installation")
    root = Path(project).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Project must be a directory")
    dest = root / LOCATIONS[agent] / "agent-optimizer"
    for path in [dest, *dest.parents]:
        if path == root:
            break
        if path.is_symlink() or (hasattr(path,"is_junction") and path.is_junction()) or not path.resolve().is_relative_to(root):
            raise ValueError("Unsafe skill path")
    if action not in ("install","uninstall","rollback"):
        raise ValueError("Unknown installation action")
    source = manifest(SKILL)
    exists = dest.exists()
    identical = exists and manifest(dest) == source
    if exists and not identical:
        raise ValueError("Existing skill differs; preserve and review manually")
    status = "already_installed" if action == "install" and identical else "not_installed" if action != "install" and not exists else "planned"
    if apply and status == "planned":
        if action == "install":
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Copy only known source files; refuse an existing destination.
            shutil.copytree(SKILL,dest)
        else:
            shutil.rmtree(dest)
        status = "applied"
    return {"action":action,"agent":agent,"destination":str(dest.relative_to(root)),"status":status,"dry_run":not apply}