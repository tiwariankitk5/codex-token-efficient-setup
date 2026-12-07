"""Single deterministic policy composition; selectively activates advisory modules.

P0: this is an *experimental* advisory interface, not the default path.
The default path is native execution (agent_optimizer.native), which
never calls this module. Budget discovery is off by default, quota
pressure, context occupancy and historical token usage are reported
as separate fields and are never merged into one number.
"""
from .policy import recommend
from .tool_selection import tool_plan
from .efficiency import execution_policy
from .context import context_policy
from .budget import discover, normalized_budget
from .runtime import launch_plan
from datetime import datetime, timezone

def optimize(task, *, agent="generic", supported=(), usage=None, occupancy=None, failures=0,
             auto_budget=False, override=None, capabilities=None, relationship="unknown", memory_max_chars=4000,
             resource_observations=None, repository_dirty=None):
    if relationship not in ("related","unrelated","unknown") or type(memory_max_chars) is not int or not 0<=memory_max_chars<=16000:
        raise ValueError("Invalid relationship or memory budget")
    # P0.3: quota, occupancy and historical usage stay separate.
    # ``usage`` here is quota used percent (a rate-limit observation).
    # It is not context occupancy and it is not historical token usage.
    budget={"source":"manual" if usage is not None else "unavailable","used_percent":usage}
    budget_discovery = False
    if agent=="codex" and usage is None and auto_budget:
        budget=discover()
        budget_discovery = True
        usage=budget["used_percent"]
    resources=normalized_budget(resource_observations,datetime.now(timezone.utc).timestamp()) if resource_observations is not None else None
    # P0.3: resource pressure is reported alongside quota pressure, never
    # merged into it. A caller that needs the stricter of the two must do
    # so explicitly and record which one governed the decision.
    resource_pressure = resources["pressure_percent"] if resources else None
    d=recommend(task,supported=tuple(supported),usage=usage,occupancy=occupancy,failures=failures,override=override)
    t=tool_plan(task,d,agent=agent,capabilities=capabilities)
    e=execution_policy(d,failures)
    simple=d["category"] in ("routine","code_understanding")
    memory_budget=0 if simple or relationship=="unrelated" else min(memory_max_chars,2000 if d["usage_pressure"] in ("high","critical") else 4000)
    unsupported=["runtime tool filtering","automatic compaction","automatic session transition"]
    if occupancy is None: unsupported.append("live context occupancy")
    if not d["host_effort"] or agent!="codex": unsupported.append("verified reasoning override")
    return {"mode":"experimental_advisory","native_default":True,
            "decision":d,"plan":launch_plan(agent,d["recommended_effort"]),"budget":budget,"budget_discovery":budget_discovery,
            "quota":{"used_percent":usage,"source":budget["source"],"pressure":d["quota_pressure"]},
            "context_occupancy":{"percent":occupancy,"status":d["context_occupancy_status"]},
            "historical_token_usage":{"percent":None,"status":"unavailable"},
            "resource_budget":resources,"resource_pressure_percent":resource_pressure,
            "tools":t,
            "execution_policy":e,"context":context_policy(occupancy),
            "optimization":{"reasoning":"ENABLE" if d["host_effort"] and agent=="codex" else "INSUFFICIENT_EVIDENCE",
                            "retrieval":"CONDITIONAL","memory":"CONDITIONAL" if memory_budget else "DISABLE",
                            "tool_filtering":"INSUFFICIENT_EVIDENCE","automatic_retry":"DISABLE",
                            "telemetry":"CONDITIONAL" if agent=="codex" else "INSUFFICIENT_EVIDENCE"},
            "memory_budget_chars":memory_budget,"relationship":relationship,
            "retrieval_strategy":"known path and targeted source range first" if simple else "targeted search; inspect callers and dependencies as needed",
            "unsupported_capabilities":unsupported,
            "repository_state":"dirty: verify affected files" if repository_dirty is True else "clean: verify relevant facts" if repository_dirty is False else "unknown: inspect before trusting checkpoint",
            "policy_priority":["security and authorization","explicit user requirements","correctness","host capability constraints","project policies","optimization preferences"],
            "automatic_utility_execution":False,"executed":False}
