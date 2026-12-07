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
    """Experimental heuristic classifier, preserved behind explicit use.

    P0.3: the three quantities callers used to conflate are now reported
    as separate fields and are never substituted for one another:
    - ``quota_pressure`` / ``usage``: quota used percent, if supplied.
      This is a rate-limit observation, not a cost and not occupancy.
    - ``context_occupancy_percent``: host-reported context occupancy,
      if supplied. ``None`` means unavailable, never inferred.
    - ``historical_token_usage_percent``: always unavailable here.
      Cumulative token totals must never be divided by context capacity
      to fabricate an occupancy value.
    The host's native reasoning setting is the default: ``host_effort``
    is set only when the caller explicitly lists a level in
    ``supported``. ``recommended_effort`` is advisory only.
    """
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
            "recommended_effort_status": "advisory_only",
            "reasoning_control": ("explicit_override_requested_unverified" if host_effort is not None
                                  else "host_native_default"),
            "native_effort": "host_native_default",
            "runtime_applied": False, "context_strategy": context, "usage_pressure": pressure,
            # P0.3: distinct fields, never substituted for one another.
            "quota_pressure": pressure,
            "quota_used_percent": usage,
            "context_occupancy_percent": occupancy,
            "context_occupancy_status": "observed" if occupancy is not None else "unavailable",
            "historical_token_usage_percent": None,
            "historical_token_usage_status": "unavailable",
            "tool_profile": classify_profile(task,{"risk":risk,"category":category}),
            "retrieval": "targeted native search; expand as evidence requires",
            "verification": "preserve all required tests and security gates",
            "retry_strategy": "change approach after repeated failure",
            "budget_action": "defer optional work" if pressure in ("high", "critical") else "normal",
            "usage_used_percent": usage,
            "optional_exploration": "minimize" if pressure in ("high", "critical") else "as_needed"}