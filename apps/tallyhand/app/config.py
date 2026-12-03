"""Runtime configuration, read from the environment (and a local .env file if present)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader: KEY=VALUE lines, existing environment wins."""
    if not path.is_file():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    session_cookie: str = "tallyhand_session"
    https_only_cookies: bool = False


def get_settings() -> Settings:
    _load_dotenv(BASE_DIR / ".env")
    return Settings(
        database_url=os.environ.get("DATABASE_URL", f"sqlite:///{BASE_DIR / 'tallyhand.db'}"),
        secret_key=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        https_only_cookies=os.environ.get("HTTPS_ONLY_COOKIES", "false").lower() == "true",
    )
