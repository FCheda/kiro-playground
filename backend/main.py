"""
FastAPI application entry point for the AI Chatbot File Explorer.

Initialises all five service backends (file store, SQL DB, vector DB, graph DB,
MongoDB) during the lifespan startup phase so they are ready before the first
request is served.  Service instances are stored on ``app.state`` for use by
routers.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle handler.

    All five services are initialised here.  The application will not accept
    requests until this coroutine yields.
    """
    # ------------------------------------------------------------------
    # 1. Load settings — raises ValueError if GEMINI_API_KEY is missing
    # ------------------------------------------------------------------
    from backend.config import (
        Settings,
        get_file_store,
        get_graph_client,
        get_mongo_client,
        get_sql_engine,
        get_vector_client,
    )

    settings = Settings()  # type: ignore[call-arg]
    app.state.settings = settings

    # ------------------------------------------------------------------
    # 2. Create local directories / files as needed
    # ------------------------------------------------------------------
    # Local file store directory
    local_file_path = Path(settings.local_file_path)
    local_file_path.mkdir(parents=True, exist_ok=True)

    # SQLite parent directory
    local_sqlite_path = Path(settings.local_sqlite_path)
    local_sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    # ChromaDB persistent directory
    local_vector_path = Path(settings.local_vector_path)
    local_vector_path.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 3. Initialise all five service backends
    # ------------------------------------------------------------------
    file_store = get_file_store(settings)
    sql_engine = get_sql_engine(settings)
    vector_client = get_vector_client(settings)
    graph_client = get_graph_client(settings)
    mongo_client = get_mongo_client(settings)

    # ------------------------------------------------------------------
    # 4. Run Alembic migrations
    # ------------------------------------------------------------------
    _run_alembic_migrations()

    # ------------------------------------------------------------------
    # 5. Log active backend for each service
    # ------------------------------------------------------------------
    _log_active_backends(settings)

    # ------------------------------------------------------------------
    # 6. Store service instances in app.state
    # ------------------------------------------------------------------
    app.state.file_store = file_store
    app.state.sql_engine = sql_engine
    app.state.vector_client = vector_client
    app.state.graph_client = graph_client
    app.state.mongo_client = mongo_client

    logger.info("Startup complete — all services are ready.")

    yield

    # ------------------------------------------------------------------
    # Shutdown: dispose async engine if applicable
    # ------------------------------------------------------------------
    try:
        await sql_engine.dispose()
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run_alembic_migrations() -> None:
    """Run Alembic migrations in-process (no subprocess, no env issues)."""
    try:
        from alembic import command
        from alembic.config import Config

        alembic_cfg = Config(str(Path(__file__).parent / "alembic.ini"))
        alembic_cfg.set_main_option(
            "script_location", str(Path(__file__).parent / "alembic")
        )
        command.upgrade(alembic_cfg, "head")
        logger.info("Alembic migrations applied successfully.")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Alembic migration failed: %s", exc)


def _log_active_backends(settings) -> None:
    """Log which backend is active for each of the five services."""
    # File store
    store = settings.file_store.lower()
    if (
        store == "s3"
        and settings.s3_bucket_name
        and settings.aws_access_key_id
        and settings.aws_secret_access_key
    ):
        logger.info("Active file store  : S3 (bucket=%s)", settings.s3_bucket_name)
    elif (
        store == "gcs"
        and settings.gcs_bucket_name
        and settings.google_application_credentials
    ):
        logger.info("Active file store  : GCS (bucket=%s)", settings.gcs_bucket_name)
    else:
        logger.info("Active file store  : local (%s)", settings.local_file_path)

    # SQL DB
    if settings.sql_database_url:
        logger.info("Active SQL DB      : remote (%s)", settings.sql_database_url)
    else:
        logger.info(
            "Active SQL DB      : local SQLite (%s)", settings.local_sqlite_path
        )

    # Vector DB
    if settings.vector_db_url:
        logger.info("Active vector DB   : remote ChromaDB (%s)", settings.vector_db_url)
    else:
        logger.info(
            "Active vector DB   : local ChromaDB (%s)", settings.local_vector_path
        )

    # Graph DB
    if settings.graph_db_url:
        logger.info("Active graph DB    : remote Gremlin (%s)", settings.graph_db_url)
    else:
        logger.info("Active graph DB    : local TinkerGraph (in-process)")

    # MongoDB
    if settings.mongodb_url:
        logger.info("Active MongoDB     : remote (%s)", settings.mongodb_url)
    else:
        logger.info("Active MongoDB     : local mongomock (in-process)")


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="AI Chatbot File Explorer",
    description="LangGraph/Gemini chatbot with a file explorer backed by four switchable databases.",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow all origins for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

from backend.routers.chat import router as chat_router  # noqa: E402
from backend.routers.files import router as files_router  # noqa: E402

app.include_router(chat_router, prefix="/chat")
app.include_router(files_router, prefix="/files")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@app.get("/health")
async def health_check():
    """Basic liveness probe."""
    return {"status": "ok"}
