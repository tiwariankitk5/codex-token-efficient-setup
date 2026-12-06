# Dynamic tool selection (Phase 7)

The nine portable task profiles identify required, optional, and unnecessary-by-default capabilities. These are advisory capability categories, not a host-specific allowlist. Security-sensitive tasks retain the security review profile even when a less restrictive profile is requested.

Run `python -m agent_optimizer tools navigation --agent codex --profile repository_navigation` for a local, no-model-call plan. PATH discovery checks Git, ripgrep, Serena and RTK; installation does not prove host availability or authorization. Serena and language-server integrations require explicit host capability evidence. RTK is opt-in (`--allow-rtk`) and remains an optional comparison tool. No new tools are installed.

The `run` command automatically reports a tool plan. Optional `--tool-guidance` appends a short native-first advisory instruction to a launched task; default execution does not add this prompt overhead. It does not restrict or grant tool access. `--schema-tokens` accepts an explicitly measured schema-token count; missing counts remain unavailable. Do not interpret this input as an independently verified reduction in total context or quota.

## Native host controls

Current Codex documentation describes `mcp_servers.<id>.enabled`, `enabled_tools`, `disabled_tools`, and `omit_tools_from` for server availability, allow/deny lists and model-facing discovery surfaces. See https://learn.chatgpt.com/docs/config-file/config-reference and https://learn.chatgpt.com/docs/extend/mcp?surface=cli. These are documented capabilities, not locally validated runtime filtering in this release. Other hosts retain generic recommendation-only behavior.

Before applying filtering, verify the installed host's specific control, the authorized effective tool inventory, tool-schema overhead and the impact on successful verification. No automated host filtering or schema savings claim is made. Preserve all security, approval, sandbox and required verification tools. No custom gateway, API proxy or new service is introduced.

Local verification: all nine profiles, fallback, risk priority, opt-in behavior, sanitized capability output, and host-control status passed regression testing. Git, ripgrep, Serena and RTK were found on PATH. Full suite: 75 passing tests. Actual host compliance with optional prompt guidance and tool-schema overhead measurements remain unverified.