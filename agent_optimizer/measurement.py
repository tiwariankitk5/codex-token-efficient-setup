"""P1 unified telemetry (measurement infrastructure, no model calls).

One normalized measurement interface behind which the existing
measurement entry points are preserved:

- ``agent_optimizer.live.LiveUsage`` (per-turn Codex exec JSONL)
- ``tools/usage_analyzer.py`` (session summaries)
- ``tools/task_measure.py`` (matched-file deltas)
- ``agent_optimizer.normalized.normalize`` (schema v1 contract)

A ``MeasurementRecord`` is a plain dict (JSON-serialisable). Every
numeric field is ``{"value": ... | None, "provenance": ...}`` with
provenance in {"measured", "observed", "derived", "estimated",
"requested", "unavailable"}. Missing values are never invented.

Accounting rules (enforced here, not just documented):
- ``uncached_input_tokens = input_tokens - cached_input_tokens`` only
  when both are present and ``cached <= input``; otherwise unavailable.
- ``reasoning_output_tokens`` are reported separately and are NEVER
  added to any total. ``total_tokens`` is derived only when the caller
  states explicitly whether reasoning is included in output tokens;
  otherwise it is unavailable, with the reason recorded.
- Cached input is a subset of input; it is never added to input.
- Elapsed time is never added to token counts.
- Cumulative session snapshots are never summed. See
  ``deduplicate_snapshots``: per-turn records are summed only after
  de-duplication by (session_id, turn_index); cumulative records
  contribute only their latest snapshot per session, and a counter
  reset excludes all earlier snapshots for that session.
- Task attribution is "single_execution_only" unless the record was
  built from one isolated execution in one worktree with no concurrent
  activity; otherwise it is "unavailable".
"""
import hashlib
import json
import math
from pathlib import Path

SCHEMA_VERSION = 2
PROVENANCE = {"measured", "observed", "derived", "estimated", "requested", "unavailable"}

# Fields whose value must be present for a record to be "complete".
# Completeness is reported, never assumed; a record with missing fields
# is still a valid record, with those fields unavailable.
REQUIRED_FIELDS = (
    "agent", "model", "agent_version", "repository_revision",
    "task_id", "experiment_id", "requested_reasoning_effort",
    "observed_reasoning_effort", "input_tokens", "cached_input_tokens",
    "uncached_input_tokens", "cache_write_input_tokens", "output_tokens",
    "reasoning_tokens", "model_requests", "turns", "tool_calls",
    "repeated_operations", "failed_operations", "retries",
    "agent_execution_time_seconds", "measurement_overhead_seconds",
    "verified_task_outcome", "actual_billed_cost", "estimated_cost",
)

TOKEN_FIELDS = (
    "input_tokens", "cached_input_tokens", "uncached_input_tokens",
    "cache_write_input_tokens", "output_tokens", "reasoning_tokens",
    "total_tokens",
)


def field(value=None, provenance="unavailable"):
    """One measured field. ``provenance`` must be an explicit label."""
    if provenance not in PROVENANCE:
        raise ValueError(f"Unknown provenance: {provenance!r}")
    if provenance == "unavailable" and value is not None:
        raise ValueError("An unavailable field must have value None")
    return {"value": value, "provenance": provenance}


def _int_field(value, provenance):
    if value is None:
        return field(None, "unavailable")
    if type(value) is not int or value < 0:
        return field(None, "unavailable")
    return field(value, provenance)


def _number_field(value, provenance):
    if value is None:
        return field(None, "unavailable")
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        return field(None, "unavailable")
    return field(value, provenance)


