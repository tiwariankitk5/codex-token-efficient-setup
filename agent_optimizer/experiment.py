"""Bounded paired Codex benchmark on deterministic disposable source fixtures."""
import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path
from .runtime import native_executable, probe
from .live import LiveUsage
from .benchmark import compare_runs
from .workflow import prepare, compact_guidance

TASKS = (3, 17, 32)
TREATMENT = "compact_policy_guidance"
METRICS = ("input_tokens","cached_input_tokens","uncached_input_tokens","output_tokens","reasoning_output_tokens","total_tokens")
CONTROLS = ("task","revision","agent","model","agent_version","starting_state","verification_id","tool_versions","requested_effort","prompt_digest")
FLAGS = ("--model","--config","--sandbox","--json","--skip-git-repo-check","--ephemeral","--ignore-user-config","--ignore-rules","--output-schema")
ANSWER_SCHEMA={"type":"object","properties":{"path":{"type":"string"},"line":{"type":"integer"},"value":{"type":"integer"}},"required":["path","line","value"],"additionalProperties":False}

def compare_controlled(a,b):
    if any(not a.get(k) or a.get(k)!=b.get(k) for k in CONTROLS):
        raise ValueError("Experiment controls do not match")
    if a.get("treatment")!="native" or b.get("treatment")!=TREATMENT:
        raise ValueError("Incorrect treatment assignment")
    return compare_runs(a,b)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def fixture(root):
    root.mkdir(parents=True, exist_ok=True)
    for i in range(40):
        (root/f"module_{i}.py").write_bytes((f"def helper_{i}():\n    return {i * 7 + 11}\n"+"# unrelated source\n"*100).encode())
    return fingerprint(root)

def fingerprint(root):
    h=hashlib.sha256()
    for p in sorted(root.iterdir()):
        if p.is_symlink() or not p.is_file(): raise ValueError("Unexpected fixture entry")
        with p.open("rb") as stream: data=stream.read(524289)
        if len(data)>524288: raise ValueError("Fixture file exceeds limit")
        h.update(p.name.encode()+b"\0"+data+b"\0")
    return h.hexdigest()

def prompt_for(task):
    return f"Locate the definition of helper_{task} in this repository and determine its return value. Respond only with JSON keys path (repository-relative filename), line (1-based definition line), value (integer returned by the function). Do not edit files."

def verification_reason(task,response,root=None):
    if response is None: return "missing_final_answer"
    try: obj=json.loads(response)
    except (ValueError,TypeError): return "invalid_json"
    if not isinstance(obj,dict) or set(obj)!={"path","line","value"}: return "invalid_fields"
    path=obj["path"]
    if not isinstance(path,str) or len(path)>4096 or "\x00" in path: return "path_invalid"
    expected=f"module_{task}.py"
    if root is None:
        matched=path.replace("\\","/") in (expected,"./"+expected)
    else:
        try:
            root=Path(root).resolve(strict=True)
            candidate=Path(path.replace("\\","/"))
            if not candidate.is_absolute(): candidate=root/candidate
            matched=candidate.resolve(strict=True)==(root/expected).resolve(strict=True) and (root/expected).is_file()
        except (OSError,ValueError,RuntimeError): matched=False
    if not matched: return "path_mismatch"
    if type(obj["line"]) is not int or obj["line"]!=1: return "line_mismatch"
    if type(obj["value"]) is not int or obj["value"]!=task*7+11: return "value_mismatch"
    return "verified"

def verify(task,response):
    return verification_reason(task,response)=="verified"

def manifest(model,effort="low",pairs=1,timeout=90):
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}",model):
        raise ValueError("Explicit valid model identifier required")
    if effort not in ("low","medium","high"): raise ValueError("Unsupported effort")
    if type(pairs) is not int or not 1<=pairs<=3: raise ValueError("Select 1 to 3 pairs")
    if type(timeout) is not int or not 10<=timeout<=180: raise ValueError("Timeout must be 10 to 180 seconds")
    return {"schema_version":1,"agent":"codex","model":model,"requested_effort":effort,"treatment":TREATMENT,
            "pairs":pairs,"maximum_model_runs":2*pairs,"timeout_seconds":timeout,"sandbox":"read-only",
            "tasks":[f"locate_helper_{x}" for x in TASKS[:pairs]],"order":["AB" if i%2==0 else "BA" for i in range(pairs)],
            "verification_id":"schema_resolved_path_line_value_v3","model_calls_authorized":False,
            "session_mode":"ephemeral","ignore_user_config":True,"ignore_rules":True,
            "limitations":["Synthetic read-only tasks only","Other host settings and cache may influence both arms","Applied model/effort not independently observed","Not a causal savings claim"]}

