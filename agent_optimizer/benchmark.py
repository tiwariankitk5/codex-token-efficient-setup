"""Compare matched synthetic or locally observed benchmark runs."""
def compare_runs(baseline, optimized):
    keys=("task","revision","agent","model","agent_version")
    if any(not baseline.get(k) or baseline.get(k)!=optimized.get(k) for k in keys):
        raise ValueError("Runs must have matching task, revision, model and agent")
    if type(baseline.get("success")) is not bool or type(optimized.get("success")) is not bool:
        raise ValueError("Verified outcome required for both runs")
    result={"baseline_success":baseline["success"],"optimized_success":optimized["success"],"deltas":{},"causal_claim":False}
    for key in ("input_tokens","uncached_input_tokens","output_tokens","total_tokens","elapsed_seconds"):
        a,b=baseline.get(key),optimized.get(key)
        if type(a) in (int,float) and type(b) in (int,float) and 0<=a<float("inf") and 0<=b<float("inf"):
            result["deltas"][key]={"absolute":b-a,"reduction_percent":round((a-b)*100/a,2) if a else None}
    result["comparable_success"]=baseline["success"] and optimized["success"]
    return result