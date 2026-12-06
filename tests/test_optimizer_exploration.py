import tempfile
import unittest
from pathlib import Path
from agent_optimizer.retrieval import retrieve,read_range
from agent_optimizer.exploration import exploration_plan
from agent_optimizer.output import inspect_output
from agent_optimizer.memory import retrieve_memory
from agent_optimizer.redundancy import inspect_events
from agent_optimizer.live import LiveUsage
import json

class ExplorationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/'src').mkdir()
        (self.root/'src'/'a.py').write_text('import os\ndef work():\n    return 1\nwork()\n',encoding='utf-8')
        (self.root/'src'/'b.py').write_text('from src.a import work\nwork()\n',encoding='utf-8')
        (self.root/'node_modules').mkdir()
        (self.root/'node_modules'/'x.py').write_text('work()')
    def test_text_and_scope(self):
        r=retrieve(self.root,'work',scope='src/a.py')
        self.assertEqual(len(r['matches']),2)
        self.assertEqual(r['matches'][0]['line'],2)
    def test_ast(self):
        for kind,count in [('definition',1),('call',2),('reference',2)]:
            self.assertEqual(len(retrieve(self.root,'work',kind=kind)['matches']),count)
        self.assertEqual(len(retrieve(self.root,'src.a',kind='dependency')['matches']),1)
    def test_path(self):
        self.assertEqual(len(retrieve(self.root,'a.py',kind='path')['matches']),1)
    def test_limits(self):
        self.assertTrue(retrieve(self.root,'work',limit=1)['truncated'])
        self.assertEqual(len(read_range(self.root,'src/a.py',2,3)['lines']),2)
    def test_escape(self):
        for path in ('../outside.py','node_modules/x.py'):
            with self.assertRaises(ValueError):
                read_range(self.root,path,1,2)
    def test_plan(self):
        self.assertEqual(exploration_plan(self.root,path='src/a.py')['preferred_strategy'],'path')
        self.assertFalse(exploration_plan(self.root)['automatic_edits'])
    def test_output(self):
        p=self.root/'log.txt'
        p.write_text('start\nwarning: check\nTraceback\nsource.py:42\nerror\n')
        r=inspect_output(p,stream='stderr',exit_code=1)
        self.assertEqual(r['exit_code'],1)
        self.assertEqual(r['stream'],'stderr')
        self.assertTrue(any('source.py:42' in x['text'] for x in r['lines']))
        self.assertTrue(r['original_available'])
    def test_memory(self):
        d=self.root/'docs';d.mkdir()
        (d/'TASK.md').write_text('Kafka migration objective\n\nUnrelated note')
        (d/'HISTORY.md').write_text('Kafka migration history')
        r=retrieve_memory(self.root,'Kafka migration',max_chars=100)
        self.assertEqual(len(r['entries']),1)
        self.assertEqual(r['entries'][0]['level'],'L0')
        self.assertLessEqual(r['returned_characters'],100)
        self.assertEqual(len(retrieve_memory(self.root,'Kafka',levels=('L3',))['entries']),1)
    def test_event_file(self):
        p=self.root/'events.jsonl'
        row=json.dumps({'kind':'read','operation':'private.py','state':'snapshot'})
        p.write_text(row+'\n'+row+'\nbad\n')
        r=inspect_events(p)
        self.assertEqual(r['potential_repetitions'],1)
        self.assertEqual(r['malformed_events'],1)
        self.assertNotIn('private.py',str(r))
    def test_cache_invalid_not_masked(self):
        p=LiveUsage()
        for a,b in ((10,20),(100,0)):
            p.feed('{"type":"turn.started"}')
            p.feed(json.dumps({'type':'turn.completed','usage':{'input_tokens':a,'cached_input_tokens':b}}))
        self.assertIsNone(p.report()['cache']['cached_input_percent'])
    def test_cache_write_observation(self):
        p=LiveUsage()
        p.feed('{"type":"turn.started"}')
        p.feed('{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":50,"cache_write_input_tokens":20}}')
        self.assertEqual(p.report()['cache']['cache_write_tokens'],20)