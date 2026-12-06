# Installation
Copy the complete skills/agent-optimizer directory into a skill location confirmed by the host. No Python is needed for skill-only use. The optional source CLI requires Python 3.11 or newer. Install defaults to preview; --apply writes an exact copy. No global settings, hook or integration changes are required. Other hosts can consume SKILL.md manually if native discovery is unavailable.

## Project installation and version management

From the controller repository, with PROJECT replaced by your target project:

    python -m agent_optimizer install codex --project PROJECT
    python -m agent_optimizer install codex --project PROJECT --apply
    python -m agent_optimizer track-install codex --project PROJECT --apply

Track the exact installed copy before updating the controller source. Then preview and apply the managed upgrade:

    python -m agent_optimizer upgrade codex --project PROJECT
    python -m agent_optimizer upgrade codex --project PROJECT --apply
    python -m agent_optimizer restore codex --project PROJECT --apply

Fingerprints identify content revisions. A managed upgrade keeps one verified previous snapshot in .agent-optimizer/installations. Restore returns to that snapshot. The installer refuses locally modified copies. Existing previous snapshots must be restored or manually archived before another upgrade. Avoid concurrent changes while installing; interrupted processes may require manual inspection of recovery directories. Legacy uninstall/rollback removes only a copy matching the current distributed skill; managed state is not automatically cleaned by those commands. No arbitrary configuration files are overwritten. Keep installation metadata private if desired.

## Native activation

Skill discovery and invocation depend on the host. Select AgentOptimizer using the supported skill mechanism or add its instructions manually. A normal coding task should use native tools first; when the controller is already available, the skill directs the agent to use the prepare command selectively. An installed skill does not prove that a host activated it. No host hook is installed automatically.