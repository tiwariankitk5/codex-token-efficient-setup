# Contributing to AgentOptimizer

Thanks for helping. AgentOptimizer is MIT-licensed (see [LICENSE](LICENSE));
by contributing you agree your contribution is licensed under the same terms.

## Ways to help (no code needed)

- **Cross-platform testing:** run the usage analyzer on macOS/Linux and
  report results in issue #8.
- **Measurements:** share an honest before/after result — including
  negative ones — in issue #9, following docs/BENCHMARK_PROTOCOL.md.
- **Docs:** unclear setup steps, broken links, and missing prerequisites
  are bugs; please report them.

## Development setup

Requires Python 3.11+ for the optional controller; the standalone skill has
no runtime dependency. From the repository root:

    python -B -m unittest discover -s tests -v

## Ground rules

- Preserve the legacy entrypoints; distinguish documented capabilities from
  verified behavior in anything you write.
- Add synthetic fixtures for telemetry and mocked adapter tests.
- Never include private logs, transcripts, credentials, or unsupported
  savings claims — in code, issues, or PRs. Redact paths and usernames.
- Keep optional integrations opt-in and off by default.
- Small, focused PRs with a test or a doc note explaining verification.

## What to expect

This is a solo-maintained preview project. Issues and PRs are read and
replied to, but response times vary. If something is unclear, ask in the
issue before building — it saves everyone time.
