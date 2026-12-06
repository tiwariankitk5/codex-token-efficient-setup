import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from task_measure import compare, FIELDS


def record(i,c,o):
    usage=dict.fromkeys(FIELDS,0)
    usage.update(input_tokens=i,cached_input_tokens=c,output_tokens=o,total_tokens=i+o)
    return {'usage':usage,'counter_decreases':0}


class MeasureTests(unittest.TestCase):
    def test_invalid_cache_accounting_is_not_masked_by_another_file(self):
        cases = [
            (record(100, 50, 0), record(110, 70, 0)),  # Invalid interval
            (record(10, 20, 0), record(100, 30, 0)),   # Invalid baseline
        ]
        for old, new in cases:
            with self.subTest(old=old, new=new):
                before = {'captured_at': 'a', 'unreadable_files': 0,
                          'files': {'x': old, 'y': record(100, 0, 0)}}
                after = {'captured_at': 'b', 'unreadable_files': 0,
                         'files': {'x': new, 'y': record(200, 0, 0)}}
                result = compare(before, after)
                self.assertIsNone(result['uncached_input_delta'])
                self.assertEqual(result['matched_changed_files'], 2)
                self.assertEqual(result['observed_token_deltas']['cached_input_tokens'],
                                 new['usage']['cached_input_tokens'] - old['usage']['cached_input_tokens'])

    def test_matched_delta_and_new_excluded(self):
        b={'captured_at':'a','files':{'x':record(100,80,10)},'unreadable_files':0}
        a={'captured_at':'b','files':{'x':record(150,120,20),'new':record(50,20,3)},'unreadable_files':0}
        r=compare(b,a)
        self.assertEqual(r['observed_token_deltas']['total_tokens'],60)
        self.assertEqual(r['uncached_input_delta'],10)
        self.assertEqual(r['excluded_changed_or_new_files'],1)

    def test_decreasing_counter(self):
        b={'captured_at':'a','files':{'x':record(100,80,10)},'unreadable_files':0}
        a={'captured_at':'b','files':{'x':record(50,40,5)},'unreadable_files':0}
        self.assertIsNone(compare(b,a)['observed_token_deltas']['total_tokens'])
