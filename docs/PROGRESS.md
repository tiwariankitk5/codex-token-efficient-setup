# Project checkpoint

## Objective and state
Increase useful verified coding work within existing Codex subscription limits by reducing avoidable context and execution overhead. Release verified at `1a261e9` on `main`. The checkout was clean and matched the local `origin/main` reference. Git tracks the checkpoint, release README, templates and measurement tools, and ignores `.serena/`.

## Verified milestones
- Phase 1: ten audit docs created; original tracked files unchanged at audit completion.
- Phase 2: global AGENTS.md backed up and updated; config.toml, hooks.json and RTK.md hashes unchanged. 1264 to 1155 bytes; no measured token savings.
- Phase 3: targeted exploration workflow and AGENTS template updated.
- Phase 4: manual RTK works in PowerShell and, per user-provided runtime report, in correctly selected Codex workspace. See RTK_WORKFLOW.md. Automatic interception and sandbox-local tracking remain unresolved; use explicit selective RTK.
- Phase 5: bounded checkpoint template and workflow added; effectiveness not yet measured.

- Phases 6–8: automatic RTK activation disabled with verified backups. Local analyzer implemented and three review findings fixed. First native-command observation recorded in BASELINE_OBSERVATION_01.md.
- Phase 9, resumed maintenance task (2026-12-06, revision 22d12a0): used the checkpoint and targeted native reads. Fixed cross-file masking of invalid cache deltas in task_measure.compare. Two regression cases reproduced incorrect uncached counts of 90 and 180 before the fix. Full suite passed 11 tests afterward.
- External PowerShell measurement succeeded despite the separate sandbox temporary-state failure: one matched file, zero excluded/missing/unreadable files; 458686 input, 451840 cached, 6846 uncached, 1803 output, 460489 total, 9 reported reasoning tokens. Observation window approximately 172 seconds, not agent execution time. No attributable quota change; unlike the first review task, this was implementation. No causal comparison.
- Phase 10 operational release preparation: README revised, rollback documented, local Serena data and usage snapshots excluded. Comparative effectiveness remains unproven.
- Release verification at `1a261e9`: all 11 tests passed with native Python. A 22.5-second observation through test completion matched one changed file with zero excluded, missing or unreadable files. Input 125704, cached 124288, uncached 1416, output 464, total 126168. The window ends before this checkpoint edit. Quota impact is unknown.

## Next action
Return to normal project development. When useful, capture start and finish from an external shell using the same persistent private state path outside Git, starting before inspection. Follow PERSONAL_COMPARISONS.md. Evidence-based selection remains pending; native commands are the conservative default.

## Verification and constraints
Analyzer and task measurement utilities are local-only. Matched-file deltas exclude new files; concurrent activity prevents attribution. Exact task attribution and repeat-search detection remain unimplemented. Record task outcome and configuration alongside usage; no cost or quota conversion.

Recheck Git status and diff before continuing. Preserve sandbox/approval controls. No further global changes or other-project edits without appropriate authorization. Review docs/LIMITATIONS.md for audit unknowns.
