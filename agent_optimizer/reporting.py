"""Local terminal report from one explicitly selected normalized report."""
from .normalized import inspect_normalized
def terminal_report(path):
    r=inspect_normalized(path)
    lines=["AgentOptimizer | local telemetry","Scope: "+r["scope"]]
    for k,v in r["metrics"].items():
        if v["value"] is not None: lines.append(f"{k}: {v['value']} ({v['provenance']})")
    missing=sum(x["value"] is None for x in r["metrics"].values())
    lines.append(f"Unavailable metrics: {missing}")
    lines.append("No inferred subscription savings or cross-session aggregation.")
    return "\n".join(lines)