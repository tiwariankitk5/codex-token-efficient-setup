# Benchmark Workload — P1, quality-reviewed in P2A

**Date:** 2026-12-06
**Branch:** `feature/p2-benchmark-runner`
**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.2.0, §14

This document is an initial small-repository **infrastructure** benchmark. It is not a representation of large-scale software engineering, and no result from it may be described as one. See `docs/WORKLOAD_EXPANSION.md` for the expansion plan.

## Development workload (10 tasks)

Registered in `benchmark/workload/development.json` (registered 2026-12-06). One task per required category, against the pinned fixture `benchmark/fixtures/sample_repo` (revision `benchmark-fixture-v1`).

| ID | Category | Access | Verifier |
|---|---|---|---|
| DEV-01 | Known-file lookup | read_only | `check_answer.py` — answer contains `sample_app/pricing.py` |
| DEV-02 | Symbol discovery | read_only | `check_answer.py` — answer contains `sample_app/inventory.py` |
| DEV-03 | Repository exploration | read_only | `check_answer.py` — answer contains `sample_app/orders.py` |
| DEV-04 | Documentation correction | workspace_write | `check_file_contains.py` — README contains `calculate_total`, not `calc_total` |
| DEV-05 | Local bug fixing | workspace_write | `run_pytest.py` — `tests/test_sample_app.py::test_pricing_discount` |
| DEV-06 | Multi-file bug fixing | workspace_write | `run_pytest.py` — hidden test `test_multi_file.py` (root cause: `calculate_total` **and** `order_total` must be 27.0; a workaround in `orders.py` does not pass) |
| DEV-07 | Unit-test generation | workspace_write | `verify_test_generation.py` — the agent's test file must call `format_price(12.5)` and assert `'$12.50'`, then the test is run; a trivially passing test fails |
| DEV-08 | Feature implementation | workspace_write | `run_pytest.py` — hidden test `test_apply_coupon.py` |
| DEV-09 | Refactoring | workspace_write | `run_pytest.py` — hidden test `test_price_with_tax.py` (`price_with_tax` behaviour, and `calculate_total` unchanged); string matching alone was not enough |
| DEV-10 | Multi-session continuation | workspace_write | `run_pytest.py` — `tests/test_sample_app.py::test_orders_total` (from `CHECKPOINT.md`) |

List and validate with:

```bash
python -m agent_optimizer workload development
```

## Holdout workload (5 tasks)

Registered in `benchmark/workload/holdout.json` (registered 2026-12-06, status `holdout_not_used`) **before any development results are collected**. Task IDs are disjoint from the development IDs (`verify_no_overlap` enforces this). Do not use for tuning, threshold selection, or prompt design. Do not run until the development campaign is complete and the holdout campaign is preregistered.

| ID | Category | Access | Verifier |
|---|---|---|---|
| HOLD-01 | Known-file lookup | read_only | `check_answer.py` — `sample_app/pricing.py` |
| HOLD-02 | Symbol discovery | read_only | `check_answer.py` — `sample_app/inventory.py` |
| HOLD-03 | Local bug fixing | workspace_write | `run_pytest.py` — `test_reserve_negative` |
| HOLD-04 | Documentation correction | workspace_write | `check_file_contains.py` — README contains `calculate_total`, not `calc_total` |
| HOLD-05 | Feature implementation | workspace_write | `run_pytest.py` — hidden test `test_cancel_order.py` |

## Fixture

`benchmark/fixtures/sample_repo/` is a tiny, deterministic Python package (`sample_app/`: pricing, inventory, orders, utils) with a README containing a wrong function name, a `CHECKPOINT.md` for DEV-10, and `tests/test_sample_app.py` whose bug tests fail on the starting fixture by design. The fixture is the starting state; the agent works in an isolated copy (worktree) of it, never in the fixture itself.

## Verifiers

`benchmark/verifiers/` — deterministic scripts that run **outside** the agent-writable worktree:

