import unittest
import json
from agent_optimizer.redundancy import repeated, RedundancyTracker
from agent_optimizer.live import LiveUsage

class RedundancyTests(unittest.TestCase):
    def test_same_state(self):
        a={"kind":"read","operation":"private.py","state":"snapshot1"}
        r=repeated([a,a,dict(a,state="snapshot2")])
        self.assertEqual(r["by_kind"]["read"],1)
        self.assertNotIn("private.py",str(r))
    def test_required_verification(self):
        a={"kind":"test","operation":"pytest","state":"a","required_verification":True}
        r=repeated([a,a])
        self.assertEqual(r["potential_repetitions"],0)
        self.assertEqual(r["required_verification_excluded"],2)
    def test_failed_retry(self):
        a={"kind":"command","operation":"test command","state":"a","exit_code":1}
        r=repeated([a,a])
        self.assertEqual(r["by_kind"]["failed_retry"],1)
        self.assertEqual(r["potential_repetitions"],1)
    def test_scope_and_unknown(self):
        a={"kind":"search","operation":"x","scope":"one"}
        r=repeated([a,a,dict(a,scope="two")])
        self.assertEqual(r["unscoped_repetitions"],1)
        self.assertEqual(r["potential_repetitions"],0)
    def test_bound(self):
        t=RedundancyTracker(limit=1)
        for op in ("a","b","a"):
            t.feed({"kind":"read","operation":op,"state":"a"})
        self.assertEqual(t.report()["evicted_keys"],2)
    def test_live_dedup(self):
        p=LiveUsage()
        for ident in ("a","a","b"):
            p.feed(json.dumps({"type":"item.completed","item":{"id":ident,"type":"command_execution","command":"secret","exit_code":0}}))
        r=p.report()["redundancy"]
        self.assertEqual(r["observed_operations"],2)
        self.assertEqual(r["unscoped_repetitions"],1)
        self.assertNotIn("secret",str(r))