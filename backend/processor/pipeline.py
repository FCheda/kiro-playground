"""
Processor pipeline — reads a file from the File_Store, tracks status in the
File_Index, runs stubbed extraction, and returns the final processed status.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import FileIndex
from backend.storage.base import FileStoreProtocol

logger = logging.getLogger(__name__)


async def run_pipeline(
    filename: str,
    file_store: FileStoreProtocol,
    db_session: AsyncSession,
) -> str:
    """Run the processing pipeline for *filename*.

    Returns the final ``processed`` status string (``"true"`` on success,
    ``"error"`` on failure).  The status will never remain ``"processing"``
    after this coroutine returns.
    """
    # 1. Read the file from File_Store
    await file_store.read(filename)

    # 2. Look up the FileIndex row
    result = await db_session.execute(
        select(FileIndex).where(FileIndex.filename == filename)
    )
    row = result.scalar_one()

    # 3. Mark as processing and commit
    row.processed = "processing"
    await db_session.commit()

    try:
        # 4. Stubbed extraction placeholder
        await asyncio.sleep(0)

        # 5. Success — mark as true
        row.processed = "true"
        await db_session.commit()
        return "true"

    except Exception as exc:  # noqa: BLE001
        # 6. Failure — store error detail and mark as error
        logger.exception("Pipeline failed for %s", filename)
        metadata = row.metadata_json or {}
        metadata["error"] = str(exc)
        row.metadata_json = metadata
        row.processed = "error"
        await db_session.commit()
        return "error"
