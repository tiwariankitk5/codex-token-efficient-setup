# Coordination with ChatGPT's Skill Pilot (PR #1)

**Date:** 2026-12-07
**PR:** [PR #1 — "Skill pilot: correctness-aware measurement and validation protocol"](https://github.com/tiwariankitk5/codex-token-efficient-setup/pull/1) (draft, head `chatgpt/skill-validation` at `4282df0`, base `main`)
**Status:** Reviewed by Muse. No duplication. No merge, no modification of that branch.

## What ChatGPT's branch adds

Three files, 161 insertions, no changes to existing code:

- `agent_optimizer/skill_pilot.py` — `summarize(pairs)`: paired native-vs-installed-skill aggregation. Enforces matched controls (task, revision, agent, agent version, model, requested effort, verification id, starting state, permission profile, cache condition, prompt digest), requires explicit boolean success per arm, keeps failed attempts in resource totals, leaves missing metrics unknown (never zero), reports the median token delta over successful pairs only, and always reports `causal_claim: False` and `release_gate: "review_required"`.
- `docs/SKILL_PILOT.md` — the pilot protocol: ten real tasks from pinned repositories, disposable worktrees, fresh sessions, AB/BA alternation, actual skill installation via the documented host mechanism (never simulated by appending instructions), and acceptance gates.
- `tests/test_skill_pilot.py` — tests for the summarizer.

## Comparison with Muse's measurement implementation

| Area | Muse (`agent_optimizer/measurement.py`, `statistics.py`, `feedback.py`, `runner.py`) | ChatGPT (`agent_optimizer/skill_pilot.py`) |
|---|---|---|
| Paired comparison | `statistics.compare_arms` (paired per-task differences, task-clustered bootstrap CI, deterministic seed) | `skill_pilot.summarize` (median token delta over successful pairs) |
| Failed attempts | All attempts retained; cost per successful task is totals over all attempts ÷ successes, undefined at zero successes | Same rule: `total_all_attempts` over all attempts, `per_success` undefined at zero successes |
| Correctness | `feedback.evaluate_pairs`: success-rate gap vs a 10-point non-inferiority margin; regressions counted from every pair, not only pairs with token data (V-P1-01 fix) | `correctness_regressions` / `correctness_improvements` counts from the success booleans |
| Unknown data | Every numeric field carries provenance (`measured`/`observed`/`estimated`/`requested`/`unavailable`); missing values are never invented | Missing metrics are `None`, never zero; incomplete observations yield undefined per-success metrics |
| Controls | Schema-v2 records carry task, repository revision, agent, agent version, model, requested effort, starting workspace state, verification outcome | Requires the same controls plus `permission_profile`, `cache_condition`, and `prompt_digest` as matched fields |
| Causal claims | No promotion below 20 comparable successful pairs; 3 pairs are a smoke test only | `causal_claim: False` always; ten pairs are exploratory, not production evidence |

## Conclusion: complementary, not duplicated

- Neither implementation duplicates the other. Muse's code does not implement `skill_pilot.summarize`, and ChatGPT's branch does not implement the campaign runner, the schema-v2 telemetry, the statistical promotion gate, or the workload.
- The two agree on the load-bearing rules (failed attempts in totals, unknown stays unknown, no causal claim from small samples), which is what the comparison was for.
- **One gap, recorded not implemented:** the runner's schema-v2 records do not emit `permission_profile`, `cache_condition`, or `prompt_digest` as first-class fields. The fingerprints module records the inputs those derive from (task fingerprint, instruction-file fingerprints, tool-config fingerprints, per-turn cache observations), so a conversion to `skill_pilot` pair format is possible offline, but the three fields are not yet emitted by the runner. Adding them is a later, separately authorized change, not part of this reproducibility fix — no new features are being added in this phase.
- **No action taken on PR #1 in this phase.** It is a draft on its own branch, based on `main`, and does not conflict with the P2B work (it touches no file the P2B branches touch). Merging it, or adapting the runner to emit its control fields, is a decision for the user and ChatGPT after CI is green.
