# P2B Completion Report — Live Infrastructure Validation (Final Verification Gate)

**Date:** 2026-12-06
**Branch:** `feature/p2-benchmark-runner`
**Base:** P2A head `5096e27553a39f44d9f042e1e07903b25eeb7acc`
**P2B implementation commit:** `d68c3f9e0c3da72bb936502041813c6e574bbb38` (this report was completed in a follow-up commit on the same branch — see git log for the head commit)
**Status:** P2B complete. Not merged into `main`. **No live model calls were executed. The live pilot was not executed.** No token savings are claimed. Feature development is frozen as instructed.

## 1. GitHub synchronization — BLOCKED ON AUTHORIZATION (resolved 2026-12-07)

**Update 2026-12-07:** the user added `codex-token-efficient-setup` to the Muse GitHub App installation. All three branches were pushed via the connector's snapshot push and verified by reading back remote files (blob SHAs match local files exactly): `refactor/p0-native-first` → remote `119cd14`, `feature/p1-measurement` → remote `22d57e2`, `feature/p2-benchmark-runner` → remote `7f76458`. Main untouched at `6fcf8298`. The tag `benchmark-fixture-v1` still cannot be created through the connector; instead a branch of the same name was created from the P1 snapshot commit (`22d57e2`) as the remotely resolvable fixture ref (see §7 and the v1.3.1 amendment). The original §1 text below is preserved as the record of the P2B state.

**GitHub is not connected.** `github status` returns `auth_status: not_connected`, `authenticated: false`, at both the start and the end of this phase. The user said in another chat that the connection was done, but the connector still reports no accounts linked, so the sign-in or the repository installation did not complete.

**Nothing was pushed.** No branch and no tag was pushed, no remote was modified, and no repository visibility was changed. The local branches and tag are ready to push; the exact commands are in §7. Remote commit hashes could not be verified against local hashes because there is no authenticated remote access — that verification is still owed, and must be done after the connection completes. Do not treat the branches as synchronized until that check passes.

Local hashes to verify against the remote after connecting:

| Ref | Local commit |
|---|---|
| `refactor/p0-native-first` | `69947aadfea08a7c3d923a9ea52acb66294fc4e4` |
| `feature/p1-measurement` | `05d227ded8f77352bc21790c99123d04c5a2426c` |
| `feature/p2-benchmark-runner` | P2B head — see git log |
| `benchmark-fixture-v1` (tag) | `a5f81958b5e6fddf71cd725467f1e4ef78162c58` |
| `main` (unchanged) | `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2` |

## 2. Final execution safety review — defects found and corrected

All corrections are in `agent_optimizer/runner.py` and are covered by deterministic tests (`tests/test_optimizer_p2_runner.py::P2BSafetyTests`, 7 tests).

| ID | Defect | Fix |
|---|---|---|
| V-P2B-01 | No repository-scoped locking: two campaign processes against the same repository could run concurrently, contend on Git worktree operations, and double-count execution slots. (A concurrent run in P2A produced transient test failures.) | `_CampaignLock`: an `flock` on `<repo>/.git/agentoptimizer-campaign.lock`, held for the whole live execution, released on process exit (so a killed campaign leaves no stale lock). A second campaign is refused with "another campaign is already running against this repository". Dry-runs do not take the lock. |
| V-P2B-02 | Campaign state was written with a plain `write_text`: a campaign interrupted mid-write could leave a truncated `campaign_state.json`, losing the record of which executions had already launched. | `_write_state_atomic`: write to a temp file in the same directory, fsync, `os.replace` over the old state, fsync the directory. The previous complete state stays in place until the new one is fully written. |
| V-P2B-03 | Interrupted execution recovery could repeat a launched model call: a task whose execution started but whose result was never recorded had no marker, so a resume would run it again (and bill it again). | A "started" marker is persisted **before** the model is launched (in the state file and as `<execution_id>.started.json`). On resume, a task in state `started` is recorded as `interrupted` with the reason "model execution was launched but the campaign was interrupted before a result was recorded; not automatically repeated — operator decision required". It is never automatically re-run. Tasks recorded as `not_run` (no launch) are still safe to attempt on resume. |
| V-P2B-04 | Per-task timeout was not capped by the campaign deadline: a task started near the deadline could run past it. | The effective per-task timeout is `min(per_task_timeout, remaining_deadline)`; a task is not started when no time remains. The effective timeout is recorded on the result as `timeout_seconds`. |
| V-P2B-05 | On timeout, only the agent process was killed (`proc.kill()`): descendant processes could keep running and hold the worktree. | Adapters start the agent in its own process group (`start_new_session=True`) and, on timeout, kill the whole group (`os.killpg(..., SIGKILL)`). Tested with a fake agent that spawns a `sleep 30` descendant: the descendant is dead after the timeout. |
| V-P2B-06 | Worktree removal checked only for a marker file: it did not check that the path was inside the campaign's worktree root, that the marker named this campaign, or that the path was actually a worktree of the repository. | `_remove_worktree` now checks all three: path inside the campaign worktree root, marker naming this campaign, and the path listed by `git worktree list --porcelain`. Any failure refuses removal. `_create_worktree` also validates that the path is inside the worktree root and that the revision resolves before creating anything. |
| V-P2B-07 | External verifier integrity was not checked: a verifier file changed mid-campaign would have been run without noticing. | The hash (SHA-256) of every verifier script is recorded in the campaign state before any execution; before each verification the hash is recomputed, and a mismatch fails verification with `verifier_integrity: changed`. |
| V-P2B-08 | Telemetry accuracy: missing telemetry was recorded, but an empty JSONL file was treated as a successful ingestion in one path. | An empty JSONL file is now recorded as `missing telemetry: agent produced no JSONL file/events`; duplicate lines and malformed events are counted on the record (`duplicate_jsonl_lines`, `malformed_jsonl_events`). |

