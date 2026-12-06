"""Offline reproducible retrieval pilot; never invokes models."""
import tempfile,time,statistics
from pathlib import Path
from .retrieval import retrieve
def retrieval_pilot():
    samples=[]
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        for i in range(40):
            (root/f"module_{i}.py").write_text(f"def helper_{i}():\n    return {i}\n"+"# unrelated source\n"*100,encoding="utf-8")
        for i in (3,17,32):
            query=f"helper_{i}"
            start=time.perf_counter()
            baseline="\n".join(p.read_text(encoding="utf-8") for p in sorted(root.glob("*.py")))
            baseline_time=time.perf_counter()-start
            r=retrieve(root,query,kind="definition")
            expected=f"module_{i}.py"
            success=len(r["matches"])==1 and r["matches"][0]["path"]==expected and r["matches"][0]["line"]==1
            samples.append({"task":query,"baseline_success":f"def {query}():" in baseline,"optimized_success":success,
                            "baseline_source_chars":len(baseline),"optimized_excerpt_chars":r["returned_characters"],
                            "baseline_elapsed_seconds":round(baseline_time,6),"optimized_elapsed_seconds":r["elapsed_seconds"]})
    return {"kind":"synthetic_local_retrieval_pilot","samples":samples,
            "all_verified":all(x["baseline_success"] and x["optimized_success"] for x in samples),
            "model_calls":0,"token_savings":None,"subscription_savings":None,
            "note":"Compares source character volume only against deliberate full-source baseline. Not end-to-end model evaluation."}