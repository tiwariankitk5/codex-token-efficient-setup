"""P1.7 budget protection: dry-run campaign planner.

A campaign is a manifest (JSON) that is inspected before any live
execution. ``plan_campaign`` never launches a model, never spends
money, and never promises strict enforcement where spending or quota
cannot be observed. It validates the manifest, computes the worst
case the manifest allows, and returns a plan with
``dry_run: True`` and ``execute: False``.

Each manifest must specify:
- maximum model executions
- maximum monetary budget, where measurable (else "unmeasurable")
- maximum execution time (seconds)
- maximum retries
- allowed models
- allowed task IDs
- stop conditions

Where actual spending or quota cannot be observed, the plan states
that limitation explicitly rather than promising enforcement.
"""
import json
from pathlib import Path

REQUIRED_FIELDS = ("campaign_id", "experiment_id", "max_model_executions",
                   "max_execution_time_seconds", "max_retries",
                   "allowed_models", "allowed_task_ids", "stop_conditions")
OPTIONAL_FIELDS = ("max_monetary_budget", "monetary_budget_currency",
                   "pricing_version", "notes")


def validate_manifest(manifest):
    """Validate a campaign manifest. Returns a list of errors (empty = valid)."""
    errors = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]
    for key in REQUIRED_FIELDS:
        if key not in manifest:
            errors.append(f"missing required field: {key}")
    if isinstance(manifest.get("max_model_executions"), int):
        if manifest["max_model_executions"] <= 0:
            errors.append("max_model_executions must be a positive integer")
    elif "max_model_executions" in manifest:
        errors.append("max_model_executions must be an integer")
    if isinstance(manifest.get("max_execution_time_seconds"), (int, float)):
        if manifest["max_execution_time_seconds"] <= 0:
            errors.append("max_execution_time_seconds must be positive")
    elif "max_execution_time_seconds" in manifest:
        errors.append("max_execution_time_seconds must be a number")
    if isinstance(manifest.get("max_retries"), int):
        if manifest["max_retries"] < 0:
            errors.append("max_retries must be >= 0")
    elif "max_retries" in manifest:
        errors.append("max_retries must be an integer")
    if "allowed_models" in manifest:
        if not isinstance(manifest["allowed_models"], list) or not manifest["allowed_models"]:
            errors.append("allowed_models must be a non-empty list")
    if "allowed_task_ids" in manifest:
        if not isinstance(manifest["allowed_task_ids"], list) or not manifest["allowed_task_ids"]:
            errors.append("allowed_task_ids must be a non-empty list")
    if "stop_conditions" in manifest:
        if not isinstance(manifest["stop_conditions"], list) or not manifest["stop_conditions"]:
            errors.append("stop_conditions must be a non-empty list")
    budget = manifest.get("max_monetary_budget")
    if budget is not None and not isinstance(budget, (int, float)):
        errors.append("max_monetary_budget must be a number or null")
    return errors


def plan_campaign(manifest, *, workload_task_ids=None):
    """Dry-run plan for a campaign manifest. Never launches a model."""
    errors = validate_manifest(manifest)
    if workload_task_ids is not None:
        unknown = [t for t in manifest.get("allowed_task_ids", []) if t not in workload_task_ids]
        if unknown:
            errors.append(f"allowed_task_ids not in workload: {unknown}")
    budget = manifest.get("max_monetary_budget")
    if budget is None:
        budget_status = ("unmeasurable: no monetary budget specified; "
                         "spending cannot be strictly enforced by this planner. "
                         "The campaign must be monitored by the operator and "
                         "stopped at the first stop condition.")
    else:
        budget_status = (f"budgeted: max {budget} "
                         f"{manifest.get('monetary_budget_currency', 'currency unspecified')}"
                         f"{' (pricing ' + manifest['pricing_version'] + ')' if manifest.get('pricing_version') else ' (pricing version unspecified — estimate only)'}; "
                         "enforcement depends on observable billing; if billing is not observable, "
                         "the operator must stop the campaign at the budget.")
    plan = {
        "campaign_id": manifest.get("campaign_id"),
        "experiment_id": manifest.get("experiment_id"),
        "dry_run": True,
        "execute": False,
        "valid": not errors,
        "errors": errors,
        "limits": {
            "max_model_executions": manifest.get("max_model_executions"),
            "max_monetary_budget": budget,
            "monetary_budget_status": budget_status,
            "max_execution_time_seconds": manifest.get("max_execution_time_seconds"),
            "max_retries": manifest.get("max_retries"),
            "allowed_models": manifest.get("allowed_models"),
            "allowed_task_ids": manifest.get("allowed_task_ids"),
            "stop_conditions": manifest.get("stop_conditions"),
        },
        "worst_case_model_executions": manifest.get("max_model_executions"),
        "worst_case_note": ("Worst case is the manifest maximum. Actual "
                            "executions must be <= this; the campaign stops "
                            "at the first stop condition reached."),
        "spending_observability": ("Actual spending or quota cannot be observed "
            "by this planner. No strict enforcement is promised; the operator "
            "must inspect the manifest, monitor the campaign, and stop it "
            "at the first stop condition."),
        "requires_inspection_before_execution": True,
        "next_step": ("Inspect this plan and the manifest. Do not execute "
                      "until explicitly authorized; execution is a separate, "
                      "explicitly authorized step, not part of this planner."),
    }
    return plan


def load_manifest(path):
    """Load and validate a campaign manifest file (<=1 MiB, regular file)."""
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("Select a regular JSON manifest file")
    raw = p.read_bytes()
    if len(raw) > 1024 * 1024:
        raise ValueError("Manifest exceeds 1 MiB")
    manifest = json.loads(raw.decode("utf-8-sig"))
    return plan_campaign(manifest)
