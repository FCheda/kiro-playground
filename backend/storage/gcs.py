from __future__ import annotations

import asyncio
from datetime import timezone

from google.cloud import storage as gcs
from google.api_core.exceptions import NotFound

from .base import FileInfo, FileStoreProtocol


class GCSFileStore:
    def __init__(self, bucket_name: str, credentials_path: str) -> None:
        self.bucket_name = bucket_name
        self._client = gcs.Client.from_service_account_json(credentials_path)
        self._bucket = self._client.bucket(bucket_name)

    async def write(self, filename: str, data: bytes) -> None:
        blob = self._bucket.blob(filename)
        await asyncio.to_thread(blob.upload_from_string, data)

    async def read(self, filename: str) -> bytes:
        blob = self._bucket.blob(filename)
        try:
            return await asyncio.to_thread(blob.download_as_bytes)
        except NotFound:
            raise FileNotFoundError(f"File not found: {filename}")

    async def delete(self, filename: str) -> None:
        blob = self._bucket.blob(filename)
        try:
            await asyncio.to_thread(blob.delete)
        except NotFound:
            raise FileNotFoundError(f"File not found: {filename}")

    async def list(self) -> list[FileInfo]:
        return await asyncio.to_thread(self._sync_list)

    def _sync_list(self) -> list[FileInfo]:
        entries = []
        for blob in self._client.list_blobs(self.bucket_name):
            ts = blob.updated.astimezone(timezone.utc) if blob.updated else None
            entries.append(
                FileInfo(
                    filename=blob.name,
                    file_size=blob.size or 0,
                    upload_timestamp=ts,
                )
            )
        return entries

    async def exists(self, filename: str) -> bool:
        blob = self._bucket.blob(filename)
        return await asyncio.to_thread(blob.exists)
