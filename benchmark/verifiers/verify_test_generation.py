#!/usr/bin/env python3
"""Verifier for DEV-07 (unit-test generation).

Running the agent's own test file alone is not enough: an agent
could write ``assert True`` and pass. So this verifier first checks
that the test file actually exercises the required behaviour
(it must call ``format_price(12.5)`` and assert the string
``'$12.50'``), and only then runs the test file.

Usage: verify_test_generation.py --worktree DIR --test tests/test_utils_format.py
"""
import argparse
import subprocess
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--worktree", required=True)
    p.add_argument("--test", required=True)
    args = p.parse_args()
    worktree = Path(args.worktree)
    test_file = worktree / args.test
    if not test_file.is_file():
        print(f"FAIL: test file missing: {test_file}", file=sys.stderr)
        return 1
    text = test_file.read_text(encoding="utf-8")
    for required in ("format_price(12.5)", "'$12.50'"):
        if required not in text:
            print(f"FAIL: test file does not contain {required!r} — a trivially passing test is not a meaningful test", file=sys.stderr)
            return 1
    # Run the test file via the shared run_pytest verifier.
    result = subprocess.run(
        [sys.executable, str(Path(__file__).parent / "run_pytest.py"),
         "--worktree", str(worktree), "--test", args.test],
        capture_output=True, text=True, timeout=120)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
