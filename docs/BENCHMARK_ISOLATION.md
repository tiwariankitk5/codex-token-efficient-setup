# Benchmark Isolation

**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.2.0, §7
**Basis:** `codex exec --help`, codex-cli 0.164.0-alpha.9 (checked 2026-12-06, Linux). Not verified by a model run.

## What the benchmark-control flags actually isolate

| Flag | Effect (from help text) |
|---|---|
| `--ignore-user-config` | Do not load `$CODEX_HOME/config.toml`. Authentication still uses `CODEX_HOME`. |
| `--ignore-rules` | Do not load user/project execpolicy `.rules` files. The help text does **not** say it ignores AGENTS.md. |
| `--ephemeral` | No session files are persisted. |
| `--skip-git-repo-check` | Permits running outside a Git repository. |

So a benchmark-control run isolates **only**: the user `config.toml`, execpolicy `.rules` files, and session persistence.

## What is NOT isolated

- AGENTS.md / project instructions (read by the host unless the host itself disables them)
- Installed skills
- `hooks.json`
- Project configuration
- Environment variables
- Host-configured integrations (RTK hooks, Serena MCP, and similar)

The runner records this table in every native plan (`native_plan()["isolation"]`, with `isolation_basis`) and in the campaign results. No document in this repository claims full host isolation, and no result may be described as "fully isolated".

## What the runner records per execution

For each execution the runner records, with a provenance label (requested / observed / verified / unavailable):

- **User-task fingerprint** — SHA-256 of the task text.
- **Known instruction-file fingerprints** — SHA-256 of the instruction files the agent can see in its worktree (currently the fixture README.md; AGENTS.md is recorded when present in the worktree).
- **Observable hook configuration** — existence and size of `$CODEX_HOME/hooks.json`; contents are **not read**, so the hooks themselves are `unknown`.
- **Observable MCP configuration** — existence and size of `$CODEX_HOME/config.toml`; contents are **not read**, so MCP servers are `unknown`.
- **Agent and model versions** — from `runtime.probe` (binary path, `--version` output, verified CLI flags).
- **Repository revision** — the pinned Git revision (tag `benchmark-fixture-v1` → commit `a5f8195`) and the fixture content hash.
- **Starting workspace state** — the fixture content hash; the worktree is created fresh at the pinned revision, so the starting state is the fixture itself.
- **Requested reasoning effort** — `host_native_default` unless an explicit effort was requested (recorded as requested, never as observed).
- **Observed reasoning effort** — `unavailable` for Codex JSONL, which does not expose the applied effort. The requested effort is never reported as the observed effort.
- **Checkpoint fingerprint** — SHA-256 of the checkpoint content when a checkpoint applies (CP-01; DEV-10's `CHECKPOINT.md`).

## What is never fabricated

- **Provider prompt-prefix hashes.** Local fingerprints are SHA-256 hashes of local files and task text. They are **not** the provider's prompt prefix, and they are never labelled as one. `fingerprints.fingerprint_inputs` returns `provider_prompt_prefix: "unavailable"` with the reason that the provider does not expose it. Cache invalidation events and (for most hosts) cache-write metrics are likewise `unavailable`.
- **Host integration state.** Optimizer-side metadata (`automatic_activation: disabled`, `enabled_by_optimizer: False`) is not host deactivation. The recorded state is `unknown; optimizer does not change host configuration` unless the operator changes the host configuration themselves.
- **Observed configuration.** Anything the runner cannot observe is recorded as `unknown` or `unavailable`, with the reason — never filled in from a default or a guess.

## Security

Benchmark isolation never bypasses mandatory host security or organizational policies. The sandbox is `--sandbox read-only` by default; `--sandbox workspace-write` is used only for an explicitly authorized workspace-write task in its own isolated worktree, and `danger-full-access` / `--dangerously-bypass-*` are never used. The runner does not modify the user's `config.toml`, `hooks.json`, or any host configuration, and it does not disable AGENTS.md or project instructions in ordinary native execution.
