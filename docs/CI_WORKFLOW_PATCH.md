# Proposed CI workflow patch — NOT live (non-executable attachment)

**Status:** proposed only. This document is a **non-executable attachment**
holding the exact proposed patch for `.github/workflows/optimizer-tests.yml`.
It is not a workflow file and GitHub will not run it. The owner must apply
it to the real workflow file via the GitHub web UI (or grant the Muse
GitHub App the `workflows` permission) — see the blocker tracked in
`docs/HANDOFF.md` ("Blockers"). This exists because the patch could not be
pushed through the API (403, App lacks the `workflows` permission).

**Review correction (2026-12-07, PR #3):** the audit previously described
this repair as "fixed in this PR". That was wrong; it is proposed, not
present in the remote PR branch.

## Proposed diff (against `main` `6fcf8298`)

```diff
 name: Optimizer tests
 on: [push, pull_request]
 jobs:
   tests:
+    # Least privilege: this job only reads the repository and runs tests.
+    permissions:
+      contents: read
     strategy:
+      # Keep fail-fast off so a failure on one platform does not cancel
+      # the others and hide their diagnostics. Re-enable only once CI
+      # is green on all platforms (see docs/BASELINE_AUDIT.md).
+      fail-fast: false
       matrix:
         os: [windows-latest, ubuntu-latest, macos-latest]
         python: ['3.11', '3.12']
     runs-on: ${{ matrix.os }}
     steps:
       - uses: actions/checkout@v4
       - uses: actions/setup-python@v5
         with:
           python-version: ${{ matrix.python }}
       - run: python -B -m unittest discover -s tests -v
```

## Why

- `permissions: contents: read` — least privilege. The default
  `GITHUB_TOKEN` permissions depend on repository/org settings and are not
  necessarily broad write, but without an explicit block the job may
  receive broader permissions than it needs. This job only reads the
  repository and runs tests.
- `fail-fast: false` — a failure on one platform currently cancels the
  others and hides their diagnostics (this already hid Windows diagnostics
  during the P2B review cycle). Keep it off until CI is green on all
  platforms.

## Verification note

The repaired workflow has **not** been tested. All CI evidence in this PR
is from the workflow as it currently exists on `main` (see
`docs/HANDOFF.md` "CI evidence"). After the owner applies the patch, the
next run on the branch will be the first evidence for the repaired
workflow.
