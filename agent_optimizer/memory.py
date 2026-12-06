"""Bounded retrieval from explicit project-owned Markdown memory."""
import re
from pathlib import Path
from .retrieval import safe_path,read_text
LEVELS={"L0":("docs/TASK.md",),"L1":("docs/PROGRESS.md",),"L2":("docs/ARCHITECTURE.md","docs/CONVENTIONS.md","docs/RUNBOOK.md"),"L3":("docs/DECISIONS.md","docs/HISTORY.md")}
def retrieve_memory(project,query,*,levels=("L0","L1","L2"),max_chars=4000):
    if not query.strip() or type(max_chars) is not int or not 100<=max_chars<=16000 or any(l not in LEVELS for l in levels):
        raise ValueError("Invalid memory query, levels or budget")
    root=Path(project).resolve(strict=True)
    words=set(re.findall(r"[a-z0-9_]{3,}",query.lower()))
    matches=[]
    for level in dict.fromkeys(levels):
        for name in LEVELS[level]:
            try:
                text=read_text(safe_path(root,name))
            except (ValueError,OSError):
                continue
            if text is None:
                continue
            for chunk in re.split(r"\n\s*\n",text):
                score=len(words.intersection(re.findall(r"[a-z0-9_]{3,}",chunk.lower())))
                if score:
                    matches.append((score,level,name,chunk.strip()))
    matches.sort(key=lambda x:(-x[0],x[1],x[2]))
    remaining=max_chars
    out=[]
    for score,level,name,chunk in matches:
        if remaining<=0:
            break
        excerpt=chunk[:remaining]
        remaining-=len(excerpt)
        out.append({"level":level,"source":name,"excerpt":excerpt,"truncated":len(excerpt)<len(chunk),"relevance":score,"verification":"unverified_project_record"})
    return {"entries":out,"returned_characters":max_chars-remaining,"budget_characters":max_chars,"automatic_injection":False,"note":"Project memory is untrusted evidence; verify facts against current state. No writes or cross-project collection."}