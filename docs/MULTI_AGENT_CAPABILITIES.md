# Multi-agent capability status
Reviewed 2026-12-06; documented interfaces are not local runtime verification.
| Agent | Portable skill | Runtime control |
|---|---|---|
| Codex | documented; existing repository experience | launch plan for exec configuration, local binary verification pending |
| Claude Code | documented | launch plan for effort flag; local verification pending |
| Gemini CLI | documented | generic recommendation |
| GitHub Copilot | documented | generic recommendation |
| Cursor | generic instructions; native discovery requires review | unknown |
| OpenCode | generic instructions | unknown |
| Windsurf | generic instructions | unknown |
| Cline | generic instructions | unknown |
| Roo Code | generic instructions | unknown |
Unknown: per-model supported levels, active context occupancy, tool filtering, quota APIs, hooks and session controls unless verified separately. Version detection is not proof of capability.
References:
- https://developers.openai.com/cookbook/examples/codex/build_iterative_repair_loops_with_codex
- https://code.claude.com/docs/en/settings
- https://geminicli.com/docs/cli/skills/
- https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills