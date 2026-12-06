"""Bounded, local deterministic retrieval. No index, network, or shell interpolation."""
import ast
import os
import subprocess
import time
from pathlib import Path

MAX_FILE=512*1024
MAX_FILES=1000
SKIP={".git",".venv","venv","node_modules","__pycache__","dist","build",".serena",".agent-optimizer"}
SUFFIX={".py",".md",".txt",".js",".jsx",".ts",".tsx",".java",".go",".rs",".c",".cpp",".h",".json",".yaml",".yml",".toml",".sql",".sh",".ps1",".css",".html"}
def safe_path(root,relative):
    p=Path(relative)
    if p.is_absolute() or ".." in p.parts or not p.parts or any(part in SKIP or part.startswith(".env") for part in p.parts):
        raise ValueError("Path outside permitted source scope")
    target=root/p
    if not target.resolve().is_relative_to(root) or any((root.joinpath(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)):
        raise ValueError("Symlinks and external paths are not supported")
    return target

def read_text(p):
    if not p.is_file() or p.stat().st_size>MAX_FILE:
        return None
    with p.open("rb") as f:
        data=f.read(MAX_FILE+1)
    if len(data)>MAX_FILE or b"\x00" in data:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeError:
        return None

def candidates(root,scope):
    target=safe_path(root,scope) if scope!="." else root
    if target.is_file():
        yield target
        return
    if not target.is_dir():
        raise ValueError("Scope does not exist")
    # Git respects ignore rules; no untracked ignored files or external directories.
    try:
        r=subprocess.run(["git","-C",str(root),"ls-files","-z","--cached","--others","--exclude-standard","--",scope],capture_output=True,timeout=8)
        if r.returncode==0:
            for name in sorted(set(os.fsdecode(r.stdout).split("\0"))):
                if not name:
                    continue
                try:
                    p=safe_path(root,name)
                    if p.is_file() and p.suffix.lower() in SUFFIX:
                        yield p
                except (ValueError,OSError):
                    continue
            return
    except (OSError,subprocess.TimeoutExpired):
        pass
    for directory,dirs,files in os.walk(target,followlinks=False):
        dirs[:]=sorted(d for d in dirs if d not in SKIP and not d.startswith(".") and not (Path(directory)/d).is_symlink())
        for name in sorted(files):
            p=Path(directory)/name
            if p.suffix.lower() in SUFFIX and not p.is_symlink() and not name.startswith("."):
                yield p

def text_matches(text,query):
    return [(i,line) for i,line in enumerate(text.splitlines(),1) if query in line]

def python_matches(text,query,kind):
    try:
        tree=ast.parse(text)
    except (SyntaxError,ValueError,RecursionError):
        return []
    rows=text.splitlines()
    hits=[]
    for node in ast.walk(tree):
        match=False
        if kind=="definition":
            match=isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.name==query
        elif kind=="reference":
            match=(isinstance(node,ast.Name) and node.id==query) or (isinstance(node,ast.Attribute) and node.attr==query)
        elif kind=="call":
            match=isinstance(node,ast.Call) and ((isinstance(node.func,ast.Name) and node.func.id==query) or (isinstance(node.func,ast.Attribute) and node.func.attr==query))
        elif kind=="dependency":
            match=(isinstance(node,ast.Import) and any(a.name==query or a.name.startswith(query+".") for a in node.names)) or (isinstance(node,ast.ImportFrom) and bool(node.module) and (node.module==query or node.module.startswith(query+".")))
        if match and hasattr(node,"lineno"):
            hits.append((node.lineno,rows[node.lineno-1]))
    return sorted(set(hits))

STRATEGIES={"text":text_matches,"definition":lambda t,q:python_matches(t,q,"definition"),"reference":lambda t,q:python_matches(t,q,"reference"),"call":lambda t,q:python_matches(t,q,"call"),"dependency":lambda t,q:python_matches(t,q,"dependency")}

def retrieve(project,query,*,kind="text",scope=".",limit=20,max_files=MAX_FILES):
    if not isinstance(query,str) or not query.strip() or len(query)>256:
        raise ValueError("Provide a nonempty query of at most 256 characters")
    if kind not in (*STRATEGIES,"path") or type(limit) is not int or not 1<=limit<=100 or type(max_files) is not int or not 1<=max_files<=5000:
        raise ValueError("Invalid retrieval strategy or limits")
    root=Path(project).resolve(strict=True)
    started=time.monotonic()
    hits=[]
    scanned=0
    skipped=0
    truncated=False
    for p in candidates(root,scope):
        if scanned>=max_files or len(hits)>=limit:
            truncated=True
            break
        scanned+=1
        rel=p.relative_to(root).as_posix()
        if kind=="path":
            matches=[(None,rel)] if query in rel else []
        else:
            if kind!="text" and p.suffix!=".py":
                skipped+=1
                continue
            try:
                text=read_text(p)
            except OSError:
                text=None
            if text is None:
                skipped+=1
                continue
            matches=STRATEGIES[kind](text,query)
        for line,value in matches:
            if len(hits)>=limit:
                truncated=True
                break
            hits.append({"path":rel,"line":line,"excerpt":value[:300],"excerpt_truncated":len(value)>300})
    return {"strategy":kind,"scope":scope,"matches":hits,"files_scanned":scanned,"files_skipped":skipped,"truncated":truncated,
            "returned_characters":sum(len(x["excerpt"]) for x in hits),"elapsed_seconds":round(time.monotonic()-started,4),
            "indexing_seconds":0,"accuracy":None,"note":"Exact local evidence; AST relationships are syntactic, not resolved semantic references. Expand scope if necessary."}

def read_range(project,path,start,end):
    if type(start) is not int or type(end) is not int or not 1<=start<=end or end-start>=200:
        raise ValueError("Select at most 200 lines")
    root=Path(project).resolve(strict=True)
    p=safe_path(root,path)
    text=read_text(p)
    if text is None:
        raise ValueError("Unreadable or oversized source")
    lines=text.splitlines()
    return {"path":p.relative_to(root).as_posix(),"start":start,"end":min(end,len(lines)),"lines":[{"line":n,"text":lines[n-1][:2000],"line_truncated":len(lines[n-1])>2000} for n in range(start,min(end,len(lines))+1)]}