import unittest
import tempfile
import json
from pathlib import Path
from agent_optimizer.discovery import discover_integrations
from agent_optimizer.feedback import evaluate_pairs
from agent_optimizer.config import load_config
class ReleaseTests(unittest.TestCase):
    def test_discovery_privacy(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/".mcp.json").write_text(json.dumps({"mcpServers":{"context-mode":{"command":"npx","args":["context-mode"],"env":{"TOKEN":"very-private-secret"}}}}))
            r=discover_integrations(root,root)
            self.assertIn({"source":"claude_project","status":"configured"},r["evidence"]["context-mode"])
            self.assertNotIn("very-private-secret",str(r))
    def test_feedback(self):
        a=dict(task="t",revision="r",agent="codex",model="m",agent_version="v",starting_state="clean",verification_id="tests",tool_versions="v",success=True,total_tokens=100)
        b=dict(a,total_tokens=80)
        self.assertEqual(evaluate_pairs([{"baseline":a,"optimized":b}])["state"],"INSUFFICIENT_EVIDENCE")
        self.assertEqual(evaluate_pairs([{"baseline":a,"optimized":dict(b,success=False)}])["state"],"DISABLE")
    def test_config(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"config.json";p.write_text('{"memory_max_chars":2000}')
            self.assertEqual(load_config(p)["memory_max_chars"],2000)
            p.write_text('{"sandbox":"unsafe"}')
            with self.assertRaises(ValueError): load_config(p)