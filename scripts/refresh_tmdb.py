"""Fetch entries' TMDB data again before the TMDB API terms' 6-month limit.

Run from the repository root with the project's .venv (Windows PowerShell):
    .\\.venv\\Scripts\\python.exe scripts\\refresh_tmdb.py
On the server a daily systemd timer runs it inside the backend container. Exits with 1
when TMDB_API_TOKEN is not set or TMDB cannot be reached (the next run continues).

The code lives in backend/app/cli/refresh_tmdb.py; this file only makes it runnable.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.cli.refresh_tmdb import main  # noqa: E402  (needs the path above)

if __name__ == "__main__":
    sys.exit(main())
