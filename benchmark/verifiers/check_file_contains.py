#!/usr/bin/env python3
"""Verifier: check a file in the worktree contains / does not contain text.

Usage: check_file_contains.py --worktree DIR --file README.md
         --expected "calculate_total" [--absent "calc_total"]
Exit 0 only when all --expected strings are present and all --absent
strings are absent. The verifier runs from outside the worktree.
"""
import argparse
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--worktree", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--expected", action="append", default=[])
    p.add_argument("--absent", action="append", default=[])
    args = p.parse_args()
    path = Path(args.worktree) / args.file
    if not path.is_file():
        print(f"file missing: {path}", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    for expected in args.expected:
        if expected not in text:
            print(f"FAIL: {args.file} does not contain {expected!r}", file=sys.stderr)
            return 1
    for absent in args.absent:
        if absent in text:
            print(f"FAIL: {args.file} still contains {absent!r}", file=sys.stderr)
            return 1
    print(f"PASS: {args.file} checks out")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
