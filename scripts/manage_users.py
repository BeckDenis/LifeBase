"""Manage LifeBase users and the email allow-list.

Run from the repository root with the project's .venv (Windows PowerShell):
    .\\.venv\\Scripts\\python.exe scripts\\manage_users.py --help
Examples (arguments after the script name):
    create-admin admin@example.test --name "Admin"
    allow friend@example.test
    list

The code lives in backend/app/cli/manage_users.py; this file only makes it runnable.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.cli.manage_users import main  # noqa: E402  (needs the path above)

if __name__ == "__main__":
    sys.exit(main())
