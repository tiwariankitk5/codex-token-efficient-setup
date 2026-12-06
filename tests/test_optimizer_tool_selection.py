import unittest
from unittest.mock import patch
from agent_optimizer.tool_selection import tool_plan, detect_tools, PROFILES, task_guidance
from agent_optimizer.policy import recommend

class ToolSelectionTests(unittest.TestCase):
    def test_profiles(self):
        self.assertEqual(set(PROFILES),{"coding","repository_navigation","testing","debugging","research","database","infrastructure","deployment","security_review"})
        for profile in PROFILES:
            r=tool_plan("work",recommend("work"),profile=profile,capabilities={})
            self.assertTrue(r["required_capabilities"])
            self.assertTrue(r["authorization_requirements"])
            self.assertFalse(r["runtime_tool_filter_applied"])
    def test_navigation(self):
        t="Identify the purpose of agent_optimizer/policy.py in two sentences"
        r=tool_plan(t,recommend(t),capabilities={"rg":{"installed_on_path":True},"serena":{"installed_on_path":True}})
        self.assertEqual(r["profile"],"repository_navigation")
        self.assertIn("rg",r["optional_available_candidates"])
        self.assertNotIn("serena",r["optional_available_candidates"])
    def test_security_priority(self):
        r=tool_plan("production migration",recommend("production migration"),capabilities={})
        self.assertEqual(r["profile"],"security_review")
    def test_rtk_opt_in(self):
        c={"rtk":{"installed_on_path":True}}
        for opt in (True,False):
            r=tool_plan("run tests",recommend("run tests"),capabilities=c,allow_rtk=opt)
            self.assertEqual("rtk" in r["optional_available_candidates"],opt)
    def test_pressure(self):
        r=tool_plan("debug failure",recommend("debug failure",usage=99),capabilities={})
        self.assertIn("defer",r["strategy"])
        self.assertFalse(r["configuration_changed"])
    def test_schema(self):
        self.assertIsNone(tool_plan("work",{},capabilities={})["schema_overhead"]["observed_tokens"])
        self.assertEqual(tool_plan("work",{},capabilities={},schema_tokens=30)["schema_overhead"]["observed_tokens"],30)
        with self.assertRaises(ValueError):
            tool_plan("work",{},capabilities={},schema_tokens=-1)
    @patch("agent_optimizer.tool_selection.shutil.which",return_value=None)
    def test_fallback(self,which):
        r=tool_plan("find symbol",{},capabilities=detect_tools())
        self.assertEqual(r["optional_available_candidates"],[])
        self.assertIn("native",r["fallback"])
    def test_database(self):
        r=tool_plan("inspect database schema",recommend("inspect database schema"),capabilities={})
        self.assertEqual(r["profile"],"database")
        self.assertIn("authorization",r["authorization_requirements"]["database_client"])
    def test_high_risk_override(self):
        r=tool_plan("production migration",recommend("production migration"),profile="coding",capabilities={})
        self.assertEqual(r["profile"],"security_review")
    def test_sanitize_and_guidance(self):
        r=tool_plan("find symbol",{},capabilities={"serena":{"host_available":True,"secret":"private"},"unknown":{"host_available":True}})
        self.assertIn("serena",r["optional_available_candidates"])
        self.assertNotIn("private",str(r))
        self.assertNotIn("unknown",r["availability"])
        self.assertIn("approvals",task_guidance(r))
    def test_host_documentation_not_verification(self):
        r=tool_plan("work",{},capabilities={},agent="codex")
        self.assertIn("enabled_tools",r["host_controls"]["allowlists"])
        self.assertFalse(r["host_controls_runtime_verified"])
        self.assertFalse(r["runtime_tool_filter_applied"])