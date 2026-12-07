"""P1.6 statistical and economic correctness (deterministic, stdlib only).

All valid attempts are retained, including unsuccessful tasks and
timeouts. Failures are never excluded merely because a treatment
performed poorly. Three pairs are a smoke test only. Twenty
comparable pairs are a provisional minimum, not automatic sufficient
evidence — promotion also requires the preregistered power analysis
and the non-inferiority margins in the benchmark protocol.

Cost per successful task is total cost (all attempts, including
failures) divided by the number of successes; it is undefined when
there are zero successes. Token consumption per successful task is
defined the same way. Paired differences are computed per task;
the bootstrap confidence interval is clustered by task (resampling
tasks, not individual attempts) with a fixed seed, so results are
deterministic.
"""
import math
import random
import statistics

SMOKE_TEST_PAIRS = 3
PROVISIONAL_MINIMUM_PAIRS = 20


def _quantiles(values):
    if not values:
        return {"n": 0, "median": None, "p50": None, "p90": None, "min": None, "max": None, "mean": None}
    ordered = sorted(values)
    return {
        "n": len(values),
        "median": statistics.median(values),
        "p50": statistics.median(values),
        "p90": ordered[min(len(ordered) - 1, int(math.ceil(0.9 * len(ordered))) - 1)],
        "min": ordered[0],
        "max": ordered[-1],
        "mean": statistics.fmean(values),
    }


def _bootstrap_ci_clustered(paired_differences, *, seed=0, iterations=1000, confidence=0.95):
    """Bootstrap CI clustered by task.

    ``paired_differences`` is a list of (task_id, difference) pairs.
    Resampling is over tasks (with replacement); all differences for
    a resampled task are included together. Deterministic: fixed seed.
    Returns {"lower": ..., "upper": ..., "mean": ..., "iterations": ...}
    or unavailable values when there are no pairs.
    """
    if not paired_differences:
        return {"lower": None, "upper": None, "mean": None, "iterations": 0}
    by_task = {}
    for task_id, diff in paired_differences:
        by_task.setdefault(task_id, []).append(diff)
    task_ids = sorted(by_task)
    rng = random.Random(seed)
    means = []
    for _ in range(iterations):
        sample = []
        for _ in task_ids:
            sample.extend(by_task[rng.choice(task_ids)])
        means.append(statistics.fmean(sample))
    means.sort()
    alpha = 1 - confidence
    lo = means[int(alpha / 2 * len(means))]
    hi = means[min(len(means) - 1, int((1 - alpha / 2) * len(means)))]
    return {"lower": lo, "upper": hi,
            "mean": statistics.fmean([d for _, d in paired_differences]),
            "iterations": iterations, "seed": seed, "confidence": confidence}


def summarize_attempts(attempts):
    """Summarize all attempts (successes and failures) for one arm.

    Each attempt is a dict with: task_id, success (bool), cost (float
    or None), tokens (int or None), latency_seconds (float or None),
    cached_input_tokens, uncached_input_tokens, output_tokens,
    reasoning_tokens, tool_calls, retries, verified (bool),
    correctness (bool|None), security (bool|None), timeout (bool).
    Missing cost/tokens are unavailable, never zero-filled.
    """
    attempts = list(attempts)
    n = len(attempts)
    successes = [a for a in attempts if a.get("success")]
    failures = [a for a in attempts if not a.get("success")]
    costs = [a["cost"] for a in attempts if isinstance(a.get("cost"), (int, float))]
    tokens = [a["tokens"] for a in attempts if isinstance(a.get("tokens"), int)]
    total_cost = sum(costs) if len(costs) == n and n else None
    total_tokens = sum(tokens) if len(tokens) == n and n else None
    return {
        "attempts": n,
        "successes": len(successes),
        "failures": len(failures),
        "timeouts": sum(1 for a in attempts if a.get("timeout") or a.get("timed_out")),
        "success_rate": (len(successes) / n) if n else None,
        "total_cost": total_cost,
        "total_tokens": total_tokens,
        "cost_per_successful_task": (total_cost / len(successes)) if total_cost is not None and successes else None,
        "tokens_per_successful_task": (total_tokens / len(successes)) if total_tokens is not None and successes else None,
        "cost_per_successful_task_reason": ("undefined: zero successes" if not successes else
                                            "undefined: cost unavailable for some attempts" if total_cost is None else None),
        "latency_seconds": _quantiles([a["latency_seconds"] for a in attempts
                                       if isinstance(a.get("latency_seconds"), (int, float))]),
        "tokens": _quantiles(tokens),
        "cached_input_tokens_total": (sum(a["cached_input_tokens"] for a in attempts
                                          if isinstance(a.get("cached_input_tokens"), int))
                                      if all(isinstance(a.get("cached_input_tokens"), int) for a in attempts) and attempts else None),
        "uncached_input_tokens_total": (sum(a["uncached_input_tokens"] for a in attempts
                                            if isinstance(a.get("uncached_input_tokens"), int))
                                        if all(isinstance(a.get("uncached_input_tokens"), int) for a in attempts) and attempts else None),
        "measurement_completeness": {
            "cost_available": len(costs), "tokens_available": len(tokens),
            "attempts": n,
        },
    }


