"""Run an npm script of the website (web/package.json).

Used by Git hooks: pre-commit runs hooks in its own environment, so this script finds
npm itself (npm.cmd on Windows) and checks that the website's dependencies are installed.

Usage: python scripts/run_in_web.py <npm script> [args...]
Examples:
  python scripts/run_in_web.py lint
  python scripts/run_in_web.py format
"""

import shutil
import subprocess
import sys
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[1] / "web"


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    npm = shutil.which("npm")
    if npm is None:
        print("npm not found. Install Node.js (version in web/.node-version).", file=sys.stderr)
        return 1
    if not (WEB_DIR / "node_modules").is_dir():
        print("Website dependencies are not installed. Run: npm ci --prefix web", file=sys.stderr)
        return 1
    script, *args = argv
    command = [npm, "run", "--silent", script]
    if args:
        command += ["--", *args]
    return subprocess.call(command, cwd=WEB_DIR)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
