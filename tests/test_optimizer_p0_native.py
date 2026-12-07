"""P0 regression and safety tests.

Deterministic only. No model calls, no network, no paid benchmarks.
These tests pin the P0 native-first defaults:

- native execution adds no optimizer prompt content;
- default commands do not discover session budgets;
- optional integrations stay disabled unless explicitly enabled;
- experimental features (classifier, tool selection, memory, prepare,
  effort overrides) remain accessible behind explicit interfaces;
- permissions and sandbox restrictions are preserved;
- missing telemetry is reported unavailable, never fabricated;
- unverified runtime capabilities are reported as unverified.
"""
import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from agent_optimizer.config import DEFAULTS, load_config
from agent_optimizer.integrations import inventory
from agent_optimizer.launcher import run_task
from agent_optimizer.native import is_native_prompt, native_plan, native_prompt
from agent_optimizer.normalized import metric, normalize
from agent_optimizer.orchestrator import optimize
from agent_optimizer.policy import recommend
from agent_optimizer.runtime import launch_plan
from agent_optimizer.tool_selection import tool_plan
from agent_optimizer.workflow import compact_guidance, prepare

ROOT = Path(__file__).resolve().parent.parent


class NativePromptTests(unittest.TestCase):
    def test_prompt_is_task_verbatim(self):
        task = "fix typo; echo unsafe"
        self.assertEqual(native_prompt(task), task)
        self.assertTrue(is_native_prompt(native_prompt(task), task))
        self.assertFalse(is_native_prompt(task + "\n\nAgentOptimizer advisory", task))

    def test_native_plan_has_no_effort_override(self):
        plan = native_plan("codex")
        self.assertEqual(plan["mode"], "native")
        self.assertEqual(plan["reasoning_control"], "host_native_default")
        self.assertNotIn("model_reasoning_effort", " ".join(plan["argv"] or []))
        self.assertFalse(plan["optimizer_guidance_added"])
        self.assertEqual(plan["added_prompt_characters"], 0)
        self.assertEqual(plan["integrations_activated"], [])

    def test_native_plan_benchmark_control_is_separate(self):
        ordinary = native_plan("codex")
        control = native_plan("codex", benchmark_control=True)
        self.assertEqual(control["mode"], "benchmark_control")
        self.assertNotEqual(ordinary["argv"], control["argv"])
        self.assertIn("--ephemeral", control["argv"])
        self.assertIn("--ignore-user-config", control["argv"])
        self.assertFalse(control["optimizer_guidance_added"])

    def test_launch_plan_none_is_native(self):
        plan = launch_plan("codex", None)
        self.assertEqual(plan["mode"], "native")
        self.assertEqual(plan["reasoning_control"], "host_native_default")

    def test_launch_plan_explicit_effort_is_labelled_override(self):
        plan = launch_plan("codex", "high")
        self.assertEqual(plan["mode"], "experimental_effort_override")
        self.assertEqual(plan["reasoning_control"], "explicit_override_requested_unverified")


