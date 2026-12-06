"""Conservative deterministic recommendations; never changes host settings."""
import re
from .context import context_policy
from .tool_selection import classify_profile

HIGH_RISK = re.compile(r"\b(security|authentication|authorization|migration|concurrency|distributed|production|payment|credential|encryption|deadlock)\b", re.I)
COMPLEX = re.compile(r"\b(architecture|refactor|debug|infrastructure|integration|deploy|implement|feature)\b", re.I)
SIMPLE = re.compile(r"\b(format|formatting|typo|rename|documentation|readme)\b", re.I)
BOUNDED_READ = re.compile(r"^(?:identify the purpose of|summarize|describe|explain|locate|find)\s+.{0,180}\b(?:[\w-]+\.(?:py|md|txt|js|ts|json|toml|yaml|yml)|function|class|symbol)\b", re.I)
MUTATION = re.compile(r"\b(fix|change|modify|update|rewrite|delete|add|replace|install|test|review|audit|optimize|all|entire|every|across|and then)\b", re.I)
LEVELS = ("minimal", "low", "medium", "high", "extra_high")

def recommend(task: str, *, failures: int = 0, occupancy: float | None = None,
              usage: float | None = None, supported: tuple = (), override: str | None = None) -> dict:
    if not task.strip():
        raise ValueError("Task must not be empty")
    if failures < 0:
        raise ValueError("Failures must be nonnegative")
    for value in (occupancy, usage):
        if value is not None and not 0 <= value <= 100:
            raise ValueError("Percentages must be between 0 and 100")
    risk = "high" if HIGH_RISK.search(task) else "normal"
    if risk == "high":
        category, effort, reason = "risk_sensitive", "high", "Risk-sensitive operation"
    elif COMPLEX.search(task):
        category, effort, reason = "engineering", "medium", "Implementation or investigation"
    elif BOUNDED_READ.search(task.strip()) and not MUTATION.search(task):
        category, effort, reason = "code_understanding", "low", "Bounded read-only code question"
    elif SIMPLE.search(task):
        category, effort, reason = "routine", "low", "Routine edit indicator"
    else:
        category, effort, reason = "unknown", "medium", "Insufficient classification evidence"
    if failures >= 2:
        effort = "high"
        reason += "; repeated failures require a changed approach"
    if override is not None:
        if override not in LEVELS:
            raise ValueError("Unknown effort override")
        if (risk == "high" or failures >= 2) and LEVELS.index(override) < LEVELS.index("high"):
            raise ValueError("Override below conservative risk floor")
        effort = override
    pressure = "unknown" if usage is None else "critical" if usage >= 95 else "high" if usage >= 80 else "elevated" if usage >= 60 else "normal"
    context = context_policy(occupancy)["strategy"]
    host_effort = effort if effort in supported else None
    return {"category": category, "risk": risk, "confidence": "low" if category == "unknown" else "heuristic",
            "reason": reason, "recommended_effort": effort, "host_effort": host_effort,
            "runtime_applied": False, "context_strategy": context, "usage_pressure": pressure,
            "tool_profile": classify_profile(task,{"risk":risk,"category":category}),
            "retrieval": "targeted native search; expand as evidence requires",
            "verification": "preserve all required tests and security gates",
            "retry_strategy": "change approach after repeated failure",
            "budget_action": "defer optional work" if pressure in ("high", "critical") else "normal",
            "usage_used_percent": usage,
            "optional_exploration": "minimize" if pressure in ("high", "critical") else "as_needed"}