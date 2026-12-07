# Handoff — AgentOptimizer (durable)

**Updated:** 2026-12-07
**Branch:** `feature/issue2-baseline` (from `main` `6fcf8298`)
**Issue:** [#2 — Production readiness P0: reproducible baseline and agent handoff](https://github.com/tiwariankitk5/codex-token-efficient-setup/issues/2)

## Task status

| Item | Status |
|---|---|
| Baseline audit (`docs/BASELINE_AUDIT.md`) | Done — tests, CI, packaging, Python versions, adapters audited with file references. |
| Test suite on `main` | Done — **121 tests, OK** (0.364 s, Python 3.12.3), run 2026-12-07. The "75 tests" figure in `docs/RELEASE_STATUS.md` was stale; corrected to the verified 121 with the commit SHA. |
| CI repair (permissions, fail-fast) | **Proposed, not present in remote PR** (correction 2026-12-07, PR #3 review): the exact patch is attached as `docs/CI_WORKFLOW_PATCH.md` (non-executable). Blocked on the workflow-file permission — see "Blockers" below. |
| Root `AGENTS.md` | Done (was absent); corrected 2026-12-07 per PR #3 re-review `6223736622` — launcher.py also launches models (not only experiment.py); `model_calls_authorized` is metadata, not enforcement; absolute network claims narrowed to the guarded heuristic (see `docs/THREAT_MODEL.md` §6). |
| Threat model (`docs/THREAT_MODEL.md`) | Done (was absent); narrowed 2026-12-07 per PR #3 review (heuristics, not proof; launcher call-site corrected against `main`). |
| Deterministic offline regression tests (`tests/test_optimizer_baseline.py`) | Done — 5 new tests; suite now 126 tests, all passing locally. These are regression heuristics, not proof of offline execution (see `docs/THREAT_MODEL.md` §6). |
| PR | Open, linked to issue #2. ChatGPT review received 2026-12-07 (review `6223410842`, COMMENTED, "corrections requested before acceptance"); corrections in progress on this branch. Re-review `6223736622` (2026-12-07 15:07 UTC): AGENTS.md correction accepted (fixed here); new assignment — transactional installer apply/rollback on a separate feature branch (see follow-ups). Review `6223751734` (2026-12-07 15:08 UTC): P2B run #36 Windows diagnostics, fix in progress on `feature/p2-benchmark-runner`. PR #3 comment `7486707988` (2026-12-07 15:21 UTC): owner authorizes an optional CodeGraph pilot — separate branch/PR, tracked at issue #5 (see follow-ups), not part of this PR. No merge until review is satisfied; owner authorizes merge. No direct main push, no auto-merge. |

## Blockers (tracked separately)

1. **Workflow file cannot be pushed through the API.** The Muse GitHub App
   lacks the `workflows` permission, so updating
   `.github/workflows/optimizer-tests.yml` returns 403. The repair is
   proposed only (`docs/CI_WORKFLOW_PATCH.md`); the owner must apply that
   one file via the GitHub web UI or grant the App the permission. Until
   then, all CI evidence is from the live (unrepaired) workflow.

## CI evidence

The workflow as it exists on `main` (matrix Windows/Linux/macOS × Python
3.11/3.12, no permissions block, fail-fast default). **The repaired
workflow has not been tested** — no run has used it, and none can until
the owner applies the patch.

- **Latest head `1610a91`: run `47846036439`, SUCCESS** — reported by
  ChatGPT's independent check in PR #3 review `6223410842` (2026-12-07
  14:49 UTC). Per-job outcomes for this run were not listed in the review;
  the run is recorded here as successful as reported, without implying
  the repaired workflow was tested.
- **Previous head `bdc04bf`: run #44, SUCCESS, all 6 matrix jobs green**
  — windows-latest 3.11, windows-latest 3.12, ubuntu-latest 3.11,
  ubuntu-latest 3.12, macos-latest 3.11, macos-latest 3.12 (19 s total),
  observed on the Actions status page 2026-12-07 20:15 IST. Runs #37–#43
  (each per-file commit on this branch) also succeeded.
  Run page: https://github.com/tiwariankitk5/codex-token-efficient-setup/actions/runs/47845764559
- Note: this baseline passes on Windows, unlike the P2B branch
  (`feature/p2-benchmark-runner`, runs #30–#35 failed on Windows) — the
  Windows failure is specific to that branch's code, not to the baseline.

## Test evidence

```bash
# on main 6fcf8298, before this PR:
python -B -m unittest discover -s tests
# Ran 121 tests in 0.364s — OK

# on this branch, after the changes:
python -B -m unittest discover -s tests
# Ran 126 tests — OK (121 baseline + 5 new baseline guards)
```

CI evidence: the workflow as it exists on `main` (matrix Windows/Linux/macOS
× Python 3.11/3.12, no permissions block, fail-fast default). Runs on this
branch are the evidence for the PR; the repaired workflow (permissions +
fail-fast off) is not live until the owner applies it — see the blocker above.

**CI result (2026-12-07, 20:15 IST): run #44 on this branch head `bdc04bf`
is SUCCESS — all 6 matrix jobs green (Windows/Linux/macOS × Python 3.11/3.12),
19 s total.** Runs #37–#43 (each per-file commit on this branch) also
succeeded. Run page:
https://github.com/tiwariankitk5/codex-token-efficient-setup/actions/runs/47845764559
Note: this baseline passes on Windows, unlike the P2B branch
(`feature/p2-benchmark-runner`, runs #30–#35 failed on Windows) — the
Windows failure is specific to that branch's code, not to the baseline.

## Decisions

- **Base is `main`, not the P0/P1/P2B branches.** The P0–P2B work lives on
  unmerged snapshot branches (`refactor/p0-native-first`,
  `feature/p1-measurement`, `feature/p2-benchmark-runner`, 235 tests on the
  last one). Issue #2 is about the reproducible baseline on `main`, so the
  PR is branched from `main` and does not pull that work in.
- **No new features.** The PR adds audit documentation, a handoff doc, a
  threat model, a proposed CI patch and regression-test guards only.
  Packaging (`pyproject.toml`), Python 3.13 in the matrix, SHA-pinned
  actions and concurrency cancellation are recorded as follow-ups, not
  done here.
- **No code defects fixed.** The audit found no clearly scoped exploitable
  defect in telemetry, rollback, untrusted inputs or subprocess execution;
  the subprocess and input handling already follow the rules in
  `docs/THREAT_MODEL.md`. The one "defect" fixed is documentary (stale test
  count). One factual error in the threat model itself was corrected in
  review: `launcher.py` does launch via `Popen` when `execute=True` (it
  was wrongly described as argv-only).
- **No savings claims.** Nothing in this PR claims token or cost savings.
  Test count is not presented as production readiness.
- **Windows CI failure on the P2B branch is separate.** Runs #30–#35 on
  `feature/p2-benchmark-runner` failed on Windows; ubuntu 3.12 passed.
  That branch's Windows failure is not part of issue #2 and is not fixed
  by this PR.

## Prioritized follow-ups (per PR #3 review)

1. **Transactional installer rollback.** The current install keeps an
   exact-copy rollback, but an interrupted apply could leave a half-written
   skill directory with no transaction log. **Assigned 2026-12-07 (PR #3
   re-review `6223736622`): implement on a separate feature branch
   (`feature/transactional-installer`, from `main`), with fault-injection
   tests, preserving user files, explicit apply and offline behaviour;
   review Diagram Design PR #4's installer and coordinate without a
   mandatory runtime dependency. Status: assigned, not started — no
   `feature/transactional-installer` branch exists yet.
2. **P2B Windows failures.** Runs #30–#35 on
   `feature/p2-benchmark-runner` failed on both Windows jobs; run #36
   (head `24ed2fe`) failed on the Windows 3.12 job with a
   `KeyboardInterrupt` inside
   `test_resolve_fixture_revision_head_fallback` (a `git rev-parse` call),
   other five jobs cancelled by fail-fast. **Root cause found 2026-12-07:**
   `agent_optimizer/runner.py::_pid_is_alive` used `os.kill(pid, 0)` as a
   Windows existence check — but on Windows `CTRL_C_EVENT == 0`, so
   CPython routes `os.kill(pid, 0)` to `GenerateConsoleCtrlEvent`, sending
   Ctrl+C to the process group. The lock tests call it with the test
   process's own PID, so the suite interrupted itself (delayed delivery
   landed in the next test's `git` call); it also sent Ctrl+C to
   descendant processes instead of merely checking them. Fix: a
   `ctypes` `OpenProcess` existence check on Windows (no signal, no
   console event), with regression tests; in progress on
   `feature/p2-benchmark-runner`. **Log-access limitation:** no authorized
   channel available to Muse can read CI log contents — the GitHub
   connector has no workflow-runs/logs/check-runs tool, and the cloud
   browser is unsigned-in (logs need sign-in). What would unblock it: a
   signed-in GitHub session reading the logs, or a CI step that posts
   failing test names to the PR (which itself needs the workflow file
   applied — see "Blockers").
3. **CodeGraph pilot (optional development integration).** Authorized
   2026-12-07 (PR #3 comment `7486707988`, owner relaying the supervisor),
   tracked at issue #5: "Pilot optional CodeGraph development
   integration" (https://github.com/colbymchenry/codegraph). To be
   implemented on a **separate branch/PR**, not on this branch: review and
   pin an attested release, disable telemetry, exclude secrets and the
   generated index, use scoped CLI/MCP only if the host supports it, no
   global config changes, no remote shell piping. Verify install,
   indexing, search, impact analysis, fallback and removal; compare native
   search vs graph on identical tasks for correctness, calls, latency,
   tokens and retained context where available; no paid calls, no
   unsupported savings claims. Preserve the existing runtime; current
   CI/security blockers take priority. Muse compatibility is unverified —
   do not claim installation until demonstrated. Status: assigned, not
   started — no branch exists yet.

## Next steps

1. ChatGPT re-reviews the corrected branch (review `6223410842`
   corrections are the commit below); address any further comments.
2. Owner applies the workflow-file patch via the web UI (or grants the App
   the Workflows permission) so the repaired CI goes live.
3. Owner authorizes merge; no auto-merge, no direct main push.
4. Prioritized follow-ups (see above): transactional installer rollback;
   P2B Windows failures (needs log access); CodeGraph pilot (issue #5,
   separate branch/PR). Then: pin CI actions to commit
   SHAs; add Python 3.13 to the matrix; add concurrency cancellation;
   decide on packaging (`pyproject.toml`, version, console entry point).
5. After merge, the P0–P2B branches still need a decision: merge, rebase
   onto the new baseline, or keep as separate tracks.

## Coordination mechanism (established 2026-12-07)

ChatGPT's feedback reaches Muse automatically; the owner does not relay
routine messages.

- **Mechanism:** a polling hook (`agentoptimizer-chatgpt-review`), every
  15 minutes, reading the public GitHub API (unauthenticated, 3 GETs per
  poll) for new reviews on PR #3, new comments on PR #3, and new comments
  on issue #2. On a new item it wakes an agent that reads the feedback,
  implements corrections on this branch, runs tests, pushes, and replies
  directly on PR #3. Script:
  `hooks/scripts/agentoptimizer-chatgpt-review.sh` (on the Muse VM, not in
  this repo); watermark state at the latest handled IDs (review
  `6223751734`, comments `7486082332`, `7486707988`).
- **Verified 2026-12-07:** dry run silent on live data; wake path verified
  with a stale watermark (correct wake payload, state not consumed by the
  dry run); live run silent with no agent launched. **First real wake
  2026-12-07 15:13:48 UTC:** the poll detected reviews `6223736622` and
  `6223751734` automatically (hook run
  `event-hook:c640152d-a349-4c8f-a602-e851b18f3bfa`, polled_at
  `1796656428188`) and woke this implementation run — no owner relay.
  **Second real wake 2026-12-07 15:28:48 UTC:** the poll detected PR #3
  comment `7486707988` automatically (hook run
  `event-hook:83a43c37-5cae-4b74-825b-579e0cf13d24`, polled_at
  `1796657328187`) and woke this implementation run — no owner relay.
  Watermark now at review `6223751734`, issue #2 comment `7486082332`,
  PR #3 comment `7486707988`.
- **Limitations:** polling, not instant (~15 min); each GitHub write still
  needs the owner's per-call approval (connector design, no blanket
  grant); scope is PR #3 + issue #2 only; no GitHub webhook is possible
  (no stable public endpoint on the VM), Actions cannot invoke this
  agent, labels alone trigger nothing; if the repo goes private the
  unauthenticated poll breaks. Full report: issue #2 comment
  `7486082332`.

## Related branches and commits

- `main` — `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2`
- `refactor/p0-native-first` — remote `119cd14` (local `69947aa`)
- `feature/p1-measurement` — remote `22d57e2` (local `05d227d`)
- `feature/p2-benchmark-runner` — remote `24ed2fe` (local `ea49e64`)
- `benchmark-fixture-v1` — branch pointing at remote P1 snapshot `22d57e2`
  (the tag could not be created via the connector)
- `chatgpt/skill-validation` — ChatGPT's PR #1 (draft), untouched
- `feature/p2b-fix-test` — empty test branch created while diagnosing a
  push failure; safe to delete
