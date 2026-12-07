import unittest
from agent_optimizer.skill_pilot import CONTROLS, summarize


def pair(native_tokens=100, skill_tokens=80, native_success=True, skill_success=True):
    controls = {key: "matched" for key in CONTROLS}
    return {
        "native": dict(controls, condition="native", success=native_success,
                       total_tokens=native_tokens),
        "skill": dict(controls, condition="skill", success=skill_success,
                      total_tokens=skill_tokens),
    }


class SkillPilotTests(unittest.TestCase):
    def test_failed_attempts_count(self):
        result = summarize([pair(), pair(skill_tokens=40, skill_success=False)])
        self.assertEqual(result["correctness_regressions"], 1)
        self.assertEqual(result["arms"]["skill"]["metrics"]["total_tokens"]["per_success"], 120)
        self.assertEqual(result["median_token_delta_successful_pairs"], -20)
        self.assertFalse(result["causal_claim"])

    def test_missing_metric_is_not_zero(self):
        result = summarize([pair(skill_tokens=None)])
        self.assertIsNone(result["arms"]["skill"]["metrics"]["total_tokens"]["per_success"])
        self.assertIsNone(result["median_token_delta_successful_pairs"])

    def test_zero_successes(self):
        result = summarize([pair(skill_success=False)])
        self.assertIsNone(result["arms"]["skill"]["metrics"]["total_tokens"]["per_success"])

    def test_controls(self):
        for key in CONTROLS:
            with self.subTest(key=key):
                item = pair()
                item["skill"][key] = "different"
                with self.assertRaises(ValueError):
                    summarize([item])

    def test_invalid_metrics(self):
        for value in (-1, float("nan"), float("inf"), True, "100"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    summarize([pair(skill_tokens=value)])

    def test_invalid_condition_and_outcome(self):
        item = pair()
        item["skill"]["condition"] = "native"
        with self.assertRaises(ValueError):
            summarize([item])
        item = pair()
        item["skill"]["success"] = 1
        with self.assertRaises(ValueError):
            summarize([item])

    def test_improvement_and_no_claim(self):
        result = summarize([pair(native_success=False)])
        self.assertEqual(result["correctness_improvements"], 1)
        self.assertEqual(result["release_gate"], "review_required")
        self.assertIsNone(result["median_token_delta_successful_pairs"])


if __name__ == "__main__":
    unittest.main()
