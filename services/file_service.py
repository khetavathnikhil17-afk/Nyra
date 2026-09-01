"""
File Service — File upload, storage, and management.

Handles uploads, storage backends (local/S3), secure access,
temporary files, and file metadata.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import FileUploadModel

logger = logging.getLogger("nyra.services.file")

# Allowed content types by category
ALLOWED_TYPES = {
    "image": {"image/jpeg", "image/png", "image/gif", "image/webp"},
    "document": {
        "application/pdf",
        "text/plain",
        "text/markdown",
        "application/json",
        "text/csv",
    },
    "audio": {"audio/mpeg", "audio/wav", "audio/ogg", "audio/webm"},
    "video": {"video/mp4", "video/webm"},
}

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


class FileService:
    """Manages file uploads, storage, and retrieval."""

    def __init__(
        self,
        db: AsyncSession,
        *,
        storage_root: str = "./uploads",
        temp_root: str = "./uploads/temp",
    ) -> None:
        self._db = db
        self._storage_root = Path(storage_root)
        self._temp_root = Path(temp_root)
        self._storage_root.mkdir(parents=True, exist_ok=True)
        self._temp_root.mkdir(parents=True, exist_ok=True)

    async def upload(
        self,
        user_id: str,
        filename: str,
        content_type: str,
        data: BinaryIO,
        *,
        is_temporary: bool = False,
        ttl_hours: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> FileUploadModel:
        """Upload a file and store it."""
        # Validate content type
        all_types = set()
        for types in ALLOWED_TYPES.values():
            all_types.update(types)
        if content_type not in all_types:
            raise ValueError(f"Unsupported content type: {content_type}")

        # Read and check size
        raw = data.read()
        if len(raw) > MAX_FILE_SIZE:
            raise ValueError(
                f"File too large: {len(raw)} bytes (max {MAX_FILE_SIZE})",
            )

        # Compute checksum (offload sync hash to thread)
        checksum = await asyncio.to_thread(
            lambda: hashlib.sha256(raw).hexdigest()
        )

        # Generate storage path
        file_id = str(uuid.uuid4())
        ext = Path(filename).suffix or ".bin"
        storage_filename = f"{file_id}{ext}"

        if is_temporary:
            storage_dir = self._temp_root / user_id
        else:
            storage_dir = self._storage_root / user_id
        storage_dir.mkdir(parents=True, exist_ok=True)

        storage_path = storage_dir / storage_filename
        await asyncio.to_thread(storage_path.write_bytes, raw)

        # Calculate expiry
        expires_at = None
        if is_temporary and ttl_hours:
            expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)

        # Create DB record
        file_record = FileUploadModel(
            id=file_id,
            user_id=user_id,
            filename=storage_filename,
            original_filename=filename,
            content_type=content_type,
            file_size=len(raw),
            storage_path=str(storage_path),
            is_temporary=is_temporary,
            expires_at=expires_at,
            checksum=checksum,
            metadata_json=metadata,
        )
        self._db.add(file_record)
        await self._db.flush()

        logger.info(
            "File uploaded: %s (%s, %d bytes)",
            filename, content_type, len(raw),
        )
        return file_record

    async def get_file(self, file_id: str) -> Optional[FileUploadModel]:
        """Get a file record by ID."""
        result = await self._db.execute(
            select(FileUploadModel).where(FileUploadModel.id == file_id),
        )
        return result.scalar_one_or_none()

    async def get_user_files(
        self,
        user_id: str,
        *,
        content_type_prefix: Optional[str] = None,
        include_temporary: bool = False,
        offset: int = 0,
        limit: int = 50,
    ) -> List[FileUploadModel]:
        """List files for a user."""
        stmt = select(FileUploadModel).where(
            FileUploadModel.user_id == user_id,
        )
        if not include_temporary:
            stmt = stmt.where(FileUploadModel.is_temporary == False)
        if content_type_prefix:
            stmt = stmt.where(
                FileUploadModel.content_type.like(f"{content_type_prefix}%"),
            )
        stmt = stmt.order_by(
            FileUploadModel.created_at.desc(),
        ).offset(offset).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def read_file(self, file_id: str) -> Optional[bytes]:
        """Read file contents from storage."""
        record = await self.get_file(file_id)
        if record is None:
            return None
        path = Path(record.storage_path)
        if not path.exists():
            return None
        return await asyncio.to_thread(path.read_bytes)

    async def delete_file(self, file_id: str) -> bool:
        """Delete a file from storage and database."""
        record = await self.get_file(file_id)
        if record is None:
            return False

        # Remove from storage
        path = Path(record.storage_path)
        if path.exists():
            await asyncio.to_thread(path.unlink)

        await self._db.delete(record)
        await self._db.flush()
        return True

    async def cleanup_expired(self) -> int:
        """Delete expired temporary files. Returns count cleaned."""
        now = datetime.now(timezone.utc)
        result = await self._db.execute(
            select(FileUploadModel).where(
                FileUploadModel.is_temporary == True,
                FileUploadModel.expires_at < now,
            ),
        )
        files = list(result.scalars().all())
        for f in files:
            path = Path(f.storage_path)
            if path.exists():
                await asyncio.to_thread(path.unlink)
            await self._db.delete(f)
        if files:
            await self._db.flush()
        return len(files)

    async def get_storage_usage(self, user_id: str) -> Dict[str, Any]:
        """Get storage usage stats for a user."""
        result = await self._db.execute(
            select(
                func.count(FileUploadModel.id),
                func.coalesce(func.sum(FileUploadModel.file_size), 0),
            ).where(FileUploadModel.user_id == user_id),
        )
        row = result.one()
        return {
            "file_count": row[0],
            "total_bytes": row[1],
            "total_mb": round(row[1] / (1024 * 1024), 2),
        }
