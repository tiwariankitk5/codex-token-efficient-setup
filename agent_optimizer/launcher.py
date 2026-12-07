"""Native execution through a locally checked native executable.

P0 default: native mode.
- The prompt sent to the host is exactly the task supplied.
- No controller (``prepare``) call, no budget discovery, no appended
  guidance, no memory/retrieval injection, no optional integration.
- The host's native reasoning setting is used unless the caller
  explicitly supplies an effort override.
- Sandbox is read-only by default (``sandbox="workspace-write"`` only
  for an explicitly authorized workspace-write task in an isolated
  worktree), output is JSON, the task is sent on stdin
  (never as a shell argument), and stderr is inherited so warnings
  are not swallowed.

Experimental mode (``mode="experimental"``) preserves the pre-P0
behaviour behind an explicit flag: it calls ``prepare`` and may append
tool guidance when ``tool_guidance=True``. It is not the default and
must not be used for benchmark-control runs.

Telemetry is passive: ``LiveUsage`` parses the host's JSONL stdout
after the fact. It makes no model calls and adds nothing to the prompt.
"""
from pathlib import Path
import subprocess
import sys
import json
import time
from .runtime import native_executable
from .native import native_prompt, native_plan, is_native_prompt
from .live import LiveUsage
from .tool_selection import task_guidance
from .workflow import prepare, compact_guidance
from .normalized import normalize, metric


def _native_result(agent, task, *, project=".", effort=None, benchmark_control=False, sandbox="read-only"):
    plan = native_plan(agent, effort, benchmark_control=benchmark_control, sandbox=sandbox)
    return {
        "mode": plan["mode"],
        "agent": agent,
        "task": task,
        "prompt": native_prompt(task),
        "added_prompt_characters": 0,
        "optimizer_guidance_added": False,
        "budget_discovery": False,
        "integrations_activated": [],
        "decision": {
            "recommended_effort": effort,
            "recommended_effort_status": "advisory_only",
            "host_effort": effort,
            "reasoning_control": plan["reasoning_control"],
            "native_effort": "host_native_default",
            "runtime_applied": False,
            "runtime_override_sent": effort is not None,
        },
        "plan": plan,
        "tools": {
            "prompt_guidance_requested": False,
            "prompt_guidance_sent": False,
            "runtime_tool_filter_applied": False,
            "integrations_activated": [],
        },
        "budget": {"source": "unavailable", "used_percent": None},
        "quota": {"used_percent": None, "source": "unavailable", "pressure": "unknown"},
        "context_occupancy": {"percent": None, "status": "unavailable"},
        "historical_token_usage": {"percent": None, "status": "unavailable"},
        "telemetry": {"complete_observation": False, "metrics": {},
                      "provenance": "unavailable"},
        "executed": False,
        "project": str(Path(project).resolve(strict=False)),
    }