## 3. Holdout workload correction

HOLD-01, HOLD-02 and HOLD-04 were replaced with genuinely distinct tasks, registered **before any development campaign results** (no development campaign has run). The protocol history is preserved (amendment v1.3.0, §16).

| ID | Old task (duplicated a development task) | New task |
|---|---|---|
| HOLD-01 | "Which file defines format_price?" → `sample_app/pricing.py` (same answer file as DEV-01) | "Which file defines the function `clamp`?" → `sample_app/utils.py` |
| HOLD-02 | "Which file defines list_low_stock?" → `sample_app/inventory.py` (same answer file as DEV-02's symbol family) | "Which file defines the function `place_order`?" → `sample_app/orders.py` |
| HOLD-04 | README correction verified identically to DEV-04 (name fix only, output 27.0 kept) | README example must match the **current** implementation: use `calculate_total` and show **24.3**, remove `calc_total` and `27.0`. Do not fix the pricing bug; only correct the documentation. |

Verified: the holdout is disjoint from development (`verify_no_overlap` valid, 10 + 5 tasks, no shared descriptions), and the new HOLD-04 verifier fails on the fixture and passes on a golden README correction. HOLD-03 and HOLD-05 are unchanged.

## 4. Checkpoint experiment verification

**The P2A preparation was not a verified multi-session experiment, and it is corrected in P2B.** In P2A, CP-01 was a single execution with an appended checkpoint instruction. That is now explicitly not represented as a multi-session experiment.

The runner now implements a **real two-session experiment** (`_execute_checkpoint_task`, `checkpoint_experiment: true` in a campaign manifest):

- **Session A** runs the task to a preregistered interruption point (`after_first_milestone`) and stops. **Session B** then continues in the **same** worktree. Each session reserves its own execution slot (a checkpoint experiment needs 2 slots per task), has its own JSONL file, its own started marker, and its own schema-v2 record; the result aggregates both sessions.
- **Both arms are equivalent:** same task list, same repository revision, same starting workspace state, same verifier, same per-task timeout, same budget, same interruption point.
- **CP-00 (control):** session A investigates and stops without writing a checkpoint; session B receives the original task text (native continuation). The host's native session handling is preserved.
- **CP-01:** session A writes a bounded checkpoint (≤600 words) to `CHECKPOINT.md`; session B reads it once, verifies it against the current code, then completes the task. The checkpoint is fingerprinted and its word count recorded.
- **All costs are measurable:** checkpoint creation (session A), retrieval (session B reading the checkpoint once), verification (session B checking it against the code), native resume, and context reconstruction (session B's re-reads) are all in the two sessions' telemetry.
- **Verified by test** (`CheckpointExperimentTests`, 3 tests, fake agent): CP-01 runs two sessions, writes a checkpoint of ≤600 words, and succeeds; CP-00 runs two sessions without a new checkpoint; a checkpoint experiment with only 1 execution slot is refused (`not_run`, 0 executions used).
- **Honest limitation:** session B is a fresh adapter invocation in the same worktree. Host `--resume` with a session id was **not** verified in this phase, and the result records `native_resume` as unverified on that point. That fidelity must be checked in the pilot preflight before a live checkpoint experiment.
- **CP-02 and CP-03 remain blocked** and are rejected by the runner, because reliable live context occupancy is not available.

## 5. Pilot preflight — NOT READY (blocker)

Command: `python -m agent_optimizer preflight` (no model call). Full results: `docs/PILOT_PREFLIGHT.md`.

| Check | Result |
|---|---|
| Installed Codex executable | Found: `/opt/hatch-image/bin/codex` (native, not a shell shim) |
| Version | **0.164.0-alpha.9**, verified from `--version` output |
| Supported flags | All required flags present in `codex exec --help`: `--sandbox`, `--json`, `--config`, `--ignore-user-config`, `--ignore-rules`, `--ephemeral`, `--skip-git-repo-check` |
| Authentication availability | **NOT AVAILABLE on this machine:** `~/.codex/auth.json` does not exist; `~/.codex/config.toml` does not exist. Only `~/.codex/tmp/` exists. Contents were never read. |
| Model configuration | Host native default, unverified (the runner does not read config contents) |
| Sandbox behaviour | Flags verified; live behaviour not verified (only a live run can prove confinement) |
| Benchmark isolation | Documented table only; no claim of full host isolation |
| Pilot manifest | Present: `PILOT-E00-001`, DEV-01 + DEV-05, 2 executions, 0 retries, concurrency 1 |

**Blocker:** there is no Codex authentication on this machine. A live pilot run here would fail at the first model call with an authentication error. The pilot must run on a machine where Codex is authenticated (the user signs in with `codex login` there), or the user authorizes Codex authentication on this machine. No credential was requested, read, or exposed, and none will be. Re-run the preflight after authentication is resolved; it must report `ready: true` (exit code 0) before the pilot is authorized.

## 6. Pilot manifest (prepared, NOT executed)

`benchmark/campaigns/pilot-dry-run.json`, campaign `PILOT-E00-001`: DEV-01 (read-only navigation) and DEV-05 (isolated workspace-write bug fixing). Maximum executions: 2. Maximum retries: 0. Maximum concurrency: 1. No experimental optimization treatments. Stop on infrastructure failure. Preserve all execution artifacts and failed attempts. Dry-run verified (valid, dry-run, execution order `["DEV-01", "DEV-05"]`).

**Exact pilot authorization command (DO NOT EXECUTE without explicit authorization, and not before the preflight blocker is resolved):**

```bash
cd ~/workspace/agentoptimizer-repo
python -m agent_optimizer run-campaign --manifest benchmark/campaigns/pilot-dry-run.json --results-dir benchmark/results/pilot-e00-001 --authorize
```

## 7. GitHub push — exact commands (run after the GitHub connection completes)

```bash
cd ~/workspace/agentoptimizer-repo
git push origin refactor/p0-native-first
git push origin feature/p1-measurement
git push origin feature/p2-benchmark-runner
git push origin benchmark-fixture-v1
```

Then verify remote hashes against the local hashes in §1:

```bash
git ls-remote origin refs/heads/refactor/p0-native-first refs/heads/feature/p1-measurement refs/heads/feature/p2-benchmark-runner refs/tags/benchmark-fixture-v1
```

Do not merge into `main`, do not force-push, do not overwrite unrelated branches, and do not change repository visibility.

## 8. Exact files modified (P2B)

New files:

- `agent_optimizer/preflight.py` — pilot preflight (no model call, no credentials read)
- `docs/PILOT_PREFLIGHT.md`, `docs/P2B_COMPLETION_REPORT.md` — this report

Modified files:

- `agent_optimizer/runner.py` — repository-scoped campaign lock, atomic state persistence, started markers and interrupted recovery, timeout capped by deadline, process-group cleanup on timeout, worktree ownership validation, verifier integrity, real two-session checkpoint experiment
- `agent_optimizer/__main__.py` — new `preflight` CLI subcommand (exit code 1 when not ready)
- `benchmark/workload/holdout.json` — HOLD-01/02/04 replaced with distinct tasks, correction registered
- `docs/BENCHMARK_PROTOCOL.md` — amended to **v1.3.0** (safety review, holdout correction, two-session checkpoint experiment, preflight)
- `docs/BENCHMARK_WORKLOAD.md` — holdout correction recorded
- `docs/CHECKPOINT_EXPERIMENT.md` — real two-session experiment; single-execution representation corrected; native-resume limitation stated
- `docs/CAMPAIGN_EXECUTION.md` — locking, atomic state, interrupted recovery, timeout capping, descendant cleanup, verifier integrity
- `tests/fake_agent.py` — `slow`, `timeout_spawn_child`, and checkpoint session modes
- `tests/test_optimizer_p2_runner.py` — 7 safety tests, 3 checkpoint tests, 1 holdout test (11 new tests)
- `tests/test_optimizer_p0_native.py` — protocol version assertion updated to 1.3.0

No files were deleted. No new features, integrations, modules, or optimization techniques were added (the preflight and the two-session checkpoint executor are verification infrastructure for the frozen scope, not new optimizations).

## 9. Tests executed and actual results

Command: `python3 -B -m unittest discover -s tests`

- **Before P2B (P2A head): 218 tests, OK.**
- **After P2B: 229 tests, OK** (14.5 s). The increase is 11 new P2B tests. All deterministic, no network, no model calls.
- Preflight: `python -m agent_optimizer preflight` exits 1, `ready: false`, because no Codex authentication exists on this machine (§5). That is the correct gate behaviour, not a test failure.

## 10. Remaining limitations

- **GitHub is not connected; nothing was pushed and remote hashes are unverified.** See §1 and §7.
- **The pilot cannot run on this machine until Codex is authenticated.** See §5.
- The real Codex adapter has not been exercised against a live model; the end-to-end tests use the fake agent.
- Host `--resume` with a session id was not verified; the two-session checkpoint experiment uses a fresh adapter invocation in the same worktree for session B.
- Billed cost and quota are unmeasurable from the host JSONL; the runner does not claim monetary or quota enforcement.
- Context occupancy is not observable from the host JSONL; CP-02 and CP-03 remain blocked.
- The runner executes sequentially (concurrency 1).
- Windows and macOS native execution were not re-verified in P2B; the Codex version checked was codex-cli 0.164.0-alpha.9 on Linux.
