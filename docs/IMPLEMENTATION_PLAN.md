# Prioritized plan
Phase 1 is documentation only. All implementation below is proposed; no benchmark result exists.

| Priority | Work | Acceptance gate |
|---|---|---|
| P0 | Resolve CLI availability and telemetry schema | Version, executable provenance, help, one authorized bounded JSONL smoke; actual usage fields and aggregation verified; missing metrics explicit. |
| P0 | Build isolated native and treatment profile launcher | Effective config evidence proves no cross-arm contamination; identical sandbox/approval rules; no global writes. |
| P0 | Define fixture manifest and independent verifiers | Fixed commits, prompts, timeouts, hidden acceptance checks; verifier cannot be altered by agent. |
| P0 | Implement process capture and parser | Separate JSONL/stderr/exit/timing; tests for malformed, missing, failed, cumulative and duplicate usage; redact exported artifacts. |
| P0 | RTK safety and exposure probes | Explicit and hook arms distinct; raw exit and stderr parity, no unsafe rewrites, actual exposure logged; fail closed. |
| P1 | Native repeatability pilot | 5–10 varied tasks x 3 repetitions; randomized paired schedule recorded; budget approved; variance and missingness reported. |
| P1 | Run individual ablations | Caveman, Ponytail, RTK explicit/hook, Serena, rg guidance if distinct; checkpoint multi-session separately; independent correctness for every run. |
| P1 | Analyze paired results | Task-cluster intervals, pass/failure rates, actual usage breakdown, cache, latency and retries; publish negative results. |
| P2 | Combined profile and replication | Only justified components; test interaction and Windows portability, then other supported OSes as resources allow. |
| P2 | Update guide and publish reproducible report | Pin sources and versions; explain scope, limitations and rollback; no unsupported marketing. |

## Proposed decision policy (final thresholds to preregister before runs)
Correctness and security are hard gates. A suggested practical threshold is at least 5% median reduction in actual tokens with confidence interval supporting benefit and no material correctness or reliability regression. Define acceptable quality noninferiority margin before testing; pilot is not a powered equivalence study. Otherwise label inconclusive/optional or remove recommendation, not user installations. Analyze latency/cost tradeoffs separately. Budget and sample size need explicit approval before paid workloads. Do not tune thresholds after seeing results.

## Deliverables and completion
Phase 1: AUDIT.md, BASELINE.md, RESEARCH_FINDINGS.md, V2_ARCHITECTURE.md, this plan. Preserve existing README and both templates unchanged. Open review branch rather than modify main. Next phase starts with telemetry and isolation gates, not running full stack experiments. No global config changes, new services, or production workloads. Remaining blockers: CLI not on PATH, no actual usage event, no verified live skill/hook/MCP execution, external implementation review and fresh-install portability pending.
