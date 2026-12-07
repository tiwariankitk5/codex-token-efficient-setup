#!/usr/bin/env python3
"""Verifier for read-only tasks: check the agent's answer file.

Usage: check_answer.py --answer ANSWER.txt --expected "sample_app/pricing.py"
Exit 0 when the expected string is present in the answer file, else 1.
The answer file is written by the harness, outside the agent-writable
worktree; the agent cannot modify this verifier or its expected value.
"""
import argparse
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--answer", required=True)
    p.add_argument("--expected", required=True)
    args = p.parse_args()
    path = Path(args.answer)
    if not path.is_file():
        print(f"answer file missing: {path}", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    if args.expected in text:
        print(f"PASS: answer contains {args.expected!r}")
        return 0
    print(f"FAIL: answer does not contain {args.expected!r}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
