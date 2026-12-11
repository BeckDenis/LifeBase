"""Load the made-up demo data from seed/ into the local database.

Run from the repository root with the project's .venv (Windows PowerShell), after
applying migrations:
    .\\.venv\\Scripts\\python.exe scripts\\load_demo.py --member you@example.test
--member adds your own local account to the demo watchlists. Never runs with
APP_ENV=production.

The code lives in backend/app/cli/load_demo.py; this file only makes it runnable.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.cli.load_demo import main  # noqa: E402  (needs the path above)

if __name__ == "__main__":
    sys.exit(main())
