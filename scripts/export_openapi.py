"""Write the API's OpenAPI schema to docs/api/openapi.json (or check it with --check).

Run from the repository root with the project's .venv (Windows PowerShell):
    .\\.venv\\Scripts\\python.exe scripts\\export_openapi.py

The code lives in backend/app/cli/export_openapi.py; this file only makes it runnable.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.cli.export_openapi import main  # noqa: E402  (needs the path above)

if __name__ == "__main__":
    sys.exit(main())
