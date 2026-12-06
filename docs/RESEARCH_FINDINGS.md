# Research findings
Reviewed 2026-12-06: https://blog.jetbrains.com/ai/2026/07/rtk-claude-code-token-savings/ (JetBrains AI, Denis Shiryaev).

The external study compared stock Claude Code 2.1.201 against RTK 0.43.0 with automatic hook and instructions, using Sonnet 5 at two effort levels and SkillsBench tasks. It reports 425 billed trials; median paired cost rose 7.6% at low effort (p=.004) and changed +0.1% at high effort (p=.99). No significant task-score difference was detected. The article reports approximately one third of shell calls eligible for rewrite, and an estimated input reduction ceiling around 3% for that workload. A compatibility failure and a malformed rewrite were observed. These are published results, not our measurements. Absence of detected quality difference is not proof of equivalence.

The article also reports that RTK's internal estimated savings were inconsistent with the actual bill. Treat compression statistics as diagnostics; cache usage, repeated turns, tool coverage and agent choices influence end-to-end results. The linked earlier Caveman study is a lead, not independently reviewed in this phase. Neither study establishes a result for Codex, Windows, RTK 1.3.0, our model, or our tasks.

## Hypotheses, not claims
- RTK may help shell-heavy tasks but add retries or instruction overhead; isolate manual and automatic modes.
- Caveman may reduce visible output without reducing input/reasoning; verify deliverable completeness.
- Ponytail may reduce unnecessary edits and/or tests; independent verifiers must detect omissions.
- Serena may reduce repeated navigation, but schema and onboarding overhead may offset gains.
- Persistent checkpoints may improve resume tasks, not necessarily single-session tasks.
- Native rg may already be selected by stock Codex; do not attribute baseline utility to the treatment.

## Evidence hierarchy
Independent acceptance tests and actual provider/CLI usage with validated semantics; process timing and event counts; treatment exposure and raw-output correctness; terminal size and vendor estimated savings last. Cost only when defensible provider pricing and usage coverage are known; subscription quota not inferred. Report failed and missing runs, uncertainty and negative results. Do not advertise a universal percentage from a narrow workload.

Codex reference: https://learn.chatgpt.com/docs/non-interactive-mode . Published JSONL examples suggest a path to direct measurement; installed version remains unverified.