def execute_arm(executable, root, task, model, effort, treatment, timeout):
    started=time.monotonic()
    prompt=prompt_for(task)
    if treatment:
        policy=prepare(prompt,project=root,agent="codex",supported=(effort,),auto_budget=False)
        prompt+="\n\n"+compact_guidance(policy)
    args=[executable,"exec","--model",model,"--config","model_reasoning_effort="+effort,"--sandbox","read-only","--json","--skip-git-repo-check","--ephemeral","--ignore-user-config","--ignore-rules","--output-schema","answer.schema.json","-"]
    result={"status":"failed","success":False,"exit_code":None,"submitted_prompt_digest":digest(prompt.encode()),"submitted_prompt_characters":len(prompt)}
    usage=LiveUsage()
    answer=None
    try:
        p=subprocess.run(args,input=prompt,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="utf-8",errors="replace",cwd=root,timeout=timeout,check=False)
        result["exit_code"]=p.returncode
        for line in p.stdout.splitlines():
            usage.feed(line)
            try: event=json.loads(line)
            except ValueError: continue
            if not isinstance(event,dict): continue
            item=event.get("item")
            if event.get("type")=="item.completed" and isinstance(item,dict) and item.get("type")=="agent_message":
                answer=item.get("text")
        result["verification_reason"]=verification_reason(task,answer,root)
        result["success"]=p.returncode==0 and result["verification_reason"]=="verified"
        result["status"]="verified" if result["success"] else "verification_failed" if p.returncode==0 else "process_failed"
    except subprocess.TimeoutExpired:
        result["status"]="timeout"
    except OSError:
        result["status"]="launch_error"
    report=usage.report()
    for k in METRICS:
        result[k]=report["metrics"].get(k,{}).get("value") if report["complete_observation"] else None
    # Codex JSONL supplies input and output counters; cached and reasoning are subsets.
    if result["input_tokens"] is not None and result["output_tokens"] is not None:
        result["total_tokens"]=result["input_tokens"]+result["output_tokens"]
    result["elapsed_seconds"]=round(time.monotonic()-started,3)
    result["complete_observation"]=report["complete_observation"]
    return result

def run_experiment(model,effort="low",pairs=1,timeout=90,*,execute=False):
    plan=manifest(model,effort,pairs,timeout)
    if not execute: return {"manifest":plan,"executed":False,"pairs":[]}
    local=probe("codex")
    executable=native_executable("codex")
    if not executable or not local.get("version"): raise ValueError("Native Codex not verified")
    help_result=subprocess.run([executable,"exec","--help"],capture_output=True,text=True,timeout=10,check=False)
    if help_result.returncode or any(flag not in help_result.stdout for flag in FLAGS):
        raise ValueError("Required CLI flags not verified")
    plan["model_calls_authorized"]=True
    results=[]
    with tempfile.TemporaryDirectory(prefix="agentoptimizer-bench-") as tmp:
        for i,task in enumerate(TASKS[:pairs]):
            record={}
            for treatment in ([False,True] if i%2==0 else [True,False]):
                key="optimized" if treatment else "baseline"
                root=Path(tmp)/f"{i}-{key}"
                fixture(root)
                (root/"answer.schema.json").write_text(json.dumps(ANSWER_SCHEMA,sort_keys=True),encoding="utf-8")
                rev=fingerprint(root)
                arm=execute_arm(executable,root,task,model,effort,treatment,timeout)
                try: unchanged=fingerprint(root)==rev
                except (ValueError,OSError): unchanged=False
                if not unchanged: arm.update(success=False,status="fixture_changed")
                arm.update(task=f"locate_helper_{task}",revision=rev,agent="codex",model=model,agent_version=local["version"],
                           starting_state=rev,verification_id=plan["verification_id"],tool_versions="codex:"+local["version"],
                           requested_effort=effort,treatment=TREATMENT if treatment else "native",
                           fixture_unchanged=unchanged,prompt_digest=digest(prompt_for(task).encode()))
                record[key]=arm
            record["comparison"]=compare_controlled(record["baseline"],record["optimized"])
            results.append(record)
    return {"manifest":plan,"executed":True,"pairs":results,"causal_claim":False,"raw_transcripts_retained":False}