import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from agent_optimizer.workflow import prepare, compact_guidance
from agent_optimizer.install import manage
from agent_optimizer.upgrade import managed_install
from agent_optimizer.pilot import retrieval_pilot


class WorkflowUpgradeTests(unittest.TestCase):
    def test_prepare_without_evidence(self):
        with patch('agent_optimizer.workflow.retrieve_memory') as memory:
            r=prepare('fix typo',auto_budget=False)
            self.assertFalse(r['automatic_utility_execution'])
            self.assertFalse(r['executed'])
            memory.assert_not_called()
            self.assertIn('security gates',compact_guidance(r))

    def test_explicit_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'example.py';p.write_text('x=1')
            r=prepare('explain example.py',project=d,evidence=True,auto_budget=False)
            self.assertEqual(r['selected_evidence'][0]['path'],'example.py')
            self.assertFalse(r['host_activation_verified'])

    def test_upgrade_restore(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as s:
            root=Path(d);src=Path(s);(src/'SKILL.md').write_text('version 2')
            manage(root,'codex','install',True)
            dest=root/'.agents/skills/agent-optimizer'
            old=(dest/'SKILL.md').read_bytes()
            self.assertEqual(managed_install(root,'codex','track',True)['status'],'applied')
            with patch('agent_optimizer.upgrade.SKILL',src):
                self.assertEqual(managed_install(root,'codex','upgrade')['status'],'planned')
                self.assertEqual((dest/'SKILL.md').read_bytes(),old)
                self.assertEqual(managed_install(root,'codex','upgrade',True)['status'],'applied')
                self.assertEqual((dest/'SKILL.md').read_text(),'version 2')
                self.assertEqual(managed_install(root,'codex','restore',True)['status'],'applied')
                self.assertEqual((dest/'SKILL.md').read_bytes(),old)

    def test_conflict_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            manage(d,'codex','install',True)
            managed_install(d,'codex','track',True)
            p=Path(d)/'.agents/skills/agent-optimizer/SKILL.md'
            p.write_text('custom')
            with self.assertRaises(ValueError): managed_install(d,'codex','upgrade',True)
            self.assertEqual(p.read_text(),'custom')

    def test_upgrade_record_failure_restores_original(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as s:
            root=Path(d);src=Path(s);(src/'SKILL.md').write_text('version 2')
            manage(root,'codex','install',True)
            managed_install(root,'codex','track',True)
            dest=root/'.agents/skills/agent-optimizer'
            original=(dest/'SKILL.md').read_bytes()
            with patch('agent_optimizer.upgrade.SKILL',src), patch('agent_optimizer.upgrade.write_record',side_effect=OSError('simulated write failure')):
                with self.assertRaises(OSError): managed_install(root,'codex','upgrade',True)
            self.assertEqual((dest/'SKILL.md').read_bytes(),original)
            self.assertFalse((root/'.agent-optimizer/installations/codex/previous').exists())

    def test_restore_record_failure_preserves_upgrade(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as s:
            root=Path(d);src=Path(s);(src/'SKILL.md').write_text('version 2')
            manage(root,'codex','install',True)
            managed_install(root,'codex','track',True)
            dest=root/'.agents/skills/agent-optimizer'
            with patch('agent_optimizer.upgrade.SKILL',src):
                managed_install(root,'codex','upgrade',True)
                with patch('agent_optimizer.upgrade.write_record',side_effect=OSError('simulated write failure')):
                    with self.assertRaises(OSError): managed_install(root,'codex','restore',True)
                self.assertEqual((dest/'SKILL.md').read_text(),'version 2')
                self.assertEqual(managed_install(root,'codex','restore',True)['status'],'applied')

    def test_offline_pilot(self):
        r=retrieval_pilot()
        self.assertTrue(r['all_verified'])
        self.assertEqual(r['model_calls'],0)
        self.assertIsNone(r['token_savings'])