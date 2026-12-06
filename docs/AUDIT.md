# Phase 1 audit — 2026-12-06
Goal: maximize verified engineering work within the existing Codex subscription. Research is secondary. Audit only; no global changes or paid runs.
## Repository and installed environment
Main at 22d12a067dfbcbb2880421e46ceabe10800ededb; initially clean. All three tracked files inspected: README.md, templates/AGENTS.md, templates/PROGRESS.md. No tracked installer, benchmark runner, collector or verifier. Setup instructions are manual.
Bridge: Windows PowerShell 5.1.26100.9818, RTK 1.3.0, ripgrep 16.0.0, Serena and uv on PATH; Codex absent from bridge PATH. Global AGENTS.md 1264 bytes; RTK.md 547; hooks.json 213; config.toml 3997. Registered RTK PreToolUse Bash matcher; Serena MCP table present. Caveman 4678 bytes/89 lines, Ponytail 3496 bytes/52 lines. Global mentions each optimization once except RTK twice. Presence is not effectiveness.
User-supplied desktop runtime evidence: Codex 0.174.0-alpha.17, gpt-6.2-astra, medium effort; skills in catalog. Global rules visible but explicitly supplied, so automatic loading unverified. Ordinary git status failed in supplied path and succeeded elsewhere without interception evidence. Serena live list_dir succeeded elsewhere, not in this guide. Activation may have written project configuration.
## Components
| Tool | Risk and evidence | Validation |
|---|---|---|
| RTK | Registered hook; coverage unknown; lossy output and double truncation possible | Compare eligible native and compressed commands; verify actual hook and exits |
| Caveman | Skill installed; extra instruction context, possible loss of explanation | Compare total usage, turns and explanation quality |
| Ponytail | Skill installed; simplicity must not undermine architecture or safety | Compare code complexity and independent quality gates |
| Ripgrep | Executable works; native overlap | Count repeated searches, precision, bytes and elapsed time |
| Serena | Live elsewhere; index/schema overhead unknown | Isolated real code repo; cold/warm lookup precision and exploration |
| Checkpoints | Template and global read rule | Bound size, verify freshness and multi-session reconstruction |
| Global rules | Multiple optimization instructions may overlap | Review effective instruction loading and deduplicate |
Actual full installed skill bodies, hook rewriting and all OS compatibility remain unverified. Preserve README setup, rollback, troubleshooting and caveats. Its 8/45 manual token estimate is not a workload benchmark. No unsupported quota or savings claims.