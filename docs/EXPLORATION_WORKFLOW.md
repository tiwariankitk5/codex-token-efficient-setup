# Phase 3 — Targeted repository exploration

Goal: reduce avoidable context consumption during ordinary development, not impose a fixed limit on necessary investigation.

## Navigation sequence

1. Establish the task and relevant repository state. For resumed tasks, consult the current checkpoint and verify its revision and claims against Git.
2. Reuse paths and symbols already established in the current context. Inspect repository-level instructions applicable to the target files.
3. If the location is unknown, search tracked paths or targeted text with native tools/ripgrep. Restrict to likely source directories and file types; widen only if evidence warrants it. Respect ignore rules and authorization.
4. Read the relevant source ranges, callers, contracts and tests. Use Serena selectively for symbol definitions, references and cross-file relationships; account for indexing and tool-schema overhead. Do not activate a project if doing so violates read-only constraints.
5. Avoid identical repeat queries unless files changed, prior results were truncated or the investigation uncovered a concrete gap. Broader scans remain appropriate for security, architecture, migration and integration tasks.
6. Verify the smallest complete change with appropriate tests, then run broader checks at integration boundaries. Preserve exact diagnostics and do not suppress failures.

## Windows-compatible read-only examples

```powershell
git status --short
git ls-files -- 'src/*' 'tests/*'
rg -n --glob '*.py' 'target_symbol' src tests
rg -n -C 4 --glob '*.py' 'target_symbol' src tests
```

Replace paths and symbols with task-specific values; these examples assume a Python repository with those directories. Ripgrep exit 1 means no matches, not an execution error. Use native file/range readers for exact source when needed. Never send secrets, entire logs or unrelated session transcripts to the agent.

## Validation during normal coding

Record task outcome, elapsed time, model/effort, input/cached/output usage, tool-call count and repeated reads/searches where observable. Compare similar tasks with equivalent quality gates; distinguish observed facts from estimates. No extra paid campaign. Do not infer subscription savings from reduced output volume alone.

## Rollout status

Global instructions were already optimized in Phase 2. This workflow and the updated reusable template implement the repository-side policy; automatic loading and behavioral improvement in fresh Codex sessions remain unverified. No changes to global settings, RTK hooks or other projects in Phase 3.