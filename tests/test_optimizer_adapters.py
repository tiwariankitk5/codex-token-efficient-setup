import unittest
from unittest.mock import patch
from agent_optimizer.adapters import adapter,import_provider,AGENT_SKILLS
from agent_optimizer.integrations import inventory
from agent_optimizer.budget import normalized_budget
class AdapterTests(unittest.TestCase):
    def test_generic(self):
        r=adapter("unknown")
        self.assertEqual(r["agent"],"generic")
        self.assertEqual(r["runtime_execution"],"recommendation_only")
    def test_registry(self):
        self.assertEqual(len(AGENT_SKILLS),10)
        for a in AGENT_SKILLS:
            self.assertFalse(adapter(a)["configuration_changed"])
    def test_claude(self):
        r=import_provider("claude",{"type":"result","is_error":False,"usage":{"input_tokens":10,"cache_read_input_tokens":60,"cache_creation_input_tokens":30,"output_tokens":20},"result":"private"})
        self.assertEqual(r["metrics"]["input_tokens"]["value"],100)
        self.assertEqual(r["metrics"]["uncached_input_tokens"]["value"],40)
        self.assertNotIn("private",str(r))
    def test_incomplete(self):
        self.assertFalse(import_provider("claude",{"type":"result","is_error":False,"usage":{"input_tokens":1}})["complete_observation"])
    def test_gemini(self):
        r=import_provider("gemini",{"stats":{"models":{"gemini":{"tokens":{"prompt":100,"candidates":20,"cached":50,"thoughts":4,"total":124}}}}})
        self.assertEqual(r["metrics"]["input_tokens"]["value"],100)
        self.assertIsNone(r["metrics"]["uncached_input_tokens"]["value"])
    def test_gemini_multi(self):
        self.assertFalse(import_provider("gemini",{"stats":{"models":{"a":{},"b":{}}}})["complete_observation"])
    @patch("agent_optimizer.integrations.shutil.which",return_value=None)
    def test_inventory(self,which):
        self.assertTrue(all(not x["installed_on_path"] for x in inventory()["integrations"]))
    def test_budget(self):
        r=normalized_budget([{"kind":"tokens","unit":"tokens","used":90,"limit":100,"observed_at":1000},{"kind":"estimated_cost","unit":"USD","used":100,"limit":1,"observed_at":1000}],1000)
        self.assertEqual(r["pressure_percent"],90)