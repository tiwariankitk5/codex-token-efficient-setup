"""Allowlisted, per-turn Codex exec JSONL metrics. No transcript retention."""
import json
from .cache import cache_summary
from .redundancy import RedundancyTracker

FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "cache_write_input_tokens")

class LiveUsage:
    def __init__(self):
        self.completed = 0
        self.failed = 0
        self.malformed = 0
        self.values = {key: [] for key in FIELDS}
        self.active = False
        self.ambiguous = False
        self.redundancy = RedundancyTracker()
        self.command_ids = set()
        # P2A verification fix (V-P1-03): exact duplicate JSONL lines
        # are counted, not silently summed. Two identical turns are
        # indistinguishable from two real turns with identical usage,
        # so duplicates are flagged, not dropped — the record carries
        # the count and the runner must report it.
        self._seen_lines = set()
        self.duplicate_lines = 0

    def feed(self, line):
        if isinstance(line, str):
            if line in self._seen_lines:
                self.duplicate_lines += 1
            elif len(self._seen_lines) < 100000:
                self._seen_lines.add(line)
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            self.malformed += 1
            return
        if not isinstance(event, dict):
            self.malformed += 1
            return
        kind = event.get("type")
        if kind == "item.completed":
            item = event.get("item")
            if isinstance(item,dict) and item.get("type") == "command_execution":
                ident=item.get("id")
                if isinstance(ident,str) and ident not in self.command_ids and len(self.command_ids)<4096:
                    self.command_ids.add(ident)
                    self.redundancy.feed({"kind":"command","operation":item.get("command"),"exit_code":item.get("exit_code")})
        if kind == "turn.started":
            if self.active:
                self.ambiguous = True
            self.active = True
        elif kind in ("turn.completed", "turn.failed"):
            if not self.active:
                self.ambiguous = True
                return
            self.active = False
            if kind == "turn.failed":
                self.failed += 1
                return
            self.completed += 1
            usage = event.get("usage")
            if not isinstance(usage, dict):
                usage = {}
            for key in FIELDS:
                value = usage.get(key)
                self.values[key].append(value if type(value) is int and value >= 0 else None)

    def report(self):
        valid = self.completed > 0 and not self.ambiguous and not self.active and not self.failed and not self.malformed
        totals = {k: sum(v) if valid and all(x is not None for x in v) else None for k,v in self.values.items()}
        inp, cached = totals["input_tokens"], totals["cached_input_tokens"]
        cache_valid = valid and all(a is not None and b is not None and b <= a for a,b in zip(self.values["input_tokens"], self.values["cached_input_tokens"]))
        totals["uncached_input_tokens"] = inp - cached if cache_valid else None
        return {"completed_turns":self.completed,"failed_turns":self.failed,"malformed_events":self.malformed,
                "duplicate_lines":self.duplicate_lines,
                "duplicate_lines_note":("Exact duplicate JSONL lines were observed; totals may double-count a turn that was read twice. "
                                        "Duplicate lines are flagged here, not dropped, because two real turns can have identical usage."),
                "complete_observation":valid,
                # P0.4: passive, single-execution observation only.
                "task_attribution":"single_execution_only",
                "reasoning_accounting":"reasoning_output_tokens are reported separately and are never added to total_tokens.",
                "metrics":{k:{"value":v,"provenance":("derived" if k == "uncached_input_tokens" else "observed") if v is not None else "unavailable"} for k,v in totals.items()},
                "context_occupancy":None,"quota_used_percent":None,"applied_effort":None,
                "cache":cache_summary(inp,cached,totals["cache_write_input_tokens"],source="live_jsonl") if cache_valid else cache_summary(source="invalid_or_incomplete_cache_observation"),"redundancy":self.redundancy.report()}