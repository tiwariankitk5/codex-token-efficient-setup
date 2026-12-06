import tempfile
import unittest
from pathlib import Path
from agent_optimizer.install import manage
from agent_optimizer.runtime import launch_plan, probe
from agent_optimizer.checkpoint import inspect_checkpoint
from agent_optimizer.redundancy import repeated

class Components(unittest.TestCase):
    def test_install(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            dest=root/".agents/skills/agent-optimizer"
            self.assertEqual(manage(root,"codex","install")["status"],"planned")
            self.assertFalse(dest.exists())
            self.assertEqual(manage(root,"codex","install",True)["status"],"applied")
            self.assertEqual(manage(root,"codex","install",True)["status"],"already_installed")
            self.assertEqual(manage(root,"codex","rollback",True)["status"],"applied")
            self.assertFalse(dest.exists())
    def test_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            manage(d,"codex","install",True)
            p=Path(d)/".agents/skills/agent-optimizer/SKILL.md"
            p.write_text("custom")
            with self.assertRaises(ValueError):
                manage(d,"codex","uninstall",True)
            self.assertEqual(p.read_text(),"custom")
    def test_unknown(self):
        self.assertFalse(probe("unknown")["installed"])
        self.assertIsNone(launch_plan("unknown","high")["argv"])
    def test_plan(self):
        self.assertIn("model_reasoning_effort=xhigh",launch_plan("codex","extra_high")["argv"])
        self.assertFalse(launch_plan("codex","high")["executed"])
    def test_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(inspect_checkpoint(d)["status"],"missing")
            p=Path(d)/"docs"
            p.mkdir()
            (p/"PROGRESS.md").write_text("word "*601)
            self.assertEqual(inspect_checkpoint(d)["status"],"prune")
    def test_repeated(self):
        a={"kind":"read","state":"a","operation":"secret"}
        b=dict(a,state="b")
        result=repeated([a,a,b])
        self.assertEqual(result["potential_repetitions"],1)
        self.assertNotIn("secret",str(result))