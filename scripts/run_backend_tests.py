"""Запускает тесты бэкенда интерпретатором из .venv проекта.

Используется хуком pre-push: pre-commit запускает хуки в своём окружении,
где нет зависимостей проекта, поэтому скрипт находит .venv сам.
Работает на Windows (.venv/Scripts) и Linux/macOS (.venv/bin).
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
        print("Не найдено виртуальное окружение .venv в корне репозитория.", file=sys.stderr)
        return 1
    return subprocess.call([str(python), "-m", "pytest", "backend", "-q"], cwd=REPO_ROOT)


if __name__ == "__main__":
    sys.exit(main())
