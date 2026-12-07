"""Measure local Codex usage between two observations without extra AI calls."""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from usage_analyzer import FIELDS, analyze


def snapshot(root):
    result = {}
    errors = 0
    for path in root.rglob('*.jsonl'):
        # Local opaque file identity; never print or publish the checkpoint.
        key = hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()
        try:
            r = analyze(path)
        except OSError:
            errors += 1
            continue
        result[key] = r
    return {'captured_at': datetime.now(timezone.utc).isoformat(),
            'files': result, 'unreadable_files': errors}


def compare(before, after):
    deltas = []
    cache_counts_valid = True
    excluded = 0
    missing = len(before['files'].keys() - after['files'].keys())
    for key, current in after['files'].items():
        old = before['files'].get(key)
        if old == current:
            continue
        if old is None or current['counter_decreases'] or old['counter_decreases']:
            # New files might be forks/resumptions, not fresh sessions.
            excluded += 1
            continue
        d = {}
        for field in FIELDS:
            a, b = old['usage'][field], current['usage'][field]
            d[field] = b-a if a is not None and b is not None and b >= a else None
        if any(d[k] is None for k in ('input_tokens','cached_input_tokens','output_tokens','total_tokens')):
            excluded += 1
            continue
        if any(usage['cached_input_tokens'] > usage['input_tokens']
               for usage in (old['usage'], current['usage'], d)):
            cache_counts_valid = False
        deltas.append(d)
    sums = {k: sum(d[k] for d in deltas) if deltas and all(d[k] is not None for d in deltas) else None for k in FIELDS}
    i,c = sums['input_tokens'],sums['cached_input_tokens']
    return {'start':before['captured_at'],'end':after['captured_at'],
            'matched_changed_files':len(deltas),'excluded_changed_or_new_files':excluded,
            'missing_files':missing,'unreadable_files':before['unreadable_files']+after['unreadable_files'],
            'observed_token_deltas':sums,'uncached_input_delta':i-c if deltas and cache_counts_valid else None,
            # P0.4: matched-file deltas are not task attribution when other
            # sessions ran, files are new, or counters reset. Elapsed time
            # is never added to token counts.
            'task_attribution':'unavailable_when_concurrent_or_new_files',
            'attribution_reason':'Matched existing files only; new files excluded; concurrent activity in the same files prevents reliable attribution to one task.',
            'reasoning_accounting':'reasoning_output_tokens are reported separately and are never added to total_tokens.',
            'elapsed_seconds_vs_tokens':'Elapsed time is reported separately and is never added to token counts.',
            'subscription_delta':None,
            'note':'Matched existing files only; not attributable to a single task if other sessions ran. New files excluded; no complete account usage claim.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['start','finish'])
    p.add_argument('--sessions',type=Path,default=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'sessions')
    p.add_argument('--state',type=Path,default=Path.home()/'.codex-usage-baseline.json')
    a=p.parse_args()
    if not a.sessions.is_dir():
        p.error('Session directory unavailable')
    if a.action=='start':
        if a.state.exists():
            p.error('State already exists; use a new --state path or finish the prior measurement')
        data=snapshot(a.sessions)
        with a.state.open('x',encoding='utf-8') as f:
            json.dump(data,f)
        print(json.dumps({'status':'baseline captured','files':len(data['files']),'unreadable_files':data['unreadable_files']}))
    else:
        with a.state.open(encoding='utf-8') as f:
            before=json.load(f)
        print(json.dumps(compare(before,snapshot(a.sessions)),indent=2))


if __name__=='__main__':
    main()
