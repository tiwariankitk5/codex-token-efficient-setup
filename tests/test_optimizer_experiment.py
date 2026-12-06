import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import subprocess
from agent_optimizer.experiment import manifest, fixture, verify, execute_arm, run_experiment, compare_controlled, FLAGS, fingerprint, verification_reason

class ExperimentTests(unittest.TestCase):
    def test_plan_no_model(self):
        with patch("agent_optimizer.experiment.subprocess.run") as run:
            r=run_experiment("gpt-test",pairs=3)
            self.assertEqual(r["manifest"]["order"],["AB","BA","AB"])
            self.assertEqual(r["manifest"]["maximum_model_runs"],6)
            self.assertFalse(r["executed"])
            run.assert_not_called()
    def test_validation(self):
        for kwargs in ({"pairs":4},{"timeout":0},{"effort":"invalid"}):
            with self.assertRaises(ValueError): manifest("gpt-test",**kwargs)
        with self.assertRaises(ValueError): manifest("--bad")
    def test_fixture(self):
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            self.assertEqual(fixture(Path(a)),fixture(Path(b)))
    def test_verifier(self):
        self.assertTrue(verify(3,'{"path":"module_3.py","line":1,"value":32}'))
        self.assertFalse(verify(3,'{"path":"module_3.py","line":true,"value":32}'))
        self.assertFalse(verify(3,'{"path":"module_3.py","line":1,"value":33}'))
    @patch("agent_optimizer.experiment.subprocess.run")
    def test_arm(self,run):
        events=[{"type":"turn.started"},{"type":"item.completed","item":{"type":"agent_message","text":'{"path":"module_3.py","line":1,"value":32}'}},{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":60,"output_tokens":20}}]
        run.return_value=SimpleNamespace(returncode=0,stdout="\n".join(map(json.dumps,events)))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); fixture(root)
            r=execute_arm("codex",root,3,"gpt-test","low",False,30)
        self.assertTrue(r["success"])
        self.assertEqual(r["total_tokens"],120)
        self.assertEqual(r["uncached_input_tokens"],40)
        self.assertIn("--sandbox",run.call_args.args[0])
        self.assertNotIn("module_3.py",str(r))
    @patch("agent_optimizer.experiment.subprocess.run",side_effect=subprocess.TimeoutExpired("codex",10))
    def test_timeout(self,run):
        r=execute_arm("codex",Path("."),3,"gpt-test","low",False,10)
        self.assertEqual(r["status"],"timeout")
        self.assertFalse(r["success"])
        self.assertIsNone(r["total_tokens"])

    @patch('agent_optimizer.experiment.probe',return_value={'version':'test'})
    @patch('agent_optimizer.experiment.native_executable',return_value='codex')
    @patch('agent_optimizer.experiment.subprocess.run')
    def test_full_pair_controls(self,run,native,probe):
        calls=[]
        def fake(args,**kw):
            if '--help' in args: return SimpleNamespace(returncode=0,stdout=' '.join(FLAGS))
            calls.append((args,kw['input'],fingerprint(kw['cwd'])))
            task=int(kw['input'].split('helper_')[1].split()[0])
            events=[{'type':'turn.started'},{'type':'item.completed','item':{'type':'agent_message','text':json.dumps({'path':f'module_{task}.py','line':1,'value':task*7+11})}},{'type':'turn.completed','usage':{'input_tokens':100,'cached_input_tokens':0,'output_tokens':10}}]
            return SimpleNamespace(returncode=0,stdout='\n'.join(map(json.dumps,events)))
        run.side_effect=fake
        r=run_experiment('gpt-test',pairs=2,execute=True)
        self.assertEqual(len(calls),4)
        for i in (0,2):
            self.assertEqual(calls[i][0],calls[i+1][0])
            self.assertEqual(calls[i][2],calls[i+1][2])
        self.assertTrue(calls[1][1].startswith(calls[0][1]))
        self.assertTrue(calls[2][1].startswith(calls[3][1]))
        for pair in r['pairs']:
            a,b=pair['baseline'],pair['optimized']
            self.assertTrue(pair['comparison']['comparable_success'])
            self.assertNotEqual(a['submitted_prompt_digest'],b['submitted_prompt_digest'])
            with self.assertRaises(ValueError): compare_controlled(a,dict(b,requested_effort='high'))
            with self.assertRaises(ValueError): compare_controlled(a,dict(b,starting_state='different'))
            with self.assertRaises(ValueError): compare_controlled(a,dict(b,treatment='native'))

    def test_unexpected_file_detected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); original=fixture(root)
            (root/'extra.txt').write_text('changed')
            self.assertNotEqual(fingerprint(root),original)

    def test_resolved_path_verification(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as other:
            root=Path(d); fixture(root); fixture(Path(other))
            def reason(path,line=1,value=32):
                return verification_reason(3,json.dumps({'path':path,'line':line,'value':value}),root)
            for path in ('module_3.py','./module_3.py','.\\module_3.py',str(root/'module_3.py')):
                self.assertEqual(reason(path),'verified')
            self.assertEqual(reason(str(Path(other)/'module_3.py')),'path_mismatch')
            self.assertEqual(reason('module_17.py'),'path_mismatch')
            self.assertEqual(reason('missing/module_3.py'),'path_mismatch')
            self.assertEqual(reason('module_3.py',line=2),'line_mismatch')
            self.assertEqual(reason('module_3.py',value=33),'value_mismatch')
            self.assertEqual(reason(None),'path_invalid')