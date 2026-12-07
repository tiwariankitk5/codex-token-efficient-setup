"""Evidence-gated recommendations; no automatic policy mutation."""
from .benchmark import compare_runs
CONTROLS=("task","revision","agent","model","agent_version","starting_state","verification_id","tool_versions")
# Protocol §11 non-inferiority margin: success rate must not be more
# than 10 percentage points below the control's.
NON_INFERIORITY_SUCCESS_POINTS = 10.0

def evaluate_pairs(pairs):
    if not isinstance(pairs,list) or len(pairs)>100: raise ValueError("Expected at most 100 matched pairs")
    valid=[];rejected=0
    # P2A verification fix (V-P1-01): count correctness regressions
    # BEFORE compare_runs, from the success fields themselves. A pair
    # whose token data is missing (compare_runs raises) was previously
    # rejected and invisible to the regression check, so a treatment
    # that failed and lacked token data could hide its regressions
    # and be promoted on its successful pairs alone.
    regressions=0
    baseline_successes=0
    optimized_successes=0
    for pair in pairs:
        if not isinstance(pair,dict): rejected+=1;continue
        a,b=pair.get("baseline"),pair.get("optimized")
        if not isinstance(a,dict) or not isinstance(b,dict) or any(not a.get(k) or a.get(k)!=b.get(k) for k in CONTROLS):
            rejected+=1;continue
        if a.get("success") and not b.get("success"):
            regressions+=1
        if a.get("success"):
            baseline_successes+=1
        if b.get("success"):
            optimized_successes+=1
        try: r=compare_runs(a,b)
        except ValueError: rejected+=1;continue
        valid.append(r)
    successes=[r for r in valid if r["comparable_success"] and "total_tokens" in r["deltas"]]
    # Success rates across all pairs that passed the control checks,
    # whether or not compare_runs succeeded (token data missing).
    n_matched = 0
    for pair in pairs:
        if not isinstance(pair,dict): continue
        a,b=pair.get("baseline"),pair.get("optimized")
        if not isinstance(a,dict) or not isinstance(b,dict): continue
        if any(not a.get(k) or a.get(k)!=b.get(k) for k in CONTROLS): continue
        n_matched+=1
    baseline_rate = (baseline_successes / n_matched * 100) if n_matched else None
    optimized_rate = (optimized_successes / n_matched * 100) if n_matched else None
    success_gap = ((baseline_rate - optimized_rate) if baseline_rate is not None and optimized_rate is not None else None)
    non_inferior = (success_gap is not None and success_gap <= NON_INFERIORITY_SUCCESS_POINTS)
    # P1.6: three pairs are a smoke test only. CONDITIONAL (preliminary
    # review) requires at least 20 comparable successful pairs, and
    # even then promotion requires the protocol's preregistered power
    # analysis and non-inferiority margins. No automatic activation.
    if regressions: state="DISABLE";reason="Observed correctness regression; investigate before activation."
    elif not non_inferior: state="DISABLE";reason="Treatment success rate is more than 10 points below the control's (protocol non-inferiority margin)."
    elif len(successes)<3: state="INSUFFICIENT_EVIDENCE";reason="At least three comparable successful pairs required for preliminary review."
    elif len(successes)<20: state="INSUFFICIENT_EVIDENCE";reason="Smoke test only: 3-19 comparable successful pairs. Promotion requires >=20 comparable successful pairs plus a preregistered power analysis."
    else:
        reductions=[r["deltas"]["total_tokens"]["reduction_percent"] for r in successes]
        if all(x is not None and x>0 for x in reductions):
            state="CONDITIONAL";reason="Consistent measured reduction in >=20 supplied pairs; independent validation and preregistered power analysis still needed before any activation."
        else: state="INSUFFICIENT_EVIDENCE";reason="Mixed or incomplete consumption evidence."
    return {"state":state,"reason":reason,"matched_pairs":len(valid),"rejected_pairs":rejected,
            "correctness_regressions":regressions,"comparable_token_pairs":len(successes),
            "baseline_success_rate_percent":baseline_rate,"optimized_success_rate_percent":optimized_rate,
            "success_rate_gap_points":success_gap,"non_inferiority_margin_points":NON_INFERIORITY_SUCCESS_POINTS,
            "automatic_policy_change":False,"causal_claim":False}
