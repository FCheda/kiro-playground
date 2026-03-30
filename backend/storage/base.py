from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class FileInfo:
    filename: str
    file_size: int
    upload_timestamp: datetime


class FileStoreProtocol(Protocol):
    async def write(self, filename: str, data: bytes) -> None: ...
    async def read(self, filename: str) -> bytes: ...
    async def delete(self, filename: str) -> None: ...
    async def list(self) -> list[FileInfo]: ...
    async def exists(self, filename: str) -> bool: ...
