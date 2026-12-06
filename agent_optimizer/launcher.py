"""Explicit Codex execution through a locally checked native executable."""
from pathlib import Path
import subprocess
import sys
import json
import time
from .runtime import native_executable
from .live import LiveUsage
from .tool_selection import task_guidance
from .workflow import prepare, compact_guidance
from .normalized import normalize, metric

def run_task(agent, task, supported=(), execute=False, project=".", usage=None, occupancy=None, failures=0, auto_budget=True, tool_guidance=False):
    result = prepare(task,project=project,agent=agent,supported=supported,usage=usage,occupancy=occupancy,failures=failures,auto_budget=auto_budget)
    decision,tools,plan=result["decision"],result["tools"],result["plan"]
    tools["prompt_guidance_requested"]=bool(tool_guidance)
    tools["prompt_guidance_sent"]=False
    prompt=task+"\n\n"+task_guidance(tools)+"\n"+compact_guidance(result) if tool_guidance else task
    if not execute:
        return result
    if agent != "codex" or not plan["argv"] or not decision["host_effort"]:
        raise ValueError("Execution requires Codex and explicitly confirmed model effort support")
    executable = native_executable("codex")
    if not executable or Path(executable).suffix.lower() in (".cmd",".bat",".ps1"):
        raise ValueError("Native Codex executable unavailable; use the manual launch plan")
    root = Path(project).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Project must be a directory")
    help_result = subprocess.run([executable,"exec","--help"],capture_output=True,text=True,timeout=10)
    if help_result.returncode or any(flag not in help_result.stdout for flag in ("--config", "--sandbox", "--json")):
        raise ValueError("Required CLI flags not locally verified")
    args = [executable,*plan["argv"][1:-1],"--sandbox","read-only","--json","-"]
    # Input is data on stdin, never interpreted as shell arguments.
    telemetry = LiveUsage()
    started = time.monotonic()
    # stderr is inherited to avoid swallowing warnings or creating a second pipe.
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", cwd=root) as child:
        try:
            child.stdin.write(prompt)
            child.stdin.close()
            tools["prompt_guidance_sent"]=bool(tool_guidance)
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
    metrics=dict(result["telemetry"]["metrics"])
    metrics.update(agent=metric("codex","observed"),elapsed_seconds=metric(result["elapsed_seconds"],"observed"),assistant_turns=metric(telemetry.completed,"observed"))
    result["normalized_telemetry"]=normalize(metrics,complete=result["telemetry"]["complete_observation"] and code==0)
    return result