#!/usr/bin/env python3
"""Verifier: run pytest on a specified test node, outside the worktree.

Usage: run_pytest.py --worktree DIR --test tests/test_sample_app.py::test_pricing_discount
   or: run_pytest.py --worktree DIR --test hidden_tests/test_apply_coupon.py --hidden
Hidden tests live outside the agent-writable workspace and are run
with the worktree on PYTHONPATH, so the agent cannot see or modify
them. Exit code is pytest's exit code (0 = pass).
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--worktree", required=True)
    p.add_argument("--test", required=True)
    p.add_argument("--hidden", action="store_true")
    args = p.parse_args()
    worktree = Path(args.worktree)
    if not worktree.is_dir():
        print(f"worktree missing: {worktree}", file=sys.stderr)
        return 1
    if args.hidden:
        test_path = Path(args.test)
        if not test_path.is_file():
            # Hidden-test paths in the workload are repo-relative.
            test_path = Path(__file__).resolve().parent.parent / args.test
        if not test_path.is_file():
            print(f"hidden test missing: {test_path}", file=sys.stderr)
            return 1
        target = str(test_path)
    else:
        target = str(worktree / args.test)
        if not Path(target.split("::")[0]).is_file():
            print(f"test file missing: {target}", file=sys.stderr)
            return 1
    env = dict(os.environ)
    env["PYTHONPATH"] = str(worktree) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", target],
        cwd=str(worktree), env=env, capture_output=True, text=True, timeout=120)
    if "No module named pytest" in (result.stdout + result.stderr):
        # Fallback for environments without pytest: run test_* functions
        # directly with the stdlib. Deterministic; same pass/fail.
        return _run_without_pytest(worktree, target, env)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return result.returncode


def _run_without_pytest(worktree, target, env):
    """Stdlib fallback: import the test file and run test_* functions."""
    import importlib.util
    file_part, _, node = target.partition("::")
    spec = importlib.util.spec_from_file_location("verifier_test_module", file_part)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(worktree))
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # noqa: BLE001 - a broken test file fails
        print(f"FAIL: test module did not import: {exc}", file=sys.stderr)
        return 1
    names = [node] if node else sorted(n for n in dir(module) if n.startswith("test_"))
    failures = 0
    for name in names:
        fn = getattr(module, name, None)
        if not callable(fn):
            print(f"FAIL: test not found: {name}", file=sys.stderr)
            return 1
        try:
            fn()
            print(f"PASS: {name}")
        except Exception as exc:  # noqa: BLE001 - a failing test fails
            print(f"FAIL: {name}: {exc}", file=sys.stderr)
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
