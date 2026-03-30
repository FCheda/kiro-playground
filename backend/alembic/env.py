"""Alembic environment — sync SQLite for migrations."""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

# ---------------------------------------------------------------------------
# Alembic Config object
# ---------------------------------------------------------------------------
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ---------------------------------------------------------------------------
# Target metadata
# ---------------------------------------------------------------------------
from backend.db.models import Base  # noqa: E402

target_metadata = Base.metadata

# ---------------------------------------------------------------------------
# Resolve the SQLite URL — use sync driver for migrations
# ---------------------------------------------------------------------------
_raw_url = os.environ.get("SQL_DATABASE_URL", "")

if _raw_url:
    # Strip async driver prefix if present so we get a sync connection
    _sync_url = _raw_url.replace("sqlite+aiosqlite", "sqlite").replace("+asyncpg", "")
else:
    # Default: workspace root data/db.sqlite3
    _workspace_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    _db_path = os.path.join(_workspace_root, "data", "db.sqlite3")
    os.makedirs(os.path.dirname(_db_path), exist_ok=True)
    _sync_url = f"sqlite:///{_db_path}"

config.set_main_option("sqlalchemy.url", _sync_url)


# ---------------------------------------------------------------------------
# Offline mode
# ---------------------------------------------------------------------------
def run_migrations_offline() -> None:
    context.configure(
        url=_sync_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


# ---------------------------------------------------------------------------
# Online mode (sync)
# ---------------------------------------------------------------------------
def run_migrations_online() -> None:
    engine = create_engine(_sync_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
