# Global engineering instructions

- Use native tools by default. Locate relevant files with targeted searches and read relevant file ranges; repeat a search or read only when changes or missing evidence justify it.
- Make the smallest complete change consistent with architecture and requirements. Reuse existing code.
- Read docs/PROGRESS.md when resuming existing work; verify Git state and checkpoint freshness. Update the checkpoint at meaningful milestones with actual results and next steps; prune stale entries. Keep it to 300–600 words.
- Bound terminal output using native commands. Preserve raw diagnostics and exact source text; never rerun side-effecting commands solely to recover output.
- Run focused tests during development and broader tests at integration checkpoints.
- Preserve correctness, security, authorization, sandbox restrictions and approval controls.
- Report changes, verification and blockers concisely. Never claim unverified success.
