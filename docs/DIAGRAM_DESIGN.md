# Diagram Design — optional project-local Agent Skill

Source: [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design) (MIT license).
Pinned upstream revision: [`bba73a8115d619bf7b48256b1bf81d5351f26463`](https://github.com/cathrynlavery/diagram-design/commit/bba73a8115d619bf7b48256b1bf81d5351f26463).

## Project setup (explicit opt-in)

From the **repository root**, with Python 3.11+ and Git installed:

```bash
python scripts/install_diagram_design.py
python scripts/install_diagram_design.py --check
```

This downloads the pinned upstream source **only when the installer is explicitly run** and copies `skills/diagram-design/` into `.agents/skills/diagram-design/` with the upstream MIT license. It does not execute downloaded scripts, alter host/global configuration, modify dependencies, contact model APIs, or install browser tooling. The generated skill directory is gitignored; it is not committed or loaded automatically by GitHub. You must execute the command on the machine/agent environment where you want the skill available. Restart the agent if it caches skill discovery. Hosts that don't read project-local `.agents/skills` may require their own documented marketplace install (Codex: `codex plugin marketplace add cathrynlavery/diagram-design` followed by `codex plugin add diagram-design@diagram-design`). Do not install the same skill twice in the same host.

## Using the skill

When a diagram communicates architecture, sequence, trust boundaries, workflow, or a data model more clearly than prose, load `.agents/skills/diagram-design/SKILL.md` and follow its linked type, semantic-pattern, style and accessibility references. Create a **self-contained HTML file with inline SVG** only for an actual diagram task; keep source diagrams reviewable and avoid editing application code as a side effect. Label aspirational and unverified integrations clearly. Do not depict a demo, prototype, or review-only capability as a deployed/live service.

**First-use styling:** the upstream skill requires a project style/profile decision before the first diagram. Do not silently use its default colors as a branded identity. Ask for an approved palette or use an explicitly selected default; never infer production branding from placeholder CSS. Keep saved profiles outside the installed package, as instructed by the upstream `references/profiles.md`.

## Privacy and maintenance

The skill has no mandatory service, but upstream templates may load **Google Fonts** over the network when a generated HTML/SVG diagram is opened, and optional website-based brand onboarding fetches URLs. For private or offline documentation, remove remote font imports and use system fonts; do not provide secrets, ticket bodies or internal customer data to an external service. Review upstream `PRIVACY.md` and `LICENSE` before use.

The install is pinned to the SHA above. Update the pin only in a reviewed PR after examining upstream changes and compatibility. Delete or back up the generated `.agents/skills/diagram-design` directory before reinstallation; the installer deliberately refuses to overwrite it. This is an optional documentation/agent capability—not a runtime dependency, required CI step, or proof of production readiness.

## AgentOptimizer diagram tasks

Suggested diagrams when useful:
- Native-first skill/controller/runtime boundary (architecture)
- Task policy recommendation and host launch (flowchart)
- Explicit install, conflict, backup and rollback lifecycle (state machine)
- Local telemetry trust boundary and offline analysis (data flow)
- GitHub review → implementation → CI acceptance (sequence), marking Muse triggering as unverified until tested

Preserve local-first operation, optional adapters, and the distinction between recommendations versus actual execution. Do not depict token or cost savings as measured without paired benchmark evidence.
