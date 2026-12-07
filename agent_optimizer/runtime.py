"""Inspect executables without authentication or model calls. Build inspectable launch plans."""
import shutil
import subprocess
import re
from pathlib import Path
import platform

AGENTS = {"codex":"codex", "claude":"claude", "gemini":"gemini", "copilot":"copilot", "opencode":"opencode", "cursor":"cursor-agent", "windsurf":"windsurf", "cline":"cline", "roo":"roo"}
def native_executable(name):
    """Resolve a native executable; never run a shell shim."""
    found = shutil.which(AGENTS[name]) if name in AGENTS else None
    if not found:
        return None
    if not found.lower().endswith((".cmd", ".bat", ".ps1")):
        return found
    if name != "codex" or platform.system() != "Windows":
        return None
    # npm's installed native package, not an arbitrary recursive executable search.
    arch = {"amd64": ("x64", "x86_64"), "x86_64": ("x64", "x86_64"), "arm64": ("arm64", "aarch64")}.get(platform.machine().lower())
    if not arch:
        return None
    package, vendor = arch
    base = Path(found).parent / "node_modules" / "@openai" / "codex"
    native = base / "node_modules" / "@openai" / ("codex-win32-" + package) / "vendor" / (vendor + "-pc-windows-msvc") / "bin" / "codex.exe"
    if native.is_file() and native.resolve().is_relative_to(base.resolve()):
        return str(native.resolve())
    return None

def probe(name):
    found = shutil.which(AGENTS[name]) if name in AGENTS else None
    executable = native_executable(name)
    result = {"agent":name,"installed":bool(found),"version":None,"runtime": "unknown","reasoning_control":"unknown"}
    if not executable:
        if found:
            result["runtime"] = "manual_shell_shim"
        return result
    # Windows shell shims require a different trust model; never execute through a shell.
    if executable.lower().endswith((".cmd",".bat",".ps1")):
        result["runtime"] = "manual_shell_shim"
        return result
    try:
        p = subprocess.run([executable,"--version"],capture_output=True,text=True,timeout=8,check=False)
        version = re.search(r"\b\d+\.\d+(?:\.\d+)?(?:[-.][\w.-]+)?",p.stdout[:300])
        if p.returncode == 0 and version:
            result["version"] = version.group()
            result["runtime"] = "version_verified"
            if name in ("codex","claude","gemini"):
                help_args=[executable,"exec","--help"] if name=="codex" else [executable,"--help"]
                help_result = subprocess.run(help_args, capture_output=True, text=True, timeout=10, check=False)
                if help_result.returncode == 0:
                    flags = ("--config", "--sandbox", "--model", "--json", "--remote", "--output-schema", "--effort", "--output-format", "--print", "--prompt", "--resume", "--allowedTools", "--approval-mode")
                    result["verified_cli_flags"] = [flag for flag in flags if re.search(r"(?<![\w-])" + re.escape(flag) + r"(?![\w-])", help_result.stdout)]
                    if name=="codex" and "--config" in result["verified_cli_flags"] and "model_reasoning_effort" in help_result.stdout:
                        result["reasoning_control"] = "cli_override_advertised_model_support_unknown"
                    elif name=="claude" and "--effort" in result["verified_cli_flags"]:
                        result["reasoning_control"] = "cli_override_advertised_model_support_unknown"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return result

def launch_plan(agent, effort=None):
    """Inspectable launch plan.

    P0: ``effort=None`` is the native default — the host's own reasoning
    setting, with no override sent. An explicit effort is an experimental
    override: it is documented, not locally verified, and the applied
    effort is not independently observed. ``launch_plan`` never changes
    a running host session and never launches anything itself.
    """
    if effort is None:
        from .native import native_plan
        return native_plan(agent)
    mapping = {"low":"low","medium":"medium","high":"high","extra_high":"xhigh"}
    if agent == "codex" and effort in mapping:
        args = ["codex","exec","--config","model_reasoning_effort="+mapping[effort],"-"]
    elif agent == "claude" and effort in ("low","medium","high"):
        args = ["claude","--print","--effort",effort]
    else:
        return {"agent":agent,"argv":None,"status":"recommendation_only","executed":False,
                "mode":"experimental_effort_override","effort":effort,
                "effort_source":"explicit_user_override",
                "reasoning_control":"explicit_override_requested_unverified"}
    return {"agent":agent,"argv":args,"status":"documented_interface_not_locally_verified",
            "mode":"experimental_effort_override","effort":effort,
            "effort_source":"explicit_user_override",
            "reasoning_control":"explicit_override_requested_unverified",
            # P0 verification: this argv is a plan fragment, not a complete
            # execution argv — it has no --sandbox or --json flags. The
            # launcher adds those (experimental mode) or builds the argv
            # from the native template (native mode, agent_optimizer.native).
            "complete_execution_argv":False,
            "executed":False,"note":"Review supported model and flags locally. Uses existing host authorization; no automatic launch. Applied effort is not independently observed."}