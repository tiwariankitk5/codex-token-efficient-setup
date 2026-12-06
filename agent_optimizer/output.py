"""Read existing log artifacts only; never rerun commands or retain new logs."""
import re
from pathlib import Path
MAX_BYTES=2*1024*1024
DIAGNOSTIC=re.compile(r"error|warning|exception|traceback|failed|fatal|panic",re.I)
def inspect_output(path,*,stream="stdout",exit_code=None,limit=60,query=None):
    if stream not in ("stdout","stderr") or type(limit) is not int or not 1<=limit<=200:
        raise ValueError("Invalid output stream or line limit")
    if exit_code is not None and type(exit_code) is not int:
        raise ValueError("Invalid exit code")
    p=Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("Select an existing regular local log file")
    with p.open("rb") as f:
        data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        return {"status":"oversized","stream":stream,"exit_code":exit_code,"lines":[],"truncated":True,"original_available":True,"note":"Select a smaller original range using native tools; no command rerun."}
    text=data.decode("utf-8-sig",errors="replace")
    lines=text.splitlines()
    indexes=set()
    for i,line in enumerate(lines):
        if (query and query in line) or DIAGNOSTIC.search(line):
            indexes.update(range(max(0,i-2),min(len(lines),i+8)))
    if not indexes:
        indexes.update(range(max(0,len(lines)-limit),len(lines)))
    selected=sorted(indexes)[:limit]
    return {"status":"review","stream":stream,"exit_code":exit_code,"lines":[{"line":i+1,"text":lines[i][:2000],"line_truncated":len(lines[i])>2000} for i in selected],
            "total_lines":len(lines),"truncated":len(selected)<len(lines),"original_available":True,
            "note":"Review full original when diagnostics are incomplete. No new log files retained; output may contain sensitive data."}