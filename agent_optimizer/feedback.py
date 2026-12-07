"""Evidence-gated recommendations; no automatic policy mutation."""
from .benchmark import compare_runs
CONTROLS=("task","revision","agent","model","agent_version","starting_state","verification_id","tool_versions")
def evaluate_pairs(pairs):
    if not isinstance(pairs,list) or len(pairs)>100: raise ValueError("Expected at most 100 matched pairs")
    valid=[];rejected=0
    for pair in pairs:
        if not isinstance(pair,dict): rejected+=1;continue
        a,b=pair.get("baseline"),pair.get("optimized")
        if not isinstance(a,dict) or not isinstance(b,dict) or any(not a.get(k) or a.get(k)!=b.get(k) for k in CONTROLS):
            rejected+=1;continue
        try: r=compare_runs(a,b)
        except ValueError: rejected+=1;continue
        valid.append(r)
    regressions=sum(r["baseline_success"] and not r["optimized_success"] for r in valid)
    successes=[r for r in valid if r["comparable_success"] and "total_tokens" in r["deltas"]]
    # P1.6: three pairs are a smoke test only. CONDITIONAL (preliminary
    # review) requires at least 20 comparable successful pairs, and
    # even then promotion requires the protocol's preregistered power
    # analysis and non-inferiority margins. No automatic activation.
    if regressions: state="DISABLE";reason="Observed correctness regression; investigate before activation."
    elif len(successes)<3: state="INSUFFICIENT_EVIDENCE";reason="At least three comparable successful pairs required for preliminary review."
    elif len(successes)<20: state="INSUFFICIENT_EVIDENCE";reason="Smoke test only: 3-19 comparable successful pairs. Promotion requires >=20 comparable successful pairs plus a preregistered power analysis."
    else:
        reductions=[r["deltas"]["total_tokens"]["reduction_percent"] for r in successes]
        if all(x is not None and x>0 for x in reductions):
            state="CONDITIONAL";reason="Consistent measured reduction in >=20 supplied pairs; independent validation and preregistered power analysis still needed before any activation."
        else: state="INSUFFICIENT_EVIDENCE";reason="Mixed or incomplete consumption evidence."
    return {"state":state,"reason":reason,"matched_pairs":len(valid),"rejected_pairs":rejected,"correctness_regressions":regressions,"comparable_token_pairs":len(successes),"automatic_policy_change":False,"causal_claim":False}