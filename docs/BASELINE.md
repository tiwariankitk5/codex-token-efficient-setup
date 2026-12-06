# Baseline and verification record
2026-12-06. Pinned repository HEAD: 22d12a067dfbcbb2880421e46ceabe10800ededb. Windows PowerShell via authorized VS Code bridge; active workspace SAGA-HEAL, not this repository. Temporary no-checkout clone used only for tracked inventory.

| Read-only check | Observed result |
|---|---|
| git ls-remote https://github.com/tiwariankitk5/codex-token-efficient-setup.git HEAD | pinned SHA above, exit 0 |
| git ls-tree -r --name-only at pinned SHA | README.md, templates/AGENTS.md, templates/PROGRESS.md |
| git show at pinned SHA for both templates | full contents reviewed |
| rtk --version | rtk 1.3.0 |
| rg --version | ripgrep 16.0.0 (669cb4c755), PCRE2 10.45 |
| serena --version | Serena 2.1.0 |
| uv --version | uv 0.13.13, Windows MSVC |
| codex --version; codex exec --help | CommandNotFoundException; no CLI on bridge PATH |
| Get-Command rtk,rg,codex | RTK and rg under WinGet Packages; Codex absent |
| rtk init --help | --codex, --dry-run, --uninstall supported |
| rtk hook --help; rtk hook check --help | codex processor and dry-run check supported |
| rtk hook check --agent codex git status | rtk git status |
| rtk hook check --agent codex 'git status \| Select-Object -First 1' | No rewrite |
| targeted local file metadata | AGENTS.md 1264 B; config.toml 3997 B; hooks.json 213 B; RTK.md 547 B |
| parsed hooks.json PreToolUse | Bash / command / rtk hook codex |
| Test-Path for both SKILL.md files | True, True |
| targeted Serena TOML header and AGENTS RTK.md reference | present, present |

No credentials, full configuration, environment values or session histories collected. Initial default cmd shell rejected PowerShell syntax; explicit powershell.exe succeeded. Environment-variable read attempt was blocked by bridge and not retried. Container clone failed DNS; authorized Windows clone succeeded. No global settings changed.

## Historical vs measured
README §10 reports two manual commands: estimated 45 original, 37 compressed, 8 saved (17.8%). This is a historical terminal proxy, not independently reproduced here. Live RTK hook, Serena invocation, skill selection and instruction loading were pending in README. No task-level token, cost, latency or correctness baseline exists yet.

## Codex telemetry
Official reference: https://learn.chatgpt.com/docs/non-interactive-mode and https://learn.chatgpt.com/docs/developer-commands?surface=cli . Documented JSONL mode reports turn.completed usage including input_tokens, cached_input_tokens, output_tokens and reasoning_output_tokens in example. Command/item events may support execution counts; verify exact local schema before using. These are documented capabilities, not verified installed capabilities. Account usage dashboard is not a per-task token meter. Desktop runtime may differ from CLI.

Next gate: locate authorized executable or install only with explicit approval; record version, binary hash and help; verify available isolation flags; execute one bounded authenticated smoke task in a disposable fixture only after budget authorization. Capture stdout JSONL, stderr, process exit and wall clock separately. Confirm event schema, usage semantics, missing/error behavior, subagent coverage and whether usage is turn aggregate or cumulative. Never double count cached input or reasoning subsets. Missing fields remain null, not zero. Do not infer billing or quota consumption from estimates.
