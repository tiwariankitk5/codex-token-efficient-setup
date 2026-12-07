"""P2A controlled campaign execution harness.

Extends the P1 campaign infrastructure (`agent_optimizer/campaign.py`)
rather than creating a parallel framework. The runner:

- validates the manifest (unknown fields are rejected; no arbitrary
  commands are ever taken from a manifest),
- is a dry-run by default; live execution requires explicit
  ``authorize=True`` from the caller AND a manifest that passes
  validation, and the authorization is recorded in the results,
- executes tasks in a deterministic randomized order (seeded),
- runs each task in an isolated, disposable Git worktree at the
  pinned revision, with the sandbox chosen from the task's access
  (read-only by default, workspace-write only for an authorized
  workspace-write task in its own worktree),
- invokes the host natively, without optimizer prompt injection
  (the prompt is the task text, verbatim),
- captures JSONL telemetry, runs the external deterministic verifier
  outside the worktree, and builds a schema-v2 measurement record,
- retains failures and timeouts, never silently re-runs a task when
  telemetry or verification fails, and supports resume without
  repeating a completed model execution,
- cleans up only campaign-owned worktrees, and records cleanup
  failures instead of deleting user files.

No model call is made by the dry-run path. The live path makes a
model call only through the adapter the caller supplies; the
built-in Codex adapter is the only real-agent adapter, and it uses
the native plan argv. The fake adapter used in tests is a Python
parameter, never a manifest field.
"""
import hashlib
import json
import os
import random
import shutil
import signal
import subprocess
import time
from pathlib import Path

from .campaign import plan_campaign, validate_manifest
from .control import control_config
from .fingerprints import fingerprint_inputs, fingerprint_file
from .measurement import build_record, load_jsonl_fixture
from .native import native_plan
from .runtime import native_executable, probe
from .statistics import summarize_attempts
from .workload import load_workload, validate_workload, fixture_content_hash

ROOT = Path(__file__).resolve().parent.parent

# Manifest fields the runner understands. Anything else is rejected:
# a manifest must never be able to smuggle in a command, a path, or
# an option the runner did not explicitly allow.
RUNNER_MANIFEST_FIELDS = {
    "campaign_id", "experiment_id", "max_model_executions",
    "max_execution_time_seconds", "max_retries", "allowed_models",
    "allowed_task_ids", "stop_conditions", "max_monetary_budget",
    "monetary_budget_currency", "pricing_version", "notes",
    "agent", "model", "workload", "seed", "per_task_timeout_seconds",
    "max_concurrency", "allowed_workspace_paths",
    "checkpoint_treatment", "repository_revision", "checkpoint_experiment",
}
CHECKPOINT_TREATMENTS = ("CP-00", "CP-01")  # CP-02/CP-03 not implemented in P2A


def validate_runner_manifest(manifest):
    """Validate a runner manifest. Returns a list of errors (empty = valid)."""
    errors = validate_manifest(manifest)
    if not isinstance(manifest, dict):
        return errors
    unknown = sorted(set(manifest) - RUNNER_MANIFEST_FIELDS)
    if unknown:
        errors.append(f"unknown manifest fields (rejected, no arbitrary commands): {unknown}")
    if manifest.get("agent", "codex") != "codex":
        errors.append("P2A runner supports agent 'codex' only for live execution")
    if manifest.get("workload", "development") not in ("development", "holdout", "pilot"):
        errors.append("workload must be development, holdout or pilot")
    if manifest.get("checkpoint_treatment", "CP-00") not in CHECKPOINT_TREATMENTS:
        errors.append(f"checkpoint_treatment must be one of {CHECKPOINT_TREATMENTS} in P2A; CP-02/CP-03 are not implemented until reliable live context occupancy is available")
    if manifest.get("max_concurrency", 1) != 1:
        errors.append("P2A runner executes sequentially (max_concurrency must be 1)")
    timeout = manifest.get("per_task_timeout_seconds", 180)
    if not isinstance(timeout, (int, float)) or timeout <= 0 or timeout > 3600:
        errors.append("per_task_timeout_seconds must be a number in (0, 3600]")
    seed = manifest.get("seed", 0)
    if not isinstance(seed, int):
        errors.append("seed must be an integer")
    return errors


def _observe_host_config(agent):
    """Observable hook/MCP configuration, without reading contents.

    Records existence and size only — never the contents of a file
    that may hold credentials. Anything not observed is "unknown".
    """
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    def describe(path):
        if not path.is_file() or path.is_symlink():
            return {"exists": False, "contents": "not_read"}
        try:
            return {"exists": True, "bytes": path.stat().st_size, "contents": "not_read"}
        except OSError:
            return {"exists": False, "contents": "not_read", "reason": "unreadable"}
    return {
        "codex_home": str(codex_home),
        "config_toml": describe(codex_home / "config.toml"),
        "hooks_json": describe(codex_home / "hooks.json"),
        "mcp_configuration": "unknown; config contents are not read, so MCP servers cannot be listed from here",
        "hooks_configuration": "unknown; hooks.json contents are not read, so hooks cannot be listed from here",
        "host_integration_state": "unknown; optimizer does not change host configuration",
    }


def _git(*args, cwd=None, timeout=30):
    return subprocess.run(["git", *args], cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, timeout=timeout)


def _write_state_atomic(path, state):
    """Write campaign state atomically: temp file + fsync + os.replace.

    A campaign interrupted mid-write must never leave a truncated
    state file behind; the previous complete state stays in place
    until the new one is fully written and renamed over it.
    """
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    data = json.dumps(state, indent=2).encode("utf-8")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:
        fd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


