"""Shared adapter registry, conservative host capability negotiation and import-only telemetry."""
from pathlib import Path
import json
from .normalized import normalize,metric
from .runtime import probe,launch_plan

AGENT_SKILLS={
    "codex":".agents/skills","claude":".claude/skills","gemini":".gemini/skills",
    "copilot":".github/skills","cursor":".cursor/skills","opencode":".opencode/skills",
    "windsurf":".windsurf/skills","cline":".cline/skills","roo":".roo/skills",
    "generic":None,
}
def adapter(agent, *, inspect=False):
    name=agent if agent in AGENT_SKILLS else "generic"
    local=probe(name) if inspect else None
    return {"agent":name,"requested_agent_recognized":agent in AGENT_SKILLS,
            "skill_directory":AGENT_SKILLS[name],"portable_skill":True,
            "runtime_execution":"codex_read_only_explicit" if name=="codex" else "recommendation_only",
            "telemetry_import":name in ("codex","claude","gemini","generic"),
            "runtime_reasoning_verified":False,"model_effort_support":"requires_explicit_confirmation",
            "capabilities":{"live_context":"unknown","compaction":"manual_only","tool_filtering":"not_applied","session_resume":"manual_only","quota":"local_observation" if name=="codex" else "unknown"},
            "local":local,"configuration_changed":False}
def import_provider(agent, data):
    """Import one explicitly selected complete result; do not aggregate sessions."""
    if not isinstance(data,dict): raise ValueError("Expected result object")
    m={"agent":metric(agent,"observed")}
    complete=False
    if agent=="claude":
        u=data.get("usage")
        complete=data.get("type")=="result" and data.get("is_error") is False and isinstance(u,dict)
        if complete:
            values=[u.get(k) for k in ("input_tokens","cache_read_input_tokens","cache_creation_input_tokens","output_tokens")]
            if all(type(v) is int and v>=0 for v in values):
                fresh,read,write,out=values
                m.update(input_tokens=metric(fresh+read+write,"derived"),cached_input_tokens=metric(read,"observed"),
                         uncached_input_tokens=metric(fresh+write,"derived"),cache_write_input_tokens=metric(write,"observed"),output_tokens=metric(out,"observed"),
                         total_tokens=metric(fresh+read+write+out,"derived"))
            else: complete=False
    elif agent=="gemini":
        stats=data.get("stats")
        models=stats.get("models") if isinstance(stats,dict) else None
        complete=isinstance(models,dict) and len(models)==1 and not data.get("error")
        if complete:
            model,entry=next(iter(models.items()))
            t=entry.get("tokens") if isinstance(entry,dict) else None
            if not isinstance(t,dict): complete=False
            else:
                for src,dst in (("prompt","input_tokens"),("candidates","output_tokens"),("cached","cached_input_tokens"),("thoughts","reasoning_output_tokens"),("total","total_tokens")):
                    if src in t: m[dst]=metric(t[src],"observed")
                # No inference of Gemini uncached tokens without validated provider semantics.
    else:
        raise ValueError("Use normalized telemetry import for generic hosts; usage for Codex")
    return normalize(m,complete=complete)
def import_file(agent,path):
    p=Path(path)
    if not p.is_file() or p.is_symlink(): raise ValueError("Select a regular result file")
    with p.open("rb") as f: raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024: raise ValueError("Result exceeds 2 MiB")
    return import_provider(agent,json.loads(raw.decode("utf-8-sig")))