import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from agent_optimizer.session import session_plan
from agent_optimizer.cache import cache_summary,from_report

class SessionTests(unittest.TestCase):
    def test_related(self):
        with tempfile.TemporaryDirectory() as d:
            r=session_plan(d,relationship="related",occupancy=55,input_tokens=100,cached_input_tokens=80)
            self.assertEqual(r["action"],"continue_related_session")
            self.assertEqual(r["cache"]["cached_input_percent"],80)
            self.assertFalse(r["automatic_action"])
    def test_high_pressure(self):
        with tempfile.TemporaryDirectory() as d:
            r=session_plan(d,relationship="related",occupancy=90)
            self.assertEqual(r["action"],"evaluate_compaction_or_transition")
            self.assertTrue(any("unconfirmed" in s for s in r["steps"]))
    def test_unrelated(self):
        with tempfile.TemporaryDirectory() as d:
            r=session_plan(d,relationship="unrelated",occupancy=10,input_tokens=100,cached_input_tokens=99)
            self.assertEqual(r["action"],"start_fresh_for_unrelated_task")
    def test_unknown_occupancy(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(session_plan(d,relationship="related")["action"],"continue_if_relevant_inspect_occupancy")
    def test_cache_invalid(self):
        for a,b in [(100,101),(-1,0),(True,0),(100,False)]:
            self.assertIsNone(cache_summary(a,b)["cached_input_percent"])
    def test_zero(self):
        self.assertIsNone(cache_summary(0,0)["cached_input_percent"])
        self.assertEqual(cache_summary(0,0)["uncached_input_tokens"],0)
    def test_report(self):
        r=from_report({"telemetry":{"complete_observation":True,"metrics":{"input_tokens":{"value":100,"provenance":"observed"},"cached_input_tokens":{"value":60,"provenance":"observed"}}}})
        self.assertEqual(r["uncached_input_tokens"],40)
        self.assertIsNone(r["request_cache_hit_rate"])
        self.assertIsNone(r["subscription_savings"])
    def test_incomplete(self):
        r=from_report({"complete_observation":False,"metrics":{"input_tokens":{"value":100,"provenance":"observed"}}})
        self.assertIsNone(r["uncached_input_tokens"])