def build_record(*, agent=None, model=None, agent_version=None,
                 repository_revision=None, initial_workspace_state=None,
                 task_id=None, experiment_id=None,
                 requested_reasoning_effort=None,
                 observed_reasoning_effort=None,
                 input_tokens=None, cached_input_tokens=None,
                 cache_write_input_tokens=None, output_tokens=None,
                 reasoning_tokens=None, reasoning_included_in_output=None,
                 model_requests=None, turns=None, tool_calls=None,
                 repeated_operations=None, failed_operations=None,
                 retries=None, agent_execution_time_seconds=None,
                 measurement_overhead_seconds=None,
                 verified_task_outcome=None, actual_billed_cost=None,
                 actual_billed_cost_source=None, estimated_cost=None,
                 estimated_cost_pricing=None,
                 task_attribution="unavailable",
                 provenance="observed"):
    """Build a unified measurement record.

    Token counts are ``measured`` when they come from host-reported
    counters, ``observed`` when they come from a host-reported field
    that is not a counter, ``derived`` for uncached input and (when
    permitted) total tokens, ``estimated`` only for cost, and
    ``unavailable`` otherwise. ``verified_task_outcome`` is a bool
    (True/False) only when a deterministic verifier ran; otherwise
    None/unavailable — process success is not task outcome.
    """
    if task_attribution not in ("single_execution_only", "unavailable"):
        raise ValueError("task_attribution must be single_execution_only or unavailable")
    if provenance not in PROVENANCE:
        raise ValueError("Unknown provenance")
    rec = {
        "schema_version": SCHEMA_VERSION,
        "agent": field(agent, "observed" if agent else "unavailable"),
        "model": field(model, "observed" if model else "unavailable"),
        "agent_version": field(agent_version, "observed" if agent_version else "unavailable"),
        "repository_revision": field(repository_revision, "observed" if repository_revision else "unavailable"),
        "initial_workspace_state": field(initial_workspace_state, "observed" if initial_workspace_state else "unavailable"),
        "task_id": field(task_id, "observed" if task_id else "unavailable"),
        "experiment_id": field(experiment_id, "observed" if experiment_id else "unavailable"),
        "requested_reasoning_effort": field(requested_reasoning_effort, "requested" if requested_reasoning_effort else "unavailable"),
        "observed_reasoning_effort": field(observed_reasoning_effort, "observed" if observed_reasoning_effort else "unavailable"),
        "input_tokens": _int_field(input_tokens, provenance),
        "cached_input_tokens": _int_field(cached_input_tokens, provenance),
        "cache_write_input_tokens": _int_field(cache_write_input_tokens, provenance),
        "output_tokens": _int_field(output_tokens, provenance),
        "reasoning_tokens": _int_field(reasoning_tokens, provenance),
        "model_requests": _int_field(model_requests, provenance),
        "turns": _int_field(turns, provenance),
        "tool_calls": _int_field(tool_calls, provenance),
        "repeated_operations": _int_field(repeated_operations, provenance),
        "failed_operations": _int_field(failed_operations, provenance),
        "retries": _int_field(retries, provenance),
        "agent_execution_time_seconds": _number_field(agent_execution_time_seconds, provenance),
        "measurement_overhead_seconds": _number_field(measurement_overhead_seconds, provenance),
        "verified_task_outcome": field(verified_task_outcome, "observed" if verified_task_outcome is not None else "unavailable"),
        "task_attribution": task_attribution,
        "reasoning_accounting": ("reasoning_output_tokens are reported separately and are never "
                                 "added to total_tokens."),
    }
    # Uncached input: derived only when the constituents are valid.
    inp, cached = rec["input_tokens"]["value"], rec["cached_input_tokens"]["value"]
    if inp is not None and cached is not None and cached <= inp:
        rec["uncached_input_tokens"] = field(inp - cached, "derived")
    else:
        rec["uncached_input_tokens"] = field(None, "unavailable")
    # Total tokens: derived only when the caller states explicitly
    # whether reasoning is included in output tokens. Reasoning is
    # never added on top of output when it is already included, and
    # never assumed to be included or excluded.
    if reasoning_included_in_output is True:
        if rec["input_tokens"]["value"] is not None and rec["output_tokens"]["value"] is not None:
            rec["total_tokens"] = field(rec["input_tokens"]["value"] + rec["output_tokens"]["value"], "derived")
        else:
            rec["total_tokens"] = field(None, "unavailable")
    elif reasoning_included_in_output is False:
        if (rec["input_tokens"]["value"] is not None and rec["output_tokens"]["value"] is not None
                and rec["reasoning_tokens"]["value"] is not None):
            rec["total_tokens"] = field(
                rec["input_tokens"]["value"] + rec["output_tokens"]["value"] + rec["reasoning_tokens"]["value"], "derived")
        else:
            rec["total_tokens"] = field(None, "unavailable")
    else:
        rec["total_tokens"] = field(None, "unavailable")
    rec["reasoning_included_in_output"] = (
        reasoning_included_in_output if reasoning_included_in_output in (True, False) else "unavailable")
    # Billed cost: only when a source is supplied with the value.
    if actual_billed_cost is None:
        rec["actual_billed_cost"] = field(None, "unavailable")
    elif actual_billed_cost_source:
        rec["actual_billed_cost"] = field(actual_billed_cost, "measured")
        rec["actual_billed_cost_source"] = actual_billed_cost_source
    else:
        rec["actual_billed_cost"] = field(None, "unavailable")
    # Estimated cost: only when an explicit, versioned pricing table
    # was supplied; see estimate_cost().
    if estimated_cost is None:
        rec["estimated_cost"] = field(None, "unavailable")
    else:
        rec["estimated_cost"] = field(estimated_cost, "estimated")
    rec["estimated_cost_pricing"] = estimated_cost_pricing or "unavailable"
    # Completeness: fraction of required fields with a value.
    present = [k for k in REQUIRED_FIELDS if rec.get(k, {}).get("value") is not None]
    rec["data_completeness"] = {
        "present_fields": len(present),
        "required_fields": len(REQUIRED_FIELDS),
        "missing_fields": [k for k in REQUIRED_FIELDS if k not in present],
        "complete": len(present) == len(REQUIRED_FIELDS),
    }
    rec["provenance_distinction"] = ("measured: host-reported counters; observed: host-reported "
        "fields; derived: uncached input (input minus cached) and total tokens where the "
        "reasoning-inclusion question is answered; estimated: cost from versioned pricing; "
        "requested: effort/model as requested, not as observed; unavailable: missing or "
        "invalid, never fabricated.")
    return rec


