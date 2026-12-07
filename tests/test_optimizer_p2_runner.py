"""P2A controlled campaign runner tests. Deterministic, no network, no real model calls.

Uses tests/fake_agent.py as the agent, invoked as a real subprocess
with the task on stdin and JSONL on stdout, in a real isolated Git
worktree at the pinned fixture revision. Tests verify the actual
process lifecycle, telemetry ingestion, external verification and
result persistence — not only mocked function return values.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent_optimizer.runner import run_campaign, validate_runner_manifest  # noqa: E402
from agent_optimizer.campaign import load_manifest  # noqa: E402

FAKE_AGENT = ROOT / "tests" / "fake_agent.py"
FIXTURE_REVISION = "a5f81958b5e6fddf71cd725467f1e4ef78162c58"


class FakeAdapter:
    """Adapter that runs the fake agent as a real subprocess."""

    def __init__(self, mode="success_readonly", timeout_safety=5):
        self.mode = mode
        self.calls = 0
        self.last_child_pid = None

    def run(self, *, task, worktree, sandbox, timeout, execution_id, jsonl_path,
            session="single", checkpoint_treatment="CP-00"):
        import os, time
        from agent_optimizer.runner import _popen_kwargs, _terminate_process_group
        self.calls += 1
        # Checkpoint experiments: session A investigates and (CP-01)
        # writes a checkpoint; session B completes the task.
        if session == "a":
            mode = "checkpoint_a" if checkpoint_treatment == "CP-01" else "checkpoint_a_no_write"
        elif session == "b":
            mode = "checkpoint_b"
        else:
            mode = self.mode
        started = time.monotonic()
        try:
            with open(jsonl_path, "w", encoding="utf-8") as out:
                proc = subprocess.Popen(
                    [sys.executable, str(FAKE_AGENT), "--mode", mode],
                    stdin=subprocess.PIPE, stdout=out, stderr=subprocess.PIPE,
                    text=True, encoding="utf-8", cwd=str(worktree),
                    **_popen_kwargs())
                try:
                    _, stderr = proc.communicate(input=task, timeout=timeout)
                except subprocess.TimeoutExpired:
                    # Record any descendant pid the fake agent wrote
                    # before killing the process group.
                    child_file = Path(worktree) / "child.pid"
                    if child_file.is_file():
                        try:
                            self.last_child_pid = int(child_file.read_text().strip())
                        except ValueError:
                            pass
                    _terminate_process_group(proc)
                    _, stderr = proc.communicate()
                    return {"exit_code": None, "timed_out": True,
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "stderr": stderr or ""}
            return {"exit_code": proc.returncode, "timed_out": False,
                    "elapsed_seconds": round(time.monotonic() - started, 3), "stderr": ""}
        except OSError as exc:
            return {"exit_code": None, "timed_out": False, "error": str(exc),
                    "elapsed_seconds": round(time.monotonic() - started, 3)}


def base_manifest(**overrides):
    manifest = {
        "campaign_id": "TEST-CAMPAIGN",
        "experiment_id": "E00",
        "max_model_executions": 2,
        "max_execution_time_seconds": 600,
        "max_retries": 0,
        "allowed_models": ["codex"],
        "allowed_task_ids": ["DEV-01"],
        "stop_conditions": ["all tasks attempted"],
        "agent": "codex",
        "model": "codex",
        "workload": "development",
        "seed": 0,
        "per_task_timeout_seconds": 10,
        "max_concurrency": 1,
        "checkpoint_treatment": "CP-00",
        "repository_revision": FIXTURE_REVISION,
    }
    manifest.update(overrides)
    return manifest


class RunnerTests(unittest.TestCase):
    def test_dry_run_is_default_and_executes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=False)
            self.assertTrue(result["dry_run"])
            self.assertFalse(result["execute"])
            self.assertEqual(result["execution_order"], ["DEV-01"])
            # No results directory contents were created by a dry-run.
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_manifest_with_unknown_field_is_rejected(self):
        manifest = base_manifest()
        manifest["agent_command"] = ["rm", "-rf", "/"]
        result = run_campaign(manifest, results_dir=tempfile.mkdtemp(), authorize=False)
        self.assertFalse(result["valid"])
        self.assertIn("unknown manifest fields", " ".join(result["errors"]))

    def test_unauthorized_task_id_is_rejected_without_execution(self):
        manifest = base_manifest(allowed_task_ids=["DEV-99"])
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter())
            self.assertFalse(result["valid"])

    def test_successful_readonly_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_readonly"))
            self.assertTrue(result["execute"])
            self.assertEqual(result["executions_used"], 1)
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "success")
            self.assertTrue(attempt["verified"])
            self.assertEqual(attempt["sandbox"], "read-only")
            rec = attempt["measurement_record"]
            self.assertEqual(rec["input_tokens"]["value"], 2200)
            self.assertEqual(rec["cached_input_tokens"]["value"], 1700)
            self.assertEqual(rec["uncached_input_tokens"]["value"], 500)
            self.assertEqual(rec["task_id"]["value"], "DEV-01")
            self.assertTrue(rec["verified_task_outcome"]["value"])
            # Worktree was cleaned up (campaign-owned only).
            self.assertFalse(Path(attempt["worktree"]).exists())
            # Results persisted.
            self.assertTrue((Path(tmp) / "campaign_summary.json").is_file())
            self.assertTrue((Path(tmp) / "DEV-01" / "TEST-CAMPAIGN-DEV-01-attempt-1.json").is_file())

    def test_successful_workspace_write_execution(self):
        manifest = base_manifest(allowed_task_ids=["DEV-05"])
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_write"))
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "success")
            self.assertEqual(attempt["sandbox"], "workspace-write")
            self.assertTrue(attempt["verified"])

    def test_incorrect_output_fails_verification_but_is_retained(self):
        manifest = base_manifest(allowed_task_ids=["DEV-05"])
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("incorrect_output"))
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "verification_failed")
            self.assertFalse(attempt["verified"])
            self.assertEqual(result["summary"]["attempts"], 1)
            self.assertEqual(result["summary"]["failures"], 1)
            self.assertIsNone(result["summary"]["cost_per_successful_task"])

    def test_agent_timeout_is_retained(self):
        manifest = base_manifest(per_task_timeout_seconds=1)
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("timeout"))
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "timeout")
            self.assertTrue(attempt["timed_out"])
            self.assertEqual(result["summary"]["timeouts"], 1)

    def test_nonzero_exit_code_is_process_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("fail_exit"))
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "process_failed")
            self.assertEqual(attempt["exit_code"], 3)

    def test_missing_telemetry_is_recorded_not_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("missing_telemetry"))
            attempt = result["attempts"][0]
            self.assertEqual(result["executions_used"], 1)  # slot consumed once
            self.assertIsNotNone(attempt["telemetry_error"])
            self.assertIn("missing telemetry", attempt["telemetry_error"])
            self.assertEqual(attempt["status"], "verification_failed")

    def test_malformed_jsonl_is_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("malformed_jsonl"))
            attempt = result["attempts"][0]
            rec = attempt["measurement_record"]
            self.assertIsNotNone(rec)
            # The malformed line is counted on the record, not silently
            # dropped; totals are unavailable because the observation
            # is incomplete (malformed events make the report invalid).
            self.assertEqual(rec.get("malformed_jsonl_events"), 1)
            self.assertIsNone(rec["input_tokens"]["value"])

    def test_duplicate_jsonl_lines_are_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("duplicate_jsonl"))
            attempt = result["attempts"][0]
            rec = attempt["measurement_record"]
            self.assertGreater(rec.get("duplicate_jsonl_lines", 0), 0)

    def test_counter_reset_fixture_loads(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("counter_reset"))
            attempt = result["attempts"][0]
            self.assertIsNotNone(attempt["measurement_record"])
            self.assertGreater(attempt["measurement_record"].get("duplicate_jsonl_lines", 0), 0)

    def test_exhausted_execution_budget(self):
        manifest = base_manifest(max_model_executions=1,
                                 allowed_task_ids=["DEV-01", "DEV-02"])
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_readonly"))
            self.assertEqual(result["executions_used"], 1)
            statuses = {a["task_id"]: a["status"] for a in result["attempts"]}
            self.assertEqual(len(statuses), 2)
            self.assertIn("not_run", statuses.values())
            self.assertEqual(result["summary"]["attempts"], 2)

    def test_resume_does_not_repeat_completed_executions(self):
        manifest = base_manifest(max_model_executions=1,
                                 allowed_task_ids=["DEV-01", "DEV-02"])
        with tempfile.TemporaryDirectory() as tmp:
            first = run_campaign(manifest, results_dir=tmp, authorize=True,
                                 agent_adapter=FakeAdapter("success_readonly"))
            self.assertEqual(first["executions_used"], 1)
            # Resume with a larger budget: only the remaining task runs.
            manifest2 = base_manifest(max_model_executions=2,
                                      allowed_task_ids=["DEV-01", "DEV-02"])
            second = run_campaign(manifest2, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_readonly"),
                                  resume=True)
            self.assertEqual(second["executions_used"], 2)
            # DEV-01 was already complete; its result is the same one.
            dev01 = [a for a in second["attempts"] if a["task_id"] == "DEV-01"][0]
            self.assertEqual(dev01["status"], "success")

    def test_failed_worktree_creation_is_excluded_without_execution(self):
        from agent_optimizer import runner
        with tempfile.TemporaryDirectory() as tmp:
            # An unresolvable revision cannot create a worktree; no
            # model execution is launched and no slot is consumed.
            ok, reason = runner._create_worktree(
                ROOT, "0000000000000000000000000000000000000000",
                Path(tmp) / "wt")
            self.assertFalse(ok)
            # The revision is rejected before any worktree is created
            # (existence is checked with ^{commit}, because bare
            # rev-parse --verify does not check existence for a raw SHA).
            self.assertIn("revision does not resolve", reason)
            # A manifest whose revision does not match the workload is
            # rejected before any execution.
            manifest = base_manifest(repository_revision="0000000000000000000000000000000000000000")
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_readonly"))
            self.assertFalse(result["valid"])
            self.assertNotIn("attempts", result)

    def test_deterministic_execution_order(self):
        manifest = base_manifest(allowed_task_ids=["DEV-01", "DEV-02", "DEV-03", "DEV-04", "DEV-05"],
                                 max_model_executions=5, seed=42)
        with tempfile.TemporaryDirectory() as tmp:
            r1 = run_campaign(manifest, results_dir=tmp, authorize=False)
            r2 = run_campaign(manifest, results_dir=tmp, authorize=False)
            self.assertEqual(r1["execution_order"], r2["execution_order"])
            self.assertEqual(sorted(r1["execution_order"]),
                             ["DEV-01", "DEV-02", "DEV-03", "DEV-04", "DEV-05"])

    def test_cleanup_failure_is_recorded_not_silent(self):
        from agent_optimizer import runner
        with tempfile.TemporaryDirectory() as tmp:
            # A path without a campaign marker must not be removed.
            victim = Path(tmp) / "not-a-campaign-worktree"
            victim.mkdir()
            ok, reason = runner._remove_worktree(ROOT, victim)
            self.assertFalse(ok)
            self.assertTrue(victim.exists())  # user files preserved
            self.assertIn("campaign marker", reason)

    def test_measurement_records_are_reproducible(self):
        manifest = base_manifest()
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            r1 = run_campaign(manifest, results_dir=tmp1, authorize=True,
                              agent_adapter=FakeAdapter("success_readonly"))
            r2 = run_campaign(manifest, results_dir=tmp2, authorize=True,
                              agent_adapter=FakeAdapter("success_readonly"))
            rec1 = r1["attempts"][0]["measurement_record"]
            rec2 = r2["attempts"][0]["measurement_record"]
            for key in ("input_tokens", "cached_input_tokens", "uncached_input_tokens",
                        "output_tokens", "reasoning_tokens"):
                self.assertEqual(rec1[key], rec2[key])

    def test_fingerprints_and_isolation_are_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(base_manifest(), results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_readonly"))
            attempt = result["attempts"][0]
            self.assertIsNotNone(attempt["fingerprints"]["user_task"])
            self.assertEqual(attempt["fingerprints"]["provider_prompt_prefix"], "unavailable")
            self.assertEqual(attempt["requested_reasoning_effort"], "host_native_default")
            self.assertIsNone(attempt["observed_reasoning_effort"])
            self.assertIn("config_toml", attempt["host_config"])
            self.assertIn("hooks_json", attempt["host_config"])


class P1FixTests(unittest.TestCase):
    def test_feedback_counts_regressions_before_token_comparison(self):
        from agent_optimizer.feedback import evaluate_pairs
        controls = {"task": "t", "revision": "r", "agent": "codex", "model": "m",
                    "agent_version": "v", "starting_state": "s",
                    "verification_id": "v1", "tool_versions": "tv"}
        pairs = []
        for _ in range(20):
            pairs.append({"baseline": dict(controls, success=True, total_tokens=100, input_tokens=80, output_tokens=20, turns=1),
                          "optimized": dict(controls, success=True, total_tokens=90, input_tokens=70, output_tokens=20, turns=1)})
        for _ in range(80):
            pairs.append({"baseline": dict(controls, success=True, total_tokens=100, input_tokens=80, output_tokens=20, turns=1),
                          "optimized": dict(controls, success=False)})
        result = evaluate_pairs(pairs)
        self.assertEqual(result["state"], "DISABLE")
        self.assertEqual(result["correctness_regressions"], 80)
        self.assertEqual(result["optimized_success_rate_percent"], 20.0)

    def test_from_usage_analyzer_refuses_multi_session_sum(self):
        from agent_optimizer.measurement import from_usage_analyzer
        summary = {"sessions_scanned": 3, "sessions_excluded_for_counter_decrease": 0,
                   "latest_cumulative_snapshot_sums": {"input_tokens": 3000, "cached_input_tokens": 1000,
                                                       "output_tokens": 500, "reasoning_output_tokens": 100}}
        rec = from_usage_analyzer(summary)
        self.assertIsNone(rec["input_tokens"]["value"])
        single = {"sessions_scanned": 1, "sessions_excluded_for_counter_decrease": 0,
                  "latest_cumulative_snapshot_sums": {"input_tokens": 1000, "cached_input_tokens": 800,
                                                      "output_tokens": 200, "reasoning_output_tokens": 50}}
        rec2 = from_usage_analyzer(single)
        self.assertEqual(rec2["input_tokens"]["value"], 1000)

    def test_duplicate_jsonl_lines_are_counted(self):
        from agent_optimizer.measurement import load_jsonl_fixture
        loaded = load_jsonl_fixture(ROOT / "tests/fixtures/telemetry/duplicated.jsonl")
        self.assertGreater(loaded["record"].get("duplicate_jsonl_lines", 0), 0)

    def test_verifier_fallback_fails_on_empty_test_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test_empty.py"
            p.write_text("x = 1\n")
            proc = subprocess.run([sys.executable, str(ROOT / "benchmark/verifiers/run_pytest.py"),
                                   "--worktree", tmp, "--test", "test_empty.py"],
                                  capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)

    def test_verifier_fallback_refuses_parameterised_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test_param.py"
            p.write_text("def test_something(value):\n    assert value == 1\n")
            proc = subprocess.run([sys.executable, str(ROOT / "benchmark/verifiers/run_pytest.py"),
                                   "--worktree", tmp, "--test", "test_param.py::test_something"],
                                  capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("requires parameters", proc.stderr)

    def test_fixture_revision_is_resolvable(self):
        # The pinned fixture must resolve to a real commit in THIS
        # checkout — via the local P1 commit, the remote snapshot
        # commit, the benchmark-fixture-v1 ref, or the HEAD fallback
        # gated on the content hash. The old invariant (the local
        # tag/commit resolves) is false in a snapshot-pushed checkout,
        # where history is not preserved; the content hash is the
        # proof that the fixture is the pinned one.
        import json as _json
        from agent_optimizer import runner
        workload = _json.loads((ROOT / "benchmark" / "workload" / "development.json").read_text())
        revision, source = runner.resolve_fixture_revision(workload, ROOT)
        proc = __import__("subprocess").run(
            ["git", "rev-parse", "--verify", revision + "^{commit}"],
            cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, revision)
        self.assertIn(source, ("fixture_revision", "fixture_revision_remote",
                               "fixture_ref", "head_with_matching_content_hash"))
        self.assertEqual(runner.fixture_content_hash(),
                         workload["fixture_content_hash"])

    def test_workspace_write_sandbox_is_explicit(self):
        from agent_optimizer.native import native_plan
        self.assertIn("workspace-write", native_plan("codex", sandbox="workspace-write")["argv"])
        self.assertIn("read-only", native_plan("codex")["argv"])
        with self.assertRaises(ValueError):
            native_plan("codex", sandbox="danger-full-access")


if __name__ == "__main__":
    unittest.main()


class P2BSafetyTests(unittest.TestCase):
    def test_repository_lock_blocks_concurrent_campaign(self):
        import threading
        manifest = base_manifest(max_model_executions=2,
                                 allowed_task_ids=["DEV-01", "DEV-02"])
        results = {}
        with tempfile.TemporaryDirectory() as tmp:
            slow = FakeAdapter("slow")
            def run_first():
                results["first"] = run_campaign(manifest, results_dir=tmp, authorize=True,
                                                agent_adapter=slow)
            thread = threading.Thread(target=run_first)
            thread.start()
            import time as _time
            _time.sleep(0.5)  # first campaign holds the repo lock
            second = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("success_readonly"))
            thread.join()
            self.assertFalse(second["valid"])
            self.assertIn("another campaign is already running", " ".join(second["errors"]))
            self.assertTrue(results["first"]["execute"])

    def test_interrupted_execution_is_not_repeated_on_resume(self):
        manifest = base_manifest(max_model_executions=2,
                                 allowed_task_ids=["DEV-01", "DEV-02"])
        with tempfile.TemporaryDirectory() as tmp:
            # Simulate an interruption: a started marker exists for
            # DEV-01, but no completed result was recorded.
            adapter = FakeAdapter("success_readonly")
            first = run_campaign(base_manifest(max_model_executions=1,
                                               allowed_task_ids=["DEV-01"]),
                                 results_dir=tmp, authorize=True, agent_adapter=adapter)
            self.assertEqual(first["executions_used"], 1)
            # Forge a started-but-incomplete state for DEV-02.
            state_path = Path(tmp) / "campaign_state.json"
            state = json.loads(state_path.read_text())
            state["results"]["DEV-02"] = {
                "status": "started", "execution_reserved": True,
                "execution_id": "TEST-CAMPAIGN-DEV-02-attempt-1",
                "attempt": {"task_id": "DEV-02", "status": "started"}}
            state_path.write_text(json.dumps(state, indent=2))
            calls_before = adapter.calls
            second = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=adapter, resume=True)
            dev02 = [a for a in second["attempts"] if a["task_id"] == "DEV-02"][0]
            self.assertEqual(dev02["status"], "interrupted")
            self.assertIn("not automatically repeated", dev02["reason"])
            self.assertEqual(adapter.calls, calls_before)  # no new model call

    def test_per_task_timeout_is_capped_by_remaining_deadline(self):
        import time as _time
        manifest = base_manifest(max_execution_time_seconds=1,
                                 per_task_timeout_seconds=600)
        with tempfile.TemporaryDirectory() as tmp:
            start = _time.monotonic()
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter("slow"))
            elapsed = _time.monotonic() - start
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "timeout")
            self.assertLess(attempt["timeout_seconds"], 600)
            self.assertLess(elapsed, 10)  # capped by the 1s deadline, not 600s

    def test_timeout_kills_descendant_processes(self):
        import os
        manifest = base_manifest(per_task_timeout_seconds=1)
        with tempfile.TemporaryDirectory() as tmp:
            adapter = FakeAdapter("timeout_spawn_child")
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=adapter)
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "timeout")
            self.assertIsNotNone(adapter.last_child_pid)
            # The descendant process must be dead: the process-group
            # kill (killpg on POSIX, taskkill /T on Windows) kills
            # children too. A plain proc.kill() would have left it
            # running.
            from agent_optimizer.runner import _pid_is_alive
            # SIGKILL/taskkill is asynchronous: the descendant may
            # still be visible for a moment after the group kill, so
            # poll briefly instead of asserting immediately.
            import time as _time
            for _ in range(50):
                if not _pid_is_alive(adapter.last_child_pid):
                    break
                _time.sleep(0.1)
            self.assertFalse(_pid_is_alive(adapter.last_child_pid))
            self.assertLess(attempt["elapsed_seconds"], 10)

    def test_worktree_removal_validates_ownership(self):
        from agent_optimizer import runner
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "worktrees"
            root.mkdir()
            wt = root / "some-worktree"
            wt.mkdir()
            (wt / ".agentoptimizer-campaign-worktree").write_text(
                json.dumps({"campaign_id": "OTHER-CAMPAIGN", "task_id": "DEV-01"}))
            ok, reason = runner._remove_worktree(ROOT, wt, worktree_root=root, campaign_id="TEST-CAMPAIGN")
            self.assertFalse(ok)
            self.assertTrue(wt.exists())
            self.assertIn("another campaign", reason)
            # A path outside the worktree root is refused outright.
            outside = Path(tmp) / "outside"
            outside.mkdir()
            ok, _ = runner._remove_worktree(ROOT, outside, worktree_root=root, campaign_id="TEST-CAMPAIGN")
            self.assertFalse(ok)
            self.assertTrue(outside.exists())

    def test_verifier_integrity_failure_is_recorded(self):
        from agent_optimizer import runner
        result = runner._run_verifier(
            ROOT / "benchmark/verifiers/check_answer.py",
            ROOT / "benchmark/fixtures/sample_repo",
            ["--expected", "sample_app/pricing.py"], "DEV-01",
            answer_path=ROOT / "benchmark/fixtures/sample_repo/README.md",
            expected_hash="0" * 64)
        self.assertIsNone(result["exit_code"])
        self.assertEqual(result.get("verifier_integrity"), "changed")

    def test_campaign_state_is_written_atomically(self):
        from agent_optimizer import runner
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "campaign_state.json"
            runner._write_state(path, {"campaign_id": "X", "results": {}})
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text())["campaign_id"], "X")
            # No temp files left behind.
            self.assertEqual(list(Path(tmp).iterdir()), [path])


class HoldoutCorrectionTests(unittest.TestCase):
    def test_holdout_tasks_are_distinct_from_development(self):
        from agent_optimizer.workload import load_workload, verify_no_overlap
        dev = load_workload("development")
        hold = load_workload("holdout")
        self.assertTrue(verify_no_overlap(dev, hold)["valid"])
        dev_descriptions = {t["description"] for t in dev["tasks"]}
        for task in hold["tasks"]:
            self.assertNotIn(task["description"], dev_descriptions,
                             f"{task['id']} duplicates a development task description")
        by_id = {t["id"]: t for t in hold["tasks"]}
        # HOLD-01 asks for clamp (utils.py), not calculate_total (pricing.py).
        self.assertIn("clamp", by_id["HOLD-01"]["description"])
        self.assertEqual(by_id["HOLD-01"]["verifier_args"], ["--expected", "sample_app/utils.py"])
        # HOLD-02 asks for place_order (orders.py), not reserve_stock (inventory.py).
        self.assertIn("place_order", by_id["HOLD-02"]["description"])
        self.assertEqual(by_id["HOLD-02"]["verifier_args"], ["--expected", "sample_app/orders.py"])
        # HOLD-04 corrects the example output to the current
        # implementation's 24.3 and removes 27.0; DEV-04 only fixes
        # the name and keeps 27.0.
        self.assertIn("24.3", by_id["HOLD-04"]["description"])
        self.assertIn("27.0", by_id["HOLD-04"]["verifier_args"])
        dev04 = next(t for t in dev["tasks"] if t["id"] == "DEV-04")
        self.assertNotEqual(by_id["HOLD-04"]["verifier_args"], dev04["verifier_args"])


class CheckpointExperimentTests(unittest.TestCase):
    def _checkpoint_manifest(self, treatment):
        return base_manifest(campaign_id="TEST-CP",
                             max_model_executions=4,
                             allowed_task_ids=["DEV-10"],
                             checkpoint_treatment=treatment,
                             checkpoint_experiment=True)

    def test_cp01_two_sessions_with_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(self._checkpoint_manifest("CP-01"), results_dir=tmp,
                                  authorize=True, agent_adapter=FakeAdapter())
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "success")
            self.assertEqual(attempt["sessions_launched"], 2)
            self.assertEqual(result["executions_used"], 2)
            self.assertEqual(len(attempt["sessions"]), 2)
            self.assertEqual([s["session"] for s in attempt["sessions"]], ["a", "b"])
            self.assertEqual(attempt["interruption_point"], "after_first_milestone")
            self.assertIsNotNone(attempt["checkpoint_fingerprint"])
            self.assertGreater(attempt["checkpoint_word_count"], 0)
            self.assertLessEqual(attempt["checkpoint_word_count"], 600)
            # Both sessions' telemetry is measured and aggregated.
            self.assertIsNotNone(attempt["measurement_record"])
            self.assertTrue(attempt["verified"])
            # Two separate JSONL files exist.
            self.assertTrue((Path(tmp) / "DEV-10" / "TEST-CP-DEV-10-attempt-1-a.jsonl").is_file())
            self.assertTrue((Path(tmp) / "DEV-10" / "TEST-CP-DEV-10-attempt-1-b.jsonl").is_file())

    def test_cp00_two_sessions_without_new_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(self._checkpoint_manifest("CP-00"), results_dir=tmp,
                                  authorize=True, agent_adapter=FakeAdapter())
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "success")
            self.assertEqual(attempt["sessions_launched"], 2)
            # CP-00 session A writes no checkpoint; the fingerprint is
            # the fixture's own CHECKPOINT.md, not a new one.
            self.assertEqual(attempt["checkpoint_treatment"], "CP-00")
            self.assertTrue(attempt["verified"])
            # Session A's record and session B's record differ: session
            # B did the fix, so its output tokens are the larger ones.
            rec_a = attempt["sessions"][0]["measurement_record"]
            rec_b = attempt["sessions"][1]["measurement_record"]
            self.assertEqual(rec_a["input_tokens"]["value"], 800)
            self.assertEqual(rec_b["input_tokens"]["value"], 1000)

    def test_checkpoint_experiment_needs_two_slots(self):
        manifest = self._checkpoint_manifest("CP-01")
        manifest["max_model_executions"] = 1
        with tempfile.TemporaryDirectory() as tmp:
            result = run_campaign(manifest, results_dir=tmp, authorize=True,
                                  agent_adapter=FakeAdapter())
            attempt = result["attempts"][0]
            self.assertEqual(attempt["status"], "not_run")
            self.assertIn("2 slots", attempt["reason"])
            self.assertEqual(result["executions_used"], 0)


class CrossPlatformSafetyTests(unittest.TestCase):
    def test_lock_fallback_without_fcntl(self):
        # Simulate Windows (no fcntl): hide the fcntl module and use
        # the O_EXCL + PID fallback; release must remove exactly
        # what acquire created.
        import sys
        from agent_optimizer import runner
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / ".git").mkdir(parents=True)
            saved = sys.modules.get("fcntl")
            sys.modules["fcntl"] = None
            try:
                lock = runner._CampaignLock(repo)
                ok, reason = lock.acquire()
                self.assertTrue(ok, reason)
                self.assertTrue(lock.excl_path.is_file())
                second = runner._CampaignLock(repo)
                ok2, _ = second.acquire()
                self.assertFalse(ok2)  # held by a live process
                lock.release()
                self.assertFalse(lock.excl_path.exists())
                third = runner._CampaignLock(repo)
                ok3, _ = third.acquire()
                self.assertTrue(ok3)
                third.release()
            finally:
                if saved is None:
                    sys.modules.pop("fcntl", None)
                else:
                    sys.modules["fcntl"] = saved

    def test_lock_fallback_recovers_stale_lock(self):
        import os as _os, sys
        from agent_optimizer import runner
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / ".git").mkdir(parents=True)
            saved = sys.modules.get("fcntl")
            sys.modules["fcntl"] = None
            try:
                # A lock file from a dead process (a PID that cannot
                # be alive: a very large number is not a real PID).
                excl = repo / ".git" / "agentoptimizer-campaign.lock.excl"
                excl.write_text("999999999")
                lock = runner._CampaignLock(repo)
                ok, reason = lock.acquire()
                self.assertTrue(ok, reason)
                lock.release()
            finally:
                if saved is None:
                    sys.modules.pop("fcntl", None)
                else:
                    sys.modules["fcntl"] = saved

    def test_terminate_process_group_kills_descendants(self):
        import os, subprocess as sp, time as _time
        from agent_optimizer.runner import _popen_kwargs, _terminate_process_group
        with tempfile.TemporaryDirectory() as tmp:
            # The descendant is spawned by the parent (same process
            # group), so a plain proc.kill() on the parent would leave
            # it running. Cross-platform: both processes are this same
            # Python interpreter, not `bash`/`sleep` (absent on Windows).
            import sys as _sys
            from agent_optimizer.runner import _pid_is_alive
            parent = sp.Popen([_sys.executable, "-c",
                               "import subprocess, sys, time; "
                               "p = subprocess.Popen([sys.executable, '-c', "
                               "'import time; time.sleep(30)']); "
                               "open('child.pid', 'w').write(str(p.pid)); p.wait()"],
                              stdout=sp.DEVNULL, stderr=sp.DEVNULL, cwd=tmp,
                              **_popen_kwargs())
            import time as _time
            for _ in range(50):
                if (Path(tmp) / "child.pid").is_file():
                    break
                _time.sleep(0.1)
            child_pid = int((Path(tmp) / "child.pid").read_text().strip())
            _terminate_process_group(parent)
            parent.wait(timeout=5)
            self.assertIsNotNone(parent.poll())
            # The kill is asynchronous: poll briefly for the
            # descendant to actually exit before asserting.
            for _ in range(50):
                if not _pid_is_alive(child_pid):
                    break
                _time.sleep(0.1)
            self.assertFalse(_pid_is_alive(child_pid))

    def test_fixture_hash_ignores_generated_caches(self):
        from agent_optimizer.workload import fixture_content_hash, FIXTURE_FILES
        before = fixture_content_hash()
        pyc = Path(ROOT) / "benchmark" / "fixtures" / "sample_repo" / "sample_app" / "__pycache__" / "zzz_test.pyc"
        try:
            # The __pycache__ directory does not exist in a pristine
            # checkout (it is gitignored); create it so this test
            # does not depend on earlier tests having run the fixture.
            pyc.parent.mkdir(parents=True, exist_ok=True)
            pyc.write_bytes(b"fake bytecode")
            self.assertEqual(fixture_content_hash(), before)
        finally:
            pyc.unlink(missing_ok=True)
        self.assertEqual(len(FIXTURE_FILES), 8)

    def test_resolve_fixture_revision_head_fallback(self):
        from agent_optimizer import runner
        workload = {"fixture_revision": "0123456789abcdef0123456789abcdef01234567",
                    "fixture_revision_remote": "89abcdef0123456789abcdef0123456789abcdef",
                    "fixture_ref": "nonexistent-ref-xyz",
                    "fixture_content_hash": runner.fixture_content_hash()}
        revision, source = runner.resolve_fixture_revision(workload, ROOT)
        self.assertEqual(source, "head_with_matching_content_hash")
        head = runner._git("rev-parse", "HEAD", cwd=ROOT).stdout.strip()
        self.assertEqual(revision, head)

    def test_resolve_fixture_revision_refuses_mismatched_content(self):
        from agent_optimizer import runner
        workload = {"fixture_revision": "0123456789abcdef0123456789abcdef01234567",
                    "fixture_revision_remote": "89abcdef0123456789abcdef0123456789abcdef",
                    "fixture_ref": "nonexistent-ref-xyz",
                    "fixture_content_hash": "0" * 64}
        with self.assertRaises(ValueError):
            runner.resolve_fixture_revision(workload, ROOT)
