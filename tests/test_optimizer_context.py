import unittest
import json
from datetime import datetime,timezone
from agent_optimizer.context import context_policy,inspect_lines

NOW=1800000000
def event(info,stamp=NOW):
    return json.dumps({"timestamp":datetime.fromtimestamp(stamp,timezone.utc).isoformat(),"type":"event_msg","payload":{"type":"token_count","info":info}})
class ContextTests(unittest.TestCase):
    def test_thresholds(self):
        for p,strategy in [(49,"continue"),(50,"limit optional additions"),(70,"evaluate compaction"),(85,"evaluate compaction or checkpoint transition")]:
            self.assertEqual(context_policy(p)["strategy"],strategy)
    def test_unknown(self):
        self.assertIsNone(context_policy()["occupancy_percent"])
    def test_reserve(self):
        r=context_policy(capacity=1000,used=650,reserve=400)
        self.assertEqual(r["unreserved_headroom_tokens"],0)
        self.assertIn("transition",r["strategy"])
    def test_invalid(self):
        for args in ({"occupancy":float("nan")},{"capacity":100,"used":101},{"thresholds":(80,70,90)},{"reserve":-1},{"capacity":100,"used":20,"occupancy":80}):
            with self.assertRaises(ValueError):
                context_policy(**args)
    def test_historical_not_current(self):
        r=inspect_lines([event({"model_context_window":1000,"last_token_usage":{"total_tokens":250},"total_token_usage":{"total_tokens":999999}})],NOW)
        self.assertEqual(r["historical_request"]["occupancy_percent"],25)
        self.assertIsNone(r["current_occupancy_percent"])
    def test_cumulative_only(self):
        r=inspect_lines([event({"model_context_window":1000,"total_token_usage":{"total_tokens":500}})],NOW)
        self.assertIsNone(r["historical_request"])
    def test_compaction_and_stale(self):
        row=event({"model_context_window":1000,"last_token_usage":{"total_tokens":900}})
        self.assertEqual(inspect_lines([row,'{"type":"compacted","payload":{}}'],NOW)["status"],"compacted_since_measurement")
        self.assertEqual(inspect_lines([row],NOW+901)["status"],"stale_or_future")
    def test_newer_missing(self):
        rows=[event({"model_context_window":1000,"last_token_usage":{"total_tokens":900}},NOW-1),event({"model_context_window":1000})]
        self.assertIsNone(inspect_lines(rows,NOW)["historical_request"])