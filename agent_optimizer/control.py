"""P1.3 native control configuration (E00).

A reproducible native baseline is a configuration, not a claim.
``control_config`` returns the exact argv, the mode, what the
optimizer adds (nothing), what it disables (nothing — host state is
unknown), and the effective host configuration wherever it is
observable. Unknown host behaviour remains unknown.

Three modes, kept separate:
- "ordinary_native": the default. Host config, instructions,
  permissions and verification as the user normally has them.
- "benchmark_control": isolated-control mode. Host isolation flags
  only (see agent_optimizer.native.ISOLATION); still no optimizer
  guidance. Project instructions are NOT claimed to be removed —
  --ignore-rules removes execpolicy .rules files only.
- "experimental": the preserved advisory path (prepare/optimize,
  explicit effort, optional integrations). Never the default.

Effective host configuration is recorded only where observable:
the native argv, the host binary path and version (from `probe`),
and the existence (not contents) of the user config file. Secrets
are never read. Anything else is "unknown".
"""
from pathlib import Path
import os

from .native import native_plan, ISOLATION
from .runtime import probe

MODES = ("ordinary_native", "benchmark_control", "experimental")


def control_config(agent, *, mode="ordinary_native", effort=None,
                   project=".", task=None):
    """Return the control configuration for one run.

    ``task`` is used only to fingerprint the user task (see
    fingerprints.fingerprint_inputs); it is never modified or
    appended to. ``effort`` must be None for the native control —
    an explicit effort makes the run an experimental override, not
    a control.
    """
    if mode not in MODES:
        raise ValueError(f"Unknown control mode: {mode!r}")
    if mode in ("ordinary_native", "benchmark_control") and effort is not None:
        raise ValueError("The native control uses the host native reasoning setting; an explicit effort is an experimental override, not a control")
    benchmark_control = mode == "benchmark_control"
    plan = native_plan(agent, effort, benchmark_control=benchmark_control)
    from .fingerprints import fingerprint_inputs
    fingerprints = fingerprint_inputs(
        task=task,
        instruction_files=(_instruction_files(project) if task is not None else ()),
        repository_revision=None)
    host = probe(agent)
    config_path = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    effective_host_config = {
        "agent": agent,
        "host_binary": host.get("executable"),
        "host_version": host.get("version"),
        "host_probe": host,
        # Existence only, never contents. A missing file is recorded
        # as missing, not as "no configuration".
        "user_config_file": str(config_path),
        "user_config_file_exists": config_path.exists(),
        "user_config_contents": "not_read",
        "host_integration_state": "unknown; optimizer does not change host configuration",
        "host_skills_state": "unknown",
        "host_hooks_state": "unknown",
    }
    return {
        "mode": mode,
        "agent": agent,
        "experiment_id": "E00" if mode in ("ordinary_native", "benchmark_control") else None,
        "plan": plan,
        "argv": plan.get("argv"),
        "optimizer_guidance_added": False,
        "added_prompt_characters": 0,
        "optimizer_instructions": [],
        "experimental_integrations": [],
        "automatic_activation": "disabled",
        "effective_host_config": effective_host_config,
        "fingerprints": fingerprints,
        "isolation": plan.get("isolation") if benchmark_control else None,
        "isolation_basis": plan.get("isolation_basis") if benchmark_control else None,
        "verification": {
            "no_optimizer_instructions": True,
            "no_experimental_integrations": True,
            "project_instructions_disabled": False,
            "host_integrations_disabled": False,
            "security": ("sandbox read-only is in the Codex argv; "
                         "benchmark-control still uses --sandbox read-only. "
                         "Security criteria are verified by the external "
                         "verifier, not by the optimizer."),
            "unknown_host_behaviour": ("Whether the host loads AGENTS.md, "
                "skills, hooks or MCP servers is host behaviour and is "
                "recorded as unknown here, not assumed."),
        },
    }


def _instruction_files(project):
    """Known instruction files in the project, if present."""
    root = Path(project)
    candidates = [root / "AGENTS.md", root / ".codex" / "AGENTS.md",
                  root / "templates" / "AGENTS.md"]
    return [p for p in candidates if p.is_file() and not p.is_symlink()]
