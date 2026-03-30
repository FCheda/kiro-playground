"""
File explorer router — provides CRUD endpoints for managing files in the
File_Store and tracking their processed status in the File_Index (SQL DB).

Endpoints
---------
GET    /files                    — list all files with processed status
POST   /files/upload             — upload one or more files
DELETE /files/{filename}         — delete a file from store and index
POST   /files/{filename}/process — trigger the processor pipeline
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import delete, select
from backend.db.models import FileIndex
from backend.db.session import async_session_factory
from backend.processor.pipeline import run_pipeline

router = APIRouter(tags=["files"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class ErrorResponse(BaseModel):
    detail: str
    code: str


class UploadResponse(BaseModel):
    filename: str
    status: str  # "created" | "updated"


class ProcessResponse(BaseModel):
    filename: str
    processed: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _error(detail: str, code: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(detail=detail, code=code).model_dump(),
    )


# ---------------------------------------------------------------------------
# GET /files
# ---------------------------------------------------------------------------


@router.get("/")
async def list_files(request: Request) -> list[dict]:
    """Return all files from File_Store merged with processed status from File_Index."""
    file_store = request.app.state.file_store
    sql_engine = request.app.state.sql_engine

    try:
        files = await file_store.list()
    except Exception as exc:
        import logging

        logging.getLogger(__name__).exception("Failed to list files from store")
        return _error(
            detail=f"Failed to list files: {exc}", code="STORE_ERROR", status_code=500
        )

    try:
        factory = async_session_factory(sql_engine)
        async with factory() as session:
            result = await session.execute(select(FileIndex))
            index_rows = {row.filename: row.processed for row in result.scalars().all()}
    except Exception as exc:
        import logging

        logging.getLogger(__name__).exception("Failed to query file index")
        index_rows = {}

    return [
        {
            "filename": f.filename,
            "file_size": f.file_size,
            "upload_timestamp": f.upload_timestamp.isoformat(),
            "processed": index_rows.get(f.filename, "false"),
        }
        for f in files
    ]


# ---------------------------------------------------------------------------
# POST /files/upload
# ---------------------------------------------------------------------------


@router.post("/upload")
async def upload_files(
    request: Request, files: list[UploadFile] = File(...)
) -> list[dict]:
    """Upload one or more files; upsert File_Index rows with processed='false'."""
    file_store = request.app.state.file_store
    sql_engine = request.app.state.sql_engine

    results: list[dict] = []
    factory = async_session_factory(sql_engine)

    for upload in files:
        filename = upload.filename or ""
        if not filename:
            continue
        try:
            data = await upload.read()
            file_size = len(data)

            exists = await file_store.exists(filename)
            await file_store.write(filename, data)

            async with factory() as session:
                result = await session.execute(
                    select(FileIndex).where(FileIndex.filename == filename)
                )
                row = result.scalar_one_or_none()

                if row is None:
                    row = FileIndex(
                        filename=filename,
                        file_size=file_size,
                        upload_timestamp=datetime.utcnow(),
                        processed="false",
                    )
                    session.add(row)
                else:
                    row.file_size = file_size
                    row.upload_timestamp = datetime.utcnow()
                    row.processed = "false"

                await session.commit()

            results.append(
                UploadResponse(
                    filename=filename,
                    status="updated" if exists else "created",
                ).model_dump()
            )
        except Exception as exc:
            import logging

            logging.getLogger(__name__).exception("Upload failed for %s", filename)
            return _error(
                detail=f"Upload failed for '{filename}': {exc}",
                code="UPLOAD_FAILED",
                status_code=500,
            )

    return results


# ---------------------------------------------------------------------------
# GET /files/{filename} — serve/download file
# ---------------------------------------------------------------------------


@router.get("/{filename}")
async def get_file(filename: str, request: Request):
    """Serve a file from the File_Store; browser will open PDFs inline."""
    file_store = request.app.state.file_store

    if not await file_store.exists(filename):
        return _error(
            detail=f"File '{filename}' not found.",
            code="FILE_NOT_FOUND",
            status_code=404,
        )

    data = await file_store.read(filename)

    import mimetypes

    content_type, _ = mimetypes.guess_type(filename)
    content_type = content_type or "application/octet-stream"

    # Use inline disposition so browsers open PDFs directly
    disposition = "inline" if content_type == "application/pdf" else "attachment"

    return StreamingResponse(
        iter([data]),
        media_type=content_type,
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# DELETE /files/{filename}
# ---------------------------------------------------------------------------


@router.delete("/{filename}")
async def delete_file(filename: str, request: Request):
    """Remove a file from File_Store and File_Index; 404 if not found."""
    file_store = request.app.state.file_store
    sql_engine = request.app.state.sql_engine

    if not await file_store.exists(filename):
        return _error(
            detail=f"File '{filename}' not found.",
            code="FILE_NOT_FOUND",
            status_code=404,
        )

    await file_store.delete(filename)

    factory = async_session_factory(sql_engine)
    async with factory() as session:
        await session.execute(delete(FileIndex).where(FileIndex.filename == filename))
        await session.commit()

    return {"filename": filename, "deleted": True}


# ---------------------------------------------------------------------------
# POST /files/{filename}/process
# ---------------------------------------------------------------------------


@router.post("/{filename}/process")
async def process_file(filename: str, request: Request):
    """Trigger the processor pipeline for a file; 404 if not found."""
    file_store = request.app.state.file_store
    sql_engine = request.app.state.sql_engine

    if not await file_store.exists(filename):
        return _error(
            detail=f"File '{filename}' not found.",
            code="FILE_NOT_FOUND",
            status_code=404,
        )

    factory = async_session_factory(sql_engine)
    async with factory() as session:
        processed = await run_pipeline(filename, file_store, session)

    return ProcessResponse(filename=filename, processed=processed).model_dump()
