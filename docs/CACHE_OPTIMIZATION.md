# Cache-aware optimization

Use `python -m agent_optimizer cache --input 50487 --cached 40064` to evaluate explicit observed counts, or `cache --report PATH` to read a bounded normalized telemetry JSON report. The live JSONL report also includes a cache summary. Invalid cache counts and incomplete observations do not produce a cache fraction.

The earlier live run reported 50487 input and 40064 cached input tokens; this yields 79.36% cached input and 10423 uncached input tokens. The cached fraction is not a request hit rate, subscription saving, billing saving, or causal token reduction. Cache-write counts and invalidation events remain unknown unless explicitly exposed. Do not compare unlike provider accounting conventions.

Prefer stable relevant instruction prefixes, targeted context retrieval and continuity for related work. Do not preserve irrelevant context merely to increase cache fraction. Actual provider cache control, automatic compaction, and controlled savings validation remain unimplemented.