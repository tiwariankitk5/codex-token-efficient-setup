# Token-efficient Codex setup on Windows

A practical, step-by-step guide to Caveman, Ponytail, RTK, ripgrep, Serena, global `AGENTS.md` and project progress checkpoints. Designed for Codex desktop users as well as CLI users.

> This is an independent community guide, not an official OpenAI product. These tools can reduce redundant work and context, but cannot remove subscription limits. Review third-party code and hooks before running them.

## Contents

1. [Prerequisites and backup](#1-prerequisites-and-backup)
2. [Caveman and Ponytail](#2-caveman-and-ponytail)
3. [Global instructions](#3-global-instructions)
4. [RTK and ripgrep](#4-rtk-and-ripgrep)
5. [Serena MCP](#5-serena-mcp)
6. [Project checkpoints](#6-project-checkpoints)
7. [Runtime verification](#7-runtime-verification)
8. [Daily workflow](#8-daily-workflow)
9. [Troubleshooting and rollback](#9-troubleshooting-and-rollback)
10. [Verification record and references](#10-verification-record-and-references)

## 1. Prerequisites and backup

Use ordinary Windows PowerShell; administrator rights are not normally needed for configuration. Have Codex, Git, Node.js/npm and winget installed. Install Node.js LTS and Git from their official distributions if missing. Run commands in PowerShell unless explicitly labeled Codex prompt. Work in your own user account, not another administrator account.

```powershell
node --version
npm.cmd --version
git --version
winget --version
$ch = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
New-Item -ItemType Directory -Force -Path $ch | Out-Null
$backup = Join-Path $HOME ('codex-config-backup-' + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Path $backup | Out-Null
foreach ($name in 'AGENTS.md','config.toml','hooks.json','RTK.md') {
    $p = Join-Path $ch $name
    if (Test-Path $p) { Copy-Item $p $backup }
}
```

Keep backups private. Never publish actual `config.toml`, credentials, session histories, or local environment data. Commands below assume `$ch` is defined in the current shell; redefine it after opening a new shell.

## 2. Caveman and Ponytail

Caveman reduces communication verbosity. Ponytail encourages simple, complete implementations. Neither guarantees savings in reasoning or usage allowance.

First inspect existing installations:

```powershell
npx.cmd skills list -g
Get-ChildItem (Join-Path $ch 'skills') -Force -ErrorAction SilentlyContinue
Get-ChildItem "$HOME\.agents\skills" -Force -ErrorAction SilentlyContinue
```

The registry listing can omit manually installed Codex skills. A missing directory alone is not an error. If either skill is missing, review the upstream repositories, then install only the missing skill:

```powershell
npx.cmd skills add JuliusBrussee/caveman --skill caveman -a codex -g
npx.cmd skills add DietrichGebert/ponytail --skill ponytail -a codex -g
```

These commands use the skills installer; check the upstream documentation and available skill names if they change. The Caveman upstream also documents a hook-enabled installer for supported Codex CLI installations; use it only if deterministic session-start activation is desired and review any existing hooks before merging. The skills-only route is adequate for explicit selection.

Check for the `SKILL.md` files in the installed directories and inspect their front matter (`name`, `description`). Restart Codex. In the **Codex prompt box**, select or type `$caveman` and `$ponytail`. Do not enter these in PowerShell: `$` denotes a PowerShell variable. Global instructions encourage selection but do not guarantee automatic invocation.

## 3. Global instructions

Open your user-level instruction file:

```powershell
notepad (Join-Path $ch 'AGENTS.md')
```

Append the relevant content from [templates/AGENTS.md](templates/AGENTS.md), preserving any existing instructions and RTK references. Save as `AGENTS.md`, not `AGENTS.md.txt`. Verify using `Get-Content (Join-Path $ch 'AGENTS.md')`. Markdown headings should start with `#`, not `\#`.

Codex discovers global and project instructions according to its instruction hierarchy. Project-specific rules belong in a repository-level `AGENTS.md`. Keep instructions short and avoid duplicated content.

## 4. RTK and ripgrep

```powershell
winget install --id rtk-ai.rtk -e
winget install --id BurntSushi.ripgrep.MSVC -e
```

Restart PowerShell or refresh its PATH:

```powershell
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
rtk --version
rg --version
rtk init -g --codex
```

Review the installer's changes and telemetry choice. Anonymous telemetry is optional; disable it with `rtk telemetry disable` if desired. The tested installer added `RTK.md`, a reference in global `AGENTS.md`, and a `PreToolUse` hook in `hooks.json` invoking `rtk hook codex` with matcher `Bash`. Do not replace other hooks. Restart Codex and review/trust the hook only if you understand its behavior.

From a Git repository:

```powershell
rtk git status
rtk git log -5
rtk gain
```

Manual compression and tracking do not prove that the automatic hook runs. Check that in Codex separately. If compressed output hides useful details, use the underlying command directly. Do not loosen sandbox restrictions just for tracking; consult the installer's narrowly scoped guidance if SQLite tracking fails.

## 5. Serena MCP

Install uv if missing, reopen PowerShell, then install Serena:

```powershell
winget install --id astral-sh.uv -e
# Skip the previous line if uv is already available.
uv --version
uv tool install -p 3.13 serena-agent
uv tool update-shell
```

Reopen PowerShell, then:

```powershell
serena --version
serena init
serena setup codex
```

If setup succeeds, inspect the resulting config and do not add another entry. If it reports that Codex is not found or not functional, the desktop app may be installed without the CLI on PATH. Manual configuration is an alternative:

```powershell
$ch = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
(Get-Command serena).Source
serena start-mcp-server --help
notepad (Join-Path $ch 'config.toml')
```

Add the following TOML table only if `[mcp_servers.serena]` is not already present. Substitute the executable path returned above. Single-quoted TOML strings preserve Windows backslashes.

```toml
[mcp_servers.serena]
command = 'C:\Users\YOUR_USER\.local\bin\serena.exe'
args = ["start-mcp-server", "--project-from-cwd", "--context=codex"]
startup_timeout_sec = 60
```

Keep all other configuration unchanged. Save as UTF-8. Verify:

```powershell
Select-String -Path (Join-Path $ch 'config.toml') -Pattern '^\[mcp_servers\.serena\]' -Context 0,4
```

Restart Codex, open an authorized project and check Serena in MCP settings. The default local stdio transport does not require a public tunnel. `--project-from-cwd` detects a repository from the process working directory; desktop apps may require explicit project activation. In Codex, ask Serena to activate the current project and locate a known symbol. Initial onboarding may cost extra context. Use semantic navigation for relevant complex searches, not every trivial operation.

## 6. Project checkpoints

In the root of each repository, create `docs/PROGRESS.md` from [templates/PROGRESS.md](templates/PROGRESS.md) if missing. Do not overwrite an existing checkpoint. In PowerShell, with the downloaded guide located at `$guide`:

```powershell
# Set $guide to the actual path of this guide repository.
New-Item -ItemType Directory -Force docs | Out-Null
if (!(Test-Path 'docs/PROGRESS.md')) {
    Copy-Item (Join-Path $guide 'templates/PROGRESS.md') 'docs/PROGRESS.md'
}
```

Populate the template with real milestones, Git state, verified test outcomes and the next concrete task. Keep it concise and free of secrets. Review the file before committing:

```powershell
git add docs/PROGRESS.md
git commit -m "docs: add project progress checkpoint"
```

A checkpoint is ordinary project documentation, not an automatically loaded Codex instruction file. The global instructions tell Codex to read it.

## 7. Runtime verification

After restarting Codex, check the skill selector, MCP settings and hook approval interface. Then run this small prompt in a project, not in PowerShell:

```text
Verify Caveman and Ponytail are available, global instructions apply,
RTK automatically processes a supported command, and Serena can activate
this project and locate a known symbol. Read docs/PROGRESS.md if present.
Report PASS/FAIL with evidence. No installation, broad scans or source edits.
```

For RTK, compare `rtk gain` before and after the agent executes a supported ordinary command. For Serena, confirm a successful actual tool call, not just a settings entry. Do not claim success based only on the agent saying it is configured.

## 8. Daily workflow

Start: `Read the project checkpoint and implement the next requested task.`

Work: keep scope small, use targeted searches, run relevant tests, inspect raw output when necessary, preserve security and correctness.

Finish: `Update docs/PROGRESS.md with changes, actual test results, blockers and next action.`

Use lower reasoning effort for simple tasks and higher effort for difficult or security-critical work. Avoid unnecessary parallel agents, repeated full scans and redundant test runs. Full suites remain appropriate at integration milestones. Fresh sessions can reduce stale context but do not reset account usage limits.

## 9. Troubleshooting and rollback

| Symptom | Resolution |
|---|---|
| `npx.ps1` blocked by execution policy | Use `npx.cmd`; no security policy change needed. |
| `npx skills list -g` omits a skill | Inspect actual skill folders and Codex selector. |
| `$caveman` produces no PowerShell output | Enter the skill mention in Codex, not the terminal. |
| `rtk` or `rg` not recognized after installation | Restart the shell or refresh PATH as above. |
| `rtk gain` shows no tracking | Run supported RTK commands in a Git repository. |
| RTK hook registered but not executing | Restart Codex, review hook trust and check supported command/tool matcher. |
| `serena setup codex` cannot detect client | Use the manual TOML configuration in section 5. |
| Serena starts without a project | Explicitly activate the selected project. |
| Usage limit still reached | Check the account usage dashboard; tool savings are not quota resets. |

Rollback: close Codex, restore only the relevant backed-up configuration files or remove the specific added entries while preserving later edits. Remove only the skills you installed if desired. For RTK, inspect `rtk init --help` and upstream uninstall instructions; for Serena use `uv tool uninstall serena-agent` after removing its MCP entry. Do not delete the entire Codex configuration directory. Restart and verify other integrations remain functional.

## 10. Verification record and references

Observed in a Windows PowerShell setup on 6 December 2026:

- Caveman and Ponytail `SKILL.md` files present in the user Codex directory.
- Global `AGENTS.md` created and formatting checked.
- RTK 1.3.0 and ripgrep 16.0.0 ran successfully; RTK registered its hook.
- Two manual Git commands: 45 estimated original tokens, 37 compressed, 8 saved (17.8%). This is a tiny sample of terminal output, not a benchmark or account-wide usage measurement.
- Serena 2.1.0 installed and initialized. Automatic Codex detection failed; the manual configuration was written and CLI arguments confirmed.
- A project checkpoint was created and committed; Git working tree was clean.
- **Pending:** live Serena tool invocation, automatic RTK hook execution, skill selection and instruction loading in Codex. Fresh-install reproduction of every command has not been independently tested.

Official upstream resources (check for version changes):

- [Caveman installation](https://docs.caveman.so/caveman/installation)
- [Ponytail](https://github.com/DietrichGebert/ponytail)
- [RTK installation](https://www.rtk-ai.app/docs/getting-started/installation/)
- [RTK repository](https://github.com/rtk-ai/rtk)
- [ripgrep](https://github.com/BurntSushi/ripgrep)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Serena repository](https://github.com/oraios/serena)
- [Serena client configuration](https://oraios.github.io/serena/02-usage/030_clients.html)
- [Codex customization](https://learn.chatgpt.com/docs/customization/overview)
- [Codex usage dashboard](https://chatgpt.com/codex/settings/usage)

Third-party tools retain their own licenses. This guide does not redistribute their implementation code.