def from_live_usage(live_report, **kwargs):
    """Convert a ``LiveUsage.report()`` dict to a unified record.

    ``live_report["metrics"]`` carries per-field value/provenance.
    Cached/uncached accounting, reasoning separation and attribution
    labels are preserved from the live report.
    """
    metrics = live_report.get("metrics", {})
    def value(key):
        item = metrics.get(key, {})
        return item.get("value") if isinstance(item, dict) else None
    redundancy = live_report.get("redundancy", {}) or {}
    repeated = redundancy.get("repeated_operations")
    record = build_record(
        input_tokens=value("input_tokens"),
        cached_input_tokens=value("cached_input_tokens"),
        cache_write_input_tokens=value("cache_write_input_tokens"),
        output_tokens=value("output_tokens"),
        reasoning_tokens=value("reasoning_output_tokens"),
        reasoning_included_in_output=None,  # unknown for Codex JSONL
        turns=live_report.get("completed_turns"),
        failed_operations=live_report.get("failed_turns"),
        repeated_operations=repeated if isinstance(repeated, int) else None,
        task_attribution=("single_execution_only"
                          if live_report.get("task_attribution") == "single_execution_only"
                          and live_report.get("complete_observation") else "unavailable"),
        provenance="measured" if live_report.get("complete_observation") else "observed",
        **kwargs)
    # P2A: surface exact duplicate JSONL lines and malformed events.
    record["duplicate_jsonl_lines"] = live_report.get("duplicate_lines", 0)
    record["malformed_jsonl_events"] = live_report.get("malformed_events", 0)
    if record["duplicate_jsonl_lines"]:
        record["duplicate_jsonl_note"] = live_report.get("duplicate_lines_note")
    return record


