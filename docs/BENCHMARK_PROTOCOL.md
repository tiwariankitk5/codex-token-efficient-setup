# AgentOptimizer benchmark protocol — 5-task A/B, honest and reproducible

**Status: protocol only. No results exist yet.** This document defines how
results will be produced and reported. It claims no savings percentage, and
no number may be published from it until real runs are recorded below.
Negative and null results are publishable results.

Purpose: test whether the AgentOptimizer setup (targeted search instead of
repo dumps, bounded project checkpoints, concise agent instructions, optional
integrations, local usage measurement) changes token usage, tool calls, time,
or correctness versus a baseline Codex setup — for one developer, in about
one hour, with everything needed for someone else to repeat it.

Companion docs in the repo: `docs/PERSONAL_COMPARISONS.md` (personal
before/after measurement), `docs/USAGE_ANALYZER.md` (analyzer instructions),
`docs/LIMITATIONS.md` (what is not established).

## 1. The 5-task A/B protocol (~1 hour, one developer)

### Setup (10 minutes, once)

1. Pick one real repository you work in (not AgentOptimizer itself) and note
   its commit SHA. Work on a throwaway branch or copy so both arms start
   from the identical state; reset to that SHA before every run
   (`git reset --hard <sha>` on the throwaway branch, remove untracked
   files the previous run created).
2. Record your environment once: OS, Codex surface (CLI/desktop + version),
   model name, reasoning effort setting. These must be identical in both
   arms.
3. Define the two arms precisely and write them down before starting:
   - **Arm A (baseline):** your normal Codex configuration with
     AgentOptimizer instructions/integrations disabled or absent. State
     exactly what "baseline" means for you (e.g. default instructions, no
     checkpoint files, unrestricted search).
   - **Arm B (AgentOptimizer):** the setup from this repo's quick start —
     concise global instructions, targeted search, bounded checkpoint,
     and whichever optional integrations you actually enabled (list them;
     e.g. RTK off, ripgrep on). Do not enable extras mid-study.
4. Choose 5 representative tasks from your real work, spanning types, e.g.:
   1. Bug fix with a failing test to make pass.
   2. Small feature addition (one module).
   3. Refactor/rename across several files.
   4. "Explain how X works in this codebase" (read-only question).
   5. Add tests for an existing function.
   Write each task prompt verbatim in advance. The identical prompt text is
   used in both arms — no rewording between arms.
5. For each task, define the correctness check in advance: the exact test
   command (or manual acceptance check for read-only tasks) and what
   "pass" means. Same check, both arms.

### Running (about 5 minutes per run × 10 runs ≈ 50 minutes)

For each task, run Arm A and Arm B (order: alternate which arm goes first
per task — A,B then B,A — to reduce learning/order effects):

1. Reset the repo to the recorded SHA. Confirm clean tree.
2. Start a **fresh Codex session** (no resumed context) with the arm's
   configuration. Paste the task prompt verbatim. Start a timer.
3. Let the agent work. Intervene only if you would normally; record every
   intervention (extra prompt, correction, manual edit) — interventions
   count against that run, they are not free.
4. Stop the timer when the agent claims completion or you abandon the run
   (record abandonment and why; an abandoned run is a result, not a
   deletion).
5. Run the pre-defined correctness check. Record pass/fail and, if fail,
   what failed.
6. Record usage for the session. Preferred, in order:
   - Token counts the tool itself reports for the session (input, cached
     input, output), if available.
   - Otherwise, the local analyzer from this repo, run immediately after
     the session so "latest" is unambiguous:
     `python -B tools/usage_analyzer.py --latest 1 --per-file`
     Record what it reports and label it as analyzer-derived, not
     invoiced/quota-exact. If neither is available, record "not
     available" — never estimate token counts.
7. Count tool calls (from the session transcript/UI if visible; otherwise
   record "not available"). Note files read in bulk if visible.
8. Fill in one row of the results table (section 2) before starting the
   next run, while details are fresh.

### Controls (what makes this a comparison, not an anecdote)

- Same model, same reasoning effort, same Codex version, both arms.
- Same repo, same starting SHA, reset before every run.
- Same task prompt, verbatim, both arms.
- Fresh session per run; no carried-over context, checkpoints only where
  Arm B's setup defines them (that difference is part of what's tested —
  say so in the report).
- Same correctness check, defined before running.
- Alternate arm order per task; report the order used.
- One developer, 5 tasks, 1 run per arm per task: this is a pilot.
  Report it as n=5 paired tasks, not as a general claim. Anyone repeating
  it adds their own row set; aggregation only across identical protocols.

