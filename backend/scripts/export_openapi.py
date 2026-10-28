"""Export the OpenAPI contract consumed by the web (TypeScript) and mobile (Dart) clients.

Usage: python scripts/export_openapi.py [--check]
--check exits non-zero if the committed schema differs (CI drift check, Part D §D.1.1).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import create_app  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "packages" / "openapi" / "openapi.json"


def render() -> str:
    schema = create_app().openapi()
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print("OpenAPI schema drift: run `python backend/scripts/export_openapi.py` and commit the result.")
            return 1
        print("OpenAPI schema up to date")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