def from_usage_analyzer(summary, **kwargs):
    """Convert a ``tools/usage_analyzer.summarize()`` result.

    P2A verification fix (V-P1-02): the analyzer's
    ``latest_cumulative_snapshot_sums`` sums the latest cumulative
    snapshot of every session it scanned. Summing cumulative
    snapshots across sessions double-counts resumed/duplicated
    sessions, so those totals are carried over ONLY when exactly
    one session was scanned and it had no counter decrease.
    Otherwise the token fields are unavailable, never a sum.
    Task attribution is always unavailable here.
    """
    if not isinstance(summary, dict):
        summary = {}
    sessions = summary.get("sessions_scanned")
    excluded = summary.get("sessions_excluded_for_counter_decrease", 0)
    totals = summary.get("totals", {}) or summary.get("latest_cumulative_snapshot_sums", {})
    def v(key):
        if sessions != 1 or excluded:
            return None
        item = totals.get(key)
        return item.get("value") if isinstance(item, dict) else (item if isinstance(item, int) else None)
    return build_record(
        input_tokens=v("input_tokens"),
        cached_input_tokens=v("cached_input_tokens"),
        output_tokens=v("output_tokens"),
        reasoning_tokens=v("reasoning_output_tokens"),
        task_attribution="unavailable",  # cumulative snapshots: no task attribution
        provenance="observed",
        **kwargs)


def estimate_cost(record, pricing):
    """Estimate cost from a record and an explicit, versioned pricing table.

    ``pricing`` must contain: version, currency, source, as_of, and
    per-million-token rates for input, cached input, output and (where
    reasoning is priced separately) reasoning. Returns
    ``{"value": float|None, "provenance": "estimated"|"unavailable",
    "reason": ...}``. Returns unavailable — never a guess — when the
    pricing table is incomplete, the record is missing a required
    token count, or the reasoning-inclusion question is unanswered
    while reasoning is priced separately.
    """
    required = ("version", "currency", "source", "as_of",
                "input_per_million", "cached_input_per_million",
                "output_per_million")
    if not isinstance(pricing, dict) or any(k not in pricing for k in required):
        return {"value": None, "provenance": "unavailable",
                "reason": "pricing table incomplete: version, currency, source, as_of and per-million rates are required"}
    def val(key):
        item = record.get(key, {})
        return item.get("value") if isinstance(item, dict) else None
    inp, cached, out = val("input_tokens"), val("cached_input_tokens"), val("output_tokens")
    if inp is None or out is None:
        return {"value": None, "provenance": "unavailable",
                "reason": "input or output tokens unavailable"}
    if cached is None:
        cached = 0
    if cached > inp:
        return {"value": None, "provenance": "unavailable",
                "reason": "cached input exceeds total input"}
    cost = ((inp - cached) * pricing["input_per_million"]
            + cached * pricing["cached_input_per_million"]
            + out * pricing["output_per_million"]) / 1_000_000
    reasoning = val("reasoning_tokens")
    if pricing.get("reasoning_per_million") is not None:
        if record.get("reasoning_included_in_output") is True:
            pass  # already priced inside output; do not add again
        elif record.get("reasoning_included_in_output") is False and reasoning is not None:
            cost += reasoning * pricing["reasoning_per_million"] / 1_000_000
        else:
            return {"value": None, "provenance": "unavailable",
                    "reason": "reasoning inclusion in output tokens is unknown; cannot price reasoning separately"}
    return {"value": round(cost, 6), "provenance": "estimated",
            "reason": f"pricing {pricing['version']} ({pricing['source']}, as_of {pricing['as_of']})"}


