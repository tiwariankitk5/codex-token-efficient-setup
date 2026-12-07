# Threat Model — AgentOptimizer baseline

**Date:** 2026-12-07
**Base commit:** `6fcf8298fa39a8fd6c0896ec075590fbdfd08db2` (`main`)
**Scope:** the baseline as it exists on `main`. No live model execution is
in scope for the baseline itself; the model-launch path is documented
because it is the highest-risk code in the tree.

Trust boundary: this tool runs on the user's own machine, as the user,
with the user's files and the user's host-agent authorization. It must
never widen that boundary: no exfiltration, no privilege escalation, no
silent configuration change, no execution beyond what the user asked for.

## 1. Local telemetry

**Assets:** Codex/Claude session JSONL, usage counters, checkpoint files,
`config.toml`, `hooks.json`.

- **Collection:** none by default. The controller reads local session data
  only on explicit request (`tools/usage_analyzer.py`,
  `agent_optimizer/live.py`, `agent_optimizer/telemetry.py`). There is no
  background collection, no scheduled upload, and no network call anywhere
  in `agent_optimizer/`, `tools/` or `tests/` (guarded by
  `tests/test_optimizer_baseline.py::test_no_network_imports`).
- **Disclosure:** normalized metrics are allowlisted (`agent_optimizer/
  normalized.py`); counter resets are excluded; raw prompts, session
  content and credentials are never exported. `docs/PRIVACY.md` states the
  same. Discovery (`agent_optimizer/discovery.py`) redacts secret values
  from its reports (covered by `tests/test_optimizer_release.py::
  test_discovery_privacy`).
- **Storage:** measurement state stays local. Session logs and observation
  state must stay outside version control (`.gitignore` excludes `*.jsonl`
  and `codex-observation-*.json`).
- **Residual risk:** a user can still paste a report containing sensitive
  data into a public place. The tool cannot prevent that; reports label
  provenance (`measured` / `observed` / `estimated` / `unavailable`) so a
  reader can tell what is real.

## 2. Installer rollback

**Assets:** the user's skill directory, `AGENTS.md`, `config.toml`,
`hooks.json`, checkpoint files.

- **Install model:** explicit dry-run or apply only
  (`agent_optimizer/install.py`). Apply writes an exact copy and keeps a
  rollback copy; `rollback` restores it. Conflict detection refuses to
  overwrite unexpected content.
- **Failure modes:** an interrupted apply could leave a half-written
  skill directory. Mitigation is the exact-copy rollback, not a
  transaction log; a crash between copy and rollback-record leaves the
  user to restore from their own backup (the README's backup step).
  Recorded as a limitation, not fixed here.
- **Scope:** the installer never touches global settings, hooks or
  integrations unless explicitly asked, and never changes another user's
  files. It runs as the user, with no privilege escalation.

## 3. Untrusted inputs

Untrusted inputs reach the controller from: task text, file paths in
workloads and manifests, model output (JSONL), verifier scripts, and
configuration files.

- **Task text:** treated as data. It is passed verbatim to the host on
  stdin (`experiment.py`) or used as a lookup key (`policy.py`); it is
  never executed, never interpolated into a shell command, and never used
  as a file path without validation.
- **Paths:** workload and checkpoint code resolve every path against an
  explicit root and reject symlinks and escapes
  (`agent_optimizer/checkpoint.py`, `agent_optimizer/config.py`,
  `agent_optimizer/budget.py`, `agent_optimizer/install.py`). A path
  outside the root is refused, not followed.
- **Model output (JSONL):** parsed with `json.loads` per line; malformed
  lines are counted, not trusted (`agent_optimizer/live.py`). Verification
  (`agent_optimizer/experiment.py::verification_reason`) checks an exact
  file path, line and value — a model cannot pass verification by
  asserting success in text.
- **Configuration:** `load_config` rejects unknown sandbox values and
  other invalid values with `ValueError` (covered by
  `tests/test_optimizer_release.py::test_config`). Config files are read
  with `tomllib`/`json` only, never executed.
- **Manifests:** campaign manifests are validated against an allowlist of
  fields and value ranges (`agent_optimizer/campaign.py` on the benchmark
  branches); unknown fields are rejected. Arbitrary commands embedded in
  a manifest are never executed — the adapter is a Python parameter, not
  a manifest field.

## 4. Subprocess execution

Subprocess calls in the baseline (all `shell=False`, fixed argv):

| Call site | Command | Controls |
|---|---|---|
| `agent_optimizer/runtime.py::probe` | `<executable> --version`, `<executable> --help` / `exec --help` | Executable resolved by `shutil.which` + `native_executable` (shell shims refused); 8–10 s timeout; output truncated to 300 chars for version parsing. No authentication probe. |
| `agent_optimizer/checkpoint.py` | `git rev-parse`, `git status --porcelain` | Fixed argv, `cwd` is the validated root, 5 s timeout; failures return "unknown", never raise. |
| `agent_optimizer/experiment.py::execute_arm` | `<executable> exec --model <model> --config model_reasoning_effort=<effort> --sandbox read-only --json --skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules --output-schema answer.schema.json -` | Model identifier validated by regex (`[A-Za-z0-9][A-Za-z0-9._-]{0,79}`); effort allowlisted (`low`/`medium`/`high`); timeout bounded 10–180 s; prompt on stdin (never in argv); stderr discarded; `model_calls_authorized: False` in the manifest. This is the only model-launch path. |
| `agent_optimizer/launcher.py`, `agent_optimizer/runtime.py::launch_plan` | None — they only *build* argv lists. | Plans are labelled `documented_interface_not_locally_verified` or `recommendation_only`; `executed: False`. |

Rules that hold across all of them: no `shell=True` anywhere in the
tree; no string interpolation into a command line; executables are never
resolved from untrusted input (the agent name is allowlisted in
`runtime.py::AGENTS`); timeouts are bounded; failures are reported as
statuses, not hidden.

## 5. What this model does not cover

- The host agents themselves (Codex, Claude, etc.) and their MCP servers,
  skills and hooks are outside this tool's control. A malicious or buggy
  installed skill can do what the host allows; this tool only reports what
  it can observe and never claims to sandbox the host.
- Supply-chain risk of third-party skills (Caveman, Ponytail, RTK, Serena)
  is documented in the README ("review third-party code and hooks before
  running them"); the controller does not audit them.
- GitHub Actions supply chain: workflow actions are pinned only by major
  tag, not by commit SHA (see `docs/BASELINE_AUDIT.md` §2).
- Physical access, a compromised user account, or a compromised Python
  installation are out of scope.

## 6. Baseline defects fixed in this PR

- None in code. The audit found no exploitable defect in the four areas
  above that is clearly scoped to the baseline; the subprocess and input
  handling already follow the rules in §3–§4. The fixes in this PR are
  documentation (release-status test count), CI permissions, and
  regression-test guards. Any deeper change (e.g. transactional install,
  SHA-pinned actions) is recorded as a follow-up in
  `docs/BASELINE_AUDIT.md` §6.
