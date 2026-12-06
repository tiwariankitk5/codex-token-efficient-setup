import unittest
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from agent_optimizer.budget import evaluate, latest_snapshot, discover

NOW=1800000000
def rate(used=70):
    return {"limit_id":"codex","primary":{"used_percent":used,"window_minutes":300,"resets_at":NOW+3600},
            "secondary":{"used_percent":90,"window_minutes":10080,"resets_at":NOW+86400}}

def line(stamp,r):
    return json.dumps({"timestamp":datetime.fromtimestamp(stamp,timezone.utc).isoformat(),"type":"event_msg","payload":{"type":"token_count","rate_limits":r,"private":"SECRET"}})

class BudgetTests(unittest.TestCase):
    def test_recent(self):
        r=evaluate((NOW-60,rate()),NOW)
        self.assertEqual(r["used_percent"],90)
        self.assertEqual(r["windows"][0]["remaining_percent"],30)
        self.assertFalse(r["account_scope_verified"])
    def test_stale_future(self):
        for t in (NOW-901,NOW+1):
            self.assertIsNone(evaluate((t,rate()),NOW)["used_percent"])
    def test_invalid(self):
        r=rate()
        r["primary"]["used_percent"]=float("nan")
        r["secondary"]["resets_at"]=NOW-1
        self.assertIsNone(evaluate((NOW,r),NOW)["used_percent"])
    def test_other_bucket(self):
        self.assertIsNone(evaluate((NOW,dict(rate(),limit_id="other")),NOW)["used_percent"])
    def test_no_merge(self):
        newer={"primary":rate()["primary"]}
        r=evaluate(latest_snapshot([line(NOW-10,rate()),"bad",line(NOW,newer)]),NOW)
        self.assertEqual(len(r["windows"]),1)
        self.assertNotIn("SECRET",str(r))
    def test_discover(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            folder=root/datetime.fromtimestamp(NOW,timezone.utc).strftime("%Y/%m/%d")
            folder.mkdir(parents=True)
            (folder/"test.jsonl").write_text(line(NOW-10,rate()),encoding="utf-8")
            self.assertEqual(discover(root,NOW)["used_percent"],90)