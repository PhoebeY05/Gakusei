"""Alembic migration environment.

Pulls the database URL and target metadata from the application so migrations
and runtime stay in sync. A safety backup of the SQLite file is taken before
any migration runs.
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from logging.config import fileConfig

from alembic import context

# Import models so their tables register on Base.metadata.
from app import models  # noqa: F401,E402
from app.config import get_settings
from app.db import Base, build_engine

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
settings = get_settings()


def render_item(type_, obj, autogen_context):  # noqa: ANN001, ANN201
    """Ensure custom column types import their module in generated migrations."""
    if type_ == "type" and obj.__class__.__module__.startswith("app."):
        autogen_context.imports.add(f"import {obj.__class__.__module__}")
    return False  # fall back to default rendering


def _backup_sqlite() -> None:
    """Copy the SQLite DB to backups/ before applying a migration."""
    db_path = settings.db_path
    if db_path is None or not db_path.exists():
        return
    backups = settings.data_dir / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    shutil.copy2(db_path, backups / f"budget-premigration-{stamp}.db")


def run_migrations_offline() -> None:
    context.configure(
        url=settings.resolved_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    _backup_sqlite()
    connectable = build_engine(settings.resolved_database_url)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # SQLite needs batch mode for ALTER
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
