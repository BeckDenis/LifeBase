"""Run the backend tests with the interpreter from the project's .venv.

Used by the pre-push hook: pre-commit runs hooks in its own environment without the
project's dependencies, so this script locates .venv itself.
Works on Windows (.venv/Scripts) and Linux/macOS (.venv/bin).
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = [
    REPO_ROOT / ".venv" / "Scripts" / "python.exe",
    REPO_ROOT / ".venv" / "bin" / "python",
]


def main() -> int:
    python = next((p for p in CANDIDATES if p.exists()), None)
    if python is None:
        print("Virtual environment .venv not found in the repository root.", file=sys.stderr)
        return 1
    return subprocess.call([str(python), "-m", "pytest", "backend", "-q"], cwd=REPO_ROOT)


if __name__ == "__main__":
    sys.exit(main())
