"""Explicit managed upgrade and rollback with verified snapshots."""
from pathlib import Path
from .install import SKILL,LOCATIONS,manifest
import hashlib,json,shutil,tempfile,os

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def paths(project,agent):
    if agent not in LOCATIONS: raise ValueError("Unsupported target")
    root=Path(project).resolve(strict=True)
    if not root.is_dir(): raise ValueError("Project must be a directory")
    dest=root/LOCATIONS[agent]/"agent-optimizer"
    state=root/".agent-optimizer"/"installations"/agent
    for p in (dest,state):
        for part in (p,*p.parents):
            if part==root: break
            if part.is_symlink() or (hasattr(part,"is_junction") and part.is_junction()) or not part.resolve().is_relative_to(root):
                raise ValueError("Unsafe installation path")
    return root,dest,state

def load_record(state):
    p=state/"manifest.json"
    if not p.is_file() or p.is_symlink(): raise ValueError("No managed installation record; review existing copy manually")
    with p.open("rb") as f: raw=f.read(262145)
    if len(raw)>262144: raise ValueError("Installation record too large")
    r=json.loads(raw)
    if not isinstance(r,dict) or r.get("schema")!=1 or not isinstance(r.get("current"),dict): raise ValueError("Invalid installation record")
    return r

def write_record(state,r):
    state.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=state,delete=False) as f:
        json.dump(r,f,sort_keys=True);name=f.name
    os.replace(name,state/"manifest.json")

def managed_install(project,agent,action,apply=False):
    root,dest,state=paths(project,agent)
    source=manifest(SKILL)
    exists=dest.exists()
    actual=manifest(dest) if exists else None
    record_path=state/"manifest.json"
    record=load_record(state) if record_path.exists() else None
    if record and actual!=record["current"]: raise ValueError("Installed copy modified or missing; preserve and review")
    if action=="track":
        if actual!=source: raise ValueError("Only an exact distributed skill can be adopted")
        status="already_managed" if record else "planned"
        if apply and not record: write_record(state,{"schema":1,"current":source,"previous":None});status="applied"
    elif action=="upgrade":
        if not record: raise ValueError("Track an unchanged installation before upgrading")
        status="already_current" if actual==source else "planned"
        if apply and status=="planned":
            if record.get("previous") is not None: raise ValueError("Previous rollback snapshot exists; restore or archive it manually first")
            backup=state/"previous"
            if backup.exists() or backup.is_symlink(): raise ValueError("Backup path already exists")
            shutil.copytree(dest,backup)
            if manifest(backup)!=actual: raise ValueError("Backup verification failed")
            stage=Path(tempfile.mkdtemp(prefix="agent-optimizer-",dir=dest.parent))
            stage.rmdir()
            shutil.copytree(SKILL,stage)
            if manifest(stage)!=source: raise ValueError("Staged copy differs")
            if manifest(dest)!=actual: raise ValueError("Destination changed during upgrade")
            old=dest.with_name("agent-optimizer-upgrade-old")
            if old.exists(): raise ValueError("Recovery path exists")
            dest.rename(old)
            try:
                stage.rename(dest)
                write_record(state,{"schema":1,"current":source,"previous":actual})
            except BaseException:
                if dest.exists():
                    if manifest(dest)!=source:
                        raise RuntimeError("Upgrade interrupted; preserve destination and recovery copy for manual review")
                    shutil.rmtree(dest)
                old.rename(dest)
                if manifest(backup)==actual: shutil.rmtree(backup)
                raise
            shutil.rmtree(old)
            status="applied"
    elif action=="restore":
        if not record or record.get("previous") is None: raise ValueError("No previous snapshot")
        backup=state/"previous"
        previous=record["previous"]
        if manifest(backup)!=previous: raise ValueError("Backup modified; preserve and review")
        status="planned"
        if apply:
            stage=Path(tempfile.mkdtemp(prefix="agent-optimizer-restore-",dir=dest.parent))
            stage.rmdir()
            shutil.copytree(backup,stage)
            if manifest(stage)!=previous: raise ValueError("Staged restore differs")
            old=dest.with_name("agent-optimizer-restore-old")
            if old.exists(): raise ValueError("Recovery path exists")
            dest.rename(old)
            try:
                stage.rename(dest)
                write_record(state,{"schema":1,"current":previous,"previous":None})
            except BaseException:
                if dest.exists():
                    if manifest(dest)!=previous:
                        raise RuntimeError("Restore interrupted; preserve destination and recovery copy for manual review")
                    shutil.rmtree(dest)
                old.rename(dest)
                raise
            shutil.rmtree(old);shutil.rmtree(backup);status="applied"
    else: raise ValueError("Unknown managed action")
    return {"action":action,"status":status,"dry_run":not apply,"current_fingerprint":fingerprint(actual) if actual is not None else None,"available_fingerprint":fingerprint(source),"destination":str(dest.relative_to(root))}