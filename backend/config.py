"""
Service factory module for the AI Chatbot File Explorer backend.

Reads environment variables (via pydantic-settings) and returns the appropriate
implementation for each service, falling back to local implementations with a
warning when remote credentials are absent.
"""

from __future__ import annotations

import logging
import os

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Absolute path to the backend/ directory — used to anchor local data paths
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Agent
    gemini_api_key: str = ""

    # File store
    file_store: str = "local"
    local_file_path: str = "./data/files"
    s3_bucket_name: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    gcs_bucket_name: str = ""
    google_application_credentials: str = ""

    # SQL database
    sql_database_url: str = ""
    local_sqlite_path: str = "./data/db.sqlite3"

    # Vector database
    vector_db_url: str = ""
    local_vector_path: str = "./data/chroma"

    # Graph database
    graph_db_url: str = ""

    # MongoDB
    mongodb_url: str = ""


# ---------------------------------------------------------------------------
# Factory functions
# ---------------------------------------------------------------------------


def get_file_store(settings: Settings):
    """Return the appropriate FileStore implementation based on settings.

    Falls back to LocalFileStore (with a warning) when cloud credentials are
    absent or FILE_STORE is not set to a recognised cloud provider.
    """
    store = settings.file_store.lower()

    if (
        store == "s3"
        and settings.s3_bucket_name
        and settings.aws_access_key_id
        and settings.aws_secret_access_key
    ):
        from backend.storage.s3 import S3FileStore  # noqa: PLC0415

        logger.info("File store: S3 (bucket=%s)", settings.s3_bucket_name)
        return S3FileStore(
            bucket_name=settings.s3_bucket_name,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )

    if (
        store == "gcs"
        and settings.gcs_bucket_name
        and settings.google_application_credentials
    ):
        from backend.storage.gcs import GCSFileStore  # noqa: PLC0415

        logger.info("File store: GCS (bucket=%s)", settings.gcs_bucket_name)
        return GCSFileStore(
            bucket_name=settings.gcs_bucket_name,
            credentials_path=settings.google_application_credentials,
        )

    # Fallback to local
    if store in ("s3", "gcs"):
        logger.warning(
            "File store: falling back to local folder at '%s' "
            "(FILE_STORE=%s but required credentials are absent).",
            settings.local_file_path,
            store,
        )
    else:
        logger.info("File store: local folder at '%s'.", settings.local_file_path)

    from backend.storage.local import LocalFileStore  # noqa: PLC0415

    return LocalFileStore(base_path=settings.local_file_path)


def get_sql_engine(settings: Settings):
    """Return an SQLAlchemy AsyncEngine.

    Uses the remote URL when SQL_DATABASE_URL is set; otherwise falls back to
    an aiosqlite engine pointing at LOCAL_SQLITE_PATH.
    """
    from sqlalchemy.ext.asyncio import create_async_engine  # noqa: PLC0415

    if settings.sql_database_url:
        logger.info("SQL DB: remote engine at '%s'.", settings.sql_database_url)
        return create_async_engine(settings.sql_database_url, echo=False)

    sqlite_url = f"sqlite+aiosqlite:///{settings.local_sqlite_path}"
    logger.warning(
        "SQL DB: falling back to local SQLite at '%s' (SQL_DATABASE_URL is not set).",
        settings.local_sqlite_path,
    )
    return create_async_engine(
        sqlite_url, echo=False, connect_args={"check_same_thread": False}
    )


def get_vector_client(settings: Settings):
    """Return a ChromaDB client.

    Uses an HttpClient when VECTOR_DB_URL is set; otherwise falls back to a
    PersistentClient at LOCAL_VECTOR_PATH.
    """
    import chromadb  # noqa: PLC0415

    if settings.vector_db_url:
        logger.info("Vector DB: remote ChromaDB at '%s'.", settings.vector_db_url)
        # Parse host/port from the URL (e.g. http://host:port)
        url = settings.vector_db_url.rstrip("/")
        # chromadb.HttpClient accepts host and port separately
        if "://" in url:
            _, netloc = url.split("://", 1)
        else:
            netloc = url
        if ":" in netloc:
            host, port_str = netloc.rsplit(":", 1)
            port = int(port_str)
        else:
            host = netloc
            port = 8000
        return chromadb.HttpClient(host=host, port=port)

    logger.warning(
        "Vector DB: falling back to local ChromaDB at '%s' (VECTOR_DB_URL is not set).",
        settings.local_vector_path,
    )
    return chromadb.PersistentClient(path=settings.local_vector_path)


def get_graph_client(settings: Settings):
    """Return a Gremlin graph client.

    Uses a DriverRemoteConnection when GRAPH_DB_URL is set; otherwise starts
    an in-process TinkerGraph via gremlin_python.
    """
    if settings.graph_db_url:
        from gremlin_python.driver.driver_remote_connection import (
            DriverRemoteConnection,
        )  # noqa: PLC0415

        logger.info("Graph DB: remote Gremlin server at '%s'.", settings.graph_db_url)
        return DriverRemoteConnection(settings.graph_db_url, "g")

    logger.warning(
        "Graph DB: falling back to in-memory stub (GRAPH_DB_URL is not set). "
        "TinkerGraph requires a running Java server; using a no-op stub for local dev."
    )

    # gremlin-python is a remote client only — there is no embeddable Python graph.
    # Return a simple namespace object so startup succeeds; swap for a real
    # Gremlin server URL via GRAPH_DB_URL when graph queries are needed.
    class _StubGraphClient:
        """No-op graph client for local development without a Gremlin server."""

        def __repr__(self) -> str:
            return "StubGraphClient(local-dev)"

    return _StubGraphClient()


def get_mongo_client(settings: Settings):
    """Return a MongoDB client.

    Uses pymongo.MongoClient when MONGODB_URL is set; otherwise falls back to
    a mongomock.MongoClient.
    """
    if settings.mongodb_url:
        import pymongo  # noqa: PLC0415

        logger.info("MongoDB: remote instance at '%s'.", settings.mongodb_url)
        return pymongo.MongoClient(settings.mongodb_url)

    logger.warning(
        "MongoDB: falling back to in-process mongomock (MONGODB_URL is not set)."
    )
    import mongomock  # noqa: PLC0415

    return mongomock.MongoClient()
