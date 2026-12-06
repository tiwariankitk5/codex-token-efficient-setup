import unittest
from agent_optimizer.benchmark import compare_runs
class BenchmarkTests(unittest.TestCase):
    def test_comparison(self):
        a=dict(task="a",revision="r",agent="codex",model="m",agent_version="v",success=True,total_tokens=100)
        b=dict(a,total_tokens=80)
        self.assertEqual(compare_runs(a,b)["deltas"]["total_tokens"]["reduction_percent"],20)
        self.assertFalse(compare_runs(a,b)["causal_claim"])
        with self.assertRaises(ValueError):
            compare_runs(a,dict(b,revision="other"))
        self.assertFalse(compare_runs(a,dict(b,success=False))["comparable_success"])