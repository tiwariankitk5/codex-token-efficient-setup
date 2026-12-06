"""Single deterministic policy composition; selectively activates advisory modules."""
from .policy import recommend
from .tool_selection import tool_plan
from .efficiency import execution_policy
from .context import context_policy
from .budget import discover, normalized_budget
from .runtime import launch_plan
from datetime import datetime, timezone

def optimize(task, *, agent="generic", supported=(), usage=None, occupancy=None, failures=0,
             auto_budget=True, override=None, capabilities=None, relationship="unknown", memory_max_chars=4000,
             resource_observations=None, repository_dirty=None):
    if relationship not in ("related","unrelated","unknown") or type(memory_max_chars) is not int or not 0<=memory_max_chars<=16000:
        raise ValueError("Invalid relationship or memory budget")
    budget={"source":"manual" if usage is not None else "unavailable","used_percent":usage}
    if agent=="codex" and usage is None and auto_budget:
        budget=discover()
        usage=budget["used_percent"]
    resources=normalized_budget(resource_observations,datetime.now(timezone.utc).timestamp()) if resource_observations is not None else None
    if resources and resources["pressure_percent"] is not None:
        usage=max(usage or 0,min(100,resources["pressure_percent"]))
    d=recommend(task,supported=tuple(supported),usage=usage,occupancy=occupancy,failures=failures,override=override)
    t=tool_plan(task,d,agent=agent,capabilities=capabilities)
    e=execution_policy(d,failures)
    simple=d["category"] in ("routine","code_understanding")
    memory_budget=0 if simple or relationship=="unrelated" else min(memory_max_chars,2000 if d["usage_pressure"] in ("high","critical") else 4000)
    unsupported=["runtime tool filtering","automatic compaction","automatic session transition"]
    if occupancy is None: unsupported.append("live context occupancy")
    if not d["host_effort"] or agent!="codex": unsupported.append("verified reasoning override")
    return {"decision":d,"plan":launch_plan(agent,d["recommended_effort"]),"budget":budget,"resource_budget":resources,"tools":t,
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