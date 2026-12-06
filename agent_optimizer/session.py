"""Deterministic session continuity guidance; never changes a host thread."""
from .context import context_policy
from .checkpoint import inspect_checkpoint
from .cache import cache_summary

def session_plan(project=".", *, relationship="unknown", occupancy=None,
                 compaction_supported=False, input_tokens=None, cached_input_tokens=None):
    if relationship not in ("related","unrelated","unknown"):
        raise ValueError("Unknown task relationship")
    context=context_policy(occupancy)
    checkpoint=inspect_checkpoint(project)
    cache=cache_summary(input_tokens,cached_input_tokens)
    steps=[]
    if relationship=="unrelated":
        action="start_fresh_for_unrelated_task"
        steps.append("Do not import unrelated history; load applicable project instructions.")
    elif relationship=="unknown":
        action="establish_task_relationship"
        steps.append("Verify whether the task actually depends on prior decisions.")
    elif occupancy is None:
        action="continue_if_relevant_inspect_occupancy"
        steps.append("Do not substitute historical token totals for current occupancy.")
    elif occupancy>=85:
        action="evaluate_compaction_or_transition"
        steps.append("Preserve verified decisions and essential evidence before changing sessions.")
    elif occupancy>=70:
        action="evaluate_compaction"
        steps.append("Prefer a bounded compaction only if context pressure warrants it.")
    else:
        action="continue_related_session"
        steps.append("Reuse relevant verified context and stable instruction prefixes.")
        if occupancy>=50:
            steps.append("Limit optional file reads and tool output.")
    if action in ("evaluate_compaction","evaluate_compaction_or_transition"):
        if not compaction_supported:
            steps.append("Native compaction support is unconfirmed; consider a reviewed handoff instead.")
        else:
            steps.append("Native compaction is user-confirmed; inspect its result before resuming.")
    if relationship!="unrelated":
        steps.insert(0,"Read applicable project instructions; verify relevant repository state before using prior context.")
        if checkpoint.get("freshness")!="revision_matches_clean_tree":
            steps.append("Review checkpoint against current Git state; do not assume saved facts are current.")
        else:
            steps.append("Revision matches a clean tree; independently verify task-relevant facts.")
    if checkpoint.get("status")=="prune":
        steps.append("Prune obsolete history; retain verified decisions, blockers and next action.")
    if cache.get("cached_input_percent") is not None:
        steps.append("Cache fraction is historical evidence only; do not preserve irrelevant context for cache hits.")
    return {"action":action,"relationship":relationship,"context":context,"checkpoint":checkpoint,
            "cache":cache,"compaction_support_user_confirmed":bool(compaction_supported),
            "automatic_action":False,"steps":steps,
            "note":"No session changed, no extra model calls, no quota reset. Confirm host capabilities before runtime actions."}