"""Pilot preflight: verify the host is ready for a live pilot run.

Checks the installed Codex executable, authentication availability,
supported flags, model configuration, sandbox behaviour, and
benchmark isolation — WITHOUT exposing credentials. No file contents
are read from any file that may hold credentials; only existence,
size, and the output of ``--version`` / ``--help`` are recorded.
No model call is made by the preflight.
"""
import json
import os
import subprocess
from pathlib import Path

from .native import native_plan
from .runtime import native_executable, probe

REQUIRED_FLAGS = ("--sandbox", "--json", "--config", "--ignore-user-config",
                  "--ignore-rules", "--ephemeral", "--skip-git-repo-check")


def run_preflight(agent="codex"):
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    result = {"agent": agent, "date": None, "checks": {}, "ready": False}
    import datetime
    result["date"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # 1. Installed executable (native, never a shell shim).
    executable = native_executable(agent)
    result["checks"]["executable"] = {
        "path": executable,
        "status": "found" if executable else "not_found",
        "note": "Resolved with shutil.which and the native-package check; shell shims are rejected." if executable else "No native Codex executable is installed on this machine.",
    }
    # 2. Version and supported flags (from --version / --help output).
    probed = probe(agent)
    result["checks"]["host_probe"] = probed
    help_flags = {}
    if executable:
        try:
            help_result = subprocess.run([executable, "exec", "--help"],
                                         capture_output=True, text=True, timeout=10)
            for flag in REQUIRED_FLAGS:
                help_flags[flag] = flag in help_result.stdout
            help_flags["help_exit_code"] = help_result.returncode
        except (OSError, subprocess.TimeoutExpired):
            help_flags = {"error": "could not run codex exec --help"}
    result["checks"]["supported_flags"] = help_flags
    # 3. Authentication availability — existence only, never contents.
    def describe(path):
        if not path.is_file():
            return {"exists": False, "contents": "not_read"}
        try:
            return {"exists": True, "bytes": path.stat().st_size, "contents": "not_read"}
        except OSError:
            return {"exists": False, "contents": "not_read", "reason": "unreadable"}
    auth = {
        "codex_home": str(codex_home),
        "auth_json": describe(codex_home / "auth.json"),
        "config_toml": describe(codex_home / "config.toml"),
        "note": ("Authentication is available if an auth file exists; "
                 "its contents are never read or printed. This check "
                 "does NOT prove the credentials are valid — a live "
                 "model call is the only proof, and that is the pilot."),
    }
    result["checks"]["authentication"] = auth
    # 4. Model configuration — host default, not read from config.
    result["checks"]["model_configuration"] = {
        "model": "host_native_default",
        "status": "unverified",
        "note": "The model is whatever the host is configured to use; the runner does not read config.toml contents and does not override the model. The pilot records the model the host reports in its JSONL.",
    }
    # 5. Sandbox behaviour — flags verified, live behaviour not yet.
    plan = native_plan(agent)
    result["checks"]["sandbox"] = {
        "argv": plan["argv"] if plan else None,
        "sandbox_flag": "read-only" if plan and "--sandbox" in (plan["argv"] or []) else "unknown",
        "status": "flags_verified_live_behaviour_not_verified",
        "note": ("--sandbox read-only is in the argv and --sandbox is in the "
                 "--help output. Whether the sandbox actually confines the "
                 "agent can only be verified by a live run; the pilot's "
                 "read-only task (DEV-01) is the first such check, and the "
                 "workspace-write task (DEV-05) runs only in its isolated worktree."),
    }
    # 6. Benchmark isolation — the documented table, not a claim.
    result["checks"]["benchmark_isolation"] = {
        "isolates": ["user_config_toml", "execpolicy_rules", "session_persistence"],
        "does_not_isolate": ["agents_md", "installed_skills", "hooks_json", "project_config",
                             "environment_variables", "host_configured_integrations"],
        "basis": "codex exec --help, codex-cli 0.164.0-alpha.9",
        "note": "See docs/BENCHMARK_ISOLATION.md. No claim of full host isolation is made.",
    }
    # 7. Pilot manifest readiness.
    manifest_path = Path(__file__).resolve().parent.parent / "benchmark" / "campaigns" / "pilot-dry-run.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            result["checks"]["pilot_manifest"] = {
                "path": str(manifest_path), "campaign_id": manifest.get("campaign_id"),
                "tasks": manifest.get("allowed_task_ids"),
                "max_model_executions": manifest.get("max_model_executions"),
                "max_retries": manifest.get("max_retries"),
                "max_concurrency": manifest.get("max_concurrency"),
                "status": "present",
            }
        except (ValueError, OSError) as exc:
            result["checks"]["pilot_manifest"] = {"path": str(manifest_path), "status": "unreadable", "error": str(exc)}
    else:
        result["checks"]["pilot_manifest"] = {"path": str(manifest_path), "status": "missing"}

    ready = bool(
        executable
        and probed.get("version")
        and all(help_flags.get(flag) for flag in REQUIRED_FLAGS)
        and auth["auth_json"]["exists"]
        and result["checks"]["pilot_manifest"].get("status") == "present"
    )
    result["ready"] = ready
    result["readiness_note"] = (
        "Ready means: a native Codex executable is installed, its version "
        "and the required flags were verified from its own output, an auth "
        "file exists (contents not read), and the pilot manifest is present. "
        "It does NOT mean the credentials are valid or that the sandbox "
        "confines the agent — only the live pilot can prove those, and the "
        "pilot stops on the first infrastructure failure."
        if ready else
        "Not ready: see the individual checks. Do not run the pilot until every check passes."
    )
    return result


def main():
    result = run_preflight()
    print(json.dumps(result, indent=2))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
