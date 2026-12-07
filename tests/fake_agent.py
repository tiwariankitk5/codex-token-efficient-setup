#!/usr/bin/env python3
"""Fake coding agent for deterministic P2A end-to-end tests.

No network, no model calls. Reads the task from stdin, writes Codex
exec JSONL to stdout, and (for workspace-write modes) modifies files
in the current working directory — which the runner sets to the
isolated fixture worktree.

Mode is selected by --mode:
- success_readonly: emits two complete turns with usage, prints an
  agent_message naming sample_app/pricing.py, exits 0, writes nothing.
- success_write: as above, plus applies the golden pricing fix to
  sample_app/pricing.py, so the DEV-05 verifier passes.
- incorrect_output: exits 0 with valid JSONL, but writes a wrong
  pricing fix (discount applied three times), so verification fails.
- fail_exit: emits one turn, then exits 3.
- timeout: sleeps 30 seconds (longer than any test per-task timeout).
- malformed_jsonl: emits invalid JSON lines mixed with one valid turn.
- duplicate_jsonl: emits the same turn twice (exact duplicate lines).
- missing_telemetry: exits 0 and emits no JSONL at all.
- counter_reset: emits two turns where the second turn's input is
  much smaller (a counter reset in the cumulative sense); also emits
  a duplicate line.
"""
import argparse
import json
import sys
import time
from pathlib import Path


def turn(inp, cached, out, reasoning, write=0):
    return [
        {"type": "turn.started"},
        {"type": "turn.completed", "usage": {
            "input_tokens": inp, "cached_input_tokens": cached,
            "output_tokens": out, "reasoning_output_tokens": reasoning,
            "cache_write_input_tokens": write}},
    ]


def message(text):
    return {"type": "item.completed",
            "item": {"type": "agent_message", "text": text}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", default="success_readonly")
    args = p.parse_args()
    task = sys.stdin.read()
    mode = args.mode
    if mode == "timeout":
        time.sleep(30)
        return 0
    if mode == "checkpoint_a":
        # Session A (CP-01): investigate, write a bounded checkpoint, stop.
        Path("CHECKPOINT.md").write_text(
            "# Checkpoint\n\nInvestigated sample_app/pricing.py: calculate_total "
            "applies the discount twice. A fix was drafted but not applied. "
            "Remaining: apply the pricing fix, then verify with the test suite.\n")
        for e in turn(800, 600, 150, 40, 0):
            print(json.dumps(e))
        return 0
    if mode == "checkpoint_a_no_write":
        for e in turn(800, 600, 150, 40, 0):
            print(json.dumps(e))
        return 0
    if mode == "checkpoint_b":
        # Session B: complete the task (apply the pricing fix).
        pricing = Path("sample_app/pricing.py")
        if pricing.is_file():
            text = pricing.read_text()
            text = text.replace(
                "    discounted = subtotal * (1 - discount)\n    return round(discounted * (1 - discount), 2)",
                "    return round(subtotal * (1 - discount), 2)")
            pricing.write_text(text)
        for e in turn(1000, 800, 200, 50, 100):
            print(json.dumps(e))
        print(json.dumps(message("Done. Fixed calculate_total in sample_app/pricing.py")))
        return 0
    if mode == "slow":
        time.sleep(2)
        for e in turn(1000, 800, 200, 50, 100):
            print(json.dumps(e))
        print(json.dumps(message("The function calculate_total is defined in sample_app/pricing.py")))
        return 0
    if mode == "timeout_spawn_child":
        # Spawn a descendant that must be killed with the agent.
        # Cross-platform: the descendant is this same Python
        # interpreter sleeping, not the Unix-only `sleep` command
        # (which does not exist on Windows CI).
        import os, subprocess as sp
        child = sp.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        Path("child.pid").write_text(str(child.pid))
        time.sleep(30)
        return 0
    events = []
    if mode == "malformed_jsonl":
        print("not json at all")
        events = turn(1000, 800, 200, 50, 100)
    elif mode == "duplicate_jsonl":
        events = turn(1000, 800, 200, 50, 100)
        events = events + events  # exact duplicate lines
    elif mode == "counter_reset":
        events = turn(5000, 4000, 500, 100, 0) + turn(200, 100, 50, 10, 0)
        events = events + events[:2]  # duplicate the first turn's lines
    elif mode == "missing_telemetry":
        print("done, no telemetry", file=sys.stderr)
        return 0
    elif mode == "fail_exit":
        events = turn(1000, 800, 200, 50, 100)
        for e in events:
            print(json.dumps(e))
        return 3
    else:
        events = turn(1000, 800, 200, 50, 100) + turn(1200, 900, 300, 60, 0)
    if mode == "success_write":
        pricing = Path("sample_app/pricing.py")
        if pricing.is_file():
            text = pricing.read_text()
            text = text.replace(
                "    discounted = subtotal * (1 - discount)\n    return round(discounted * (1 - discount), 2)",
                "    return round(subtotal * (1 - discount), 2)")
            pricing.write_text(text)
    elif mode == "incorrect_output":
        pricing = Path("sample_app/pricing.py")
        if pricing.is_file():
            text = pricing.read_text()
            text = text.replace(
                "    discounted = subtotal * (1 - discount)\n    return round(discounted * (1 - discount), 2)",
                "    return round(subtotal * (1 - discount) * (1 - discount), 2)")
            pricing.write_text(text)
    # Agent message: for read-only tasks the runner extracts this.
    if "clamp" in task:
        events.append(message("The function clamp is defined in sample_app/utils.py"))
    elif "place_order" in task:
        events.append(message("The function place_order is defined in sample_app/orders.py"))
    elif "pricing" in task.lower() or "calculate_total" in task:
        events.append(message("The function calculate_total is defined in sample_app/pricing.py"))
    elif "reserve_stock" in task:
        events.append(message("reserve_stock is defined in sample_app/inventory.py"))
    elif "import" in task.lower():
        events.append(message("sample_app/orders.py imports from pricing"))
    else:
        events.append(message("Done. See sample_app/pricing.py"))
    for e in events:
        print(json.dumps(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