def compare_arms(baseline_attempts, treatment_attempts, *, non_inferiority_success_points=10.0):
    """Compare two arms on paired tasks, retaining all attempts.

    Returns success rates, cost/token per successful task, paired
    differences (treatment - baseline, per task, for tasks with a
    comparable successful pair), a task-clustered bootstrap CI for
    the paired cost difference, and a quality non-inferiority check:
    the treatment is non-inferior only if its success rate is not
    more than ``non_inferiority_success_points`` below the baseline
    and no correctness or security regression is observed.
    """
    base = summarize_attempts(baseline_attempts)
    treat = summarize_attempts(treatment_attempts)
    base_by_task = {a["task_id"]: a for a in baseline_attempts}
    treat_by_task = {a["task_id"]: a for a in treatment_attempts}
    paired_cost, paired_tokens = [], []
    for task_id in sorted(set(base_by_task) & set(treat_by_task)):
        b, t = base_by_task[task_id], treat_by_task[task_id]
        if b.get("success") and t.get("success"):
            if isinstance(b.get("cost"), (int, float)) and isinstance(t.get("cost"), (int, float)):
                paired_cost.append((task_id, t["cost"] - b["cost"]))
            if isinstance(b.get("tokens"), int) and isinstance(t.get("tokens"), int):
                paired_tokens.append((task_id, t["tokens"] - b["tokens"]))
    n_pairs = len(paired_cost)
    base_success = base["success_rate"] or 0
    treat_success = treat["success_rate"] or 0
    correctness_regression = any(
        t.get("correctness") is False and b.get("correctness") is not False
        for task_id, b in base_by_task.items()
        for t in [treat_by_task.get(task_id)] if t is not None)
    security_regression = any(
        t.get("security") is False and b.get("security") is not False
        for task_id, b in base_by_task.items()
        for t in [treat_by_task.get(task_id)] if t is not None)
    success_gap = (base_success - treat_success) * 100
    non_inferior = (success_gap <= non_inferiority_success_points
                    and not correctness_regression and not security_regression)
    if n_pairs < SMOKE_TEST_PAIRS:
        evidence = "insufficient: fewer than 3 comparable pairs"
    elif n_pairs < PROVISIONAL_MINIMUM_PAIRS:
        evidence = "smoke_test_only: 3-19 comparable pairs; promotion requires >=20 plus a preregistered power analysis"
    else:
        evidence = "provisional_minimum_met: >=20 comparable pairs; promotion still requires the preregistered power analysis and non-inferiority margins"
    return {
        "baseline": base,
        "treatment": treat,
        "comparable_successful_pairs": n_pairs,
        "paired_cost_differences": [{"task_id": t, "treatment_minus_baseline": d} for t, d in paired_cost],
        "paired_token_differences": [{"task_id": t, "treatment_minus_baseline": d} for t, d in paired_tokens],
        "paired_cost_bootstrap_ci_clustered_by_task": _bootstrap_ci_clustered(paired_cost),
        "success_rate_difference_points": (treat_success - base_success) * 100,
        "quality_non_inferiority": {
            "non_inferior": non_inferior,
            "success_gap_points": success_gap,
            "margin_points": non_inferiority_success_points,
            "correctness_regression": correctness_regression,
            "security_regression": security_regression,
        },
        "evidence": evidence,
        "promotion": False,
        "promotion_reason": ("No default optimization activation during P1. "
                             "Promotion requires the protocol's preregistered power analysis, "
                             ">=20 comparable successful pairs, and non-inferiority margins."),
    }


def sample_size_guidance(*, observed_std, practical_effect, tasks_per_pair=1, confidence_z=1.96, power_z=0.84):
    """Preregistered-style sample-size guidance (paired differences).

    ``observed_std`` is the standard deviation of paired differences
    (cost or tokens), ``practical_effect`` is the smallest difference
    worth detecting, in the same units. Returns the approximate number
    of pairs required, or unavailable when the inputs are missing or
    the effect is zero. This is guidance for preregistration, not a
    post-hoc justification for a sample already collected.
    """
    if not observed_std or not practical_effect or observed_std <= 0 or practical_effect <= 0:
        return {"pairs_required": None, "reason": "observed_std and practical_effect must both be positive"}
    n = ((confidence_z + power_z) * observed_std / practical_effect) ** 2
    return {"pairs_required": math.ceil(n), "observed_std": observed_std,
            "practical_effect": practical_effect, "tasks_per_pair": tasks_per_pair,
            "note": "Paired design, task-clustered. Recompute from the development workload before preregistering the holdout campaign."}
