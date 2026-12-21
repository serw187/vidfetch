# vidfetch/storage/history_repository.py
"""Async SQLite history repository with versioned migrations and CSV export."""
from __future__ import annotations

import csv
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional

import aiosqlite

from vidfetch.core.entities import (
    DownloadJob,
    DownloadProfile,
    DownloadStatus,
    SubtitleFormat,
    SubtitleTrack,
    VideoFormat,
    VideoMetadata,
    VideoQuality,
)
from vidfetch.core.exceptions import StorageError

logger = logging.getLogger(__name__)

_SCHEMA_VERSION = 1

_DDL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS download_history (
    job_id          TEXT PRIMARY KEY,
    url             TEXT NOT NULL,
    title           TEXT NOT NULL,
    provider_id     TEXT NOT NULL,
    format_id       TEXT NOT NULL,
    format_ext      TEXT NOT NULL,
    status          TEXT NOT NULL,
    progress_pct    REAL NOT NULL DEFAULT 0,
    error_message   TEXT,
    output_dir      TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_history_url ON download_history(url);
CREATE INDEX IF NOT EXISTS idx_history_status ON download_history(status);
CREATE INDEX IF NOT EXISTS idx_history_created ON download_history(created_at);
"""


class HistoryRepository:
    """Async SQLite repository for completed and in-flight download jobs.

    Args:
        db_path: Path to the SQLite database file.
    """

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def _db(self) -> aiosqlite.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return aiosqlite.connect(self._db_path)   # returns context manager, not awaitable

    async def migrate(self) -> None:
        """Apply all pending schema migrations.

        Safe to call on every application start — already-applied
        migrations are skipped.

        Raises:
            StorageError: On any database error.
        """
        try:
            async with self._db() as conn:
                conn.row_factory = aiosqlite.Row
                await conn.executescript(_DDL)
                async with conn.execute("SELECT version FROM schema_version") as cur:
                    row = await cur.fetchone()
                current_version = row["version"] if row else 0
                if current_version < _SCHEMA_VERSION:
                    await conn.execute(
                        "INSERT OR REPLACE INTO schema_version(version) VALUES (?)",
                        (_SCHEMA_VERSION,),
                    )
                    await conn.commit()
                    logger.info("Database migrated to schema version %d", _SCHEMA_VERSION)
        except aiosqlite.Error as exc:
            raise StorageError(f"Migration failed: {exc}") from exc

    async def add(self, job: DownloadJob) -> None:
        """Insert or replace a job record.

        Args:
            job: The completed (or failed) job to persist.

        Raises:
            StorageError: On database error.
        """
        try:
            async with self._db() as conn:
                conn.row_factory = aiosqlite.Row
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO download_history
                        (job_id, url, title, provider_id, format_id, format_ext,
                         status, progress_pct, error_message, output_dir, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job.job_id,
                        job.metadata.url,
                        job.metadata.title,
                        job.metadata.provider_id,
                        job.chosen_format.format_id,
                        job.chosen_format.ext,
                        job.status.value,
                        job.progress_pct,
                        job.error_message,
                        str(job.output_dir),
                        job.created_at.isoformat(),
                    ),
                )
                await conn.commit()
        except aiosqlite.Error as exc:
            raise StorageError(f"Failed to add job to history: {exc}") from exc

    async def exists(self, url: str) -> bool:
        """Check whether a URL has already been successfully downloaded.

        Args:
            url: Video URL to check.

        Returns:
            ``True`` if a DONE record exists for *url*.

        Raises:
            StorageError: On database error.
        """
        try:
            async with self._db() as conn:
                conn.row_factory = aiosqlite.Row
                async with conn.execute(
                    "SELECT 1 FROM download_history WHERE url=? AND status=?",
                    (url, DownloadStatus.DONE.value),
                ) as cur:
                    return await cur.fetchone() is not None
        except aiosqlite.Error as exc:
            raise StorageError(f"Failed to check existence: {exc}") from exc

    async def search(
        self,
        query: Optional[str] = None,
        provider: Optional[str] = None,
        status: Optional[DownloadStatus] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> list[DownloadJob]:
        """Query the history with optional filters.

        Args:
            query: Free-text match against title or URL.
            provider: Filter by ``provider_id``.
            status: Filter by :class:`~vidfetch.core.entities.DownloadStatus`.
            date_from: Inclusive start date filter.
            date_to: Inclusive end date filter.

        Returns:
            Matching :class:`~vidfetch.core.entities.DownloadJob` list.

        Raises:
            StorageError: On database error.
        """
        conditions: list[str] = []
        params: list[object] = []

        if query:
            conditions.append("(title LIKE ? OR url LIKE ?)")
            params += [f"%{query}%", f"%{query}%"]
        if provider:
            conditions.append("provider_id = ?")
            params.append(provider)
        if status:
            conditions.append("status = ?")
            params.append(status.value)
        if date_from:
            conditions.append("created_at >= ?")
            params.append(date_from.isoformat())
        if date_to:
            conditions.append("created_at <= ?")
            params.append(f"{date_to.isoformat()}T23:59:59")

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM download_history {where} ORDER BY created_at DESC"

        try:
            async with self._db() as conn:
                conn.row_factory = aiosqlite.Row
                async with conn.execute(sql, params) as cur:
                    rows = await cur.fetchall()
            return [self._row_to_job(r) for r in rows]
        except aiosqlite.Error as exc:
            raise StorageError(f"Search failed: {exc}") from exc

    async def delete(self, job_id: str) -> None:
        """Delete a job record by ID.

        Args:
            job_id: UUID of the job to delete.

        Raises:
            StorageError: On database error.
        """
        try:
            async with self._db() as conn:
                conn.row_factory = aiosqlite.Row
                await conn.execute(
                    "DELETE FROM download_history WHERE job_id=?", (job_id,)
                )
                await conn.commit()
        except aiosqlite.Error as exc:
            raise StorageError(f"Failed to delete job {job_id}: {exc}") from exc

    async def export_csv(self, path: Path) -> None:
        """Export the full history to a CSV file.

        Args:
            path: Destination file path (created or overwritten).

        Raises:
            StorageError: On database or I/O error.
        """
        try:
            rows = await self.search()
        except StorageError:
            raise

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow([
                    "job_id", "url", "title", "provider_id",
                    "format_id", "format_ext", "status",
                    "progress_pct", "error_message", "output_dir", "created_at",
                ])
                for job in rows:
                    writer.writerow([
                        job.job_id,
                        job.metadata.url,
                        job.metadata.title,
                        job.metadata.provider_id,
                        job.chosen_format.format_id,
                        job.chosen_format.ext,
                        job.status.value,
                        job.progress_pct,
                        job.error_message or "",
                        str(job.output_dir),
                        job.created_at.isoformat(),
                    ])
        except OSError as exc:
            raise StorageError(f"Failed to write CSV: {exc}") from exc

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _row_to_job(self, row: aiosqlite.Row) -> DownloadJob:
        """Reconstruct a minimal DownloadJob from a database row.

        The reconstructed job has stub metadata and format objects because
        the full provider data is not stored in the history table (only
        the fields needed for display and deduplication).

        Args:
            row: SQLite row from ``download_history``.

        Returns:
            Reconstructed :class:`~vidfetch.core.entities.DownloadJob`.
        """
        fmt = VideoFormat(
            format_id=row["format_id"],
            ext=row["format_ext"],
            resolution="",
            filesize_approx=None,
            vcodec="",
            acodec="",
        )
        meta = VideoMetadata(
            url=row["url"],
            title=row["title"],
            description=None,
            duration_seconds=None,
            thumbnail_url=None,
            uploader=None,
            upload_date=None,
            view_count=None,
            formats=(fmt,),
            subtitles=(),
            provider_id=row["provider_id"],
        )
        return DownloadJob(
            job_id=row["job_id"],
            metadata=meta,
            chosen_format=fmt,
            output_dir=Path(row["output_dir"]),
            status=DownloadStatus(row["status"]),
            progress_pct=row["progress_pct"],
            error_message=row["error_message"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
