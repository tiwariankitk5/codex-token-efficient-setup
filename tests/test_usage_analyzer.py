import json
import tempfile
import unittest
from pathlib import Path
from tools.usage_analyzer import analyze, summarize

def snapshot(i, c, o, r):
    return {"type":"event_msg","payload":{"type":"token_count","info":{
        "total_token_usage":{"input_tokens":i,"cached_input_tokens":c,
         "output_tokens":o,"reasoning_output_tokens":r,"total_tokens":i+o},
        "last_usage_includes_reasoning":True,"model_context_window":1000},
        "rate_limits":{"primary":{"used_percent":12,"secret":"never export"}}}}

class UsageTests(unittest.TestCase):
    def report(self, events):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sample.jsonl"
            p.write_text("\n".join(json.dumps(e) for e in events)+"\ninvalid\n", encoding="utf-8")
            return analyze(p)

    def test_cumulative_not_summed(self):
        r = self.report([snapshot(100, 80, 10, 5), snapshot(200, 160, 20, 8), snapshot(200, 160, 20, 8)])
        self.assertEqual(r["usage"]["total_tokens"], 220)
        self.assertEqual(r["uncached_input_tokens"], 40)
        self.assertEqual(r["cached_input_percent"], 80)
        self.assertEqual(r["malformed_records"], 1)
        self.assertNotIn("secret", json.dumps(r))
        self.assertEqual(summarize([r])["latest_cumulative_snapshot_sums"]["total_tokens"], 220)

    def test_reset_excluded(self):
        r = self.report([snapshot(200, 100, 20, 8), snapshot(10, 5, 2, 1)])
        self.assertEqual(r["counter_decreases"], 1)
        self.assertIsNone(summarize([r])["latest_cumulative_snapshot_sums"]["total_tokens"])

    def test_invalid_cached(self):
        r = self.report([snapshot(10, 20, 2, 1)])
        self.assertIsNone(r["uncached_input_tokens"])

    def test_tool_dedup_and_privacy(self):
        call = {"type":"response_item","payload":{"type":"custom_tool_call","call_id":"private-id","input":"secret prompt"}}
        r = self.report([call, call, snapshot(10, 5, 2, 1)])
        self.assertEqual(r["tool_calls_observed"], 1)
        self.assertNotIn("private-id", json.dumps(r))
        self.assertNotIn("secret prompt", json.dumps(r))

    def test_missing_usage(self):
        r = self.report([])
        self.assertIsNone(r["usage"]["input_tokens"])
        self.assertIsNone(summarize([r])["latest_cumulative_snapshot_sums"]["input_tokens"])

    def test_partial_snapshot_does_not_hide_decrease(self):
        partial = snapshot(200, 100, 20, 8)
        del partial["payload"]["info"]["total_token_usage"]["input_tokens"]
        r = self.report([snapshot(200, 100, 20, 8), partial, snapshot(150, 100, 20, 8)])
        self.assertEqual(r["counter_decreases"], 1)
        self.assertIsNone(summarize([r])["latest_cumulative_snapshot_sums"]["total_tokens"])

    def test_invalid_cache_not_masked_by_valid_session(self):
        invalid = self.report([snapshot(10, 20, 2, 1)])
        valid = self.report([snapshot(100, 30, 10, 2)])
        r = summarize([invalid, valid])
        self.assertEqual(r["sessions_with_invalid_cache_count"], 1)
        self.assertIsNone(r["uncached_input_tokens"])
        self.assertIsNone(r["cached_input_percent"])

    def test_malformed_event_type_does_not_abort(self):
        for kind in ([], {}, None, 123):
            with self.subTest(kind=kind):
                r = self.report([{"type":"response_item","payload":{"type":kind}}, snapshot(100,80,10,5)])
                self.assertEqual(r["usage"]["total_tokens"], 110)

if __name__ == "__main__":
    unittest.main()