class NativeRunTests(unittest.TestCase):
    @patch("agent_optimizer.launcher.subprocess.run")
    def test_default_run_is_native_and_discovers_no_budget(self, run):
        with patch("agent_optimizer.orchestrator.discover") as discover:
            result = run_task("codex", "fix typo")
            discover.assert_not_called()
        self.assertEqual(result["mode"], "native")
        self.assertEqual(result["prompt"], "fix typo")
        self.assertEqual(result["added_prompt_characters"], 0)
        self.assertFalse(result["optimizer_guidance_added"])
        self.assertFalse(result["budget_discovery"])
        self.assertFalse(result["executed"])
        run.assert_not_called()

    @patch("agent_optimizer.launcher.subprocess.run")
    def test_default_run_rejects_guidance_and_budget_flags(self, run):
        with self.assertRaises(ValueError):
            run_task("codex", "fix typo", tool_guidance=True)
        with self.assertRaises(ValueError):
            run_task("codex", "fix typo", auto_budget=True)

    @patch("agent_optimizer.launcher.native_executable", return_value="codex.exe")
    @patch("agent_optimizer.launcher.subprocess.run")
    @patch("agent_optimizer.launcher.subprocess.Popen")
    def test_native_execution_sends_task_verbatim_on_stdin(self, popen, run, which):
        run.return_value = SimpleNamespace(returncode=0, stdout="--sandbox --json")
        child = MagicMock()
        child.stdout = StringIO(
            '{"type":"turn.started"}\n'
            '{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":60,"output_tokens":12}}\n')
        child.wait.return_value = 0
        popen.return_value.__enter__.return_value = child
        task = "fix typo; echo unsafe"
        result = run_task("codex", task, execute=True)
        argv = popen.call_args.args[0]
        self.assertIn("--sandbox", argv)
        self.assertIn("read-only", argv)
        self.assertIn("--json", argv)
        self.assertNotIn("model_reasoning_effort", " ".join(argv))
        self.assertNotIn(task, argv)
        child.stdin.write.assert_called_once_with(task)
        self.assertIsNone(result["decision"]["runtime_applied"])
        self.assertFalse(result["decision"]["runtime_override_sent"])

    @patch("agent_optimizer.launcher.native_executable", return_value="codex.cmd")
    @patch("agent_optimizer.launcher.subprocess.run")
    def test_native_execution_refuses_shell_shim(self, run, which):
        with self.assertRaises(ValueError):
            run_task("codex", "fix typo", execute=True)
        run.assert_not_called()

    def test_experimental_mode_remains_accessible(self):
        result = run_task("codex", "fix typo", mode="experimental", supported=("low",))
        self.assertEqual(result["mode"], "experimental")
        self.assertFalse(result["executed"])
        # The preserved experimental path still produces guidance text
        # when explicitly requested, via compact_guidance.
        self.assertIn("advisory", compact_guidance(result))