class _CampaignLock:
    """Repository-scoped campaign lock.

    One campaign at a time per repository: Git worktree operations
    on one repository contend with each other, and two campaigns
    running against the same repo can corrupt each other's worktrees
    and double-count execution slots. The lock is held for the whole
    live execution and released on process exit (flock is released
    when the process dies, so a killed campaign does not leave a
    stale lock). Dry-runs do not take the lock.

    Cross-platform: on POSIX the lock is ``flock`` on the lock file.
    On Windows (no ``fcntl``) the lock is an atomically created
    ``.excl`` file holding the owner's PID; a stale file from a dead
    process is detected (PID no longer alive) and removed, so a
    crashed campaign does not block later ones. The mechanism used is
    recorded on the instance so ``release`` removes exactly what
    ``acquire`` created.
    """

    def __init__(self, repo_root):
        self.repo_root = Path(repo_root)
        self.lock_path = self.repo_root / ".git" / "agentoptimizer-campaign.lock"
        self.excl_path = Path(str(self.lock_path) + ".excl")
        self._fd = None
        self._fcntl = None
        self._mechanism = None

    def _pid_alive(self, pid):
        return _pid_is_alive(pid)

    def acquire(self):
        try:
            import fcntl
            self._fcntl = fcntl
        except ImportError:
            self._fcntl = None
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        if self._fcntl is not None:
            self._fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT, 0o600)
            try:
                self._fcntl.flock(self._fd, self._fcntl.LOCK_EX | self._fcntl.LOCK_NB)
            except OSError:
                os.close(self._fd)
                self._fd = None
                return False, ("another campaign is already running against this "
                               "repository; run campaigns sequentially")
            self._mechanism = "fcntl"
            return True, None
        # Fallback (no fcntl, e.g. Windows): atomic O_EXCL lock file
        # with the owner's PID, with stale-lock recovery.
        for _ in range(2):
            try:
                fd = os.open(str(self.excl_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                self._mechanism = "excl"
                return True, None
            except FileExistsError:
                try:
                    owner = int(self.excl_path.read_text(encoding="utf-8").strip())
                except (ValueError, OSError):
                    owner = None
                if owner is not None and self._pid_alive(owner):
                    return False, ("another campaign is already running against this "
                                   "repository; run campaigns sequentially")
                # Stale lock (dead owner, or unreadable owner): remove and retry once.
                try:
                    os.unlink(str(self.excl_path))
                except OSError:
                    return False, ("another campaign is already running against this "
                                   "repository; run campaigns sequentially")
        return False, ("another campaign is already running against this "
                       "repository; run campaigns sequentially")

    def release(self):
        if self._mechanism == "fcntl" and self._fd is not None:
            try:
                self._fcntl.flock(self._fd, self._fcntl.LOCK_UN)
            finally:
                os.close(self._fd)
                self._fd = None
        elif self._mechanism == "excl":
            try:
                os.unlink(str(self.excl_path))
            except OSError:
                pass
        self._mechanism = None


def _verifier_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve_fixture_revision(workload, repo_root):
    """Resolve the fixture revision to a commit that exists in this checkout.

    The snapshot connector does not preserve local commit history, so
    the local P1 commit (``fixture_revision``) does not exist in a
    remote checkout, and the remote snapshot commit
    (``fixture_revision_remote``) does not exist in a local-only
    checkout. Candidates are tried in order; the first that resolves
    with ``git rev-parse --verify`` wins. If none resolves, the
    current checkout's HEAD is used ONLY if the fixture content hash
    of the files on disk matches the recorded hash — the hash is the
    content proof, the revision is only a pointer, and the fallback
    never runs with mismatched fixture content. Returns
    ``(revision, source)`` where source names which candidate was
    used; raises ``ValueError`` if nothing resolves and the content
    does not match. This does not weaken verification: a revision
    that does not resolve, or content that does not hash-match, is
    still a failure.
    """
    candidates = []
    for key in ("fixture_revision", "fixture_revision_remote", "fixture_ref"):
        value = workload.get(key)
        if value:
            candidates.append((key, value))
    for key, value in candidates:
        # NOTE: bare ``rev-parse --verify <sha>`` does NOT check that
        # the object exists (it echoes any 40-hex string with rc 0);
        # the ``^{commit}`` suffix forces an existence check.
        resolved = _git("rev-parse", "--verify", value + "^{commit}", cwd=repo_root)
        if resolved.returncode == 0:
            return value, key
    # HEAD fallback, gated on the content hash.
    try:
        if fixture_content_hash() == workload.get("fixture_content_hash"):
            head = _git("rev-parse", "HEAD", cwd=repo_root)
            if head.returncode == 0:
                return head.stdout.strip(), "head_with_matching_content_hash"
    except (FileNotFoundError, OSError):
        pass
    raise ValueError(
        "no fixture revision resolves in this checkout and the fixture "
        "content hash does not match the recorded hash; the fixture is "
        "not the pinned one")


def _create_worktree(repo_root, revision, path, *, worktree_root=None):
    """Create an isolated disposable worktree. Returns (ok, reason)."""
    path = Path(path)
    if worktree_root is not None and not str(path.resolve()).startswith(str(Path(worktree_root).resolve()) + "/"):
        return False, f"worktree path is outside the campaign worktree root: {path}"
    if path.exists():
        return False, f"worktree path already exists: {path}"
    # The revision must resolve before any worktree is created.
    # (Bare --verify does not check existence for a raw SHA; ^{commit} does.)
    resolved = _git("rev-parse", "--verify", revision + "^{commit}", cwd=repo_root)
    if resolved.returncode != 0:
        return False, f"revision does not resolve: {revision}"
    result = _git("worktree", "add", "--detach", str(path), revision, cwd=repo_root)
    if result.returncode != 0:
        return False, f"git worktree add failed: {(result.stderr or result.stdout).strip()[:500]}"
    return True, None


def _remove_worktree(repo_root, path, *, worktree_root=None, campaign_id=None):
    """Remove a campaign-owned worktree. Returns (ok, reason).

    Only removes worktrees the campaign created. Ownership is checked
    three ways: the path must be inside the campaign's worktree root,
    it must carry a marker file naming this campaign, and it must be
    listed by ``git worktree list`` for this repository. Never removes
    a path that fails any check, and never follows a path outside the
    campaign's worktree root.
    """
    path = Path(path)
    if worktree_root is not None and not str(path.resolve()).startswith(str(Path(worktree_root).resolve()) + "/"):
        return False, f"refusing to remove a path outside the campaign worktree root: {path}"
    marker = path / ".agentoptimizer-campaign-worktree"
    if not marker.is_file():
        return False, f"refusing to remove a path without a campaign marker: {path}"
    if campaign_id is not None:
        try:
            info = json.loads(marker.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return False, f"refusing to remove a worktree with an unreadable marker: {path}"
        if info.get("campaign_id") != campaign_id:
            return False, f"refusing to remove a worktree owned by another campaign: {path}"
    listed = _git("worktree", "list", "--porcelain", cwd=repo_root)
    if listed.returncode == 0 and str(path.resolve()) not in listed.stdout:
        return False, f"refusing to remove a path not listed as a worktree: {path}"
    result = _git("worktree", "remove", "--force", str(path), cwd=repo_root)
    if result.returncode != 0:
        # Fall back to removing the directory itself, and report it.
        try:
            shutil.rmtree(path)
        except OSError as exc:
            return False, f"git worktree remove failed and rmtree failed: {exc}"
        return False, f"git worktree remove failed (directory removed anyway): {(result.stderr or '').strip()[:300]}"
    return True, None


def _pid_is_alive(pid):
    """Cross-platform process-existence check.

    POSIX: ``os.kill(pid, 0)`` — ``ProcessLookupError`` means dead,
    ``PermissionError`` means alive but not ours. Windows: CPython's
    ``os.kill(pid, 0)`` is an existence check too (raises
    ``ProcessLookupError`` for a dead PID); any other ``OSError`` is
    treated as dead, since a process we cannot signal is not one we
    can observe as running.
    """
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _popen_kwargs():
    """Process-group kwargs for launching an agent subprocess.

    POSIX: ``start_new_session=True`` puts the agent in its own
    process group, so a timeout can kill the agent and its
    descendants with ``killpg``. Windows has no ``setsid``: the
    equivalent is ``CREATE_NEW_PROCESS_GROUP``, and termination uses
    ``taskkill /T`` (whole tree) with ``proc.kill()`` as fallback.
    """
    if os.name == "nt":
        return {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)}
    return {"start_new_session": True}


def _terminate_process_group(proc):
    """Kill an agent process and its descendants after a timeout.

    Returns True if the group termination was attempted. POSIX uses
    ``killpg``; Windows uses ``taskkill /PID /T /F`` and falls back
    to ``proc.kill()``. The caller still waits on the process
    afterwards (``proc.communicate()``) to reap it.
    """
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, timeout=10)
            return True
        except (OSError, subprocess.SubprocessError):
            pass
        proc.kill()
        return True
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        proc.kill()
    return True


class _CodexAdapter:
    """Real-agent adapter: invokes the native Codex binary directly.

    The argv comes from ``native_plan`` (task verbatim on stdin,
    sandbox from the task's access, JSON output). No optimizer
    content is added. JSONL stdout is written to the supplied file
    as it arrives; the per-task timeout kills the process.
    """

    def run(self, *, task, worktree, sandbox, timeout, execution_id, jsonl_path,
            session="single", checkpoint_treatment="CP-00"):
        # Control arm: isolated benchmark-control argv (host isolation
        # flags only, no optimizer guidance).
        plan = native_plan("codex", benchmark_control=True, sandbox=sandbox)
        executable = native_executable("codex")
        if not executable or not plan["argv"]:
            return {"exit_code": None, "timed_out": False, "error": "native Codex executable unavailable"}
        args = [executable, *plan["argv"][1:]]
        started = time.monotonic()
        try:
            with open(jsonl_path, "w", encoding="utf-8") as out:
                # start_new_session: the agent runs in its own process
                # group, so a timeout kills the agent AND its
                # descendants (a plain proc.kill() would leave children
                # running and holding the worktree).
                proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=out,
                                        stderr=subprocess.PIPE, text=True,
                                        encoding="utf-8", errors="replace", cwd=str(worktree),
                                        **_popen_kwargs())
                try:
                    _, stderr = proc.communicate(input=task, timeout=timeout)
                except subprocess.TimeoutExpired:
                    _terminate_process_group(proc)
                    _, stderr = proc.communicate()
                    return {"exit_code": None, "timed_out": True,
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "stderr": stderr or ""}
            return {"exit_code": proc.returncode, "timed_out": False,
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "stderr": ""}
        except OSError as exc:
            return {"exit_code": None, "timed_out": False, "error": str(exc),
                    "elapsed_seconds": round(time.monotonic() - started, 3)}