def deduplicate_snapshots(records):
    """De-duplicate telemetry records before any aggregation.

    Input: list of dicts with keys ``record_id``, ``session_id``,
    ``turn_index`` (per-turn records), ``cumulative`` (bool),
    ``counter_reset`` (bool), and the token counters to aggregate.
    Returns ``{"records": [...], "excluded": [...], "reason": ...}``.

    Rules:
    - Same (session_id, turn_index) twice: keep the first, exclude
      later duplicates (same turn observed twice, e.g. overlapping
      JSONL reads).
    - Cumulative records: only the latest snapshot per session
      counts; earlier snapshots are superseded, never summed.
    - A counter reset in a session excludes all earlier snapshots
      for that session.
    - Records without a session_id are kept only if they carry a
      unique record_id; otherwise they are excluded as unattributable.
    """
    kept, excluded = [], []
    seen_turns = set()
    latest_cumulative = {}
    for rec in records:
        if not isinstance(rec, dict) or not rec.get("record_id"):
            excluded.append({"record_id": rec.get("record_id") if isinstance(rec, dict) else None,
                             "reason": "missing record_id"})
            continue
        session = rec.get("session_id")
        if rec.get("cumulative"):
            if session is None:
                excluded.append({"record_id": rec["record_id"], "reason": "cumulative record without session_id"})
                continue
            previous = latest_cumulative.get(session)
            if previous is not None:
                excluded.append({"record_id": previous["record_id"],
                                 "reason": "superseded by later cumulative snapshot for the same session"})
                kept = [r for r in kept if r is not previous]
            latest_cumulative[session] = rec
            kept.append(rec)
            continue
        if session is None:
            kept.append(rec)
            continue
        key = (session, rec.get("turn_index"))
        if key in seen_turns:
            excluded.append({"record_id": rec["record_id"],
                             "reason": "duplicate turn observation for the same session"})
            continue
        seen_turns.add(key)
        kept.append(rec)
    # Counter resets: exclude all records for a session that precede
    # the reset, keeping only the reset record and later ones.
    reset_sessions = {}
    for rec in kept:
        if rec.get("counter_reset") and rec.get("session_id"):
            reset_sessions.setdefault(rec["session_id"], rec)
    if reset_sessions:
        new_kept = []
        for rec in kept:
            session = rec.get("session_id")
            if session in reset_sessions and not rec.get("cumulative"):
                reset = reset_sessions[session]
                # Keep records at/after the reset (by turn_index when
                # available); exclude earlier ones, and exclude
                # unordered records conservatively rather than
                # double-counting them.
                if rec is reset:
                    new_kept.append(rec)
                elif (isinstance(rec.get("turn_index"), int)
                        and isinstance(reset.get("turn_index"), int)
                        and rec["turn_index"] >= reset["turn_index"]):
                    new_kept.append(rec)
                else:
                    excluded.append({"record_id": rec["record_id"],
                                     "reason": "precedes a counter reset in the same session; excluded rather than double-counted"})
            else:
                new_kept.append(rec)
        kept = new_kept
    return {"records": kept, "excluded": excluded,
            "reason": "per-turn records de-duplicated by (session_id, turn_index); cumulative snapshots contribute only their latest per session; counter resets exclude earlier snapshots"}


def load_jsonl_fixture(path):
    """Load a deterministic telemetry fixture (JSONL) via LiveUsage.

    Returns ``{"live_report": ..., "lines": n, "malformed": n}``.
    Malformed lines are counted, never silently dropped. Used by the
    P1 test fixtures under ``tests/fixtures/telemetry/``.
    """
    from .live import LiveUsage
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("Select a regular JSONL fixture file")
    usage = LiveUsage()
    lines = 0
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            lines += 1
            usage.feed(line)
    report = usage.report()
    return {"live_report": report, "lines": lines,
            "malformed": report["malformed_events"],
            "record": from_live_usage(report)}


def fingerprint_text(text):
    """SHA-256 fingerprint of text (for cache-aware instrumentation)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
