import json
import unittest
from agent_optimizer.live import LiveUsage

class LiveTests(unittest.TestCase):
    def test_metrics_and_privacy(self):
        p=LiveUsage()
        p.feed('{"type":"turn.started"}')
        p.feed('{"type":"item.completed","item":{"text":"private content"}}')
        p.feed(json.dumps({"type":"turn.completed","usage":{"input_tokens":200,"cached_input_tokens":150,"output_tokens":10}}))
        r=p.report()
        self.assertEqual(r["metrics"]["uncached_input_tokens"]["value"],50)
        self.assertIsNone(r["metrics"]["reasoning_output_tokens"]["value"])
        self.assertNotIn("private content",str(r))
        self.assertIsNone(r["quota_used_percent"])
    def test_duplicate(self):
        p=LiveUsage()
        p.feed('{"type":"turn.started"}')
        line='{"type":"turn.completed","usage":{"input_tokens":100}}'
        p.feed(line)
        p.feed(line)
        self.assertFalse(p.report()["complete_observation"])
        self.assertIsNone(p.report()["metrics"]["input_tokens"]["value"])
    def test_invalid_cache(self):
        p=LiveUsage()
        p.feed('{"type":"turn.started"}')
        p.feed('{"type":"turn.completed","usage":{"input_tokens":10,"cached_input_tokens":15}}')
        self.assertIsNone(p.report()["metrics"]["uncached_input_tokens"]["value"])
    def test_failed_and_malformed(self):
        p=LiveUsage()
        p.feed('broken json')
        p.feed('{"type":"turn.started"}')
        p.feed('{"type":"turn.failed"}')
        self.assertEqual(p.report()["failed_turns"],1)
        self.assertFalse(p.report()["complete_observation"])