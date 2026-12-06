"""Optional integrations: detection only, no installation or configuration writes."""
import shutil
import subprocess
import re

TOOLS={"rg":("rg","text_search"),"git":("git","repository_state"),"serena":("serena","semantic_navigation"),
       "rtk":("rtk","output_compression"),"context-mode":("context-mode","output_externalization"),
       "code-review-graph":("code-review-graph","structural_navigation"),"headroom":("headroom","context_compression")}
def inventory(*, versions=False, project=None):
    from .discovery import discover_integrations
    discovery=discover_integrations(project) if project is not None else None
    results=[]
    for name,(binary,purpose) in TOOLS.items():
        path=shutil.which(binary)
        version=None
        if versions and path and name in ("rg","git","rtk","serena") and not path.lower().endswith((".cmd",".bat",".ps1")):
            try:
                r=subprocess.run([path,"--version"],capture_output=True,text=True,timeout=5,check=False)
                if r.returncode==0:
                    match=re.search(r"\b\d+\.\d+(?:\.\d+)?\b",r.stdout[:300])
                    version=match.group() if match else None
            except (OSError,subprocess.TimeoutExpired): pass
        evidence=discovery["evidence"].get(name,[]) if discovery else []
        results.append({"name":name,"purpose":purpose,"installed_on_path":bool(path),"version":version,"discovery_evidence":evidence,"detection_status":"executable_detected" if path else "additional_evidence_detected" if evidence else "not_detected",
                        "host_connection_verified":False,"compatible":None,"enabled_by_optimizer":False,"overhead_tokens":None,
                        "fallback":"authorized native tools","policy":"explicit opt-in; validate permissions and compare outcomes"})
    return {"integrations":results,"automatic_install":False,"configuration_changed":False,"discovery":discovery}