class DefaultsTests(unittest.TestCase):
    def test_config_defaults_disable_budget_discovery(self):
        self.assertFalse(DEFAULTS["auto_budget"])
        self.assertFalse(DEFAULTS["tool_guidance"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text("{}")
            self.assertFalse(load_config(p)["auto_budget"])

    @patch("agent_optimizer.orchestrator.discover")
    def test_optimize_default_discovers_no_budget(self, discover):
        discover.side_effect = AssertionError("budget discovery must not run by default")
        result = optimize("fix typo")
        self.assertFalse(result["budget_discovery"])
        self.assertEqual(result["budget"]["source"], "unavailable")
        discover.assert_not_called()

    @patch("agent_optimizer.workflow.optimize")
    def test_prepare_default_discovers_no_budget(self, mock_optimize):
        mock_optimize.return_value = optimize("fix typo", auto_budget=False)
        prepare("fix typo")
        self.assertFalse(mock_optimize.call_args.kwargs.get("auto_budget", True))

    def test_integrations_disabled_by_default(self):
        result = inventory()
        self.assertEqual(result["automatic_activation"], "disabled")
        self.assertFalse(result["automatic_install"])
        self.assertFalse(result["configuration_changed"])
        for item in result["integrations"]:
            self.assertFalse(item["enabled_by_optimizer"])
            self.assertFalse(item["auto_enabled"])
            self.assertEqual(item["activation"], "explicit_opt_in_only")
            self.assertFalse(item["host_connection_verified"])

    def test_tool_plan_applies_no_filter(self):
        plan = tool_plan("fix typo", recommend("fix typo"))
        self.assertFalse(plan["runtime_tool_filter_applied"])
        self.assertFalse(plan["host_controls_runtime_verified"])
        self.assertFalse(plan["configuration_changed"])
        self.assertFalse(plan["rtk_opt_in"])
        self.assertEqual(plan["automatic_activation"], "disabled")


class SeparationTests(unittest.TestCase):
    def test_quota_occupancy_and_history_are_separate(self):
        r = recommend("production migration", usage=99, occupancy=75)
        self.assertEqual(r["quota_pressure"], "critical")
        self.assertEqual(r["quota_used_percent"], 99)
        self.assertEqual(r["context_occupancy_percent"], 75)
        self.assertEqual(r["context_occupancy_status"], "observed")
        self.assertIsNone(r["historical_token_usage_percent"])
        self.assertEqual(r["historical_token_usage_status"], "unavailable")

    def test_unavailable_occupancy_stays_unavailable(self):
        r = recommend("fix typo")
        self.assertIsNone(r["context_occupancy_percent"])
        self.assertEqual(r["context_occupancy_status"], "unavailable")
        self.assertEqual(r["reasoning_control"], "host_native_default")
        self.assertIsNone(r["host_effort"])

    def test_orchestrator_does_not_merge_resource_pressure_into_quota(self):
        r = optimize("fix typo", usage=50, auto_budget=False,
                     resource_observations=[{"kind": "subscription_percent", "unit": "percent",
                                             "used": 90, "limit": 100, "observed_at": 1780000000}])
        # resource_observations use a fixed old timestamp in this test;
        # the point under test is the separation of fields, which holds
        # regardless of whether the observation is in-window.
        self.assertIn("quota", r)
        self.assertIn("context_occupancy", r)
        self.assertIn("historical_token_usage", r)
        self.assertEqual(r["historical_token_usage"]["status"], "unavailable")
        self.assertEqual(r["quota"]["used_percent"], 50)


class MeasurementTests(unittest.TestCase):
    def test_missing_telemetry_is_not_fabricated(self):
        r = normalize({})
        for field in ("input_tokens", "output_tokens", "total_tokens", "context_occupancy"):
            self.assertIsNone(r["metrics"][field]["value"])
            self.assertEqual(r["metrics"][field]["provenance"], "unavailable")
        self.assertIn("reasoning_accounting", r)
        self.assertIn("task_attribution", r)

    def test_reasoning_is_not_added_to_total(self):
        # Host reports output 20 including reasoning 10; total must be
        # input + output (30), not input + output + reasoning (40).
        r = normalize({
            "input_tokens": metric(10, "observed"),
            "output_tokens": metric(20, "observed"),
            "reasoning_output_tokens": metric(10, "observed"),
            "total_tokens": metric(30, "observed"),
        })
        self.assertEqual(r["metrics"]["total_tokens"]["value"], 30)
        self.assertEqual(r["metrics"]["reasoning_output_tokens"]["value"], 10)

    def test_usage_analyzer_labels_attribution_unavailable(self):
        from tools.usage_analyzer import summarize
        report = {
            "usage": {"input_tokens": 100, "cached_input_tokens": 60,
                      "output_tokens": 12, "reasoning_output_tokens": 0,
                      "total_tokens": 112, "cache_write_input_tokens": 0},
            "uncached_input_tokens": 40, "cached_input_percent": 60.0,
            "counter_decreases": 0, "tool_calls_observed": 1,
            "task_start_events": 1, "malformed_records": 0,
        }
        out = summarize([report])
        self.assertEqual(out["task_attribution"], "unavailable")
        self.assertIn("reasoning_accounting", out)

    def test_task_measure_labels_attribution_and_no_double_count(self):
        from tools.task_measure import compare
        before = {"captured_at": "2026-12-06T00:00:00+00:00", "files": {}, "unreadable_files": 0}
        after = {"captured_at": "2026-12-06T00:01:00+00:00", "files": {}, "unreadable_files": 0}
        out = compare(before, after)
        self.assertEqual(out["task_attribution"], "unavailable_when_concurrent_or_new_files")
        self.assertIn("never added to token counts", out["elapsed_seconds_vs_tokens"])


class InstructionOverheadTests(unittest.TestCase):
    def test_skill_and_template_are_smaller_than_pre_p0(self):
        skill = (ROOT / "skills/agent-optimizer/SKILL.md").read_text(encoding="utf-8")
        template = (ROOT / "templates/AGENTS.md").read_text(encoding="utf-8")
        # Pre-P0 sizes measured on main 6fcf8298: SKILL 4193 chars,
        # AGENTS 1157 chars. P0 must reduce both.
        self.assertLess(len(skill), 4193)
        self.assertLess(len(template), 1157)
        self.assertLess(len(skill), 3000)

    def test_skill_has_no_mandatory_prepare_call(self):
        skill = (ROOT / "skills/agent-optimizer/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("call `python -m agent_optimizer prepare", skill)
        self.assertIn("native", skill.lower())

    def test_template_has_no_optional_integration_defaults(self):
        template = (ROOT / "templates/AGENTS.md").read_text(encoding="utf-8")
        for name in ("Caveman", "Ponytail", "Serena", "RTK"):
            self.assertNotIn(name, template)

    def test_benchmark_protocol_is_frozen_and_versioned(self):
        doc = (ROOT / "docs/BENCHMARK_PROTOCOL.md").read_text(encoding="utf-8")
        # P0 froze 1.0.0; P1 amended it to 1.1.0; P2A to 1.2.0; P2B
        # to 1.3.0 and the ChatGPT-review follow-up to 1.3.1, each
        # with a changelog entry. The version must be explicit and
        # the history must retain 1.0.0, 1.1.0, 1.2.0 and 1.3.0.
        self.assertIn("Version:** 1.3.1", doc)
        self.assertIn("**1.0.0 — 2026-12-06.**", doc)
        self.assertIn("**1.1.0 — 2026-12-06 (P1).**", doc)
        self.assertIn("**1.2.0 — 2026-12-06 (P2A).**", doc)
        self.assertIn("**1.3.0 — 2026-12-06 (P2B).**", doc)
        self.assertIn("2026-12-06", doc)
        self.assertIn("smoke test only", doc)
        self.assertIn("20 comparable successful pairs", doc)


class VerificationGateTests(unittest.TestCase):
    """P0 verification gate regressions (2026-12-06).

    V1: native execution with an explicit effort must keep --sandbox
    read-only and --json. V2: benchmark-control isolation must be
    recorded exactly as verified from `codex exec --help`, and must
    report requested != effective where no flags exist. V3: optimizer
    integration metadata must not be mistaken for host deactivation.
    """

    def test_native_effort_keeps_sandbox_and_json(self):
        plan = native_plan("codex", "high")
        self.assertIn("--sandbox", plan["argv"])
        self.assertIn("read-only", plan["argv"])
        self.assertIn("--json", plan["argv"])
        self.assertIn("--config", plan["argv"])
        self.assertEqual(plan["reasoning_control"],
                         "explicit_override_requested_unverified")

    def test_native_effort_plus_benchmark_control_keeps_both(self):
        plan = native_plan("codex", "high", benchmark_control=True)
        self.assertTrue(plan["benchmark_control_effective"])
        self.assertIn("--sandbox", plan["argv"])
        self.assertIn("--json", plan["argv"])
        self.assertIn("--ignore-user-config", plan["argv"])
        self.assertIn("--ephemeral", plan["argv"])

    def test_native_effort_run_preview_keeps_sandbox_and_json(self):
        result = run_task("codex", "fix typo", mode="native", effort="high")
        self.assertIn("--sandbox", result["plan"]["argv"])
        self.assertIn("--json", result["plan"]["argv"])
        self.assertEqual(result["prompt"], "fix typo")

    def test_benchmark_control_isolation_is_narrow_and_recorded(self):
        plan = native_plan("codex", benchmark_control=True)
        self.assertEqual(plan["isolation"]["isolates"],
                         ["user_config_toml", "execpolicy_rules",
                          "session_persistence"])
        self.assertIn("agents_md", plan["isolation"]["does_not_isolate"])
        self.assertIn("installed_skills",
                      plan["isolation"]["does_not_isolate"])
        self.assertIn("hooks_json", plan["isolation"]["does_not_isolate"])
        self.assertFalse(plan["host_integrations_disabled"])
        self.assertFalse(plan["project_instructions_disabled"])

    def test_benchmark_control_ineffective_for_claude(self):
        plan = native_plan("claude", benchmark_control=True)
        self.assertTrue(plan["benchmark_control_requested"])
        self.assertFalse(plan["benchmark_control_effective"])
        self.assertEqual(plan["mode"], "native")
        self.assertIsNone(plan["isolation"])

    def test_integration_metadata_is_not_host_deactivation(self):
        inv = inventory()
        self.assertEqual(inv["host_integration_state"],
                         "unknown; optimizer does not change host configuration")
        self.assertFalse(inv["host_integrations_disabled_by_optimizer"])
        self.assertFalse(inv["configuration_changed"])

    def test_launch_plan_effort_argv_is_not_complete_execution_argv(self):
        plan = launch_plan("codex", "high")
        self.assertFalse(plan["complete_execution_argv"])


if __name__ == "__main__":
    unittest.main()
