# Global engineering instructions

- Use native tools by default. Locate relevant files with targeted ripgrep searches; use Serena only when complex symbol navigation warrants it.
- Read relevant file ranges, reuse verified findings and repeat searches or reads only when changes or missing evidence justify them. Expand scope when correctness requires it.
- Use Caveman selectively for communication and Ponytail only when simplicity preserves quality.
- Bound terminal output using native commands by default. Use RTK only when explicitly requested for a controlled comparison. Preserve raw diagnostics and exact source text; never rerun side-effecting commands solely to recover output.
- Read docs/PROGRESS.md when resuming existing work; verify Git state and checkpoint freshness.
- Update the checkpoint at meaningful milestones with actual results and next steps; prune stale entries.
- Run focused tests during development and broader tests at integration checkpoints.
- Preserve correctness, security, authorization, sandbox restrictions and approval controls.
- Report changes, verification and blockers concisely. Never claim unverified success.