### What to record per run

Task ID, arm (A/B), order, model + reasoning effort, input tokens, cached
input tokens, output tokens (each: value + source, or "not available"),
tool-call count (or "not available"), wall-clock minutes, interventions
(count + one-line description), correctness (pass/fail + check used),
abandoned? (yes/no + reason), and free-text notes (anything surprising,
including where the setup hurt).

## 2. Results table template

Copy this table per tester. Leave cells as "n/a" rather than guessing.
**Negative results (Arm B worse) and null results (no difference) must be
reported in the same table, with the same prominence as positive ones.**
Do not drop tasks, rerun quietly, or report only the best pair.

| Task | Arm | Order | Input tok | Cached tok | Output tok | Token source | Tool calls | Time (min) | Interventions | Correct? | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 bug fix | A baseline | 1st | | | | | | | | | |
| T1 bug fix | B AgentOptimizer | 2nd | | | | | | | | | |
| T2 feature | B AgentOptimizer | 1st | | | | | | | | | |
| T2 feature | A baseline | 2nd | | | | | | | | | |
| T3 refactor | A baseline | 1st | | | | | | | | | |
| T3 refactor | B AgentOptimizer | 2nd | | | | | | | | | |
| T4 explain | B AgentOptimizer | 1st | | | | | | | | | |
| T4 explain | A baseline | 2nd | | | | | | | | | |
| T5 tests | A baseline | 1st | | | | | | | | | |
| T5 tests | B AgentOptimizer | 2nd | | | | | | | | | |

Summary block (fill after all 10 runs; arithmetic only, no adjectives):

- Environment: OS / Codex surface+version / model / reasoning effort:
- Baseline definition (exactly what Arm A was):
- AgentOptimizer definition (exactly what Arm B enabled):
- Repo + starting SHA (or "private repo, size/language only" — see privacy):
- Tasks passed: A _/5, B _/5. Abandoned runs: A _, B _.
- Total tokens (only if measured the same way in both arms): A _, B _.
- Total time: A _ min, B _ min. Total tool calls: A _, B _.
- Where B was worse or no different (required, even if "nowhere in this
  run" — say that explicitly):
- Deviations from this protocol (required; "none" if none):

Interpretation rule: with n=5 paired tasks from one developer, the only
honest claims are "in this run, on these tasks, X happened." No universal
savings percentage, no subscription/quota savings claim (terminal-output
compression ≠ model-token savings ≠ subscription savings), no extrapolation
to other models, repos, or developers.

## 3. Privacy rules

- **Never share transcripts, prompts containing private code, credentials,
  API keys, `config.toml`, session files, or raw analyzer state.** Only the
  aggregated numbers in the table and summary block are shared.
- Task descriptions stay generic ("bug fix in a Python web app"), never
  proprietary code, customer data, internal URLs, or employer-confidential
  details. If your repo is private, report language/size class only, not
  its name or SHA.
- Analyzer output: share only the summary counts you transcribed into the
  table. Keep the underlying session summaries on your machine; they are
  not invoices and may contain paths/prompts.
- Check your table and notes once for accidental secrets (tokens in error
  messages, paths with usernames are fine to redact) before posting.
- Participation is voluntary and results are public once posted to the
  issue; post only what you're comfortable with being public permanently.

## 4. How external testers submit results (GitHub issue #9)

Results are collected on issue #9, "share your before/after measurement
using the personal comparison protocol":
https://github.com/tiwariankitk5/codex-token-efficient-setup/issues/9

1. Run the protocol above (or the lighter personal-comparison flow in
   `docs/PERSONAL_COMPARISONS.md` if a full A/B is too much — say which
   you did; the two are not interchangeable).
2. Post **one comment** on issue #9 containing: the filled results table,
   the summary block, and your environment line. Markdown table format as
   in section 2 so results stay comparable.
3. State deviations honestly (different task count, missing token source,
   reruns and why). A partial or negative result submitted honestly is
   more valuable than a polished one.
4. Maintainer response commitment: every submitted result set gets a reply
   acknowledging it, questions only about protocol clarity, and inclusion
   in any aggregate summary with negative/null results shown alongside
   positive ones. Aggregates will state n (testers × tasks) and will not
   convert pilot data into a savings claim.

---

*No results have been recorded under this protocol yet. First results will
be appended/linked here when they exist, including negative ones.*
