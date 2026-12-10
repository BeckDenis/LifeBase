"""Run a Python module with the interpreter from the project's .venv.

Used by Git hooks: pre-commit runs hooks in its own environment without the project's
dependencies, so this script locates .venv itself. Works on Windows (.venv/Scripts)
and Linux/macOS (.venv/bin).

Usage: python scripts/run_in_venv.py <directory> <module> [args...]
  <directory> is relative to the repository root, e.g. "." or "backend".
Examples:
  python scripts/run_in_venv.py . pytest backend -q
  python scripts/run_in_venv.py backend mypy --config-file pyproject.toml
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = [
    REPO_ROOT / ".venv" / "Scripts" / "python.exe",
    REPO_ROOT / ".venv" / "bin" / "python",
]


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    python = next((p for p in CANDIDATES if p.exists()), None)
    if python is None:
        print("Virtual environment .venv not found in the repository root.", file=sys.stderr)
        return 1
    directory, module, *args = argv
    return subprocess.call([str(python), "-m", module, *args], cwd=REPO_ROOT / directory)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