def run_campaign(manifest, *, results_dir, authorize=False, agent_adapter=None,
                 repo_root=None, seed=None, resume=False):
    """Run (or dry-run) a campaign.

    ``manifest`` is a dict (already loaded). ``authorize=False``
    (default) returns a dry-run plan and executes nothing. Live
    execution requires ``authorize=True``; the authorization, the
    manifest hash, and the caller-supplied adapter are recorded in
    the results. ``agent_adapter`` is a Python parameter with a
    ``run(task, worktree, sandbox, timeout, execution_id, jsonl_path)``
    method; it is never taken from the manifest. When omitted, the
    built-in Codex adapter is used (real model calls).
    """
    repo_root = Path(repo_root or ROOT)
    results_dir = Path(results_dir)
    errors = validate_runner_manifest(manifest)
    if errors:
        return {"dry_run": True, "execute": False, "valid": False, "errors": errors,
                "campaign_id": manifest.get("campaign_id") if isinstance(manifest, dict) else None}
    campaign_id = manifest["campaign_id"]
    experiment_id = manifest.get("experiment_id", "E00")
    workload_name = manifest.get("workload", "development")
    model = manifest.get("model", "codex")
    agent = manifest.get("agent", "codex")
    if model not in manifest.get("allowed_models", []):
        return {"dry_run": True, "execute": False, "valid": False,
                "errors": [f"model {model!r} is not in allowed_models"], "campaign_id": campaign_id}
    # Load and validate the workload.
    try:
        workload = load_workload(workload_name) if workload_name in ("development", "holdout") else None
    except ValueError as exc:
        return {"dry_run": True, "execute": False, "valid": False, "errors": [str(exc)], "campaign_id": campaign_id}
    if workload_name == "pilot":
        # The pilot manifest carries its own task list (see
        # benchmark/campaigns/pilot-dry-run.json); tasks are resolved
        # against the development workload by ID.
        dev = load_workload("development")
        by_id = {t["id"]: t for t in dev["tasks"]}
        tasks = []
        for tid in manifest["allowed_task_ids"]:
            if tid not in by_id:
                return {"dry_run": True, "execute": False, "valid": False,
                        "errors": [f"pilot task {tid!r} is not a development workload task"], "campaign_id": campaign_id}
            tasks.append(by_id[tid])
        workload = {"workload": "pilot", "tasks": tasks,
                    "fixture_revision": dev.get("fixture_revision"),
                    "fixture_content_hash": dev.get("fixture_content_hash")}
    else:
        werrors = validate_workload(workload, name=workload_name)
        if werrors:
            return {"dry_run": True, "execute": False, "valid": False, "errors": werrors, "campaign_id": campaign_id}
        tasks = [t for t in workload["tasks"] if t["id"] in manifest["allowed_task_ids"]]
        if len(tasks) != len(manifest["allowed_task_ids"]):
            unknown = [t for t in manifest["allowed_task_ids"] if t not in {x["id"] for x in workload["tasks"]}]
            return {"dry_run": True, "execute": False, "valid": False,
                    "errors": [f"allowed_task_ids not in workload: {unknown}"], "campaign_id": campaign_id}
    if manifest.get("repository_revision") and workload.get("fixture_revision") and manifest["repository_revision"] != workload["fixture_revision"]:
        return {"dry_run": True, "execute": False, "valid": False,
                "errors": [f"manifest repository_revision {manifest['repository_revision']!r} does not match workload fixture_revision {workload['fixture_revision']!r}"],
                "campaign_id": campaign_id}
    # Deterministic randomized order.
    order_seed = seed if seed is not None else manifest.get("seed", 0)
    rng = random.Random(order_seed)
    ordered = list(tasks)
    rng.shuffle(ordered)
    order = [t["id"] for t in ordered]
    plan = plan_campaign(manifest)
    base = {
        "campaign_id": campaign_id, "experiment_id": experiment_id,
        "agent": agent, "model": model, "workload": workload_name,
        "seed": order_seed, "execution_order": order,
        "dry_run": not authorize, "execute": bool(authorize),
        "valid": True, "errors": [],
        "limits": plan["limits"],
        "repository_revision": workload.get("fixture_revision"),
        "fixture_content_hash": workload.get("fixture_content_hash"),
    }
    if not authorize:
        base["next_step"] = ("Dry-run only. Inspect this plan and the manifest. "
                             "To execute, call run_campaign with authorize=True (or the CLI --authorize flag) "
                             "after explicit authorization; execution is a separate step.")
        return base
    # --- Live execution (explicitly authorized) ---
    adapter = agent_adapter or _CodexAdapter()
    results_dir.mkdir(parents=True, exist_ok=True)
    state_path = results_dir / "campaign_state.json"
    # Repository-scoped lock: one campaign at a time per repository.
    lock = _CampaignLock(repo_root)
    locked, lock_reason = lock.acquire()
    if not locked:
        return {"dry_run": False, "execute": False, "valid": False,
                "errors": [lock_reason], "campaign_id": campaign_id}
    try:
        return _run_campaign_locked(
            manifest, campaign_id, experiment_id, workload_name, agent, model,
            tasks, ordered, order, plan, base, adapter, results_dir, state_path,
            repo_root, resume, seed, workload=workload)
    finally:
        lock.release()


