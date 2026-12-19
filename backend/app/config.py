"""Application configuration, sourced from environment variables.

Kept deliberately small and explicit. Everything that could differ between a
local-only deployment and a future hosted one lives here so the rest of the
code never reads os.environ directly.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root is backend/ ; data lives under backend/var by default so it is
# easy to back up and is covered by .gitignore.
BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = BACKEND_ROOT / "var"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BUDGET_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Networking: localhost only by default ---
    host: str = "127.0.0.1"
    port: int = 8787

    # --- Storage ---
    data_dir: Path = DEFAULT_DATA_DIR
    database_url: str | None = None  # if unset, derived from data_dir

    # --- Import watched folder ---
    # Defaults to the iCloud Drive "Bank Statements" folder on macOS. Override
    # with BUDGET_INBOX_DIR. The watcher creates it on startup if missing.
    inbox_dir: Path = Field(
        default_factory=lambda: Path.home()
        / "Library"
        / "Mobile Documents"
        / "com~apple~CloudDocs"
        / "Bank Statements"
    )

    # --- CORS: the Vite dev server origin ---
    frontend_origin: str = "http://localhost:5173"

    # --- Home base for location tagging ---
    home_country: str = "IE"
    home_timezone: str = "Europe/Dublin"

    # --- Reporting currencies (shown side by side everywhere) ---
    primary_currency: str = "EUR"
    secondary_currency: str = "SGD"

    # --- FX ---
    # When false, the FX service never reaches the network (used in tests, and
    # could be set for a fully offline run). Rates then come from cache only.
    fx_allow_network: bool = True

    # --- Recommendations ---
    # When false (the default), the cost-index service never reaches the
    # network: indices come from the bundled snapshot + cache only. Tests and
    # the offline-first default rely on this staying false.
    recommend_allow_network: bool = False

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{self.data_dir / 'budget.db'}"

    @property
    def db_path(self) -> Path | None:
        url = self.resolved_database_url
        prefix = "sqlite:///"
        if url.startswith(prefix):
            return Path(url[len(prefix):])
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
