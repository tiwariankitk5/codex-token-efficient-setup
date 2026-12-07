"""P1.2 cache-aware instrumentation.

Fingerprints are SHA-256 hashes of observable inputs. They are NOT
the provider's prompt prefix: the provider does not expose the
complete prompt prefix, cache invalidation events, or (for most
hosts) cache-write metrics, and this module never labels a
fingerprint as a prefix, a cache hit, or a causal saving.

Recorded separately, so a change in any one of them can be detected
without attributing it to another:
- user task
- known instruction files (e.g. AGENTS.md, skill files, templates)
- observable tool configuration (paths and hashes of config files
  the host loads; never their secret contents)
- checkpoint content
- repository revision

Per-turn cache observations come only from host-reported JSONL
(``LiveUsage``). Where the host does not expose a field, it is
unavailable — never inferred from a percentage.
"""
import hashlib
from pathlib import Path

PROVIDER_PREFIX = "unavailable"
PROVIDER_PREFIX_REASON = ("The provider does not expose the complete prompt "
    "prefix, cache invalidation events, or cache-write metrics in the "
    "host JSONL observed here. Fingerprints below are hashes of "
    "observable inputs, not the provider prompt prefix.")


def fingerprint_text(text):
    if not isinstance(text, str):
        raise ValueError("fingerprint_text expects str")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fingerprint_file(path):
    """SHA-256 of a file's bytes. Returns {"sha256": ..., "bytes": n}
    or {"sha256": None, "reason": ...} when the file is missing or
    unreadable. Never reads secrets: callers must only pass
    instruction/config files, never credentials."""
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        return {"sha256": None, "reason": "file missing or is a symlink"}
    try:
        data = p.read_bytes()
    except OSError as exc:
        return {"sha256": None, "reason": f"unreadable: {exc}"}
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def fingerprint_inputs(*, task=None, instruction_files=(), tool_config_files=(),
                       checkpoint_content=None, repository_revision=None):
    """Fingerprint the observable inputs of one run, separately.

    ``instruction_files`` and ``tool_config_files`` are paths; each
    file gets its own fingerprint so a change in one file is not
    attributed to another. Missing files are recorded as missing,
    not as empty.
    """
    return {
        "user_task": fingerprint_text(task) if task is not None else None,
        "instruction_files": {str(p): fingerprint_file(p) for p in instruction_files},
        "tool_config_files": {str(p): fingerprint_file(p) for p in tool_config_files},
        "checkpoint_content": (fingerprint_text(checkpoint_content)
                               if checkpoint_content is not None else None),
        "repository_revision": repository_revision,
        # Explicitly not the provider prompt prefix.
        "provider_prompt_prefix": PROVIDER_PREFIX,
        "provider_prompt_prefix_reason": PROVIDER_PREFIX_REASON,
    }


def per_turn_cache(live_usage):
    """Per-turn cache observations from a LiveUsage object.

    Returns a list of per-turn dicts with input, cached, uncached and
    cache-write tokens, each with provenance, plus a summary. A turn
    whose host-reported usage is missing or invalid is reported with
    unavailable values, not interpolated. Cached-input percentages
    are reported as observed ratios only; they are not causal cache
    savings.
    """
    values = live_usage.values
    turns = []
    n = len(values.get("input_tokens", []))
    for i in range(n):
        def get(key):
            v = values.get(key, [None] * n)[i] if i < len(values.get(key, [])) else None
            return v
        inp, cached = get("input_tokens"), get("cached_input_tokens")
        uncached = inp - cached if (isinstance(inp, int) and isinstance(cached, int)
                                    and cached <= inp) else None
        turns.append({
            "turn_index": i,
            "input_tokens": {"value": inp, "provenance": "measured" if inp is not None else "unavailable"},
            "cached_input_tokens": {"value": cached, "provenance": "measured" if cached is not None else "unavailable"},
            "uncached_input_tokens": {"value": uncached, "provenance": "derived" if uncached is not None else "unavailable"},
            "cache_write_input_tokens": {"value": get("cache_write_input_tokens"),
                                         "provenance": "measured" if get("cache_write_input_tokens") is not None else "unavailable"},
            "cache_condition": "observed" if inp is not None else "unavailable",
        })
    complete = [t for t in turns if t["input_tokens"]["value"] is not None
                and t["cached_input_tokens"]["value"] is not None]
    return {
        "turns": turns,
        "turns_with_cache_observation": len(complete),
        "turns_total": n,
        "provider_prompt_prefix": PROVIDER_PREFIX,
        "provider_prompt_prefix_reason": PROVIDER_PREFIX_REASON,
        "cache_invalidation_events": {"value": None, "provenance": "unavailable",
                                      "reason": "provider does not expose cache invalidation events in host JSONL"},
        "note": ("Cached-input percentages are observed ratios only. "
                 "Do not infer causal cache savings from them."),
    }
