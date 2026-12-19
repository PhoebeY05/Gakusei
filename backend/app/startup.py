"""Startup routines: apply migrations, then seed baseline data.

For a local single-user app it is convenient to bring the schema up to date on
boot rather than asking the user to run a migration command.
"""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config

from alembic import command
from app.config import get_settings
from app.db import session_scope
from app.events import bus
from app.seed import seed_all
from app.watcher.folder import FolderWatcher

BACKEND_ROOT = Path(__file__).resolve().parent.parent

_watcher: FolderWatcher | None = None


def run_migrations() -> None:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(cfg, "head")


def initialize() -> None:
    run_migrations()
    with session_scope() as session:
        seed_all(session)


def start_watcher() -> None:
    """Start the inbox folder watcher, wiring its notifications to the bus."""
    global _watcher
    settings = get_settings()
    _watcher = FolderWatcher(settings.inbox_dir, notifier=bus.notify)
    _watcher.start()


def stop_watcher() -> None:
    global _watcher
    if _watcher is not None:
        _watcher.stop()
        _watcher = None
