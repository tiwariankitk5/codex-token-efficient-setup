import unittest
from unittest.mock import patch
from types import SimpleNamespace
from io import StringIO
from unittest.mock import MagicMock
from agent_optimizer.launcher import run_task

class LauncherTests(unittest.TestCase):
    @patch("agent_optimizer.launcher.subprocess.run")
    def test_preview(self, run):
        self.assertFalse(run_task("codex","fix typo")["executed"])
        run.assert_not_called()

    @patch("agent_optimizer.launcher.subprocess.run")
    def test_unknown_effort(self, run):
        with self.assertRaises(ValueError):
            run_task("codex","fix typo",execute=True)
        run.assert_not_called()

    @patch("agent_optimizer.launcher.native_executable",return_value="codex.cmd")
    @patch("agent_optimizer.launcher.subprocess.run")
    def test_shim(self, run, which):
        with self.assertRaises(ValueError):
            run_task("codex","fix typo",supported=("low",),execute=True)
        run.assert_not_called()

    @patch("agent_optimizer.launcher.native_executable",return_value="codex.exe")
    @patch("agent_optimizer.launcher.subprocess.run")
    @patch("agent_optimizer.launcher.subprocess.Popen")
    def test_native(self, popen, run, which):
        run.return_value=SimpleNamespace(returncode=0,stdout="--config --sandbox --json")
        child=MagicMock()
        child.stdout=StringIO('{"type":"turn.started"}\n{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":60,"output_tokens":12}}\n')
        child.wait.return_value=0
        popen.return_value.__enter__.return_value=child
        task="fix typo; echo unsafe"
        result=run_task("codex",task,supported=("low",),execute=True)
        self.assertTrue(result["executed"])
        self.assertIn("read-only",popen.call_args.args[0])
        self.assertIn("--json",popen.call_args.args[0])
        child.stdin.write.assert_called_once_with(task)
        self.assertNotIn(task,popen.call_args.args[0])
        self.assertTrue(result["plan"]["executed"])
        self.assertIsNone(result["decision"]["runtime_applied"])
        self.assertEqual(result["telemetry"]["metrics"]["uncached_input_tokens"]["value"],40)