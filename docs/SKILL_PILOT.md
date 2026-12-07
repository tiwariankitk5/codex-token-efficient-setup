# Skill v0.1 validation protocol

This branch owns measurement and release validation, not core skill implementation. Keep main untouched. Coordinate with Muse through pull requests.

## Pilot (not executed)

Select ten actual tasks from two or three pinned repositories: three straightforward named-file tasks, four bounded changes with independent tests, and three exploratory or resumed tasks. Record each original prompt, exact revision, verifier, repository preparation procedure and expected outcome before running. Use disposable worktrees and fresh sessions. For resumed tasks, prepare equivalent prior-work evidence for both conditions; distinguish a checkpoint-specific experiment from the full skill experiment.

Compare native execution (skill absent) against actual skill installed using the documented host mechanism. Do not simulate installation by appending its instructions to the prompt. Alternate AB/BA order, record actual cache conditions and activation evidence where observable, and record agent/model/effort, permissions, other installed skills and hooks. Unknown activation must not be reported as nonactivation. Do not run paid experiments without user authorization and a budget.

## Reporting

Use agent_optimizer.skill_pilot.summarize on a list of paired observations, each with native and skill arms. Match the CONTROLS fields; record condition, independently verified boolean success and observed metrics. Missing metrics are null, not zero. Do not mix currencies or pricing models in billed_cost. Keep failed attempts in totals; zero successes or incomplete observations yield undefined per-success metrics. Preserve redacted diagnostic evidence separately. Infrastructure failures require explicit classification and review, not silent removal.

Example offline invocation from the repository root:

    python -c "import json,sys; from agent_optimizer.skill_pilot import summarize; print(json.dumps(summarize(json.load(sys.stdin)), indent=2))" < results.json

The example uses POSIX shell input redirection; in PowerShell use Get-Content results.json -Raw piped to the same Python command without the redirection.

## Acceptance gates

- Independent tests and installation/removal checks pass on each claimed host.
- Simple tasks show no material measured regression; define the tolerance before running and account for uncertainty and discovery metadata.
- No correctness regression is acceptable without investigation.
- The pilot reports individual observations, success rates, missing data, and total resource use per successful task.
- Ten pairs are exploratory; they do not establish universal savings or production readiness.
- No live performance claims until actual results are available.
