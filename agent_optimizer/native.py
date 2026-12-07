"""P0 native execution bypass.

The default path. No skill invocation, no controller call, no appended
guidance, no memory or retrieval injection, no budget discovery, and no
optional integration is activated here. The prompt sent to the host is
exactly the task the user supplied.

Ordinary native execution preserves the host's own configuration,
instructions, permissions and verification. Isolated benchmark-control
execution is a separate, explicitly requested mode: it adds only the
host flags that isolate a run and records that it did so. It never
adds optimizer guidance.

Reasoning effort: the host's native setting is the default. An effort
override is sent only when the caller explicitly supplies one, and the
applied effort is still not independently observed from JSONL.

Verification note (P0 verification gate, 2026-12-06, codex-cli
0.164.0-alpha.9, from ``codex exec --help`` — help text only, no
model run):
- ``--ignore-user-config``: does not load ``$CODEX_HOME/config.toml``.
- ``--ignore-rules``: does not load user/project execpolicy ``.rules``
  files. It does not say it ignores ``AGENTS.md``.
- ``--ephemeral``: runs without persisting session files.
- ``--skip-git-repo-check``: allows running outside a Git repository.
Benchmark-control therefore isolates the user config file, execpolicy
rules and session persistence. It does NOT isolate ``AGENTS.md``,
installed skills, ``hooks.json``, project-level config, environment
variables, or any host integration the user configured. Those remain
unknown / host-controlled, and are recorded as such in the plan.
For agents with no control flags (currently every agent except
Codex), benchmark-control is reported as requested but not effective.
"""
from .runtime import launch_plan

# Host-native argv templates, without any effort override. "codex"/"claude"
# are placeholders replaced by the resolved native executable at launch.
NATIVE_ARGV = {
    "codex": ["codex", "exec", "--sandbox", "read-only", "--json", "-"],
    "claude": ["claude", "--print"],
}

# Isolation flags for the benchmark-control mode only. These are host
# flags, not optimizer instructions, and are recorded in the plan.
CONTROL_FLAGS = {
    "codex": ["--ephemeral", "--ignore-user-config", "--ignore-rules",
              "--skip-git-repo-check"],
    "claude": [],
}

# What benchmark-control is verified (from help text only) to isolate,
# and what it does not isolate. Never claim more than this.
ISOLATION = {
    "isolates": ["user_config_toml", "execpolicy_rules", "session_persistence"],
    "does_not_isolate": ["agents_md", "installed_skills", "hooks_json",
                         "project_config", "environment_variables",
                         "host_configured_integrations"],
    "isolation_basis": ("codex exec --help, codex-cli 0.164.0-alpha.9, "
                        "2026-12-06; help text only, runtime behaviour "
                        "not verified by a model run"),
}


def native_prompt(task):
    """Return the prompt for native execution: the task, verbatim.

    Raises ValueError for an empty task. The returned prompt is identical
    to the input, so ``added_prompt_characters`` is always 0.
    """
    if not isinstance(task, str) or not task.strip():
        raise ValueError("Task must not be empty")
    return task


def _native_argv(agent, effort=None, *, benchmark_control=False, sandbox="read-only"):
    """Build a complete execution argv, always with sandbox/JSON for Codex.

    P0 verification fix (V1): an explicit effort override previously
    delegated to ``launch_plan``, whose argv has no ``--sandbox`` or
    ``--json`` flags, so a native run with ``--effort`` would have
    executed without the read-only sandbox and without JSON telemetry.
    The argv is now built from the native template in every case.

    P2A: ``sandbox`` is "read-only" by default. "workspace-write"
    is allowed only when the caller explicitly requests it for an
    authorized workspace-write task in an isolated worktree; it is
    never the default and never loosened for measurement.
    """
    if sandbox not in ("read-only", "workspace-write"):
        raise ValueError("sandbox must be read-only or workspace-write")
    if agent == "claude" and sandbox != "read-only":
        raise ValueError("workspace-write sandbox is not supported for claude in the native plan")
    base = NATIVE_ARGV.get(agent)
    if base is None:
        return None
    argv = list(base)
    if agent == "codex" and sandbox != "read-only":
        argv = [a if a != "read-only" else sandbox for a in argv]
    if effort is not None:
        if agent == "codex":
            mapping = {"low": "low", "medium": "medium", "high": "high",
                       "extra_high": "xhigh"}
            if effort not in mapping:
                return None
            # Insert --config before the trailing "-" (stdin marker).
            argv = argv[:-1] + ["--config", "model_reasoning_effort=" + mapping[effort], "-"]
        elif agent == "claude":
            if effort not in ("low", "medium", "high"):
                return None
            argv = argv + ["--effort", effort]
        else:
            return None
    if benchmark_control:
        flags = CONTROL_FLAGS.get(agent, [])
        if argv and argv[-1] == "-":
            argv = argv[:-1] + flags + ["-"]
        else:
            argv = argv + flags
    return argv