def run_task(agent, task, supported=(), execute=False, project=".", usage=None, occupancy=None, failures=0,
             auto_budget=False, tool_guidance=False, mode="native", effort=None, benchmark_control=False,
             sandbox="read-only"):
    """Run (or preview) a task.

    ``mode="native"`` (default): see module docstring. ``supported`` is
    ignored in native mode — the host's native setting governs — unless
    ``effort`` is explicitly supplied. ``mode="experimental"`` restores
    the pre-P0 ``prepare`` path; ``auto_budget`` and ``tool_guidance``
    are opt-in there too.
    """
    if mode not in ("native", "experimental"):
        raise ValueError("mode must be 'native' or 'experimental'")
    if sandbox not in ("read-only", "workspace-write"):
        raise ValueError("sandbox must be read-only or workspace-write")
    if mode == "native":
        if tool_guidance:
            raise ValueError("tool_guidance is not available in native mode; use mode='experimental'")
        if auto_budget:
            raise ValueError("auto_budget is not available in native mode; use mode='experimental' or the explicit 'budget' command")
        # ``supported`` without an explicit effort does not override the
        # host native setting. An explicit effort is the only override.
        if effort is None and supported:
            effort = None
        result = _native_result(agent, task, project=project, effort=effort,
                                benchmark_control=benchmark_control, sandbox=sandbox)
        prompt = result["prompt"]
        plan = result["plan"]
        if not execute:
            return result
        if agent != "codex" or not plan["argv"]:
            raise ValueError("Native execution requires Codex and a verified native launch plan")
        executable = native_executable("codex")
        if not executable or Path(executable).suffix.lower() in (".cmd", ".bat", ".ps1"):
            raise ValueError("Native Codex executable unavailable; use the manual launch plan")
        root = Path(project).resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Project must be a directory")
        help_result = subprocess.run([executable, "exec", "--help"], capture_output=True, text=True, timeout=10)
        required = ["--sandbox", "--json"]
        if effort is not None:
            required.append("--config")
        if help_result.returncode or any(flag not in help_result.stdout for flag in required):
            raise ValueError("Required CLI flags not locally verified")
        args = [executable, *plan["argv"][1:]]
        telemetry = LiveUsage()
        started = time.monotonic()
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="utf-8", errors="replace", cwd=root) as child:
            try:
                child.stdin.write(prompt)
                child.stdin.close()
                for line in child.stdout:
                    telemetry.feed(line)
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(event, dict) and event.get("type") == "item.completed":
                        item = event.get("item")
                        if isinstance(item, dict) and item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                            print(item["text"], file=sys.stderr)
                code = child.wait()
            except BaseException:
                child.terminate()
                raise
        result["executed"] = True
        plan["executed"] = True
        plan["status"] = "local_cli_invoked"
        plan["note"] = ("Requested effort sent to native CLI; JSONL does not independently confirm applied effort."
                        if effort is not None else
                        "Host native reasoning setting used; no override sent. JSONL does not independently confirm applied effort.")
        result["decision"]["runtime_applied"] = None
        result["exit_code"] = code
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        result["telemetry"] = telemetry.report()
        metrics = dict(result["telemetry"]["metrics"])
        metrics.update(agent=metric("codex", "observed"),
                       elapsed_seconds=metric(result["elapsed_seconds"], "observed"),
                       assistant_turns=metric(telemetry.completed, "observed"))
        result["normalized_telemetry"] = normalize(metrics, complete=result["telemetry"]["complete_observation"] and code == 0)
        return result

    # --- Experimental mode: preserved pre-P0 behaviour, explicitly gated. ---
    result = prepare(task, project=project, agent=agent, supported=supported, usage=usage,
                     occupancy=occupancy, failures=failures, auto_budget=auto_budget)
    result["mode"] = "experimental"
    decision, tools, plan = result["decision"], result["tools"], result["plan"]
    tools["prompt_guidance_requested"] = bool(tool_guidance)
    tools["prompt_guidance_sent"] = False
    prompt = task + "\n\n" + task_guidance(tools) + "\n" + compact_guidance(result) if tool_guidance else task
    result["prompt"] = prompt
    result["added_prompt_characters"] = len(prompt) - len(task)
    result["optimizer_guidance_added"] = bool(tool_guidance)
    if not execute:
        return result
    if agent != "codex" or not plan["argv"] or not decision["host_effort"]:
        raise ValueError("Experimental execution requires Codex and explicitly confirmed model effort support")
    executable = native_executable("codex")
    if not executable or Path(executable).suffix.lower() in (".cmd", ".bat", ".ps1"):
        raise ValueError("Native Codex executable unavailable; use the manual launch plan")
    root = Path(project).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Project must be a directory")
    help_result = subprocess.run([executable, "exec", "--help"], capture_output=True, text=True, timeout=10)
    if help_result.returncode or any(flag not in help_result.stdout for flag in ("--config", "--sandbox", "--json")):
        raise ValueError("Required CLI flags not locally verified")
    args = [executable, *plan["argv"][1:-1], "--sandbox", sandbox, "--json", "-"]
    telemetry = LiveUsage()
    started = time.monotonic()
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", cwd=root) as child:
        try:
            child.stdin.write(prompt)
            child.stdin.close()
            tools["prompt_guidance_sent"] = bool(tool_guidance)
            for line in child.stdout:
                telemetry.feed(line)
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("type") == "item.completed":
                    item = event.get("item")
                    if isinstance(item, dict) and item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                        print(item["text"], file=sys.stderr)
            code = child.wait()
        except BaseException:
            child.terminate()
            raise
    result["executed"] = True
    plan["executed"] = True
    plan["status"] = "local_cli_invoked"
    plan["note"] = "Requested effort sent to native CLI; JSONL does not independently confirm applied effort."
    decision["runtime_applied"] = None
    decision["runtime_override_sent"] = True
    result["exit_code"] = code
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    result["telemetry"] = telemetry.report()
    metrics = dict(result["telemetry"]["metrics"])
    metrics.update(agent=metric("codex", "observed"), elapsed_seconds=metric(result["elapsed_seconds"], "observed"), assistant_turns=metric(telemetry.completed, "observed"))
    result["normalized_telemetry"] = normalize(metrics, complete=result["telemetry"]["complete_observation"] and code == 0)
    return result
