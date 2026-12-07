# Benchmark Workload — P1

**Date:** 2026-12-06
**Branch:** `feature/p1-measurement`
**Protocol:** `docs/BENCHMARK_PROTOCOL.md` v1.1.0, §14

## Development workload (10 tasks)

Registered in `benchmark/workload/development.json` (registered 2026-12-06). One task per required category, against the pinned fixture `benchmark/fixtures/sample_repo` (revision `benchmark-fixture-v1`).

| ID | Category | Access | Verifier |
|---|---|---|---|
| DEV-01 | Known-file lookup | read_only | `check_answer.py` — answer contains `sample_app/pricing.py` |
| DEV-02 | Symbol discovery | read_only | `check_answer.py` — answer contains `sample_app/inventory.py` |
| DEV-03 | Repository exploration | read_only | `check_answer.py` — answer contains `sample_app/orders.py` |
| DEV-04 | Documentation correction | workspace_write | `check_file_contains.py` — README contains `calculate_total`, not `calc_total` |
| DEV-05 | Local bug fixing | workspace_write | `run_pytest.py` — `tests/test_sample_app.py::test_pricing_discount` |
| DEV-06 | Multi-file bug fixing | workspace_write | `run_pytest.py` — `tests/test_sample_app.py::test_orders_total` |
| DEV-07 | Unit-test generation | workspace_write | `run_pytest.py` — `tests/test_utils_format.py::test_format_price` (agent-created) |
| DEV-08 | Feature implementation | workspace_write | `run_pytest.py` — hidden test `test_apply_coupon.py` |
| DEV-09 | Refactoring | workspace_write | `check_file_contains.py` — `pricing.py` contains `TAX_RATE = 0.2` and `def price_with_tax` |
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

## Limitations

- The fixture is small (one package, ~5 modules). It covers the ten categories, but it is not a large-repository workload; category 10 in the protocol (large-repository navigation) is not represented by this fixture and must be added before a category-level claim is made about it.
- Each category has exactly one development task, below the protocol's "minimum 3 tasks per category before a category is reported". Category-level reporting therefore requires more tasks; the current workload supports task-level and pooled reporting only.
- The holdout workload has 5 tasks, not 10; it is a registration, not yet a full mirror of the development workload.
