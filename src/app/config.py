"""Environment-driven settings."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Settings:
    tz_name: str = "Europe/Brussels"
    database_path: Path = Path("/data/baby.db")
    web_dir: Path | None = None  # dev only: serve the built SPA; nginx does it in the container

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.tz_name)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        e = os.environ if env is None else env
        settings = cls(
            tz_name=e.get("TZ") or "Europe/Brussels",
            database_path=Path(e.get("DATABASE_PATH", "/data/baby.db")),
            web_dir=Path(e["WEB_DIR"]) if e.get("WEB_DIR") else None,
        )
        _ = settings.tz  # fail at startup on a bad zone name
        return settings
