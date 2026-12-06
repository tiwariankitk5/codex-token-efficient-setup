import unittest
from agent_optimizer.orchestrator import optimize
from agent_optimizer.normalized import normalize,metric
from agent_optimizer.efficiency import execution_policy
class UnifiedTests(unittest.TestCase):
    def test_simple(self):
        r=optimize("Explain policy.py",agent="codex",supported=("low",),auto_budget=False)
        self.assertEqual(r["decision"]["recommended_effort"],"low")
        self.assertEqual(r["memory_budget_chars"],0)
        self.assertFalse(r["executed"])
    def test_risk(self):
        r=optimize("production migration",usage=99,failures=2)
        self.assertEqual(r["decision"]["recommended_effort"],"high")
        self.assertEqual(r["execution_policy"]["retry"]["automatic_retries"],0)
        self.assertTrue(r["execution_policy"]["required_checks_preserved"])
    def test_missing(self):
        r=normalize({"input_tokens":metric(100,"observed"),"private":"secret"})
        self.assertIsNone(r["metrics"]["output_tokens"]["value"])
        self.assertNotIn("secret",str(r))
    def test_invalid(self):
        r=normalize({"input_tokens":metric(True,"observed"),"context_occupancy":metric(101,"observed"),"output_tokens":metric(4,"invented")})
        self.assertEqual(len(r["invalid_fields"]),3)
    def test_reset(self):
        self.assertIsNone(normalize({"input_tokens":metric(100,"observed")},counter_reset=True)["metrics"]["input_tokens"]["value"])
    def test_no_inferred_cache(self):
        r=normalize({"input_tokens":metric(100,"observed"),"cached_input_tokens":metric(50,"observed")})
        self.assertIsNone(r["metrics"]["uncached_input_tokens"]["value"])
    def test_unrelated(self):
        self.assertEqual(optimize("implement feature",relationship="unrelated")["memory_budget_chars"],0)
    def test_override(self):
        with self.assertRaises(ValueError): optimize("security",override="low")