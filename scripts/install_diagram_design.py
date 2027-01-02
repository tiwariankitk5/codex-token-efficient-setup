#!/usr/bin/env python3
"""Explicit, project-local installation of the upstream Diagram Design Agent Skill.

The installer does nothing on import. Running it downloads a pinned Git commit,
copies only the skill package and MIT license, and never executes upstream scripts.
Generated skill files are intentionally ignored by Git.
"""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

UPSTREAM_URL = "https://github.com/cathrynlavery/diagram-design.git"
UPSTREAM_SHA = "bba73a8115d619bf7b48256b1bf81d5351f26463"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DESTINATION = PROJECT_ROOT / ".agents" / "skills" / "diagram-design"


def git(*args):
    result = subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True,
        timeout=180,
    )
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true",
        help="Inspect the local installation without fetching or changing anything",
    )
    args = parser.parse_args()
    marker = DESTINATION / ".upstream-commit"
    if args.check:
        if marker.is_file() and (DESTINATION / "SKILL.md").is_file():
            actual = marker.read_text(encoding="utf-8").strip()
            print(f"Diagram Design installed: {actual}")
            if actual != UPSTREAM_SHA:
                raise SystemExit("Installed revision differs from the pinned revision.")
            return
        raise SystemExit("Diagram Design is not installed in this checkout.")

    if DESTINATION.exists() or DESTINATION.is_symlink():
        raise SystemExit(
            f"{DESTINATION} already exists. Refusing to overwrite a skill; "
            "use --check to inspect it."
        )

    with tempfile.TemporaryDirectory(prefix="diagram-design-") as tmp:
        checkout = Path(tmp) / "source"
        git("init", "--quiet", str(checkout))
        git("-C", str(checkout), "fetch", "--quiet", "--no-tags", "--depth", "1",
            UPSTREAM_URL, UPSTREAM_SHA)
        git("-C", str(checkout), "checkout", "--quiet", "--detach", "FETCH_HEAD")
        if git("-C", str(checkout), "rev-parse", "HEAD") != UPSTREAM_SHA:
            raise SystemExit("Fetched upstream revision did not match the pin.")
        skill = checkout / "skills" / "diagram-design"
        if not (skill / "SKILL.md").is_file():
            raise SystemExit("Upstream skill layout changed unexpectedly.")
        if not (checkout / "LICENSE").is_file():
            raise SystemExit("Upstream license is missing.")
        DESTINATION.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copytree(skill, DESTINATION, symlinks=False)
            shutil.copy2(checkout / "LICENSE", DESTINATION / "LICENSE.upstream")
            marker.write_text(UPSTREAM_SHA + "\n", encoding="utf-8")
        except Exception:
            shutil.rmtree(DESTINATION, ignore_errors=True)
            raise
    print(f"Installed Diagram Design {UPSTREAM_SHA[:12]} to {DESTINATION}")
    print("Restart your agent session if it caches Agent Skill discovery.")
    print("Before making a diagram, complete the skill's first-time style/profile gate.")


if __name__ == "__main__":
    main()
