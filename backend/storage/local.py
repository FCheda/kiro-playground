from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone

from .base import FileInfo, FileStoreProtocol


class LocalFileStore:
    def __init__(self, base_path: str) -> None:
        self.base_path = base_path
        os.makedirs(base_path, exist_ok=True)

    def _full_path(self, filename: str) -> str:
        return os.path.join(self.base_path, filename)

    async def write(self, filename: str, data: bytes) -> None:
        path = self._full_path(filename)
        await asyncio.to_thread(self._sync_write, path, data)

    def _sync_write(self, path: str, data: bytes) -> None:
        with open(path, "wb") as f:
            f.write(data)

    async def read(self, filename: str) -> bytes:
        path = self._full_path(filename)
        if not os.path.exists(path):
            raise FileNotFoundError(f"File not found: {filename}")
        return await asyncio.to_thread(self._sync_read, path)

    def _sync_read(self, path: str) -> bytes:
        with open(path, "rb") as f:
            return f.read()

    async def delete(self, filename: str) -> None:
        path = self._full_path(filename)
        if not os.path.exists(path):
            raise FileNotFoundError(f"File not found: {filename}")
        await asyncio.to_thread(os.remove, path)

    async def list(self) -> list[FileInfo]:
        return await asyncio.to_thread(self._sync_list)

    def _sync_list(self) -> list[FileInfo]:
        entries = []
        for name in os.listdir(self.base_path):
            full = os.path.join(self.base_path, name)
            if os.path.isfile(full):
                stat = os.stat(full)
                entries.append(
                    FileInfo(
                        filename=name,
                        file_size=stat.st_size,
                        upload_timestamp=datetime.fromtimestamp(
                            stat.st_mtime, tz=timezone.utc
                        ),
                    )
                )
        return entries

    async def exists(self, filename: str) -> bool:
        path = self._full_path(filename)
        return await asyncio.to_thread(os.path.exists, path)
