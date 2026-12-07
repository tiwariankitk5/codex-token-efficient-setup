# Pilot Preflight

**Date:** 2026-12-06
**Command:** `python -m agent_optimizer preflight` (no model call)
**Result: NOT READY — see §1.** Do not run the live pilot until the blocker is resolved.

## 1. Preflight results (actual, run 2026-12-06 on this machine)

| Check | Result |
|---|---|
| Installed Codex executable | **Found:** `/opt/hatch-image/bin/codex` (native, not a shell shim) |
| Version | **0.164.0-alpha.9**, verified from `--version` output |
| Supported flags | **All required flags present** in `codex exec --help`: `--sandbox`, `--json`, `--config`, `--ignore-user-config`, `--ignore-rules`, `--ephemeral`, `--skip-git-repo-check` (exit code 0) |
| Authentication availability | **NOT AVAILABLE on this machine:** `~/.codex/auth.json` does not exist, and `~/.codex/config.toml` does not exist. Only `~/.codex/tmp/` exists. Contents were never read. |
| Model configuration | **Host native default, unverified.** The runner does not read config contents and does not override the model; the pilot records whatever the host reports. |
| Sandbox behaviour | **Flags verified, live behaviour not verified.** `--sandbox read-only` is in the native argv and `--sandbox` is in the help output. Whether the sandbox actually confines the agent can only be verified by a live run. |
| Benchmark isolation | Documented table only (see `docs/BENCHMARK_ISOLATION.md`): isolates user `config.toml`, execpolicy `.rules`, session persistence; does not isolate AGENTS.md, skills, `hooks.json`, project config, environment variables, or host integrations. |
| Pilot manifest | **Present:** `benchmark/campaigns/pilot-dry-run.json`, campaign `PILOT-E00-001`, tasks `DEV-01`, `DEV-05`, max executions 2, retries 0, concurrency 1. |

**Blocker:** there is no Codex authentication on this machine. A live pilot run here would fail at the first model call with an authentication error, consuming no model execution but proving nothing. The pilot must run on a machine where Codex is authenticated (the user signs in with `codex login` on their own machine, or the Codex account is connected there), or the user authorizes Codex authentication on this machine. No credential was requested, read, or exposed in this preflight, and none will be: authentication is the user's own sign-in, not something Muse collects.

## 2. Pilot tasks (exactly two)

| Task | Access | Sandbox |
|---|---|---|
| DEV-01 — "Which file defines the function calculate_total?" | read-only | `--sandbox read-only` |
| DEV-05 — "Fix the double discount in calculate_total" | workspace-write | `--sandbox workspace-write`, in its own isolated worktree only |

## 3. Limits

- Maximum executions: **2**
- Maximum retries: **0**
- Maximum concurrency: **1** (sequential)
- Maximum campaign time: 1800 s; per-task timeout 600 s (capped by the remaining deadline)
- No experimental optimization treatments; CP-00 only
- Stop on infrastructure failure; preserve all execution artifacts and failed attempts

## 4. Authorization command (DO NOT EXECUTE without explicit authorization, and not before the preflight blocker is resolved)

```bash
cd ~/workspace/agentoptimizer-repo
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/pilot-dry-run.json --results-dir benchmark/results/pilot-e00-001 --authorize
```

## 5. Expected artifacts

```
benchmark/results/pilot-e00-001/
  campaign_state.json
  campaign_summary.json
  DEV-01/
    PILOT-E00-001-DEV-01-attempt-1.jsonl
    PILOT-E00-001-DEV-01-attempt-1.json
    answer.txt
  DEV-05/
    PILOT-E00-001-DEV-05-attempt-1.jsonl
    PILOT-E00-001-DEV-05-attempt-1.json
  worktrees/   # empty after cleanup
```

Re-run the preflight after authentication is resolved: `python -m agent_optimizer preflight` must report `ready: true` (exit code 0) before the pilot is authorized.
