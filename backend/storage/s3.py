from __future__ import annotations

import asyncio
from datetime import timezone

import boto3
from botocore.exceptions import ClientError

from .base import FileInfo, FileStoreProtocol


class S3FileStore:
    def __init__(
        self, bucket_name: str, aws_access_key_id: str, aws_secret_access_key: str
    ) -> None:
        self.bucket_name = bucket_name
        self._client = boto3.client(
            "s3",
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )

    async def write(self, filename: str, data: bytes) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self.bucket_name,
            Key=filename,
            Body=data,
        )

    async def read(self, filename: str) -> bytes:
        try:
            response = await asyncio.to_thread(
                self._client.get_object,
                Bucket=self.bucket_name,
                Key=filename,
            )
            return await asyncio.to_thread(response["Body"].read)
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
                raise FileNotFoundError(f"File not found: {filename}") from e
            raise

    async def delete(self, filename: str) -> None:
        if not await self.exists(filename):
            raise FileNotFoundError(f"File not found: {filename}")
        await asyncio.to_thread(
            self._client.delete_object,
            Bucket=self.bucket_name,
            Key=filename,
        )

    async def list(self) -> list[FileInfo]:
        return await asyncio.to_thread(self._sync_list)

    def _sync_list(self) -> list[FileInfo]:
        entries = []
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket_name):
            for obj in page.get("Contents", []):
                entries.append(
                    FileInfo(
                        filename=obj["Key"],
                        file_size=obj["Size"],
                        upload_timestamp=obj["LastModified"].astimezone(timezone.utc),
                    )
                )
        return entries

    async def exists(self, filename: str) -> bool:
        try:
            await asyncio.to_thread(
                self._client.head_object,
                Bucket=self.bucket_name,
                Key=filename,
            )
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
                return False
            raise
