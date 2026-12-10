"""Write the API's OpenAPI schema to docs/api/openapi.json, or check that it is current.

The committed schema is the contract that clients are generated from (the website now,
Android and iOS later). A backend test fails when the file is out of date, and the web
CI job checks that the generated website client matches it.

Usage (from the repository root):
    .\\.venv\\Scripts\\python.exe scripts\\export_openapi.py          # write the file
    .\\.venv\\Scripts\\python.exe scripts\\export_openapi.py --check  # exit 1 if outdated
"""

import argparse
import json
from pathlib import Path

from app.main import create_app

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "docs" / "api" / "openapi.json"


def schema_text() -> str:
    """The current schema as stable, readable JSON (same output on every machine)."""
    return json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export the OpenAPI schema.")
    parser.add_argument("--check", action="store_true", help="only check, do not write")
    args = parser.parse_args(argv)
    current = schema_text()
    if args.check:
        saved = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else ""
        if saved != current:
            print(f"{SCHEMA_PATH} is out of date. Run scripts/export_openapi.py")
            return 1
        print("OpenAPI schema is up to date.")
        return 0
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(current, encoding="utf-8", newline="\n")
    print(f"Wrote {SCHEMA_PATH}")
    return 0
