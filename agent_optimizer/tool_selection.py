"""Portable task-specific tool recommendations; no host permission changes."""
import re
import shutil

PROFILES = {
    "coding": (("file_read","file_edit","shell","git"),("rg","serena","language_server","test_runner"),("web_search","database_client","deployment_client","rtk")),
    "repository_navigation": (("file_read","search"),("rg","git","language_server","serena"),("file_edit","deployment_client","database_client","rtk")),
    "testing": (("file_read","shell","test_runner"),("git","rg","rtk"),("deployment_client","database_client","web_search")),
    "debugging": (("file_read","shell","search"),("rg","test_runner","language_server","serena","git","rtk"),("deployment_client","web_search")),
    "research": (("source_search","source_read"),("web_search","file_read","rg"),("file_edit","deployment_client","database_client","rtk")),
    "database": (("file_read","database_schema_inspection"),("database_client","shell","rg","test_runner"),("deployment_client","web_search","rtk")),
    "infrastructure": (("file_read","shell","git"),("rg","infrastructure_client","test_runner","rtk"),("database_client","web_search")),
    "deployment": (("file_read","git","deployment_inspection"),("shell","deployment_client","test_runner"),("serena","database_client","rtk")),
    "security_review": (("file_read","search","git","verification"),("rg","language_server","serena","test_runner","security_scanner"),("deployment_client","rtk")),
}
PATTERNS = (
    ("deployment", r"\b(deploy(?:ment|ing)?|release rollout|rollback)\b"),
    ("infrastructure", r"\b(infrastructure|terraform|kubernetes|docker compose|network configuration|cloud resources)\b"),
    ("database", r"\b(database|postgresql|sql query|schema inspection|sql migration)\b"),
    ("testing", r"^(?:run|write|execute|add|inspect)\s+(?:the\s+)?(?:unit |integration |regression |end.to.end )?tests?\b|\bpytest\b"),
    ("debugging", r"\b(debug(?:ging)?|traceback|stack trace|investigate failure|root cause)\b"),
    ("research", r"^(?:research|compare documentation|look up|investigate upstream)\b"),
    ("repository_navigation", r"^(?:find|locate|search|identify the purpose of|explain|describe|summarize)\b"),
)
EXTERNAL = {"rg":"rg","serena":"serena","rtk":"rtk","git":"git"}
AUTH = {
    "file_edit":"Project write authorization; preserve sandbox.",
    "shell":"Host command permissions and sandbox; inspect side effects.",
    "database_client":"Explicit authorized connection; read-only by default; writes need separate authorization.",
    "deployment_client":"Explicit target and deployment authorization; no automatic mutations.",
    "infrastructure_client":"Explicit target and authorization for changes.",
    "web_search":"Use approved host source tools; do not send private source or credentials.",
    "serena":"Host-confirmed project-scoped integration and permissions.",
    "rtk":"Opt-in comparison only; original diagnostics must remain accessible.",
    "security_scanner":"Authorized scope; never suppress required findings.",
}
def detect_tools():
    return {name: {"installed_on_path":bool(shutil.which(binary)), "host_available":None}
            for name,binary in EXTERNAL.items()}

def classify_profile(task, decision):
    if decision.get("risk")=="high":
        return "security_review"
    if decision.get("category")=="code_understanding":
        return "repository_navigation"
    for profile,pattern in PATTERNS:
        if re.search(pattern,task.strip(),re.I):
            return profile
    return "coding"

def tool_plan(task, decision, *, capabilities=None, profile=None, allow_rtk=False, schema_tokens=None, agent="generic"):
    if not isinstance(task,str) or not task.strip():
        raise ValueError("Task must not be empty")
    profile=profile or classify_profile(task,decision)
    if profile not in PROFILES:
        raise ValueError("Unknown tool profile")
    if decision.get("risk")=="high" and profile!="security_review":
        profile="security_review"
    caps=detect_tools() if capabilities is None else capabilities
    known={name for groups in PROFILES.values() for group in groups for name in group}
    caps={name:{key:value[key] if type(value.get(key)) is bool else None for key in ("installed_on_path","host_available")}
          for name,value in caps.items() if name in known and isinstance(value,dict)}
    required,optional,unnecessary=PROFILES[profile]
    candidates=[]
    for name in optional:
        if name=="rtk" and not allow_rtk:
            continue
        value=caps.get(name,{})
        if not isinstance(value,dict):
            continue
        # A local binary alone does not establish a host MCP connection.
        if value.get("host_available") is True:
            candidates.append(name)
        elif name in ("rg","git","rtk") and value.get("installed_on_path") is True:
            candidates.append(name)
    pressure=decision.get("usage_pressure","unknown")
    overhead=None
    if schema_tokens is not None:
        if type(schema_tokens) is not int or schema_tokens<0:
            raise ValueError("Schema token observation must be a nonnegative integer")
        overhead=schema_tokens
    controls={"mcp_enablement":"recommendation_only","allowlists":"recommendation_only","deferred_discovery":"recommendation_only","filtering":"recommendation_only"}
    if agent=="codex":
        controls.update({"mcp_enablement":"documented: mcp_servers.<id>.enabled","allowlists":"documented: mcp_servers.<id>.enabled_tools","deferred_discovery":"documented: mcp_servers.<id>.omit_tools_from","filtering":"documented: mcp_servers.<id>.disabled_tools"})
    return {
        # P0.3: experimental advisory interface only. Nothing here is
        # activated automatically; optional integrations (rtk, serena)
        # require an explicit opt-in, and no tool filter is applied.
        "mode":"experimental_advisory","automatic_activation":"disabled",
        "profile":profile,"required_capabilities":list(required),"optional_capabilities":list(optional),
        "unnecessary_by_default":list(unnecessary),"optional_available_candidates":candidates,
        "availability":caps,
        "authorization_requirements":{name:AUTH.get(name,"Use only host-authorized capabilities.") for name in (*required,*optional)},
        "schema_overhead":{"observed_tokens":overhead,"attribution":"user_supplied" if overhead is not None else "unavailable","disable_based_on_unmeasured_overhead":False},
        "strategy":"native_first; defer optional discovery" if pressure in ("high","critical") else "native_first; discover alternatives only when evidence requires",
        "fallback":"Use equivalent authorized native capabilities; otherwise report missing capability.",
        "host_controls":controls,"host_controls_runtime_verified":False,
        "runtime_tool_filter_applied":False,"configuration_changed":False,"rtk_opt_in":bool(allow_rtk),
        "note":"Availability is not authorization. Profiles describe defaults, not hard restrictions. Required verification and safety controls always take priority."
    }

def task_guidance(plan):
    """Small optional per-task prompt guidance, never a permission override."""
    profile=plan["profile"]
    if profile not in PROFILES:
        raise ValueError("Unknown tool profile")
    preferred=", ".join(PROFILES[profile][0])
    return (f"Tool guidance ({profile}): prefer authorized native capabilities for {preferred}; "
            "discover optional tools only as needed. Preserve required verification, approvals and sandbox limits.")