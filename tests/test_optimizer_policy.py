import unittest
from agent_optimizer.policy import recommend

class PolicyTests(unittest.TestCase):
    def test_routine(self):
        self.assertEqual(recommend("Fix typo")["recommended_effort"], "low")
    def test_risk_floor(self):
        self.assertEqual(recommend("production migration", usage=99)["recommended_effort"], "high")
        with self.assertRaises(ValueError):
            recommend("security", override="low")
    def test_unknown_host(self):
        r = recommend("implement feature")
        self.assertIsNone(r["host_effort"])
        self.assertFalse(r["runtime_applied"])
    def test_supported(self):
        self.assertEqual(recommend("format", supported=("low",))["host_effort"], "low")
    def test_retry(self):
        self.assertEqual(recommend("fix typo", failures=2)["recommended_effort"], "high")
    def test_context(self):
        self.assertIn("compaction", recommend("feature", occupancy=85)["context_strategy"])
    def test_invalid(self):
        with self.assertRaises(ValueError):
            recommend("feature", occupancy=101)
        with self.assertRaises(ValueError):
            recommend("")
    def test_unknown_usage(self):
        self.assertEqual(recommend("work")["usage_pressure"], "unknown")
    def test_bounded_read(self):
        self.assertEqual(recommend("Identify the purpose of agent_optimizer/policy.py in two sentences")["recommended_effort"], "low")
        self.assertEqual(recommend("Explain security.py")["recommended_effort"], "high")
        self.assertNotEqual(recommend("Explain policy.py and then fix it")["category"], "code_understanding")
    def test_retry_override(self):
        with self.assertRaises(ValueError):
            recommend("fix typo", failures=2, override="low")