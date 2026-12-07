"""Optional integrations: detection only, no installation or configuration writes.

P0.3: every integration is disabled by default. Detection (a binary on
PATH, or a config entry) is not activation, is not host availability,
and is not evidence of a saving. Activation requires an explicit,
per-task opt-in under the benchmark protocol.
"""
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
                        "host_connection_verified":False,"compatible":None,"enabled_by_optimizer":False,
                        "auto_enabled":False,"activation":"explicit_opt_in_only",
                        "automatic_activation":"disabled","overhead_tokens":None,
                        "fallback":"authorized native tools","policy":"explicit opt-in; validate permissions and compare outcomes"})
    return {"integrations":results,"automatic_install":False,"automatic_activation":"disabled",
            # P0 verification (V3): optimizer-side metadata is not host
            # deactivation. A host-configured RTK hook, Serena MCP server
            # or skill will still run unless the user changes the host
            # configuration themselves. The optimizer never does that.
            "host_integration_state":"unknown; optimizer does not change host configuration",
            "host_integrations_disabled_by_optimizer":False,
            "configuration_changed":False,"discovery":discovery}