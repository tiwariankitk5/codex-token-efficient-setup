# Phase 7 — Local usage analyzer

Run from this repository in PowerShell:

```powershell
python -B tools/usage_analyzer.py --latest 3 --per-file
python -B -m unittest discover -s tests -v
```

Python standard library only. Reads existing local session JSONL files; no network, API calls, installs, config writes or transcript exports. Default directory is CODEX_HOME/sessions or ~/.codex/sessions. Use --sessions for an explicit location. Output contains only allowlisted aggregate fields and rate-limit snapshots, never raw prompts, commands, paths or IDs. Keep even aggregate account usage private unless you choose to share it.

The analyzer reads cumulative token_count snapshots and retains the latest per file, rather than summing every snapshot. Counter decreases exclude a file from aggregate token sums. Missing values are null; cached input is subtracted only when it is no larger than input. Reasoning and cache-write tokens are reported separately, never added to reported totals. The last reasoning-inclusion flag is not a proof of cumulative accounting semantics.

The latest N files are not a date window or task boundary. Resumption/forking/duplicate files may overlap, so cross-file sums are provisional. Tool calls are counted from recognized response_item types, deduplicated by ID within a file; anonymous calls may overcount, unknown schemas may undercount. Task-start events are not model requests. Context capacity is not occupancy. Rate-limit snapshots are not additive and do not establish quota consumption attributable to a task. Billing cost is unavailable. Repeat-search/read detection and exact task deltas are future work.

Next: observe ordinary tasks with matched model/effort and independent task verification; record pre/post snapshots and quota readings where available. Do not run paid experiments without authorization. Native-command baseline still includes the current global instructions and available skills, not a fully isolated E00 control.

## Phase 8: before/after observation

Use an existing Codex thread, wait for it to be idle, and run the following in external PowerShell from this repository:

```powershell
$state = Join-Path $HOME ('codex-observation-' + (Get-Date -Format yyyyMMdd-HHmmss) + '.json')
python -B tools/task_measure.py start --state $state
# Complete one ordinary coding task in the existing thread, then wait for logs to flush.
python -B tools/task_measure.py finish --state $state
```

Keep the state file private and outside Git. Avoid concurrent Codex activity. Record task acceptance checks, model, reasoning effort, elapsed time and any quota window changes separately. New session files are intentionally excluded because forked/resumed histories may carry overlapping counters. The result is a matched-file observation, not an exact account-wide or task-attributed total. If files are missing, excluded or unreadable, treat the result as incomplete. No baseline task has been executed by this utility; it only reads local records.