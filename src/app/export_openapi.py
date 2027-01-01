"""Write the committed OpenAPI document: `python -m app.export_openapi`."""

from __future__ import annotations

import json
from pathlib import Path

from app.config import Settings
from app.main import create_app

OUT = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def main() -> None:
    app = create_app(Settings(database_path=Path("/nonexistent/x.db")))
    OUT.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
