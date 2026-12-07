"""P1 measurement infrastructure tests. Deterministic only.

No model calls, no network, no paid benchmarks. Covers:
- unified telemetry (P1.1): no invented values, no double-counting,
  cumulative snapshots never summed, pricing requires a versioned table
- cache-aware instrumentation (P1.2): separate fingerprints, provider
  prefix unavailable, per-turn cache observations
- native control configuration (P1.3): ordinary vs benchmark-control
  vs experimental, no optimizer instructions, unknown host behaviour
- workload (P1.4): 10 development tasks, holdout disjoint and registered
- statistics (P1.6): failures retained, cost per success, 3 pairs smoke
  only, 20 pairs provisional minimum
- campaign planner (P1.7): dry-run only, manifest validation, no launch
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent_optimizer.measurement import (  # noqa: E402
    build_record, deduplicate_snapshots, estimate_cost, from_live_usage,
    load_jsonl_fixture)
from agent_optimizer.fingerprints import fingerprint_inputs, per_turn_cache  # noqa: E402
from agent_optimizer.live import LiveUsage  # noqa: E402
from agent_optimizer.control import control_config  # noqa: E402
from agent_optimizer.workload import (  # noqa: E402
    CATEGORIES, load_workload, validate_workload, verify_no_overlap)
from agent_optimizer.statistics import compare_arms, summarize_attempts, sample_size_guidance  # noqa: E402
from agent_optimizer.campaign import plan_campaign, load_manifest  # noqa: E402
from agent_optimizer.feedback import evaluate_pairs  # noqa: E402


def _attempt(task_id, success, cost=None, tokens=None, latency=10.0, **kw):
    a = {"task_id": task_id, "success": success, "cost": cost,
         "tokens": tokens, "latency_seconds": latency,
         "cached_input_tokens": kw.get("cached", 0),
         "uncached_input_tokens": kw.get("uncached", 0),
         "output_tokens": kw.get("output", 0),
         "reasoning_tokens": kw.get("reasoning", 0),
         "tool_calls": 1, "retries": 0, "verified": success,
         "correctness": success, "security": True, "timeout": False}
    a.update(kw)
    return a


class MeasurementTests(unittest.TestCase):
    def test_missing_values_are_unavailable_never_invented(self):
        rec = build_record(task_id="DEV-01")
        self.assertIsNone(rec["model"]["value"])
        self.assertEqual(rec["model"]["provenance"], "unavailable")
        self.assertIsNone(rec["input_tokens"]["value"])
        self.assertFalse(rec["data_completeness"]["complete"])
        self.assertIn("model", rec["data_completeness"]["missing_fields"])

    def test_uncached_is_derived_and_cached_never_added(self):
        rec = build_record(input_tokens=1000, cached_input_tokens=800)
        self.assertEqual(rec["uncached_input_tokens"]["value"], 200)
        self.assertEqual(rec["uncached_input_tokens"]["provenance"], "derived")
        self.assertIsNone(rec["total_tokens"]["value"])  # reasoning inclusion unknown

    def test_cached_exceeding_input_is_unavailable(self):
        rec = build_record(input_tokens=100, cached_input_tokens=200)
        self.assertIsNone(rec["uncached_input_tokens"]["value"])
        # cached itself is recorded as observed; the derived uncached is unavailable
        self.assertEqual(rec["cached_input_tokens"]["value"], 200)

    def test_reasoning_never_added_to_total(self):
        # reasoning included in output: total = input + output only
        rec = build_record(input_tokens=1000, output_tokens=200,
                           reasoning_tokens=50, reasoning_included_in_output=True)
        self.assertEqual(rec["total_tokens"]["value"], 1200)
        # reasoning NOT included: total = input + output + reasoning
        rec2 = build_record(input_tokens=1000, output_tokens=200,
                            reasoning_tokens=50, reasoning_included_in_output=False)
        self.assertEqual(rec2["total_tokens"]["value"], 1250)

    def test_from_live_usage_valid_fixture(self):
        loaded = load_jsonl_fixture(ROOT / "tests/fixtures/telemetry/valid.jsonl")
        rec = loaded["record"]
        self.assertEqual(rec["input_tokens"]["value"], 2200)
        self.assertEqual(rec["cached_input_tokens"]["value"], 1700)
        self.assertEqual(rec["uncached_input_tokens"]["value"], 500)
        self.assertEqual(rec["output_tokens"]["value"], 500)
        self.assertEqual(rec["reasoning_tokens"]["value"], 110)
        self.assertEqual(loaded["malformed"], 0)

    def test_malformed_fixture_counts_malformed_never_drops_silently(self):
        loaded = load_jsonl_fixture(ROOT / "tests/fixtures/telemetry/malformed.jsonl")
        self.assertGreater(loaded["malformed"], 0)
        self.assertEqual(loaded["live_report"]["completed_turns"], 1)

    def test_partial_fixture_leaves_missing_fields_unavailable(self):
        loaded = load_jsonl_fixture(ROOT / "tests/fixtures/telemetry/partial.jsonl")
        rec = loaded["record"]
        self.assertIsNone(rec["reasoning_tokens"]["value"])
        self.assertIsNone(rec["cache_write_input_tokens"]["value"])

    def test_duplicated_fixture_is_visible_not_hidden(self):
        # Two identical turns in the JSONL: LiveUsage reports both.
        # Naive summation would double-count; per-turn de-duplication
        # by (session_id, turn_index) is the record-level guard.
        loaded = load_jsonl_fixture(ROOT / "tests/fixtures/telemetry/duplicated.jsonl")
        self.assertEqual(loaded["live_report"]["completed_turns"], 2)
        self.assertEqual(loaded["record"]["input_tokens"]["value"], 2000)

    def test_deduplicate_cumulative_snapshots_never_summed(self):
        records = [
            {"record_id": "s1", "session_id": "sess", "cumulative": True, "input_tokens": 1000},
            {"record_id": "s2", "session_id": "sess", "cumulative": True, "input_tokens": 1500},
        ]
        out = deduplicate_snapshots(records)
        self.assertEqual([r["record_id"] for r in out["records"]], ["s2"])
        self.assertEqual(len(out["excluded"]), 1)

    def test_deduplicate_duplicate_turns(self):
        records = [
            {"record_id": "t1", "session_id": "sess", "turn_index": 0, "input_tokens": 100},
            {"record_id": "t2", "session_id": "sess", "turn_index": 0, "input_tokens": 100},
            {"record_id": "t3", "session_id": "sess", "turn_index": 1, "input_tokens": 50},
        ]
        out = deduplicate_snapshots(records)
        self.assertEqual([r["record_id"] for r in out["records"]], ["t1", "t3"])
        self.assertEqual(len(out["excluded"]), 1)

    def test_deduplicate_counter_reset_excludes_earlier(self):
        records = [
            {"record_id": "a", "session_id": "sess", "turn_index": 0, "input_tokens": 5000},
            {"record_id": "b", "session_id": "sess", "turn_index": 1, "input_tokens": 200, "counter_reset": True},
            {"record_id": "c", "session_id": "sess", "turn_index": 2, "input_tokens": 100},
        ]
        out = deduplicate_snapshots(records)
        self.assertEqual([r["record_id"] for r in out["records"]], ["b", "c"])
        self.assertEqual(len(out["excluded"]), 1)

    def test_estimate_cost_requires_versioned_pricing(self):
        rec = build_record(input_tokens=1000, cached_input_tokens=200,
                           output_tokens=100, reasoning_tokens=10,
                           reasoning_included_in_output=True)
        self.assertEqual(estimate_cost(rec, {})["provenance"], "unavailable")
        pricing = {"version": "test-pricing-2026-12-06", "currency": "USD",
                   "source": "test", "as_of": "2026-12-06",
                   "input_per_million": 1.0, "cached_input_per_million": 0.5,
                   "output_per_million": 2.0}
        est = estimate_cost(rec, pricing)
        self.assertEqual(est["provenance"], "estimated")
        # (800*1 + 200*0.5 + 100*2)/1e6 = 0.0011
        self.assertAlmostEqual(est["value"], 0.0011)

    def test_estimate_cost_refuses_unknown_reasoning_inclusion(self):
        rec = build_record(input_tokens=1000, cached_input_tokens=0,
                           output_tokens=100, reasoning_tokens=10)
        pricing = {"version": "v1", "currency": "USD", "source": "test",
                   "as_of": "2026-12-06", "input_per_million": 1.0,
                   "cached_input_per_million": 0.5, "output_per_million": 2.0,
                   "reasoning_per_million": 3.0}
        self.assertEqual(estimate_cost(rec, pricing)["provenance"], "unavailable")


class FingerprintTests(unittest.TestCase):
    def test_fingerprints_are_separate(self):
        fp = fingerprint_inputs(task="fix typo",
                                instruction_files=[ROOT / "templates/AGENTS.md"],
                                checkpoint_content="checkpoint text",
                                repository_revision="benchmark-fixture-v1")
        self.assertIsNotNone(fp["user_task"])
        self.assertNotEqual(fp["user_task"], fp["checkpoint_content"])
        self.assertIn(str(ROOT / "templates/AGENTS.md"), fp["instruction_files"])
        self.assertEqual(fp["repository_revision"], "benchmark-fixture-v1")

    def test_provider_prefix_is_unavailable_not_a_fingerprint(self):
        fp = fingerprint_inputs(task="x")
        self.assertEqual(fp["provider_prompt_prefix"], "unavailable")
        self.assertIn("does not expose", fp["provider_prompt_prefix_reason"])

    def test_per_turn_cache_observations(self):
        usage = LiveUsage()
        for line in (ROOT / "tests/fixtures/telemetry/valid.jsonl").read_text().splitlines():
            usage.feed(line)
        obs = per_turn_cache(usage)
        self.assertEqual(obs["turns_total"], 2)
        self.assertEqual(obs["turns_with_cache_observation"], 2)
        self.assertEqual(obs["turns"][0]["uncached_input_tokens"]["value"], 200)
        self.assertEqual(obs["provider_prompt_prefix"], "unavailable")
        self.assertEqual(obs["cache_invalidation_events"]["provenance"], "unavailable")


class ControlTests(unittest.TestCase):
    def test_ordinary_native_control_adds_nothing(self):
        cfg = control_config("codex", mode="ordinary_native", task="fix typo")
        self.assertEqual(cfg["mode"], "ordinary_native")
        self.assertEqual(cfg["optimizer_guidance_added"], False)
        self.assertEqual(cfg["added_prompt_characters"], 0)
        self.assertEqual(cfg["optimizer_instructions"], [])
        self.assertEqual(cfg["argv"], ["codex", "exec", "--sandbox", "read-only", "--json", "-"])
        self.assertEqual(cfg["effective_host_config"]["host_integration_state"],
                         "unknown; optimizer does not change host configuration")

    def test_benchmark_control_is_separate_from_ordinary_native(self):
        ordinary = control_config("codex", mode="ordinary_native")
        control = control_config("codex", mode="benchmark_control")
        self.assertNotEqual(ordinary["argv"], control["argv"])
        self.assertIn("--ignore-user-config", control["argv"])
        self.assertIsNotNone(control["isolation"])
        self.assertIsNone(ordinary["isolation"])

    def test_native_control_rejects_explicit_effort(self):
        with self.assertRaises(ValueError):
            control_config("codex", mode="ordinary_native", effort="high")

    def test_experimental_mode_is_not_a_control(self):
        cfg = control_config("codex", mode="experimental")
        self.assertIsNone(cfg["experiment_id"])


class WorkloadTests(unittest.TestCase):
    def test_development_workload_has_all_ten_categories(self):
        data = load_workload("development")
        self.assertEqual(validate_workload(data, name="development"), [])
        self.assertEqual(len(data["tasks"]), 10)
        self.assertEqual({t["category"] for t in data["tasks"]}, set(CATEGORIES))
        self.assertEqual(len({t["id"] for t in data["tasks"]}), 10)

    def test_holdout_is_registered_before_development_results(self):
        data = load_workload("holdout")
        self.assertEqual(validate_workload(data, name="holdout"), [])
        self.assertEqual(data.get("registered"), "2026-12-06")
        self.assertEqual(data.get("status"), "holdout_not_used")
        self.assertGreaterEqual(len(data["tasks"]), 1)

    def test_holdout_and_development_are_disjoint(self):
        dev = load_workload("development")
        hold = load_workload("holdout")
        result = verify_no_overlap(dev, hold)
        self.assertTrue(result["valid"])
        self.assertEqual(result["overlap"], [])

    def test_verifiers_fail_on_fixture_and_pass_on_golden(self):
        worktree = ROOT / "benchmark/fixtures/sample_repo"
        script = ROOT / "benchmark/verifiers/run_pytest.py"
        fail = subprocess.run([sys.executable, str(script), "--worktree", str(worktree),
                               "--test", "tests/test_sample_app.py::test_pricing_discount"],
                              capture_output=True, text=True)
        self.assertNotEqual(fail.returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            import shutil
            copy = Path(tmp) / "repo"
            shutil.copytree(worktree, copy)
            pricing = copy / "sample_app/pricing.py"
            pricing.write_text(pricing.read_text().replace(
                "    discounted = subtotal * (1 - discount)\n    return round(discounted * (1 - discount), 2)",
                "    return round(subtotal * (1 - discount), 2)"))
            ok = subprocess.run([sys.executable, str(script), "--worktree", str(copy),
                                 "--test", "tests/test_sample_app.py::test_pricing_discount"],
                                capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

    def test_check_answer_verifier(self):
        script = ROOT / "benchmark/verifiers/check_answer.py"
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("see sample_app/pricing.py\n")
            answer = f.name
        ok = subprocess.run([sys.executable, str(script), "--answer", answer,
                             "--expected", "sample_app/pricing.py"], capture_output=True)
        self.assertEqual(ok.returncode, 0)
        bad = subprocess.run([sys.executable, str(script), "--answer", answer,
                              "--expected", "sample_app/orders.py"], capture_output=True)
        self.assertNotEqual(bad.returncode, 0)


class StatisticsTests(unittest.TestCase):
    def test_failures_are_retained_in_cost_per_success(self):
        # 2 successes cost 1 each, 1 failure cost 10: cost per success = 12/2 = 6
        attempts = [_attempt("A", True, cost=1, tokens=100),
                    _attempt("B", True, cost=1, tokens=100),
                    _attempt("C", False, cost=10, tokens=1000)]
        summary = summarize_attempts(attempts)
        self.assertEqual(summary["attempts"], 3)
        self.assertEqual(summary["successes"], 2)
        self.assertEqual(summary["cost_per_successful_task"], 6)
        self.assertEqual(summary["tokens_per_successful_task"], 600)

    def test_cost_per_success_undefined_with_zero_successes(self):
        summary = summarize_attempts([_attempt("A", False, cost=5, tokens=100)])
        self.assertIsNone(summary["cost_per_successful_task"])
        self.assertIn("zero successes", summary["cost_per_successful_task_reason"])

    def test_three_pairs_are_smoke_test_only(self):
        base = [_attempt(f"T{i}", True, cost=10, tokens=100) for i in range(3)]
        treat = [_attempt(f"T{i}", True, cost=9, tokens=90) for i in range(3)]
        result = compare_arms(base, treat)
        self.assertEqual(result["comparable_successful_pairs"], 3)
        self.assertIn("smoke_test_only", result["evidence"])
        self.assertFalse(result["promotion"])

    def test_twenty_pairs_are_provisional_minimum_not_sufficient(self):
        base = [_attempt(f"T{i}", True, cost=10, tokens=100) for i in range(20)]
        treat = [_attempt(f"T{i}", True, cost=9, tokens=90) for i in range(20)]
        result = compare_arms(base, treat)
        self.assertEqual(result["comparable_successful_pairs"], 20)
        self.assertIn("provisional_minimum_met", result["evidence"])
        self.assertFalse(result["promotion"])

    def test_bootstrap_ci_is_deterministic_and_clustered(self):
        base = [_attempt(f"T{i}", True, cost=10, tokens=100) for i in range(5)]
        treat = [_attempt(f"T{i}", True, cost=9, tokens=90) for i in range(5)]
        r1 = compare_arms(base, treat)
        r2 = compare_arms(base, treat)
        self.assertEqual(r1["paired_cost_bootstrap_ci_clustered_by_task"],
                         r2["paired_cost_bootstrap_ci_clustered_by_task"])
        self.assertEqual(r1["paired_cost_bootstrap_ci_clustered_by_task"]["mean"], -1)

    def test_quality_non_inferiority_blocks_on_regression(self):
        base = [_attempt("A", True, cost=10, tokens=100),
                _attempt("B", True, cost=10, tokens=100)]
        treat = [_attempt("A", True, cost=9, tokens=90, correctness=False),
                 _attempt("B", True, cost=9, tokens=90)]
        result = compare_arms(base, treat)
        self.assertFalse(result["quality_non_inferiority"]["non_inferior"])
        self.assertTrue(result["quality_non_inferiority"]["correctness_regression"])

    def test_sample_size_guidance(self):
        guide = sample_size_guidance(observed_std=2.0, practical_effect=1.0)
        self.assertGreater(guide["pairs_required"], 0)
        self.assertIsNone(sample_size_guidance(observed_std=0, practical_effect=1.0)["pairs_required"])

    def test_feedback_requires_twenty_pairs_for_conditional(self):
        # Build 3 valid matched pairs with a reduction: must NOT be CONDITIONAL now.
        from agent_optimizer.benchmark import compare_runs  # noqa: F401
        pairs = []
        for i in range(3):
            controls = {"task": "t", "revision": "r", "agent": "codex",
                        "model": "m", "agent_version": "v",
                        "starting_state": "s", "verification_id": "v1",
                        "tool_versions": "tv"}
            base = dict(controls, success=True, total_tokens=100, input_tokens=80,
                        output_tokens=20, turns=1)
            opt = dict(controls, success=True, total_tokens=90, input_tokens=70,
                       output_tokens=20, turns=1)
            pairs.append({"baseline": base, "optimized": opt})
        self.assertEqual(evaluate_pairs(pairs)["state"], "INSUFFICIENT_EVIDENCE")
        self.assertIn("Smoke test only", evaluate_pairs(pairs)["reason"])


class CampaignTests(unittest.TestCase):
    def test_baseline_manifest_is_a_valid_dry_run(self):
        plan = load_manifest(ROOT / "benchmark/campaigns/baseline-dry-run.json")
        self.assertTrue(plan["valid"])
        self.assertTrue(plan["dry_run"])
        self.assertFalse(plan["execute"])
        self.assertEqual(plan["limits"]["max_model_executions"], 10)
        self.assertEqual(len(plan["limits"]["allowed_task_ids"]), 10)
        self.assertIn("unmeasurable", plan["limits"]["monetary_budget_status"])

    def test_holdout_manifest_is_a_valid_dry_run(self):
        plan = load_manifest(ROOT / "benchmark/campaigns/holdout-dry-run.json")
        self.assertTrue(plan["valid"])
        self.assertEqual(plan["limits"]["max_model_executions"], 5)

    def test_invalid_manifest_is_reported_not_launched(self):
        plan = plan_campaign({"campaign_id": "x"})
        self.assertFalse(plan["valid"])
        self.assertTrue(plan["errors"])
        self.assertFalse(plan["execute"])

    def test_campaign_never_launches_a_model(self):
        plan = load_manifest(ROOT / "benchmark/campaigns/baseline-dry-run.json")
        self.assertFalse(plan["execute"])
        self.assertTrue(plan["requires_inspection_before_execution"])


if __name__ == "__main__":
    unittest.main()