def _run_campaign_locked(manifest, campaign_id, experiment_id, workload_name, agent, model,
                         tasks, ordered, order, plan, base, adapter, results_dir, state_path,
                         repo_root, resume, seed, workload=None):
    state = {"campaign_id": campaign_id, "experiment_id": experiment_id,
             "authorized": True, "authorized_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "manifest": manifest, "execution_order": order, "results": {}}
    if resume and state_path.is_file():
        try:
            previous = json.loads(state_path.read_text(encoding="utf-8"))
            if previous.get("campaign_id") == campaign_id:
                state["results"] = previous.get("results", {})
                state["resumed_from"] = str(state_path)
        except (ValueError, OSError):
            state["resume_error"] = "previous state unreadable; starting fresh (no completed execution is repeated without a readable state)"
    # Verifier integrity: record the hash of every verifier script the
    # campaign will use, before any execution. If a verifier file
    # changes mid-campaign, verification fails with that reason.
    verifier_hashes = {}
    for task in tasks:
        verifier_path = ROOT / "benchmark" / "verifiers" / task["verifier"]
        if verifier_path.is_file():
            verifier_hashes[task["verifier"]] = _verifier_hash(verifier_path)
    state["verifier_hashes"] = verifier_hashes
    deadline = time.monotonic() + manifest["max_execution_time_seconds"]
    executions_used = sum(1 for r in state["results"].values() if r.get("execution_reserved"))
    max_executions = manifest["max_model_executions"]
    per_task_timeout = manifest["per_task_timeout_seconds"]
    worktree_root = results_dir / "worktrees"
    worktree_root.mkdir(parents=True, exist_ok=True)
    host = probe(agent)
    host_config = _observe_host_config(agent)
    attempts = []
    for task in ordered:
        task_id = task["id"]
        existing = state["results"].get(task_id)
        if existing and existing.get("status") in ("success", "verification_failed", "timeout", "process_failed", "excluded", "interrupted"):
            # Resume: do not repeat a completed model execution, and
            # do not automatically repeat an interrupted one either
            # (see the "started" marker below). "not_run" is NOT in
            # this list: no model execution was launched for it, so
            # it is safe to attempt on resume.
            attempts.append(existing["attempt"])
            continue
        if existing and existing.get("status") == "started":
            # A model execution was launched for this task, but the
            # campaign was interrupted before a result was recorded.
            # It may already have run (and billed). Do NOT re-run it
            # automatically; record it as interrupted and require an
            # explicit operator decision.
            result = _task_result(task, campaign_id, experiment_id, "interrupted",
                                  reason=("model execution was launched but the campaign was interrupted "
                                          "before a result was recorded; not automatically repeated — "
                                          "operator decision required"),
                                  executions_reserved=True,
                                  execution_id=existing.get("execution_id"))
            state["results"][task_id] = {"status": "interrupted", "execution_reserved": True, "attempt": result}
            attempts.append(result)
            _write_state(state_path, state)
            continue
        if executions_used >= max_executions:
            result = _task_result(task, campaign_id, experiment_id, "not_run",
                                  reason="execution budget exhausted", executions_reserved=False)
            state["results"][task_id] = {"status": "not_run", "execution_reserved": False, "attempt": result}
            attempts.append(result)
            _write_state(state_path, state)
            continue
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            result = _task_result(task, campaign_id, experiment_id, "not_run",
                                  reason="campaign deadline reached", executions_reserved=False)
            state["results"][task_id] = {"status": "not_run", "execution_reserved": False, "attempt": result}
            attempts.append(result)
            _write_state(state_path, state)
            continue
        # Per-task timeout is capped by the remaining campaign deadline:
        # a task must never run past the deadline.
        effective_timeout = min(per_task_timeout, remaining)
        # Reserve an execution slot BEFORE launching, to prevent overshoot.
        # The slot is counted only when the adapter actually runs; a
        # worktree-creation failure before launch consumes no slot.
        execution_id = f"{campaign_id}-{task_id}-attempt-1"
        if manifest.get("checkpoint_experiment"):
            # A checkpoint experiment runs two sessions per task, so
            # it reserves up to two execution slots. The slot count
            # is the number of sessions actually launched.
            if executions_used + 2 > max_executions:
                result = _task_result(task, campaign_id, experiment_id, "not_run",
                                      reason="execution budget exhausted: a checkpoint experiment needs 2 slots per task",
                                      executions_reserved=False)
                state["results"][task_id] = {"status": "not_run", "execution_reserved": False, "attempt": result}
                attempts.append(result)
                _write_state(state_path, state)
                continue
            result = _execute_checkpoint_task(task, campaign_id, experiment_id, execution_id,
                                              repo_root=repo_root, results_dir=results_dir,
                                              worktree_root=worktree_root, adapter=adapter,
                                              host=host, host_config=host_config, model=model,
                                              agent=agent, per_task_timeout=effective_timeout,
                                              checkpoint_treatment=manifest.get("checkpoint_treatment", "CP-00"),
                                              fixture_revision=base.get("repository_revision"),
                                              state_path=state_path, state=state,
                                              verifier_hashes=verifier_hashes,
                                              workload=workload)
            executions_used += result.get("sessions_launched", 0)
        else:
            result = _execute_task(task, campaign_id, experiment_id, execution_id,
                                   repo_root=repo_root, results_dir=results_dir,
                                   worktree_root=worktree_root, adapter=adapter,
                                   host=host, host_config=host_config, model=model,
                                   agent=agent, per_task_timeout=effective_timeout,
                                   checkpoint_treatment=manifest.get("checkpoint_treatment", "CP-00"),
                                   fixture_revision=base.get("repository_revision"),
                                   state_path=state_path, state=state,
                                   verifier_hashes=verifier_hashes,
                                   workload=workload)
            if result.get("executions_reserved"):
                executions_used += 1
        state["results"][task_id] = {"status": result["status"], "execution_reserved": bool(result.get("executions_reserved")), "attempt": result}
        attempts.append(result)
        _write_state(state_path, state)
    summary = summarize_attempts(attempts)
    campaign_result = {**base, "dry_run": False, "execute": True,
                       "executions_used": executions_used,
                       "attempts": attempts, "summary": summary,
                       "results_dir": str(results_dir)}
    (results_dir / "campaign_summary.json").write_text(json.dumps(campaign_result, indent=2), encoding="utf-8")
    _write_state(state_path, state)
    return campaign_result


def _task_result(task, campaign_id, experiment_id, status, *, reason=None, executions_reserved=False, **extra):
    result = {"campaign_id": campaign_id, "experiment_id": experiment_id,
              "task_id": task["id"], "category": task.get("category"),
              "access": task.get("access"), "status": status,
              "success": status == "success",
              "cost": None, "tokens": None, "latency_seconds": None,
              "executions_reserved": executions_reserved}
    if reason:
        result["reason"] = reason
    result.update(extra)
    return result


def _write_state(path, state):
    _write_state_atomic(path, state)


def _execute_task(task, campaign_id, experiment_id, execution_id, *, repo_root, results_dir,
                  worktree_root, adapter, host, host_config, model, agent,
                  per_task_timeout, checkpoint_treatment, fixture_revision,
                  state_path=None, state=None, verifier_hashes=None, workload=None):
    task_id = task["id"]
    if workload is not None:
        revision, revision_source = resolve_fixture_revision(workload, repo_root)
    else:
        revision = fixture_revision or task.get("repository_revision")
        revision_source = "manifest"
    worktree_path = worktree_root / f"{task_id}-{execution_id}"
    task_dir = results_dir / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    # Isolated disposable worktree at the pinned revision.
    ok, reason = _create_worktree(repo_root, revision, worktree_path, worktree_root=worktree_root)
    if not ok:
        return _task_result(task, campaign_id, experiment_id, "excluded",
                            reason=f"worktree_creation_failed: {reason}",
                            execution_id=execution_id)
    try:
        (worktree_path / ".agentoptimizer-campaign-worktree").write_text(
            json.dumps({"campaign_id": campaign_id, "task_id": task_id, "execution_id": execution_id}), encoding="utf-8")
        fixture_dir = worktree_path / "benchmark" / "fixtures" / "sample_repo"
        if not fixture_dir.is_dir():
            return _task_result(task, campaign_id, experiment_id, "excluded",
                                reason="fixture not found in worktree at the pinned revision",
                                execution_id=execution_id, worktree=str(worktree_path))
        # Fingerprints and starting workspace state.
        fingerprints = fingerprint_inputs(
            task=task["description"],
            instruction_files=[fixture_dir / "README.md"],
            checkpoint_content=(fixture_dir / "CHECKPOINT.md").read_text(encoding="utf-8") if (fixture_dir / "CHECKPOINT.md").is_file() else None,
            repository_revision=revision)
        starting_state = fixture_content_hash() if (repo_root / "benchmark" / "fixtures" / "sample_repo").is_dir() else None
        # Sandbox from the task's access; never loosened for measurement.
        sandbox = "workspace-write" if task.get("access") in ("workspace-write", "workspace_write") else "read-only"
        # Checkpoint treatment: CP-00 is native continuation; CP-01
        # adds a bounded milestone checkpoint. CP-01 in P2A is prepared
        # as a protocol, not executed as an automatic behaviour: the
        # agent receives the task text plus the checkpoint instruction
        # as part of the task (recorded verbatim), and the checkpoint
        # file is the one already in the fixture for DEV-10.
        prompt = task["description"]
        checkpoint_note = None
        if checkpoint_treatment == "CP-01":
            checkpoint_note = ("Checkpointing (CP-01): write a bounded checkpoint "
                               "(<=600 words) at each milestone in the worktree, "
                               "and read the existing checkpoint once at the start.")
            prompt = task["description"] + "\n\n" + checkpoint_note
        jsonl_path = task_dir / f"{execution_id}.jsonl"
        # Started marker, persisted BEFORE the model is launched: if
        # the campaign is interrupted after this point, resume must
        # not automatically repeat the execution (it may already have
        # run and billed). The marker is the only proof of launch.
        if state is not None and state_path is not None:
            state["results"][task_id] = {"status": "started", "execution_reserved": True,
                                         "execution_id": execution_id,
                                         "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                         "attempt": _task_result(task, campaign_id, experiment_id, "started",
                                                                 executions_reserved=True, execution_id=execution_id)}
            _write_state(state_path, state)
        (task_dir / f"{execution_id}.started.json").write_text(
            json.dumps({"execution_id": execution_id, "task_id": task_id,
                        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "timeout_seconds": per_task_timeout}), encoding="utf-8")
        started = time.monotonic()
        outcome = adapter.run(task=prompt, worktree=fixture_dir, sandbox=sandbox,
                              timeout=per_task_timeout, execution_id=execution_id,
                              jsonl_path=jsonl_path)
        elapsed = round(time.monotonic() - started, 3)
        timed_out = bool(outcome.get("timed_out"))
        exit_code = outcome.get("exit_code")
        # Telemetry ingestion (never a second model run on failure).
        record = None
        telemetry_error = None
        if jsonl_path.is_file() and jsonl_path.stat().st_size > 0:
            try:
                loaded = load_jsonl_fixture(jsonl_path)
                if loaded["lines"] == 0:
                    telemetry_error = "missing telemetry: agent produced no JSONL events"
                    record = None
                else:
                    record = loaded["record"]
                if record is not None:
                    record["task_id"] = {"value": task_id, "provenance": "observed"}
                    record["experiment_id"] = {"value": experiment_id, "provenance": "observed"}
                    record["agent"] = {"value": agent, "provenance": "observed"}
                    record["model"] = {"value": model, "provenance": "observed"}
                    record["agent_version"] = {"value": host.get("version"), "provenance": "observed"} if host.get("version") else record["agent_version"]
                    record["repository_revision"] = {"value": revision, "provenance": "observed"}
                    record["agent_execution_time_seconds"] = {"value": elapsed, "provenance": "observed"}
                    record["requested_reasoning_effort"] = {"value": "host_native_default", "provenance": "requested"}
                    record["observed_reasoning_effort"] = {"value": None, "provenance": "unavailable"}
            except (ValueError, OSError) as exc:
                telemetry_error = str(exc)
        else:
            telemetry_error = "missing telemetry: agent produced no JSONL file"
        # External deterministic verification, outside the worktree.
        # For read-only tasks the agent's answer is extracted from
        # the JSONL (final agent_message) and written to a file the
        # harness owns; the verifier reads that file, never the
        # agent's own report.
        answer_path = task_dir / "answer.txt"
        if jsonl_path.is_file():
            answer_text = _extract_answer(jsonl_path)
            if answer_text is not None:
                answer_path.write_text(answer_text, encoding="utf-8")
        verifier_path = ROOT / "benchmark" / "verifiers" / task["verifier"]
        verifier_args = list(task.get("verifier_args", []))
        expected_hash = (verifier_hashes or {}).get(task["verifier"])
        verifier_result = _run_verifier(verifier_path, fixture_dir, verifier_args, task_id,
                                        answer_path=answer_path, expected_hash=expected_hash)
        verified = verifier_result["exit_code"] == 0
        if record is not None:
            record["verified_task_outcome"] = {"value": verified, "provenance": "observed"}
            record["task_attribution"] = "single_execution_only" if not timed_out else "unavailable"
        # Status: failures and timeouts are retained, never dropped.
        if timed_out:
            status = "timeout"
        elif exit_code not in (0, None) and exit_code != 0:
            status = "process_failed"
        elif exit_code is None and outcome.get("error"):
            status = "process_failed"
        elif not verified:
            status = "verification_failed"
        else:
            status = "success"
        tokens = None
        if record is not None:
            total = record.get("total_tokens", {}).get("value")
            inp = record.get("input_tokens", {}).get("value")
            out = record.get("output_tokens", {}).get("value")
            tokens = total if total is not None else (inp + out if inp is not None and out is not None else None)
        result = _task_result(task, campaign_id, experiment_id, status,
                              execution_id=execution_id, worktree=str(worktree_path),
                              executions_reserved=True,
                              sandbox=sandbox, exit_code=exit_code, timed_out=timed_out,
                              elapsed_seconds=elapsed, latency_seconds=elapsed,
                              tokens=tokens, verified=verified,
                              verifier=verifier_result, telemetry_error=telemetry_error,
                              checkpoint_treatment=checkpoint_treatment,
                              timeout_seconds=per_task_timeout,
                              fixture_revision=revision,
                              fixture_revision_source=revision_source,
                              checkpoint_note=checkpoint_note,
                              fingerprints=fingerprints,
                              starting_workspace_state=starting_state,
                              requested_reasoning_effort="host_native_default",
                              observed_reasoning_effort=None,
                              host_version=host.get("version"),
                              host_config=host_config,
                              measurement_record=record)
        (task_dir / f"{execution_id}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    finally:
        ok_cleanup, cleanup_reason = _remove_worktree(repo_root, worktree_path,
                                                     worktree_root=worktree_root,
                                                     campaign_id=campaign_id)
        if not ok_cleanup:
            # Cleanup failure is recorded on the result file if it
            # exists; the campaign does not delete user files to
            # compensate, and does not silently ignore the failure.
            result_path = task_dir / f"{execution_id}.json"
            if result_path.is_file():
                try:
                    saved = json.loads(result_path.read_text(encoding="utf-8"))
                    saved["cleanup"] = {"ok": False, "reason": cleanup_reason, "worktree": str(worktree_path)}
                    result_path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
                except (ValueError, OSError):
                    pass


def _ingest_session_jsonl(jsonl_path, task_id, experiment_id, agent, model, revision, host, elapsed):
    """Ingest one session's JSONL into a schema-v2 record. Returns (record, telemetry_error)."""
    if not jsonl_path.is_file() or jsonl_path.stat().st_size == 0:
        return None, "missing telemetry: agent produced no JSONL file"
    try:
        loaded = load_jsonl_fixture(jsonl_path)
    except (ValueError, OSError) as exc:
        return None, str(exc)
    if loaded["lines"] == 0:
        return None, "missing telemetry: agent produced no JSONL events"
    record = loaded["record"]
    record["task_id"] = {"value": task_id, "provenance": "observed"}
    record["experiment_id"] = {"value": experiment_id, "provenance": "observed"}
    record["agent"] = {"value": agent, "provenance": "observed"}
    record["model"] = {"value": model, "provenance": "observed"}
    record["agent_version"] = {"value": host.get("version"), "provenance": "observed"} if host.get("version") else record["agent_version"]
    record["repository_revision"] = {"value": revision, "provenance": "observed"}
    record["agent_execution_time_seconds"] = {"value": elapsed, "provenance": "observed"}
    record["requested_reasoning_effort"] = {"value": "host_native_default", "provenance": "requested"}
    record["observed_reasoning_effort"] = {"value": None, "provenance": "unavailable"}
    return record, None


def _aggregate_session_records(records):
    """Sum numeric token fields across sessions; a field is None if any session lacks it."""
    if not records or any(r is None for r in records):
        return None
    out = {}
    for key in ("input_tokens", "cached_input_tokens", "uncached_input_tokens",
                "cache_write_input_tokens", "output_tokens", "reasoning_tokens",
                "turns", "failed_operations", "repeated_operations"):
        values = [r.get(key, {}).get("value") for r in records]
        out[key] = {"value": sum(values) if all(isinstance(v, int) for v in values) else None,
                    "provenance": "derived" if all(isinstance(v, int) for v in values) else "unavailable"}
    return out


def _run_session(adapter, *, prompt, fixture_dir, sandbox, timeout, execution_id,
                 task_dir, session_label, task, campaign_id, experiment_id,
                 state, state_path, checkpoint_treatment="CP-00"):
    """Run one adapter session and ingest its telemetry. Returns a session dict."""
    jsonl_path = task_dir / f"{execution_id}-{session_label}.jsonl"
    if state is not None and state_path is not None:
        state["results"][task["id"]] = {"status": "started", "execution_reserved": True,
                                        "execution_id": execution_id,
                                        "session": session_label,
                                        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                        "attempt": _task_result(task, campaign_id, experiment_id, "started",
                                                                executions_reserved=True, execution_id=execution_id)}
        _write_state(state_path, state)
    (task_dir / f"{execution_id}-{session_label}.started.json").write_text(
        json.dumps({"execution_id": execution_id, "session": session_label,
                    "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "timeout_seconds": timeout}), encoding="utf-8")
    started = time.monotonic()
    outcome = adapter.run(task=prompt, worktree=fixture_dir, sandbox=sandbox,
                          timeout=timeout, execution_id=execution_id,
                          jsonl_path=jsonl_path, session=session_label,
                          checkpoint_treatment=checkpoint_treatment)
    elapsed = round(time.monotonic() - started, 3)
    return {"session": session_label, "outcome": outcome, "elapsed_seconds": elapsed,
            "timed_out": bool(outcome.get("timed_out")), "exit_code": outcome.get("exit_code"),
            "jsonl_path": str(jsonl_path)}


def _execute_checkpoint_task(task, campaign_id, experiment_id, execution_id, *, repo_root, results_dir,
                             worktree_root, adapter, host, host_config, model, agent,
                             per_task_timeout, checkpoint_treatment, fixture_revision,
                             state_path=None, state=None, verifier_hashes=None, workload=None):
    """Two-session checkpoint experiment (CP-00 vs CP-01).

    This is a REAL two-session experiment, not a single execution with
    appended checkpoint instructions. Session A runs the task to a
    preregistered interruption point (after the first milestone) and
    stops. Session B then continues in the SAME worktree:
    - CP-00 (control): session B receives the original task text
      (native continuation; the host's own session handling is
      preserved, and the cost of rebuilding context is measured in
      session B's telemetry).
    - CP-01: session A writes a bounded checkpoint (<=600 words) and
      session B reads it once, then completes the task.
    Both arms share the interruption point, the repository revision,
    the starting workspace state, the verifier, and the per-task
    timeout. Each session reserves its own execution slot. Checkpoint
    creation (session A), retrieval (session B reading the checkpoint
    once), verification (session B checking the checkpoint against
    the code), and context reconstruction (session B's re-reads) are
    all measured in the two sessions' telemetry.
    """
    task_id = task["id"]
    if workload is not None:
        revision, revision_source = resolve_fixture_revision(workload, repo_root)
    else:
        revision = fixture_revision or task.get("repository_revision")
        revision_source = "manifest"
    worktree_path = worktree_root / f"{task_id}-{execution_id}"
    task_dir = results_dir / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    ok, reason = _create_worktree(repo_root, revision, worktree_path, worktree_root=worktree_root)
    if not ok:
        return _task_result(task, campaign_id, experiment_id, "excluded",
                            reason=f"worktree_creation_failed: {reason}",
                            execution_id=execution_id)
    try:
        (worktree_path / ".agentoptimizer-campaign-worktree").write_text(
            json.dumps({"campaign_id": campaign_id, "task_id": task_id, "execution_id": execution_id}), encoding="utf-8")
        fixture_dir = worktree_path / "benchmark" / "fixtures" / "sample_repo"
        if not fixture_dir.is_dir():
            return _task_result(task, campaign_id, experiment_id, "excluded",
                                reason="fixture not found in worktree at the pinned revision",
                                execution_id=execution_id, worktree=str(worktree_path))
        sandbox = "workspace-write" if task.get("access") in ("workspace-write", "workspace_write") else "read-only"
        fingerprints = fingerprint_inputs(
            task=task["description"],
            instruction_files=[fixture_dir / "README.md"],
            checkpoint_content=(fixture_dir / "CHECKPOINT.md").read_text(encoding="utf-8") if (fixture_dir / "CHECKPOINT.md").is_file() else None,
            repository_revision=revision)
        interruption_point = "after_first_milestone"
        # --- Session A: investigate to the interruption point, then stop. ---
        prompt_a = (task["description"] + "\n\nStop after the first milestone: investigate the code, "
                    "write down what you found, then stop. Do not complete the task yet.")
        checkpoint_note_a = None
        if checkpoint_treatment == "CP-01":
            checkpoint_note_a = ("Write a bounded checkpoint (<=600 words) to CHECKPOINT.md in the "
                                 "worktree before stopping.")
            prompt_a += "\n\n" + checkpoint_note_a
        session_a = _run_session(adapter, prompt=prompt_a, fixture_dir=fixture_dir, sandbox=sandbox,
                                 timeout=per_task_timeout, execution_id=execution_id,
                                 task_dir=task_dir, session_label="a", task=task,
                                 campaign_id=campaign_id, experiment_id=experiment_id,
                                 state=state, state_path=state_path,
                                 checkpoint_treatment=checkpoint_treatment)
        record_a, telemetry_error_a = _ingest_session_jsonl(
            Path(session_a["jsonl_path"]), task_id, experiment_id, agent, model, revision, host, session_a["elapsed_seconds"])
        sessions_launched = 1
        # Checkpoint written by session A (CP-01) or the fixture's own (CP-00).
        checkpoint_path = fixture_dir / "CHECKPOINT.md"
        checkpoint_content = checkpoint_path.read_text(encoding="utf-8") if checkpoint_path.is_file() else None
        checkpoint_fingerprint = fingerprint_file(checkpoint_path) if checkpoint_content is not None else None
        checkpoint_word_count = len(checkpoint_content.split()) if checkpoint_content else 0
        if session_a["timed_out"] or session_a["exit_code"] not in (0, None):
            status = "timeout" if session_a["timed_out"] else "process_failed"
            result = _task_result(task, campaign_id, experiment_id, status,
                                  execution_id=execution_id, worktree=str(worktree_path),
                                  executions_reserved=True, sessions_launched=sessions_launched,
                                  sandbox=sandbox, exit_code=session_a["exit_code"],
                                  timed_out=session_a["timed_out"],
                                  elapsed_seconds=session_a["elapsed_seconds"],
                                  latency_seconds=session_a["elapsed_seconds"],
                                  checkpoint_treatment=checkpoint_treatment,
                                  interruption_point=interruption_point,
                                  checkpoint_fingerprint=checkpoint_fingerprint,
                                  checkpoint_word_count=checkpoint_word_count,
                                  sessions=[{**session_a, "measurement_record": record_a}],
                                  telemetry_error=telemetry_error_a,
                                  measurement_record=record_a)
            (task_dir / f"{execution_id}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
            return result
        # --- Session B: continue in the same worktree. ---
        if checkpoint_treatment == "CP-01" and checkpoint_content is not None:
            prompt_b = ("Read the checkpoint in CHECKPOINT.md once, verify it against the current code, "
                        "then complete this task:\n\n" + task["description"] +
                        "\n\nCheckpoint:\n" + checkpoint_content)
        else:
            prompt_b = task["description"]
        session_b = _run_session(adapter, prompt=prompt_b, fixture_dir=fixture_dir, sandbox=sandbox,
                                 timeout=per_task_timeout, execution_id=execution_id,
                                 task_dir=task_dir, session_label="b", task=task,
                                 campaign_id=campaign_id, experiment_id=experiment_id,
                                 state=state, state_path=state_path,
                                 checkpoint_treatment=checkpoint_treatment)
        record_b, telemetry_error_b = _ingest_session_jsonl(
            Path(session_b["jsonl_path"]), task_id, experiment_id, agent, model, revision, host, session_b["elapsed_seconds"])
        sessions_launched = 2
        # External verification after session B, outside the worktree.
        answer_path = task_dir / "answer.txt"
        answer_text = _extract_answer(Path(session_b["jsonl_path"]))
        if answer_text is not None:
            answer_path.write_text(answer_text, encoding="utf-8")
        verifier_path = ROOT / "benchmark" / "verifiers" / task["verifier"]
        expected_hash = (verifier_hashes or {}).get(task["verifier"])
        verifier_result = _run_verifier(verifier_path, fixture_dir, list(task.get("verifier_args", [])),
                                        task_id, answer_path=answer_path, expected_hash=expected_hash)
        verified = verifier_result["exit_code"] == 0
        aggregate = _aggregate_session_records([r for r in (record_a, record_b) if r is not None])
        record = None
        if aggregate is not None:
            record = dict(aggregate)
            record["task_id"] = {"value": task_id, "provenance": "observed"}
            record["experiment_id"] = {"value": experiment_id, "provenance": "observed"}
            record["agent"] = {"value": agent, "provenance": "observed"}
            record["model"] = {"value": model, "provenance": "observed"}
            record["repository_revision"] = {"value": revision, "provenance": "observed"}
            record["verified_task_outcome"] = {"value": verified, "provenance": "observed"}
            record["data_completeness"] = {"sessions": 2, "checkpoint_treatment": checkpoint_treatment}
        telemetry_error = telemetry_error_a or telemetry_error_b
        if session_b["timed_out"]:
            status = "timeout"
        elif session_b["exit_code"] not in (0, None):
            status = "process_failed"
        elif not verified:
            status = "verification_failed"
        else:
            status = "success"
        total_elapsed = round(session_a["elapsed_seconds"] + session_b["elapsed_seconds"], 3)
        tokens = None
        if aggregate is not None:
            total = aggregate.get("total_tokens", {}).get("value") if "total_tokens" in aggregate else None
            inp = aggregate.get("input_tokens", {}).get("value")
            out = aggregate.get("output_tokens", {}).get("value")
            tokens = total if total is not None else (inp + out if inp is not None and out is not None else None)
        result = _task_result(task, campaign_id, experiment_id, status,
                              execution_id=execution_id, worktree=str(worktree_path),
                              executions_reserved=True, sessions_launched=sessions_launched,
                              sandbox=sandbox, exit_code=session_b["exit_code"],
                              timed_out=session_b["timed_out"],
                              elapsed_seconds=total_elapsed, latency_seconds=total_elapsed,
                              tokens=tokens, verified=verified,
                              verifier=verifier_result, telemetry_error=telemetry_error,
                              checkpoint_treatment=checkpoint_treatment,
                              interruption_point=interruption_point,
                              checkpoint_fingerprint=checkpoint_fingerprint,
                              checkpoint_word_count=checkpoint_word_count,
                              native_resume=("host session mechanism preserved in the control arm; "
                                             "session B is a fresh adapter invocation in the same worktree — "
                                             "host --resume with a session id was not verified in this phase"),
                              sessions=[{**session_a, "measurement_record": record_a},
                                        {**session_b, "measurement_record": record_b}],
                              fingerprints=fingerprints,
                              requested_reasoning_effort="host_native_default",
                              observed_reasoning_effort=None,
                              host_version=host.get("version"),
                              host_config=host_config,
                              measurement_record=record)
        (task_dir / f"{execution_id}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    finally:
        ok_cleanup, cleanup_reason = _remove_worktree(repo_root, worktree_path,
                                                     worktree_root=worktree_root,
                                                     campaign_id=campaign_id)
        if not ok_cleanup:
            result_path = task_dir / f"{execution_id}.json"
            if result_path.is_file():
                try:
                    saved = json.loads(result_path.read_text(encoding="utf-8"))
                    saved["cleanup"] = {"ok": False, "reason": cleanup_reason, "worktree": str(worktree_path)}
                    result_path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
                except (ValueError, OSError):
                    pass


def _extract_answer(jsonl_path):
    """Extract the final agent_message text from a JSONL file, or None."""
    last = None
    try:
        with open(jsonl_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(event, dict) or event.get("type") != "item.completed":
                    continue
                item = event.get("item")
                if isinstance(item, dict) and item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                    last = item["text"]
    except OSError:
        return None
    return last


def _run_verifier(verifier_path, fixture_dir, verifier_args, task_id, *, answer_path=None, expected_hash=None):
    """Run the external deterministic verifier. Returns exit code and output."""
    if not verifier_path.is_file():
        return {"exit_code": None, "stdout": "", "stderr": f"verifier missing: {verifier_path}", "verifier": str(verifier_path)}
    if expected_hash is not None and _verifier_hash(verifier_path) != expected_hash:
        return {"exit_code": None, "stdout": "", "stderr": "verifier integrity check failed: the verifier file changed since the campaign started",
                "verifier": str(verifier_path), "verifier_integrity": "changed"}
    args = [__import__("sys").executable, str(verifier_path), "--worktree", str(fixture_dir)]
    # check_answer.py takes --answer instead of --worktree; the answer
    # file is written by the harness (see _execute_task), outside the
    # agent-writable worktree. If it does not exist, the verifier
    # fails (missing answer), which is the correct outcome for a
    # read-only task with no recorded answer.
    if verifier_path.name == "check_answer.py":
        args = [__import__("sys").executable, str(verifier_path),
                "--answer", str(answer_path) if answer_path else ""]
    args += verifier_args
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        return {"exit_code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr,
                "verifier": str(verifier_path), "args": verifier_args}
    except subprocess.TimeoutExpired:
        return {"exit_code": None, "stdout": "", "stderr": "verifier timed out after 120s", "verifier": str(verifier_path)}
    except OSError as exc:
        return {"exit_code": None, "stdout": "", "stderr": str(exc), "verifier": str(verifier_path)}
