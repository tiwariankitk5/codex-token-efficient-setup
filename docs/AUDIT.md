# Phase 1 — repository audit
Date: 2026-12-06. Scope: main at 22d12a067dfbcbb2880421e46ceabe10800ededb, plus limited read-only Windows host checks. No benchmark runs or runtime changes.

## Inventory and architecture
The complete tracked tree (git ls-tree -r) contains README.md (94de50d...), templates/AGENTS.md (9ded1cc...), templates/PROGRESS.md (2e364ea...). All three were reviewed. This is a documentation/template repository, not a packaged application: there are no tracked installers, hook implementations, vendored skills, config files, tests, CI, or benchmark runner. README sections 1–10 contain manual PowerShell commands, external installers, global configuration, checkpoint workflow, rollback and historical verification. External implementations were not audited line by line.

| Component | Classification | Evidence and recommendation |
|---|---|---|
| README installation and rollback | MODIFY | Preserve backup, explicit consent, raw fallback and rollback; separate historical workflow from isolated experiment setup. |
| Caveman | BENCHMARK | README §2 and AGENTS first bullet; concise responses, possible output reduction but no demonstrated total savings. |
| Ponytail | BENCHMARK | Same instruction; simpler implementation may affect correctness and scope, not merely tokens. |
| RTK binary/manual wrapper | BENCHMARK | README §4; compare explicit invocation separately from hook. |
| RTK global automatic hook | OPTIONAL | README §4; global installation unsuitable for experimental isolation. Preserve existing user setup; do not enable automatically in V2. |
| RTK gain estimates | MODIFY | Diagnostic proxy only, never model usage or cost. |
| Ripgrep | KEEP | Targeted search utility; available equally to native and treatment arms; incremental agent guidance can be benchmarked separately. |
| Serena MCP | BENCHMARK | README §5; semantic navigation, onboarding and tool schema overhead; live activation unverified. |
| uv | KEEP | Optional dependency for Serena; pin version and package source for experiments. |
| Global AGENTS template | MODIFY | Nine bullets mix behavior, tool routing and checkpoint policy; isolate and minimize, never overwrite user config. |
| PROGRESS template | MODIFY | Preserve verified state and handoff; bound size, prune stale items, measure multi-session benefit separately. |
| Git, Node/npm, winget | KEEP | Existing prerequisites/installation routes; do not install in Phase 1. |
| Broad claims of savings or quota relief | REMOVE | Remove unsupported claims from future marketing; README already explicitly disclaims quota resets and labels tiny sample correctly. No present blanket savings guarantee identified. |
| Reasoning-effort/task guidance | KEEP | README §8; hold effort constant across arms. |
| Verification prompt | MODIFY | Replace self-report with independent observable evidence and one component per probe. |

## Redundancy and overhead
README §§3, 6–8 and both templates repeat checkpoint/read/verify/update instructions; AGENTS and RTK.md may duplicate wrapper directives; Caveman/Ponytail selection adds context and may duplicate concise/minimal instructions. These are plausible overhead sources, not measured penalties. Serena and rg overlap on navigation but have distinct capabilities; do not remove either on that basis. Always-read checkpoints may be irrelevant for single-shot tasks; avoid blindly loading. Concision must not omit safety warnings, tests or required deliverables; simplicity must not override correctness. Broad vs focused tests should follow task acceptance criteria. Manual RTK advice and automatic rewrite can confound treatment exposure.

## Host evidence
See BASELINE.md. RTK installed via winget package path; README prescribes winget install --id rtk-ai.rtk -e then rtk init -g --codex. Local hooks.json contains PreToolUse matcher Bash, command rtk hook codex; AGENTS references RTK.md. Dry-run rewrite of git status returns rtk git status; a PowerShell pipeline is not rewritten. Actual hook firing, trust status and interception coverage inside Codex remain unverified. Skills files and Serena table exist; availability inside agent not established.

## Security, portability, maintainability
Global install/config changes have broad blast radius; preserve existing settings and sandbox permissions. Third-party npx, winget and uv installs are supply-chain surfaces; review source and pin versions/checksums where feasible. MCP can read/write project data; restrict roots and tool permissions, never expose credentials or private checkpoints. Treat repository content and tool output as untrusted. Raw evidence can contain secrets; redact before export and keep raw logs access-restricted. Never use a filter on an authorization decision or verifier; verify raw exit codes, stderr and failure details. Windows-specific PATH refresh, PowerShell quoting, paths and hook matcher are not evidence of Linux/macOS compatibility. Test shell behavior and no-rewrite cases before activation. Prefer small standard-library harness and local fixtures, no new services. Preserve user backups, raw fallback, security policy, project instructions, focused/full test distinction and verified checkpoint semantics.

## Limitations
Remote tree is exhaustive for tracked files only. No local clone of this project was open; used a temporary no-checkout clone on Windows. Local Codex CLI not on PATH; no authenticated execution or token telemetry observed. External skill source, binary provenance, actual global instruction contents beyond targeted checks, runtime permissions and Serena activation not fully audited. No install/uninstall, settings modification, test workload, or source edits performed. Documentation branch only.
