# Overhead Audit — P0

**Date:** 2026-12-06
**Baseline:** `main` at `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2`
**Branch:** `refactor/p0-native-first`
**Method:** character counts measured directly from the files in this repository. Token figures are **estimates only**, computed as characters ÷ 4, and are labelled as such everywhere they appear. They are not provider token counts, not billing figures, and not savings claims. No model runs were executed for this audit.

## 1. What the native bypass removes, per task

In native mode (`python -m agent_optimizer native <agent> "<task>"`, or `run --mode native`, the P0 default) the prompt sent to the host is exactly the task supplied. The following are **not** added:

| Added content (pre-P0 / experimental path) | Measured size | Status in P0 native mode |
|---|---|---|
| `compact_guidance()` — low-effort sample, `prepare("fix typo")` | 306 chars, 40 words, ~76 est tokens (chars/4) | Not appended |
| `task_guidance()` — coding-profile sample | 201 chars, 25 words, ~50 est tokens (chars/4) | Not appended (and rejected by the launcher in native mode) |
| `prepare()` call itself | 1 extra tool invocation + 1 subprocess + JSON output the agent must read | Not called |
| Budget discovery (`budget.discover()`) | Reads up to 8 session files, 512 KiB tail each, from local Codex logs | Off by default; explicit `--auto-budget` only, experimental mode only |
| Memory injection | Up to 4,000 chars by default (`config.DEFAULTS["memory_max_chars"]`) | Off by default; explicit `--evidence` + `related` only, experimental mode only |
| Retrieval injection | Up to 20 matches × 300 chars per excerpt | Off by default; explicit only |
| Optional integrations (RTK, Serena, Caveman, Ponytail) | MCP tool schemas, hook rewriting, skill text — not measured here because no host schema was available to measure | Disabled by default; explicit opt-in only |

The two guidance samples together are 507 chars, ~126 est tokens (chars/4) on a trivial task. That is the *measured appended text* removed by the native bypass for that sample; it is not a claim about total task cost, because total cost also depends on turns, cache condition, output and retries, none of which were measured in P0.

## 2. Instruction sizes — before and after P0

Measured with `len(text)` on the file contents, in this repository, on the P0 branch. Token figures are characters ÷ 4, labelled estimates.

| File | Before (main `6fcf8298`) | After (P0) | Change |
|---|---|---|---|
| `skills/agent-optimizer/SKILL.md` | 4,193 chars, 541 words, ~1,048 est tokens | 2,410 chars, 320 words, ~602 est tokens | −1,783 chars (−42.5%), −221 words |
| `templates/AGENTS.md` | 1,157 chars, 162 words, ~289 est tokens | 968 chars, 136 words, ~242 est tokens | −189 chars (−16.3%), −26 words |
| **Combined, when both are loaded** | **5,350 chars, ~1,337 est tokens** | **3,378 chars, ~844 est tokens** | **−1,972 chars (−36.9%)** |

References are **not** part of the native baseline. They are loaded only on explicit request. Their sizes, unchanged in P0, for completeness:

| Reference | Size |
|---|---|
| `skills/agent-optimizer/references/reasoning.md` | 341 chars, ~85 est tokens (chars/4) |
| `skills/agent-optimizer/references/context.md` | 399 chars, ~100 est tokens (chars/4) |
| `skills/agent-optimizer/references/tools.md` | 915 chars, ~229 est tokens (chars/4) |
| `skills/agent-optimizer/references/memory.md` | 418 chars, ~104 est tokens (chars/4) |
| `skills/agent-optimizer/references/verification.md` | 360 chars, ~90 est tokens (chars/4) |
| **All five references together** | **2,433 chars, ~608 est tokens (chars/4)** |

Duplication removed: the pre-P0 `SKILL.md` contained a mandatory `prepare` call, a full “Optional optimization” section, and bullets that repeated `templates/AGENTS.md`. The P0 `SKILL.md` states the native default once, cross-references the template once, and contains no mandatory controller call. The P0 `templates/AGENTS.md` contains no Caveman, Ponytail, Serena or RTK defaults (previously: one bullet each for Serena, Caveman/Ponytail and RTK).

## 3. Cache effects — what is known, what is not

**Known (from the repository's own observations, cited in the audit):** cached input was 79–95% of input in every recorded observation (for example, 168,510 input / 153,472 cached in `docs/BASELINE.md`; 123,330 / 116,736 in `docs/BASELINE_OBSERVATION_01.md`). Uncached input and output are therefore the small, decisive fractions, and any intervention that changes the prompt prefix could in principle change them.

**Not known, and not assumed in P0:** whether appending ~100–500 chars of guidance invalidates the *entire* provider cache, part of it, or none of it. The audit's earlier wording treated prefix invalidation as a structural risk; P0 corrects that to an **experimental question**. No claim in either direction is made in code or in this document. `docs/BENCHMARK_PROTOCOL.md` v1.0.0 §3 requires prompt-prefix hashes to be recorded per turn, so the question is answered by measurement in P1, not by assumption in P0.

What P0 does instead, on the strength of the measured sizes alone, is remove appended text that has no demonstrated benefit: the guidance text is ~126 est tokens on a trivial task, its content is advisory only (the host may ignore it), and its benefit is unproven. Removing it costs nothing to measure and cannot increase prompt size.

## 4. Other overhead traced in P0

- **Controller subprocesses per `prepare` call (pre-P0 default path):** `optimize()` → `recommend()` + `tool_plan()` + `execution_policy()` + `context_policy()` + `launch_plan()` + (previously, by default) `budget.discover()` reading local session logs, plus optional `retrieve_memory()` and git subprocesses in checkpoint inspection. In native mode, zero of these run.
- **CLI surface:** `agent_optimizer/__main__.py` still exposes ~30 subcommands (unchanged in P0 except for the addition of `native` and the `--mode`/`--effort`/`--benchmark-control`/`--auto-budget` flags). Consolidating that surface is deferred to P3; it is not in the prompt path, so it is not P0 overhead.
- **Measurement overhead:** passive measurement (`LiveUsage`, `usage_analyzer`, `task_measure`, normalised telemetry) runs offline or after the fact, makes no model calls, and adds nothing to the prompt. Its cost is local CPU and file I/O only.

## 5. What this audit does not claim

- No token-saving percentage, no cost-saving percentage, and no quota effect is claimed. The character reductions above are reductions in *instruction text on disk / in the prompt*, not measured savings on real tasks.
- No cache effect is claimed.
- No benchmark result is reported; no live experiment was run in P0.
