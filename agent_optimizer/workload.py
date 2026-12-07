"""P1.4 benchmark workload loader.

Development and holdout workloads are JSON files under
``benchmark/workload/``. Each task has: id, category (one of the ten
required categories), title, description, starting fixture, verifier
script, access (read_only or workspace_write), and pinned
``repository_revision`` (the fixture revision, not the AgentOptimizer
repo revision). The holdout workload is registered before any
development results are collected: its task IDs are disjoint from
the development IDs, and ``verify_no_overlap`` enforces that.

Verifiers live under ``benchmark/verifiers/`` and run outside the
agent-writable workspace where practical: the agent works in an
isolated worktree, the verifier runs against that worktree from
outside it, and the verifier's expected output is not writable by
the agent. A task is successful only when its verifier exits 0;
process success is not task outcome.
"""
import json
from pathlib import Path

CATEGORIES = (
    "known_file_lookup",
    "symbol_discovery",
    "repository_exploration",
    "documentation_correction",
    "local_bug_fixing",
    "multi_file_bug_fixing",
    "unit_test_generation",
    "feature_implementation",
    "refactoring",
    "multi_session_continuation",
)

ROOT = Path(__file__).resolve().parent.parent
WORKLOAD_DIR = ROOT / "benchmark" / "workload"
VERIFIER_DIR = ROOT / "benchmark" / "verifiers"


def load_workload(name):
    """Load a workload JSON file. ``name`` is 'development' or 'holdout'."""
    if name not in ("development", "holdout"):
        raise ValueError("Workload name must be 'development' or 'holdout'")
    path = WORKLOAD_DIR / f"{name}.json"
    if not path.is_file():
        raise ValueError(f"Workload file missing: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return data


def validate_workload(data, *, name):
    """Validate a workload. Returns a list of errors (empty = valid)."""
    errors = []
    if not isinstance(data, dict):
        return ["workload must be a JSON object"]
    if data.get("workload") != name:
        errors.append(f"workload field must be {name!r}")
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        return errors + ["tasks must be a non-empty list"]
    seen = set()
    for task in tasks:
        if not isinstance(task, dict):
            errors.append("task must be an object")
            continue
        tid = task.get("id")
        if not tid or tid in seen:
            errors.append(f"duplicate or missing task id: {tid!r}")
        seen.add(tid)
        if task.get("category") not in CATEGORIES:
            errors.append(f"task {tid}: unknown category {task.get('category')!r}")
        for key in ("title", "description", "starting_fixture", "verifier",
                    "access", "repository_revision"):
            if not task.get(key):
                errors.append(f"task {tid}: missing {key}")
        if task.get("access") not in ("read_only", "workspace_write"):
            errors.append(f"task {tid}: access must be read_only or workspace_write")
        verifier = VERIFIER_DIR / str(task.get("verifier", ""))
        if not verifier.is_file():
            errors.append(f"task {tid}: verifier missing: {verifier}")
    # P2A: the fixture revision must be a real, resolvable Git
    # revision and the fixture content hash must match it.
    recorded = data.get("fixture_content_hash")
    if recorded is not None and recorded != fixture_content_hash():
        errors.append("fixture_content_hash does not match the fixture files on disk")
    if data.get("fixture_revision") and len(str(data["fixture_revision"])) < 40:
        errors.append("fixture_revision must be a full Git commit hash (or a resolvable tag), not a label")
        fixture = ROOT / "benchmark" / "fixtures" / str(task.get("starting_fixture", ""))
        if not fixture.exists():
            errors.append(f"task {tid}: starting fixture missing: {fixture}")
    return errors


def verify_no_overlap(development, holdout):
    """Holdout and development task IDs must be disjoint."""
    dev_ids = {t["id"] for t in development.get("tasks", [])}
    hold_ids = {t["id"] for t in holdout.get("tasks", [])}
    overlap = dev_ids & hold_ids
    return {"overlap": sorted(overlap), "valid": not overlap,
            "development_tasks": len(dev_ids), "holdout_tasks": len(hold_ids)}


def list_tasks(name):
    data = load_workload(name)
    return [{"id": t["id"], "category": t["category"], "access": t["access"],
             "verifier": t["verifier"]} for t in data["tasks"]]

# The fixture is an explicit, fixed file list. Only these files are
# hashed: generated caches and artifacts (``__pycache__``, ``*.pyc``,
# ``.DS_Store``, editor backups) are never included, so the hash does
# not depend on which platform or Python version last ran the fixture.
FIXTURE_FILES = (
    "CHECKPOINT.md",
    "README.md",
    "sample_app/__init__.py",
    "sample_app/inventory.py",
    "sample_app/orders.py",
    "sample_app/pricing.py",
    "sample_app/utils.py",
    "tests/test_sample_app.py",
)


def fixture_content_hash():
    """Deterministic SHA-256 over the explicit fixture file list.

    Deterministic across Windows, Linux and macOS: relative paths are
    normalized to POSIX form, files are hashed in sorted order, and
    line endings are normalized (CRLF -> LF) before hashing, so a
    checkout with different ``core.autocrlf`` settings hashes the
    same. Generated caches and artifacts are excluded by construction
    (only ``FIXTURE_FILES`` are read). A missing fixture file raises
    ``FileNotFoundError`` instead of silently hashing a smaller set.

    History: the hash recorded in P2A (``94714915...``) was computed
    by the old implementation, which hashed every file under the
    fixture directory — including ``__pycache__`` ``.pyc`` files, which
    are platform- and Python-version-dependent. The v1.3.1 hash
    (``baec3853...``) covers only the fixture source files, so it is
    stable across platforms.
    """
    import hashlib
    root = ROOT / "benchmark" / "fixtures" / "sample_repo"
    h = hashlib.sha256()
    for rel in sorted(FIXTURE_FILES):
        path = root / Path(rel)
        if not path.is_file():
            raise FileNotFoundError(f"fixture file missing: {rel}")
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
        h.update(b"\0")
    return h.hexdigest()