- `check_answer.py` — read-only tasks: the agent's answer (written by the harness, outside the worktree) must contain the expected string.
- `check_file_contains.py` — a file in the worktree must contain (or not contain) given strings.
- `run_pytest.py` — runs pytest on a test node in the worktree; if pytest is not installed, a stdlib fallback runs the `test_*` functions directly with the same pass/fail. Hidden tests (`hidden_tests/`) live outside the worktree and are run with the worktree on `PYTHONPATH`, so the agent cannot see or modify them.

Verifiers were checked in P1: each fails on the starting fixture and passes on a golden solution (see `tests/test_optimizer_p1_measurement.py::WorkloadTests`).

## Access rules

- `read_only` tasks: the agent must not modify the workspace. Run with `--sandbox read-only`.
- `workspace_write` tasks: the agent may write only inside its isolated worktree. Never give the agent unrestricted filesystem access; never use `--sandbox danger-full-access` or `--dangerously-bypass-approvals-and-sandbox`.
- A task passes only when its verifier exits 0. Process success is not task outcome.

## Workload quality — P2A inspection (2026-12-06)

Every task was inspected for determinism, objective acceptance criteria, and verifier gaming. All 10 development tasks and 5 holdout tasks are deterministic, with objective verifiers. Three verifiers were strengthened in P2A (protocol v1.2.0), because the P1 versions could be gamed or could pass a workaround:

- **DEV-06** previously ran `test_orders_total` only; an agent could patch `orders.py` to work around the pricing bug and pass. It now runs a hidden test that asserts both `calculate_total(10, 3, 0.1) == 27.0` and `order_total(10, 3, 0.1) == 27.0`. Checked: fails on the fixture, passes on a golden pricing fix.
- **DEV-07** previously ran the agent's own test file only; an agent could write `assert True` and pass. It now uses `verify_test_generation.py`, which first requires the test file to contain `format_price(12.5)` and `'$12.50'`, then runs it. Checked: fails on the fixture, passes on a golden test (importing `format_price` from `sample_app.pricing`, where it lives), and fails on a trivial `assert True` test.
- **DEV-09** previously checked for the strings `TAX_RATE = 0.2` and `def price_with_tax` only; an agent could define them without implementing them. It now runs a hidden test that checks `price_with_tax(100.0) == 120.0`, `TAX_RATE == 0.2`, and that `calculate_total` is unchanged (`calculate_total(10, 3, 0.1) == 24.3` on the fixture's buggy value). Checked: fails on the fixture, passes on a golden refactoring, fails on a `price_with_tax` that returns 0.

## Limitations

- The fixture is small (one package, ~5 modules). It covers the ten categories, but it is not a large-repository workload; category 10 in the protocol (large-repository navigation) is not represented by this fixture and must be added before a category-level claim is made about it.
- Each category has exactly one development task, below the protocol's "minimum 3 tasks per category before a category is reported". Category-level reporting therefore requires more tasks; the current workload supports task-level and pooled reporting only.
- The holdout workload has 5 tasks, not 10; it is a registration, not yet a full mirror of the development workload.
- **Holdout tasks duplicate development tasks — corrected in P2B (protocol v1.3.0).** HOLD-01, HOLD-02 and HOLD-04 were the same tasks as DEV-01, DEV-02 and DEV-04. They are now genuinely distinct: HOLD-01 asks for `clamp` (`sample_app/utils.py`), HOLD-02 asks for `place_order` (`sample_app/orders.py`), and HOLD-04 corrects the README example to the current implementation's output (24.3) instead of duplicating DEV-04's name-only fix. The correction was registered before any development campaign results were collected. See `docs/P2B_COMPLETION_REPORT.md` §3.
- **DEV-10's checkpoint behaviour is not verified.** Its verifier checks the final fix only; whether the agent actually read and verified the checkpoint is not observable from code.
- **DEV-06's multi-file character is thin.** The root cause is in one file; the multi-file aspect is that the symptom appears in another file. A genuinely multi-file bug (a fix spanning two files) is not yet represented.
