"""Aggregate paired skill pilot results without hiding failed attempts."""
from math import isfinite
from statistics import median

CONTROLS = ("task", "revision", "agent", "agent_version", "model",
            "requested_effort", "verification_id", "starting_state",
            "permission_profile", "cache_condition", "prompt_digest")
METRICS = ("total_tokens", "input_tokens", "cached_input_tokens",
           "output_tokens", "elapsed_seconds", "tool_calls",
           "repeated_reads", "repeated_searches", "billed_cost")


def observed(value):
    return type(value) in (int, float) and isfinite(value) and value >= 0


def summarize(pairs):
    """Require matched controls and explicit outcomes; missing metrics stay unknown."""
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 1000:
        raise ValueError("Expected 1 to 1000 paired observations")
    arms = {"native": [], "skill": []}
    regressions = 0
    improvements = 0
    rows = []
    for pair in pairs:
        if not isinstance(pair, dict):
            raise ValueError("Invalid pair")
        a, b = pair.get("native"), pair.get("skill")
        if not isinstance(a, dict) or not isinstance(b, dict):
            raise ValueError("Both arms required")
        if any(not a.get(k) or a[k] != b.get(k) for k in CONTROLS):
            raise ValueError("Unmatched experiment controls")
        if a.get("condition") != "native" or b.get("condition") != "skill":
            raise ValueError("Incorrect condition assignment")
        if type(a.get("success")) is not bool or type(b.get("success")) is not bool:
            raise ValueError("Explicit independent verification required")
        for name, run in (("native", a), ("skill", b)):
            for metric in METRICS:
                if run.get(metric) is not None and not observed(run[metric]):
                    raise ValueError("Invalid metric: " + metric)
            arms[name].append(run)
        regressions += a["success"] and not b["success"]
        improvements += b["success"] and not a["success"]
        rows.append({"task": a["task"], "native_success": a["success"],
                     "skill_success": b["success"], "token_delta":
                     b["total_tokens"] - a["total_tokens"]
                     if observed(a.get("total_tokens")) and observed(b.get("total_tokens"))
                     else None})
    summary = {}
    for name, runs in arms.items():
        successes = sum(r["success"] for r in runs)
        metrics = {}
        for metric in METRICS:
            values = [r.get(metric) for r in runs]
            complete = all(observed(v) for v in values)
            total = sum(values) if complete else None
            metrics[metric] = {"observations": sum(observed(v) for v in values),
                               "total_all_attempts": total,
                               "per_success": total / successes
                               if complete and successes else None}
        summary[name] = {"attempts": len(runs), "successes": successes,
                         "success_rate": successes / len(runs), "metrics": metrics}
    paired = [r["token_delta"] for r in rows if r["native_success"]
              and r["skill_success"] and r["token_delta"] is not None]
    return {"arms": summary, "pairs": rows, "correctness_regressions": regressions,
            "correctness_improvements": improvements,
            "successful_pairs_with_tokens": len(paired),
            "median_token_delta_successful_pairs": median(paired) if paired else None,
            "causal_claim": False, "release_gate": "review_required"}