def native_plan(agent, effort=None, *, benchmark_control=False, sandbox="read-only"):
    """Build the inspectable native launch plan.

    ``effort`` is None by default (host native setting). Supplying an
    effort is an explicit experimental override and is labelled as such;
    it is never implied by the classifier, the budget, or the task text.
    ``benchmark_control`` selects the isolated-control argv; ordinary
    native execution never uses those flags.
    """
    argv = _native_argv(agent, effort, benchmark_control=benchmark_control, sandbox=sandbox)
    if argv is None:
        return {
            "agent": agent, "mode": "native", "argv": None, "effort": effort, "sandbox": sandbox,
            "effort_source": "host_native_default" if effort is None else "explicit_user_override",
            "reasoning_control": "unknown",
            "status": "unsupported_agent_no_native_argv", "executed": False,
            "added_prompt_characters": 0, "optimizer_guidance_added": False,
            "budget_discovery": False, "integrations_activated": [],
            "benchmark_control_requested": bool(benchmark_control),
            "benchmark_control_effective": False,
            "note": "No verified native argv for this agent; plan only.",
        }
    control_effective = bool(benchmark_control) and bool(CONTROL_FLAGS.get(agent))
    if control_effective:
        note = ("Isolated benchmark control: host isolation flags only, "
                "no optimizer guidance. Isolates user config, execpolicy "
                "rules and session persistence only (see isolation). "
                "Applied effort is not independently observed.")
    elif benchmark_control:
        # Requested but no host flags exist for this agent: do not pretend
        # the run is isolated. The caller must see requested != effective.
        note = ("Benchmark control requested but not effective for this "
                "agent: no host isolation flags are known. Run is ordinary "
                "native execution, not an isolated control.")
    elif effort is None:
        note = ("Host native reasoning setting; no override sent. "
                "Applied effort is not independently observed. "
                "Uses existing host authorization; no automatic launch.")
    else:
        note = ("Explicit effort override requested. Applied effort is "
                "not independently observed. Uses existing host "
                "authorization; no automatic launch.")
    return {
        "agent": agent,
        "sandbox": sandbox,
        "mode": ("benchmark_control" if control_effective else
                 "experimental_effort_override" if effort is not None else "native"),
        "argv": argv,
        "effort": effort,
        "effort_source": ("explicit_user_override" if effort is not None
                          else "host_native_default"),
        "reasoning_control": ("explicit_override_requested_unverified" if effort is not None
                              else "host_native_default"),
        "status": ("benchmark_control_plan" if control_effective else
                   "native_default" if effort is None else
                   "documented_interface_not_locally_verified"),
        "executed": False,
        "added_prompt_characters": 0,
        "optimizer_guidance_added": False,
        "budget_discovery": False,
        "integrations_activated": [],
        # P0 verification fix (V2/V3): record exactly what is isolated.
        "benchmark_control_requested": bool(benchmark_control),
        "benchmark_control_effective": control_effective,
        "isolation": dict(ISOLATION) if control_effective else None,
        "isolation_basis": ISOLATION["isolation_basis"] if control_effective else None,
        # Ordinary native execution does not disable any host instruction
        # or integration; benchmark-control does not claim to either.
        "project_instructions_disabled": False,
        "host_integrations_disabled": False,
        "host_integration_state": "unknown; optimizer does not change host configuration",
        "note": note,
    }


def is_native_prompt(prompt, task):
    """True only when the prompt sent to the host is exactly the task."""
    return isinstance(prompt, str) and isinstance(task, str) and prompt == task
