"""Build a private source-only archive of tracked and nonignored project files."""
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

def main():
    root = Path(__file__).resolve().parent.parent
    # Only known source locations; do not package local config, logs or usage snapshots.
    paths = subprocess.check_output(["git","-C",str(root),"ls-files","-z","--cached","--others","--exclude-standard"]).decode("utf-8").split("\0")
    exact = {"README.md","CHANGELOG.md","SECURITY.md","CONTRIBUTING.md",".gitignore"}
    prefixes = ("agent_optimizer/","skills/agent-optimizer/","docs/","templates/","tools/","tests/",".github/workflows/")
    target = root.parent / "AgentOptimizer-preview.zip"
    count = 0
    with ZipFile(target,"x",compression=ZIP_DEFLATED) as z:
        for name in sorted(set(paths)):
            if not name or name == "docs/PROGRESS.md":
                continue
            if name not in exact and not (name.startswith(prefixes) and Path(name).suffix in {".py",".md",".yml",".yaml"}):
                continue
            p = root / name
            if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root):
                continue
            z.write(p,"AgentOptimizer/"+name)
            count += 1
    with ZipFile(target) as z:
        if z.testzip() is not None:
            raise RuntimeError("Archive integrity check failed")
    print({"archive":str(target),"files":count,"sha256":hashlib.sha256(target.read_bytes()).hexdigest()})

if __name__ == "__main__":
    main()