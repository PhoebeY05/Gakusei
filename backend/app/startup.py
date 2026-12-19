"""Startup routines: apply migrations, then seed baseline data.

For a local single-user app it is convenient to bring the schema up to date on
boot rather than asking the user to run a migration command.
"""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config

from alembic import command
from app.db import session_scope
from app.seed import seed_all

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(cfg, "head")


def initialize() -> None:
    run_migrations()
    with session_scope() as session:
        seed_all(session)
