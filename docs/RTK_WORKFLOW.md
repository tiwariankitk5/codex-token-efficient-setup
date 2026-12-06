# Phase 4 — RTK runtime checks and safe usage

Verified locally on Windows with RTK 1.3.0 on 2026-12-06. Manual `rtk git status` succeeded. `rtk gain` reported five cumulative commands, estimated original 212 tokens and compressed 66 (146 saved, 68.9%); this is local output accounting, not Codex token usage or billing. Native `git status --short` was already shorter than the manual RTK output in this particular case. Single timing samples are not benchmarks.

`rtk rewrite` returned exit 1 with no rewrite for `git status`, `git status --short`, `Get-ChildItem`, `rg -n Serena README.md`, and `git diff -- README.md` in the bridge environment. Per installed help, exit 1 means no rewrite; exit 3 can represent a rewrite requiring host approval. This does not establish why the commands were not rewritten or whether desktop hook dispatch works. Registered PreToolUse Bash matcher and desktop runtime behavior remain separate issues. Do not bypass host approvals or change global hooks on this evidence.

Native and RTK `git show definitely-not-a-real-revision` both returned 128 and identical stderr in this sample. This is not universal error-preservation proof. Installed help exposes `rtk recall --full HASH` and `rtk bypass`; recovery storage behavior and retention remain unverified.

## Daily policy

Superseding decision, revised Phase 6: default RTK activation is disabled for baseline observation. Use native commands in ordinary work and explicit RTK only for requested controlled comparisons. The earlier selective-use policy below is historical guidance for possible future treatments, not the active default.

- Native concise output first: `git status --short`, targeted `rg`, exact source reads.
- Use explicit RTK wrappers for compatible verbose output only when useful, not for already-short commands by default.
- Preserve exact source anchors, structured data, security diagnostics and stack traces; use native output when necessary. Do not rerun commands with side effects to recover output.
- Use recall only with a recovery hint and authorized non-sensitive output. Do not export raw logs or credentials.
- Avoid additional tool calls solely to obtain compression statistics on each command. Compare task-level telemetry during ordinary work.

## Remaining runtime gate

In a fresh desktop thread rooted at the actual worktree, execute a normal read-only supported command without an explicit RTK prefix, and verify hook evidence and effective command from sanitized local records. Compare with native behavior; do not treat the presence of a hook as proof. If unresolved, leave automatic rewriting unverified and continue with selective manual use. No global settings changes, paid benchmarks or guarantees of subscription savings in Phase 4.

## Desktop follow-up (user-provided runtime report)

After opening this repository as the actual Codex project, seven read-only commands exited 0. Native Git and explicit RTK both worked; the runner counted 107 versus 17 output tokens (84.1% reduction for this command). Plain git status remained verbose, so automatic interception was not demonstrated. All three gain calls returned no tracking data in Codex; cause unknown. External PowerShell gain reported 237/316 estimated output tokens saved across seven commands. These are different measurements and neither establishes end-to-end subscription savings. Prefer selective explicit RTK; do not weaken sandboxing for tracking. Untracked `.serena/` was observed; do not assume it is safe to publish.