"""Selective task preparation, with bounded evidence only on explicit opt-in."""
from .orchestrator import optimize
from .memory import retrieve_memory
from .retrieval import safe_path
from pathlib import Path
import re

def prepare(task, *, project=".", agent="generic", supported=(), usage=None, occupancy=None,
            failures=0, relationship="unknown", auto_budget=True, evidence=False):
    result=optimize(task,agent=agent,supported=supported,usage=usage,occupancy=occupancy,
                    failures=failures,relationship=relationship,auto_budget=auto_budget)
    actions=[]
    if evidence:
        root=Path(project).resolve(strict=True)
        # A task must explicitly name a source path; never scan the entire repo by default.
        paths=list(dict.fromkeys(re.findall(r"(?<![\w/.-])(?:[\w.-]+/)*[\w-]+\.(?:py|md|ts|js|java|go|rs|toml|yaml|yml)\b",task)))
        if len(paths)==1:
            try:
                p=safe_path(root,paths[0])
                if p.is_file():
                    actions.append({"utility":"known_path","path":paths[0]})
            except (ValueError,OSError):
                pass
        if relationship=="related" and result["memory_budget_chars"]:
            actions.append({"utility":"memory","result":retrieve_memory(root,task,max_chars=result["memory_budget_chars"])})
    result["selected_evidence"]=actions
    result["automatic_utility_execution"]=bool(actions)
    result["host_activation_verified"]=False
    return result

def compact_guidance(result):
    d=result["decision"]
    e=result["execution_policy"]
    return ("AgentOptimizer advisory: recommended effort "+d["recommended_effort"]+" (advisory only). "+result["retrieval_strategy"]+". "
            +e["scope"]+". "+e["retry"]["action"]+". "
            +"Preserve all required tests, permissions and security gates. "
            +("Defer optional exploration. " if d["usage_pressure"] in ("high","critical") else "")
            +"Do not assume context or runtime settings changed.")