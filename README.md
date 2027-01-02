# AgentOptimizer — token-efficient setup for Codex and coding agents

[![Optimizer tests](https://github.com/tiwariankitk5/codex-token-efficient-setup/actions/workflows/optimizer-tests.yml/badge.svg)](https://github.com/tiwariankitk5/codex-token-efficient-setup/actions/workflows/optimizer-tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Reduce avoidable context and execution overhead in AI coding agents — locally, measurably, and without inflated savings claims.**

AgentOptimizer is an independent, open-source toolkit for developers who use Codex (and other coding agents) daily and want lower token waste: targeted search instead of full-repo dumps, bounded project checkpoints for resumed work, concise agent instructions, optional integrations (RTK, ripgrep, Serena, Caveman, Ponytail), and a local Python session-usage analyzer so you can measure your own before/after instead of trusting marketing numbers.

- **Who it's for:** Codex desktop/CLI users, and anyone running coding agents on real projects with real usage limits.
- **Status:** preview, actively maintained by [@tiwariankitk5](https://github.com/tiwariankitk5). Issues and contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
- **Honesty note:** no verified savings percentage or automatic runtime switching is claimed. Terminal-output compression is not the same as model-token or subscription savings; the [research review](docs/RESEARCH_FINDINGS.md) and [limitations](docs/LIMITATIONS.md) say exactly what is and isn't established.

- **Benchmarks:** reproducible A/B protocol in [docs/BENCHMARK_PROTOCOL.md](docs/BENCHMARK_PROTOCOL.md) — results, including negative ones, collected in [issue #9](https://github.com/tiwariankitk5/codex-token-efficient-setup/issues/9). No savings claimed until measured.

## Quick start

```powershell
git clone https://github.com/tiwariankitk5/codex-token-efficient-setup.git
cd codex-token-efficient-setup
python -B tools/usage_analyzer.py --latest 3 --per-file
python -B -m unittest discover -s tests -v
```

Then follow the [quick start](docs/QUICKSTART.md), the [standalone skill](skills/agent-optimizer/SKILL.md), and the [architecture](docs/ARCHITECTURE.md). The full Windows setup guide follows below.

## License

MIT — see [LICENSE](LICENSE).

---

A Windows-first, local-first guide to reducing avoidable Codex context and execution overhead. Includes optional Caveman, Ponytail, RTK, ripgrep and Serena integrations, bounded project checkpoints, and a Python session-usage analyzer. Designed for desktop and CLI users.

> This is an independent community guide, not an official OpenAI product. These tools may reduce redundant work, but no reduction in subscription consumption has been established. They cannot remove subscription limits. Review third-party code and hooks before running them.

## Recommended default

Use native Codex commands, targeted searches, concise global instructions and bounded checkpoints for resumed work. Keep RTK automatic activation disabled; use RTK only for explicitly requested comparisons. Caveman, Ponytail and Serena are optional, not mandatory. Match reasoning effort to task complexity and preserve correctness and security.

Terminal-output compression is not equivalent to model token savings or subscription savings. See the [research review](docs/RESEARCH_FINDINGS.md), [limitations](docs/LIMITATIONS.md) and [personal observation protocol](docs/PERSONAL_COMPARISONS.md).

### Measure existing usage locally

With Python installed, run from this repository:

```powershell
python -B tools/usage_analyzer.py --latest 3 --per-file
python -B -m unittest discover -s tests -v
```

For before/after measurement during ordinary coding, see [usage analyzer instructions](docs/USAGE_ANALYZER.md). No additional model calls or packages are required. Local session summaries are not invoices or precise task-attributed quota measurements. Keep measurement state private.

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

Check for the `SKILL.md` files in the installed directories and inspect their front matter (`name`, `description`). Restart Codex. In the **Codex prompt box**, select or type `$caveman` and `$ponytail`. Do not enter these in PowerShell: `$` denotes a PowerShell variable. Use explicit selection only when appropriate; availability does not guarantee invocation or efficiency.

## 3. Global instructions

Open your user-level instruction file:

```powershell
notepad (Join-Path $ch 'AGENTS.md')
```

Merge the relevant content from [templates/AGENTS.md](templates/AGENTS.md), preserving unrelated instructions and avoiding duplicates. For the native-command default, remove only the RTK instruction reference and its automatic hook after backing up and reviewing the configuration. Save as `AGENTS.md`, not `AGENTS.md.txt`. Verify using `Get-Content (Join-Path $ch 'AGENTS.md')`. Markdown headings should start with `#`, not `\#`.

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
```

RTK installation is optional. Do not run `rtk init -g --codex` for the recommended native-command setup. That historical opt-in command added `RTK.md`, a global instruction reference and a `PreToolUse` Bash hook. If previously enabled, back up the files, remove only that RTK hook and instruction reference, preserve all other hooks and restart Codex. Anonymous telemetry is optional; inspect the installed version's help. See [RTK workflow](docs/RTK_WORKFLOW.md).

For an explicitly requested manual comparison, from a Git repository:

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

Populate the template with real milestones, Git state, verified test outcomes and the next concrete task. Aim for 300–600 words or less where practical, replace stale state and keep it free of secrets. Review the file before committing:

```powershell
git add docs/PROGRESS.md
git commit -m "docs: add project progress checkpoint"
```

A checkpoint is ordinary project documentation, not an automatically loaded Codex instruction file. The global instructions tell Codex to read it.

## 7. Runtime verification

After restarting Codex, check the skill selector, MCP settings and hook approval interface. Then run this small prompt in a project, not in PowerShell:

```text
Verify the intended global instructions are present and native Git works
in the authorized project. Check optional skills only when relevant.
If explicitly testing RTK or Serena, verify actual invocation separately.
Report PASS/FAIL with evidence. No installation, broad scans or source edits.
```

For optional RTK tests, distinguish explicit compression, automatic interception and tracking; do not enable hooks solely to obtain a savings metric. For Serena, confirm a successful actual tool call, not just a settings entry. Do not claim success based only on the agent saying it is configured.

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
- Subsequent checks confirmed explicit RTK compression inside the correct Codex workspace and live Serena navigation in another workspace. Automatic RTK interception and sandbox-local RTK tracking were not demonstrated; default activation was subsequently removed with backups. Updated global instructions were observed in context, but automatic loading was not independently isolated.
- The local analyzer and task measurement utilities passed 11 automated tests. Two observational tasks are not comparable controlled experiments. No subscription savings established. Fresh-install and cross-platform reproduction remain unverified.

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
## Optional Diagram Design skill

For reviewable architecture, security-boundary, workflow and data-model diagrams, this repository supports the [Diagram Design Agent Skill](https://github.com/cathrynlavery/diagram-design) as an **optional, pinned, project-local** installation. From the repo root run `python scripts/install_diagram_design.py` after reviewing the source; verify with `python scripts/install_diagram_design.py --check`. See [Diagram Design setup and privacy notes](docs/DIAGRAM_DESIGN.md). The skill is not part of the application runtime, required tests, or automatic deployment. No agent/machine installation occurs merely by merging this configuration.
