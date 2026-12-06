"""Bounded read-only discovery; never launch package runners or export config values."""
from pathlib import Path
import os
import json
import tomllib
import importlib.metadata
import re

ALIASES={"context-mode":("context-mode","context_mode"),"code-review-graph":("code-review-graph","code_review_graph"),"headroom":("headroom","headroom-ai"),"serena":("serena","serena-agent"),"rtk":("rtk",),"rg":("ripgrep",),"git":("git",)}
MAX_BYTES=512*1024

def read_config(path):
    if not path.is_file() or path.is_symlink(): return None
    with path.open("rb") as f: raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: return None
    s=raw.decode("utf-8-sig")
    return tomllib.loads(s) if path.suffix==".toml" else json.loads(s)

def matches(value,aliases):
    return isinstance(value,str) and any(re.search(r"(?<![\w-])"+re.escape(a)+r"(?![\w-])",value,re.I) for a in aliases)

def config_evidence(data,aliases):
    if not isinstance(data,dict): return []
    servers=data.get("mcpServers",data.get("mcp_servers",{}))
    if not isinstance(servers,dict): return []
    states=[]
    for name,server in list(servers.items())[:100]:
        if not isinstance(server,dict): continue
        args=server.get("args",[])
        values=[name,server.get("command")]
        if isinstance(args,list): values.extend(args[:40])
        if any(matches(v,aliases) for v in values):
            states.append("configured_disabled" if server.get("enabled") is False or server.get("disabled") is True else "configured")
    return sorted(set(states))

def discover_integrations(project=".",home=None):
    root=Path(project).resolve(strict=True)
    home=Path.home() if home is None else Path(home)
    codex=Path(os.environ.get("CODEX_HOME",str(home/".codex"))) if home==Path.home() else home/".codex"
    configs=[("codex_user",codex/"config.toml"),("codex_project",root/".codex/config.toml"),
             ("claude_project",root/".mcp.json"),("claude_user",home/".claude.json"),
             ("gemini_project",root/".gemini/settings.json"),("gemini_user",home/".gemini/settings.json"),
             ("cursor_project",root/".cursor/mcp.json"),("cursor_user",home/".cursor/mcp.json"),
             ("vscode_project",root/".vscode/mcp.json"),("opencode_project",root/"opencode.json")]
    evidence={name:[] for name in ALIASES}
    unreadable=[]
    for label,path in configs:
        try: data=read_config(path)
        except (OSError,ValueError,UnicodeError):
            unreadable.append(label);continue
        for name,aliases in ALIASES.items():
            for state in config_evidence(data,aliases):
                evidence[name].append({"source":label,"status":state})
    npm_roots=[root/"node_modules",home/"node_modules",home/".npm-global/lib/node_modules"]
    if os.environ.get("APPDATA") and home==Path.home(): npm_roots.append(Path(os.environ["APPDATA"])/"npm/node_modules")
    for name,aliases in ALIASES.items():
        for alias in aliases:
            try:
                v=importlib.metadata.version(alias)
                evidence[name].append({"source":"current_python_distribution","status":"package_detected","version":v if re.fullmatch(r"[A-Za-z0-9.+_-]{1,60}",v) else None})
            except importlib.metadata.PackageNotFoundError: pass
            for npm in npm_roots:
                p=npm/alias/"package.json"
                try: data=read_config(p)
                except (OSError,ValueError,UnicodeError): continue
                if isinstance(data,dict) and data.get("name")==alias:
                    evidence[name].append({"source":"npm_package","status":"package_detected"})
        # Conventional pipx/uv virtual environments; directory evidence is not a verified installation.
        for base,label in ((home/".local/share/pipx/venvs","pipx_environment"),(home/".local/share/uv/tools","uv_environment"),(home/"pipx/venvs","pipx_environment")):
            if any((base/a).is_dir() for a in aliases):
                evidence[name].append({"source":label,"status":"environment_detected"})
    return {"evidence":evidence,"unreadable_config_sources":unreadable,"host_connection_verified":False,"note":"Bounded known locations only; no package runners, secrets, commands, URLs or config values exported. Missing evidence is not proof of absence."}