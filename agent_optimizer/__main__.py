"""AgentOptimizer command line; no model calls by default."""
import argparse
import json
from .policy import recommend, LEVELS
from .runtime import AGENTS, probe, launch_plan
from .install import manage
from .checkpoint import inspect_checkpoint

def main():
    parser = argparse.ArgumentParser(description="AgentOptimizer: local recommendation and skill management")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("recommend", "explain"):
        p = sub.add_parser(command)
        p.add_argument("task")
        p.add_argument("--failures", type=int, default=0)
        p.add_argument("--occupancy", type=float)
        p.add_argument("--usage", type=float)
        p.add_argument("--supported", nargs="*", choices=LEVELS, default=[])
        p.add_argument("--override", choices=LEVELS)
    p = sub.add_parser("capabilities")
    p.add_argument("agent", nargs="?", default="generic")
    sub.add_parser("doctor")
    sub.add_parser("agents")
    p=sub.add_parser("prepare",help="Select task-specific guidance and optional bounded local evidence")
    p.add_argument("task")
    p.add_argument("--agent",default="generic")
    p.add_argument("--project",default=".")
    p.add_argument("--supported",nargs="*",choices=LEVELS,default=[])
    p.add_argument("--relationship",choices=("related","unrelated","unknown"),default="unknown")
    p.add_argument("--usage",type=float)
    p.add_argument("--occupancy",type=float)
    p.add_argument("--failures",type=int,default=0)
    # P0: budget discovery is off by default; --auto-budget opts in.
    p.add_argument("--auto-budget",action="store_true",help="Explicitly opt in to local session budget discovery")
    p.add_argument("--no-auto-budget",action="store_true",help="Deprecated: budget discovery is already off by default")
    p.add_argument("--evidence",action="store_true")
    p.add_argument("--compact",action="store_true")
    for command in ("track-install","upgrade","restore"):
        p=sub.add_parser(command,help="Manage an unchanged project skill and its verified rollback snapshot")
        p.add_argument("agent")
        p.add_argument("--project",default=".")
        p.add_argument("--apply",action="store_true")
    sub.add_parser("benchmark-pilot",help="Run offline deterministic retrieval benchmark; no model calls")
    p=sub.add_parser("benchmark-run",help="Preview or explicitly execute a bounded matched Codex experiment")
    p.add_argument("--model",required=True,help="Explicit model identifier")
    p.add_argument("--effort",choices=("low","medium","high"),default="low")
    p.add_argument("--pairs",type=int,choices=(1,2,3),default=1)
    p.add_argument("--timeout",type=int,default=90,help="Seconds per arm (10–180)")
    p.add_argument("--execute",action="store_true",help="Authorize model runs; may consume account usage")
    p=sub.add_parser("adapter",help="Inspect host compatibility without running a model")
    p.add_argument("agent",default="generic",nargs="?")
    p.add_argument("--inspect",action="store_true")
    p=sub.add_parser("integrations",help="Detect optional integrations without installing anything")
    p.add_argument("--versions",action="store_true")
    p.add_argument("--project",default=".")
    p=sub.add_parser("report",help="Local human-readable telemetry report")
    p.add_argument("path")
    p=sub.add_parser("feedback",help="Evaluate explicit matched benchmark pairs")
    p.add_argument("path")
    p=sub.add_parser("import-telemetry",help="Normalize an explicitly selected provider result file")
    p.add_argument("agent",choices=("claude","gemini"))
    p.add_argument("path")
    p=sub.add_parser("optimize",help="Unified advisory plan; no model calls")
    p.add_argument("task")
    p.add_argument("--agent",default="generic")
    p.add_argument("--supported",nargs="*",choices=LEVELS,default=[])
    p.add_argument("--usage",type=float)
    p.add_argument("--occupancy",type=float)
    p.add_argument("--failures",type=int,default=0)
    p.add_argument("--override",choices=LEVELS)
    p.add_argument("--relationship",choices=("related","unrelated","unknown"),default="unknown")
    p.add_argument("--config",help="Explicit validated local JSON settings")
    p.add_argument("--auto-budget",action="store_true",help="Explicitly opt in to local session budget discovery")
    p.add_argument("--no-auto-budget",action="store_true",help="Deprecated: budget discovery is already off by default")
    p=sub.add_parser("telemetry",help="Validate a normalized telemetry report")
    p.add_argument("path")
    p = sub.add_parser("tools", help="Inspect task-specific tool recommendations; no configuration changes")
    p.add_argument("task")
    p.add_argument("--agent",default="generic")
    p.add_argument("--profile", choices=("coding","repository_navigation","testing","debugging","research","database","infrastructure","deployment","security_review"))
    p.add_argument("--usage",type=float)
    p.add_argument("--schema-tokens",type=int)
    p.add_argument("--allow-rtk",action="store_true")
    sub.add_parser("budget", help="Read recent local Codex quota observations; no model calls")
    p = sub.add_parser("context", help="Evaluate context measurements or an explicit local session; no model calls")
    p.add_argument("--session", help="Explicit local Codex JSONL file; historical proxy only")
    p.add_argument("--occupancy", type=float)
    p.add_argument("--capacity", type=int)
    p.add_argument("--used", type=int, help="Actual host-reported context tokens, not cumulative usage")
    p.add_argument("--reserve", type=int, default=0)
    p.add_argument("--thresholds", type=float, nargs=3, default=(50,70,85))
    p = sub.add_parser("plan")
    p.add_argument("agent")
    p.add_argument("effort", choices=LEVELS+("native",), help="Effort override, or 'native' for the host native setting (default, P0)")
    for command in ("install","uninstall","rollback"):
        p = sub.add_parser(command)
        p.add_argument("agent")
        p.add_argument("--project", default=".")
        p.add_argument("--apply", action="store_true")
    p = sub.add_parser("checkpoint")
    p.add_argument("--project", default=".")
    p.add_argument("--max-words", type=int, default=600)
    p = sub.add_parser("explore",help="Plan scoped repository exploration")
    p.add_argument("--project",default=".")
    p.add_argument("--path")
    p.add_argument("--symbol")
    p.add_argument("--broad",action="store_true")
    p = sub.add_parser("retrieve",help="Search local source with bounded results")
    p.add_argument("query")
    p.add_argument("--project",default=".")
    p.add_argument("--kind",choices=("text","path","definition","reference","call","dependency"),default="text")
    p.add_argument("--scope",default=".")
    p.add_argument("--limit",type=int,default=20)
    p.add_argument("--max-files",type=int,default=1000)
    p = sub.add_parser("read-range",help="Read an explicit bounded source range")
    p.add_argument("path")
    p.add_argument("start",type=int)
    p.add_argument("end",type=int)
    p.add_argument("--project",default=".")
    p = sub.add_parser("output",help="Inspect existing log diagnostics without rerunning commands")
    p.add_argument("path")
    p.add_argument("--stream",choices=("stdout","stderr"),default="stdout")
    p.add_argument("--exit-code",type=int)
    p.add_argument("--limit",type=int,default=60)
    p.add_argument("--query")
    p = sub.add_parser("memory",help="Retrieve relevant bounded project Markdown records")
    p.add_argument("query")
    p.add_argument("--project",default=".")
    p.add_argument("--levels",nargs="+",choices=("L0","L1","L2","L3"),default=("L0","L1","L2"))
    p.add_argument("--max-chars",type=int,default=4000)
    p = sub.add_parser("redundancy",help="Inspect explicit normalized event JSONL")
    p.add_argument("path")
    p = sub.add_parser("session", help="Plan session continuity; never modifies a live session")
    p.add_argument("--project", default=".")
    p.add_argument("--relationship", choices=("related","unrelated","unknown"), default="unknown")
    p.add_argument("--occupancy", type=float)
    p.add_argument("--compaction-supported", action="store_true")
    p.add_argument("--input", type=int)
    p.add_argument("--cached", type=int)
    p = sub.add_parser("cache", help="Evaluate reported cache counts, not savings")
    p.add_argument("--input", type=int)
    p.add_argument("--cached", type=int)
    p.add_argument("--report", help="Explicit normalized telemetry JSON file")
    p = sub.add_parser("usage")
    p.add_argument("session", help="Explicit local Codex JSONL file")
    p = sub.add_parser("run", help="Native execution by default (P0); use --mode experimental for the preserved advisory path")
    p.add_argument("agent")
    p.add_argument("task")
    p.add_argument("--supported", nargs="*", choices=LEVELS, default=[])
    p.add_argument("--project", default=".")
    p.add_argument("--execute", action="store_true", help="Explicitly authorize one model run; may consume usage")
    p.add_argument("--mode", choices=("native","experimental"), default="native", help="Native (default): task verbatim, host native setting, no guidance or budget discovery")
    p.add_argument("--effort", choices=LEVELS, default=None, help="Explicit effort override; only in native mode when supplied, otherwise host native setting")
    p.add_argument("--benchmark-control", action="store_true", help="Isolated benchmark-control execution: host isolation flags only, no optimizer guidance")
    p.add_argument("--sandbox", choices=("read-only", "workspace-write"), default="read-only", help="read-only (default) or workspace-write for an explicitly authorized workspace-write task in an isolated worktree")
    p.add_argument("--auto-budget", action="store_true", help="Explicitly opt in to local session budget discovery (experimental mode only)")
    p.add_argument("--no-auto-budget", action="store_true", help="Deprecated: budget discovery is already off by default")
    p.add_argument("--tool-guidance", action="store_true", help="Append concise advisory tool guidance to this task; experimental mode only, does not filter permissions")
    p.add_argument("--usage", type=float, help="User-supplied current quota used percent")
    p.add_argument("--occupancy", type=float, help="User-supplied actual context occupancy percent")
    p.add_argument("--failures", type=int, default=0)
    p = sub.add_parser("native", help="Native execution bypass (P0 default): task verbatim, host native setting, no optimizer content")
    p.add_argument("agent")
    p.add_argument("task")
    p.add_argument("--project", default=".")
    p.add_argument("--execute", action="store_true", help="Explicitly authorize one model run; may consume usage")
    p.add_argument("--effort", choices=LEVELS, default=None, help="Explicit effort override; otherwise host native setting")
    p.add_argument("--benchmark-control", action="store_true", help="Isolated benchmark-control execution: host isolation flags only, no optimizer guidance")
    p.add_argument("--sandbox", choices=("read-only", "workspace-write"), default="read-only", help="read-only (default) or workspace-write for an explicitly authorized workspace-write task in an isolated worktree")
    p = sub.add_parser("compare")
    p.add_argument("baseline")
    p.add_argument("optimized")
    # P1 measurement infrastructure: no model calls in any of these.
    p = sub.add_parser("measure", help="Build a unified measurement record from a Codex exec JSONL file; no model calls")
    p.add_argument("--jsonl", required=True, help="Explicit local Codex exec JSONL file")
    p.add_argument("--task-id")
    p.add_argument("--experiment-id", default="E00")
    p.add_argument("--agent", default="codex")
    p.add_argument("--model")
    p.add_argument("--repository-revision")
    p = sub.add_parser("control", help="Show the native control configuration (E00) for an agent; no model calls")
    p.add_argument("agent")
    p.add_argument("--benchmark-control", action="store_true")
    p.add_argument("--project", default=".")
    p = sub.add_parser("campaign", help="Dry-run plan a campaign manifest; never launches a model")
    p.add_argument("action", choices=("plan",))
    p.add_argument("--manifest", required=True)
    p = sub.add_parser("workload", help="List benchmark workload tasks; no model calls")
    p.add_argument("name", choices=("development", "holdout"), nargs="?", default="development")
    p = sub.add_parser("preflight", help="Pilot preflight: verify the installed Codex executable, auth availability (no credentials exposed), flags, model config, sandbox and isolation; no model call")
    p = sub.add_parser("run-campaign", help="Controlled campaign runner: dry-run by default; --authorize is required to execute")
    p.add_argument("--manifest", required=True, help="Campaign manifest JSON file")
    p.add_argument("--results-dir", required=True, help="Directory for campaign results (created if missing)")
    p.add_argument("--authorize", action="store_true", help="Explicitly authorize model execution. Without this flag the command is a dry-run only.")
    p.add_argument("--resume", action="store_true", help="Resume a previous campaign in --results-dir without repeating completed model executions")
    p.add_argument("--seed", type=int, help="Override the manifest's deterministic execution-order seed")
    a = parser.parse_args()
    try:
        if a.command in ("recommend","explain"):
            result = recommend(a.task, failures=a.failures, occupancy=a.occupancy, usage=a.usage,
                               supported=tuple(a.supported), override=a.override)
        elif a.command == "capabilities":
            result = probe(a.agent)
        elif a.command == "prepare":
            from .workflow import prepare,compact_guidance
            result=prepare(a.task,project=a.project,agent=a.agent,supported=a.supported,relationship=a.relationship,usage=a.usage,occupancy=a.occupancy,failures=a.failures,auto_budget=a.auto_budget and not a.no_auto_budget,evidence=a.evidence)
            if a.compact:
                print(compact_guidance(result))
                return 0
        elif a.command in ("track-install","upgrade","restore"):
            from .upgrade import managed_install
            result=managed_install(a.project,a.agent,"track" if a.command=="track-install" else a.command,a.apply)
        elif a.command == "benchmark-pilot":
            from .pilot import retrieval_pilot
            result=retrieval_pilot()
        elif a.command == "benchmark-run":
            from .experiment import run_experiment
            result=run_experiment(a.model,a.effort,a.pairs,a.timeout,execute=a.execute)
        elif a.command == "adapter":
            from .adapters import adapter
            result=adapter(a.agent,inspect=a.inspect)
        elif a.command == "integrations":
            from .integrations import inventory
            result=inventory(versions=a.versions,project=a.project)
        elif a.command == "report":
            from .reporting import terminal_report
            print(terminal_report(a.path))
            return 0
        elif a.command == "feedback":
            from pathlib import Path
            from .feedback import evaluate_pairs
            with Path(a.path).open("rb") as stream:
                raw=stream.read(1024*1024+1)
            if len(raw)>1024*1024: raise ValueError("Benchmark file exceeds 1 MiB")
            result=evaluate_pairs(json.loads(raw.decode("utf-8-sig")))
        elif a.command == "import-telemetry":
            from .adapters import import_file
            result=import_file(a.agent,a.path)
        elif a.command == "optimize":
            from .orchestrator import optimize
            from .config import load_config,DEFAULTS
            settings=load_config(a.config) if a.config else DEFAULTS
            result=optimize(a.task,agent=a.agent,supported=a.supported,usage=a.usage,occupancy=a.occupancy,failures=a.failures,override=a.override,relationship=a.relationship,auto_budget=(settings["auto_budget"] or a.auto_budget) and not a.no_auto_budget,memory_max_chars=settings["memory_max_chars"])
        elif a.command == "telemetry":
            from .normalized import inspect_normalized
            result=inspect_normalized(a.path)
        elif a.command in ("agents","doctor"):
            result = {"agents":[probe(agent) for agent in AGENTS],"model_calls":False}
        elif a.command == "tools":
            from .tool_selection import tool_plan
            result = tool_plan(a.task,recommend(a.task,usage=a.usage),profile=a.profile,allow_rtk=a.allow_rtk,schema_tokens=a.schema_tokens,agent=a.agent)
        elif a.command == "budget":
            from .budget import discover
            result = discover()
        elif a.command == "context":
            from .context import context_policy, inspect_session
            if a.session:
                if any(v is not None for v in (a.occupancy,a.capacity,a.used)) or a.reserve or tuple(a.thresholds)!=(50,70,85):
                    parser.error("Session inspection and manual context inputs are separate modes")
                result = inspect_session(a.session)
            else:
                result = context_policy(a.occupancy,capacity=a.capacity,used=a.used,reserve=a.reserve,thresholds=a.thresholds)
        elif a.command == "plan":
            result = launch_plan(a.agent, None if a.effort == "native" else a.effort)
        elif a.command in ("install","uninstall","rollback"):
            result = manage(a.project,a.agent,a.command,a.apply)
        elif a.command == "checkpoint":
            result = inspect_checkpoint(a.project,a.max_words)
        elif a.command == "explore":
            from .exploration import exploration_plan
            result = exploration_plan(a.project,path=a.path,symbol=a.symbol,broad=a.broad)
        elif a.command == "retrieve":
            from .retrieval import retrieve
            result = retrieve(a.project,a.query,kind=a.kind,scope=a.scope,limit=a.limit,max_files=a.max_files)
        elif a.command == "read-range":
            from .retrieval import read_range
            result = read_range(a.project,a.path,a.start,a.end)
        elif a.command == "output":
            from .output import inspect_output
            result = inspect_output(a.path,stream=a.stream,exit_code=a.exit_code,limit=a.limit,query=a.query)
        elif a.command == "memory":
            from .memory import retrieve_memory
            result = retrieve_memory(a.project,a.query,levels=a.levels,max_chars=a.max_chars)
        elif a.command == "redundancy":
            from .redundancy import inspect_events
            result = inspect_events(a.path)
        elif a.command == "session":
            from .session import session_plan
            result = session_plan(a.project,relationship=a.relationship,occupancy=a.occupancy,compaction_supported=a.compaction_supported,input_tokens=a.input,cached_input_tokens=a.cached)
        elif a.command == "cache":
            from .cache import cache_summary, inspect_report
            if a.report and (a.input is not None or a.cached is not None):
                parser.error("Use a report or explicit counts, not both")
            result = inspect_report(a.report) if a.report else cache_summary(a.input,a.cached)
        elif a.command == "usage":
            from .telemetry import codex_usage
            result = codex_usage(a.session)
        elif a.command == "run":
            from .launcher import run_task
            result = run_task(a.agent,a.task,a.supported,a.execute,a.project,usage=a.usage,occupancy=a.occupancy,failures=a.failures,auto_budget=a.auto_budget and not a.no_auto_budget,tool_guidance=a.tool_guidance,mode=a.mode,effort=a.effort,benchmark_control=a.benchmark_control,sandbox=a.sandbox)
        elif a.command == "native":
            from .launcher import run_task
            result = run_task(a.agent,a.task,(),a.execute,a.project,mode="native",effort=a.effort,benchmark_control=a.benchmark_control,sandbox=a.sandbox)
        elif a.command == "compare":
            from .benchmark import compare_runs
            from pathlib import Path
            result = compare_runs(json.loads(Path(a.baseline).read_text(encoding="utf-8")),json.loads(Path(a.optimized).read_text(encoding="utf-8")))
        elif a.command == "measure":
            from .measurement import load_jsonl_fixture
            loaded = load_jsonl_fixture(a.jsonl)
            rec = loaded["record"]
            rec["task_id"] = {"value": a.task_id, "provenance": "observed"} if a.task_id else rec["task_id"]
            rec["experiment_id"] = {"value": a.experiment_id, "provenance": "observed"}
            rec["agent"] = {"value": a.agent, "provenance": "observed"}
            if a.model:
                rec["model"] = {"value": a.model, "provenance": "observed"}
            if a.repository_revision:
                rec["repository_revision"] = {"value": a.repository_revision, "provenance": "observed"}
            result = {"record": rec, "lines": loaded["lines"], "malformed": loaded["malformed"]}
        elif a.command == "control":
            from .control import control_config
            result = control_config(a.agent, mode="benchmark_control" if a.benchmark_control else "ordinary_native", project=a.project)
        elif a.command == "campaign":
            from .campaign import load_manifest
            from .workload import load_workload
            manifest = load_manifest(a.manifest)
            # Validate task IDs against the workload the manifest names.
            try:
                workload = load_workload("holdout" if "holdout" in a.manifest else "development")
                ids = {t["id"] for t in workload["tasks"]}
                unknown = [t for t in (manifest["limits"]["allowed_task_ids"] or []) if t not in ids]
                if unknown:
                    manifest["errors"] = manifest["errors"] + [f"allowed_task_ids not in workload: {unknown}"]
                    manifest["valid"] = False
            except ValueError:
                pass
            result = manifest
        elif a.command == "preflight":
            from .preflight import run_preflight
            result = run_preflight()
            # Preflight is a gate: a non-ready result must fail the command.
            if not result.get("ready"):
                import sys as _sys
                print(json.dumps(result, indent=2))
                return 1
        elif a.command == "run-campaign":
            from pathlib import Path
            from .runner import run_campaign
            with Path(a.manifest).open("rb") as stream:
                raw = stream.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError("Manifest exceeds 1 MiB")
            manifest = json.loads(raw.decode("utf-8-sig"))
            result = run_campaign(manifest, results_dir=a.results_dir,
                                  authorize=a.authorize, resume=a.resume,
                                  seed=a.seed)
        elif a.command == "workload":
            from .workload import load_workload, validate_workload, verify_no_overlap
            data = load_workload(a.name)
            other = load_workload("holdout" if a.name == "development" else "development")
            result = {"workload": a.name, "registered": data.get("registered"),
                      "tasks": [{"id": t["id"], "category": t["category"], "access": t["access"],
                                 "verifier": t["verifier"]} for t in data["tasks"]],
                      "validation_errors": validate_workload(data, name=a.name),
                      "holdout_overlap": verify_no_overlap(data, other) if a.name == "development" else verify_no_overlap(other, data)}
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return result.get("exit_code",0) if a.command == "run" else 0

if __name__ == "__main__":
    raise SystemExit(main())
