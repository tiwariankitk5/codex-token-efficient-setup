"""Deterministic offline regression tests for the reproducible baseline.

Issue #2: the baseline must stay offline, stdlib-only and deterministic.
These tests are regression heuristics for that property: they catch an
accidental introduction of a network import, a third-party dependency,
or nondeterministic behaviour. They are NOT proof of offline execution
and NOT proof of the absence of unsafe subprocess behaviour (see
docs/THREAT_MODEL.md §6). A subprocess can be unsafe with shell=False,
and a program can reach the network without importing the blacklisted
modules; PATH executables and child processes remain trust boundaries.
"""
import ast
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_NETWORK_MODULES = {"urllib", "requests", "socket", "http", "httpx", "aiohttp"}


def _iter_source_files():
    for base in ("agent_optimizer", "tools", "tests"):
        for path in sorted((ROOT / base).rglob("*.py")):
            yield path


class BaselineOfflineTests(unittest.TestCase):
    def test_no_network_imports(self):
        """No baseline module imports a blacklisted network library.

        Heuristic only: it does not prove the baseline never reaches
        the network (see the module docstring).
        """
        offenders = []
        for path in _iter_source_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                for name in names:
                    if name in FORBIDDEN_NETWORK_MODULES:
                        offenders.append(f"{path.relative_to(ROOT)}: {name}")
        self.assertEqual(offenders, [])

    def test_stdlib_only(self):
        """The runtime uses only the standard library (plus its own package)."""
        stdlib = sys.stdlib_module_names
        # Own modules: the package and tools directories themselves, so
        # intra-package imports (e.g. `from policy import ...` inside
        # agent_optimizer/) are not mistaken for third-party imports.
        own = {"agent_optimizer", "tools", "usage_analyzer"}
        for base in ("agent_optimizer", "tools"):
            own |= {p.stem for p in (ROOT / base).glob("*.py")}
        offenders = []
        for path in _iter_source_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                for name in names:
                    if name not in stdlib and name not in own:
                        offenders.append(f"{path.relative_to(ROOT)}: {name}")
        self.assertEqual(offenders, [])

    def test_policy_recommend_is_deterministic(self):
        """The deterministic controller returns identical results for identical inputs."""
        from agent_optimizer.policy import recommend
        first = recommend("fix a typo", failures=0)
        for _ in range(5):
            self.assertEqual(recommend("fix a typo", failures=0), first)
        self.assertEqual(
            recommend("refactor the payment module", failures=2),
            recommend("refactor the payment module", failures=2))

    def test_cli_help_runs_offline(self):
        """The CLI starts and prints help with no network and no model call."""
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "agent_optimizer", "--help"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("AgentOptimizer", proc.stdout)
        self.assertEqual(proc.stderr, "")

    def test_no_shell_true_in_tree(self):
        """No subprocess call in the baseline passes shell=True.

        Checked on the AST (a call with a `shell` keyword set to True),
        not by string search, so this test's own docstring does not
        trip the guard. Heuristic only: shell=False does not by itself
        make a subprocess call safe (see the module docstring).
        """
        offenders = []
        for path in _iter_source_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
