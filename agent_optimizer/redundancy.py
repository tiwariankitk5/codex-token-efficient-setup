"""In-memory detection of repeated operations. No raw arguments are exported."""
import hashlib
import json
from pathlib import Path

class RedundancyTracker:
    """Bounded advisory detector. Unknown workspace state is never called unchanged."""
    def __init__(self, limit=2048):
        if type(limit) is not int or not 1<=limit<=16384:
            raise ValueError("Invalid tracker capacity")
        self.limit=limit
        self.seen={}
        self.counts={k:0 for k in ("read","search","command","test","retrieval","failed_retry")}
        self.unscoped_repetitions=0
        self.observed=0
        self.excluded_verification=0
        self.evictions=0

    def feed(self, event):
        if not isinstance(event,dict):
            return
        kind=event.get("kind")
        op=event.get("operation")
        if kind not in ("read","search","command","test","retrieval") or not isinstance(op,str) or not op:
            return
        self.observed+=1
        if event.get("required_verification") is True:
            self.excluded_verification+=1
            return
        state=event.get("state")
        scoped=isinstance(state,str) and bool(state)
        scope=event.get("scope")
        key=(kind,hashlib.sha256(str(scope).encode()).digest(),hashlib.sha256(state.encode()).digest() if scoped else None,hashlib.sha256(op.encode()).digest())
        previous=self.seen.pop(key,None)
        failed=event.get("exit_code")
        failed=type(failed) is int and failed!=0
        if previous is not None:
            if scoped:
                self.counts[kind]+=1
                if previous[0] and failed:
                    self.counts["failed_retry"]+=1
            else:
                self.unscoped_repetitions+=1
        if len(self.seen)>=self.limit:
            self.seen.pop(next(iter(self.seen)))
            self.evictions+=1
        self.seen[key]=(failed,)

    def report(self):
        return {"observed_operations":self.observed,"potential_repetitions":sum(v for k,v in self.counts.items() if k!="failed_retry"),
                "by_kind":dict(self.counts),"unscoped_repetitions":self.unscoped_repetitions,
                "required_verification_excluded":self.excluded_verification,"evicted_keys":self.evictions,
                "action":"review repeated failures and change approach" if self.counts["failed_retry"] else "review candidates; preserve verification",
                "blocked_operations":0,"note":"Advisory candidates only; identical commands do not prove identical workspace state or waste."}

def repeated(events):
    tracker=RedundancyTracker()
    for event in events:
        tracker.feed(event)
    return tracker.report()

def inspect_events(path):
    """Inspect explicit normalized JSONL events, never export raw operations."""
    p=Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("Select an existing regular event file")
    with p.open("rb") as stream:
        data=stream.read(2*1024*1024+1)
    if len(data)>2*1024*1024:
        raise ValueError("Event file exceeds 2 MiB")
    tracker=RedundancyTracker()
    malformed=0
    for line in data.decode("utf-8-sig",errors="replace").splitlines():
        try:
            event=json.loads(line)
        except ValueError:
            malformed+=1
            continue
        if not isinstance(event,dict):
            malformed+=1
            continue
        tracker.feed(event)
    return dict(tracker.report(),malformed_events=malformed)