# tests/unit/test_history_repository.py
"""Tests for HistoryRepository — CRUD, anti-duplicate, CSV export, search."""

from __future__ import annotations

from pathlib import Path

import pytest

from vidfetch.core.entities import (
    DownloadJob,
    DownloadStatus,
    VideoFormat,
    VideoMetadata,
)
from vidfetch.storage.history_repository import HistoryRepository

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_job(
    url: str = "https://youtube.com/watch?v=test",
    title: str = "Test Video",
    status: DownloadStatus = DownloadStatus.DONE,
    tmp_path: Path | None = None,
) -> DownloadJob:
    fmt = VideoFormat(
        format_id="22",
        ext="mp4",
        resolution="720p",
        filesize_approx=None,
        vcodec="avc1",
        acodec="mp4a",
    )
    meta = VideoMetadata(
        url=url,
        title=title,
        description=None,
        duration_seconds=120,
        thumbnail_url=None,
        uploader="Tester",
        upload_date="20240101",
        view_count=1000,
        formats=(fmt,),
        subtitles=(),
        provider_id="youtube",
    )
    job = DownloadJob(
        metadata=meta,
        chosen_format=fmt,
        output_dir=tmp_path or Path("/tmp"),
        status=status,
    )
    return job


@pytest.fixture
def repo(tmp_path: Path) -> HistoryRepository:
    return HistoryRepository(tmp_path / "test.db")


@pytest.fixture
async def migrated_repo(tmp_path: Path) -> HistoryRepository:
    """HistoryRepository with migrations applied."""
    r = HistoryRepository(tmp_path / "history.db")
    await r.migrate()
    return r


# ---------------------------------------------------------------------------
# migrate / schema
# ---------------------------------------------------------------------------


class TestMigrate:
    @pytest.mark.asyncio
    async def test_migrate_creates_db(self, tmp_path: Path) -> None:
        db_path = tmp_path / "vidfetch.db"
        repo = HistoryRepository(db_path)
        await repo.migrate()
        assert db_path.exists()

    @pytest.mark.asyncio
    async def test_migrate_is_idempotent(self, tmp_path: Path) -> None:
        db_path = tmp_path / "vidfetch.db"
        repo = HistoryRepository(db_path)
        await repo.migrate()
        await repo.migrate()  # second call should not raise


# ---------------------------------------------------------------------------
# add / exists
# ---------------------------------------------------------------------------


class TestAddAndExists:
    @pytest.mark.asyncio
    async def test_add_job(self, migrated_repo: HistoryRepository, tmp_path: Path) -> None:
        job = _make_job(tmp_path=tmp_path)
        await migrated_repo.add(job)
        assert await migrated_repo.exists(job.metadata.url)

    @pytest.mark.asyncio
    async def test_exists_returns_false_for_unknown(self, migrated_repo: HistoryRepository) -> None:
        assert not await migrated_repo.exists("https://youtube.com/watch?v=notexist")

    @pytest.mark.asyncio
    async def test_exists_only_true_for_done_status(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        job = _make_job(status=DownloadStatus.FAILED, tmp_path=tmp_path)
        await migrated_repo.add(job)
        # exists() checks for DONE only
        assert not await migrated_repo.exists(job.metadata.url)

    @pytest.mark.asyncio
    async def test_add_duplicate_url_overwrites(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        job1 = _make_job(url="https://youtube.com/watch?v=dup", tmp_path=tmp_path)
        job2 = _make_job(url="https://youtube.com/watch?v=dup", tmp_path=tmp_path)
        job2.job_id = job1.job_id  # same job_id → INSERT OR REPLACE
        await migrated_repo.add(job1)
        await migrated_repo.add(job2)
        rows = await migrated_repo.search()
        assert sum(1 for r in rows if r.metadata.url == job1.metadata.url) == 1


# ---------------------------------------------------------------------------
# delete
# ---------------------------------------------------------------------------


class TestDelete:
    @pytest.mark.asyncio
    async def test_delete_removes_job(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        job = _make_job(tmp_path=tmp_path)
        await migrated_repo.add(job)
        await migrated_repo.delete(job.job_id)
        assert not await migrated_repo.exists(job.metadata.url)

    @pytest.mark.asyncio
    async def test_delete_nonexistent_does_not_raise(
        self, migrated_repo: HistoryRepository
    ) -> None:
        await migrated_repo.delete("nonexistent-uuid")  # should not raise


# ---------------------------------------------------------------------------
# search
# ---------------------------------------------------------------------------


class TestSearch:
    @pytest.mark.asyncio
    async def test_search_all_returns_all(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        for i in range(3):
            await migrated_repo.add(
                _make_job(url=f"https://youtube.com/watch?v={i}", tmp_path=tmp_path)
            )
        results = await migrated_repo.search()
        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_search_by_title_query(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        await migrated_repo.add(_make_job(title="Python Tutorial", tmp_path=tmp_path))
        await migrated_repo.add(
            _make_job(
                url="https://youtube.com/watch?v=other",
                title="Rick Astley",
                tmp_path=tmp_path,
            )
        )
        results = await migrated_repo.search(query="Python")
        assert len(results) == 1
        assert results[0].metadata.title == "Python Tutorial"

    @pytest.mark.asyncio
    async def test_search_by_status(self, migrated_repo: HistoryRepository, tmp_path: Path) -> None:
        done_job = _make_job(
            url="https://youtube.com/watch?v=done",
            status=DownloadStatus.DONE,
            tmp_path=tmp_path,
        )
        failed_job = _make_job(
            url="https://youtube.com/watch?v=failed",
            status=DownloadStatus.FAILED,
            tmp_path=tmp_path,
        )
        await migrated_repo.add(done_job)
        await migrated_repo.add(failed_job)
        results = await migrated_repo.search(status=DownloadStatus.FAILED)
        assert len(results) == 1
        assert results[0].status == DownloadStatus.FAILED

    @pytest.mark.asyncio
    async def test_search_by_provider(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        await migrated_repo.add(_make_job(tmp_path=tmp_path))
        results = await migrated_repo.search(provider="youtube")
        assert len(results) == 1
        results_none = await migrated_repo.search(provider="vimeo")
        assert len(results_none) == 0

    @pytest.mark.asyncio
    async def test_search_empty_returns_empty_list(self, migrated_repo: HistoryRepository) -> None:
        results = await migrated_repo.search()
        assert results == []


# ---------------------------------------------------------------------------
# export_csv
# ---------------------------------------------------------------------------


class TestExportCsv:
    @pytest.mark.asyncio
    async def test_export_creates_file(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        await migrated_repo.add(_make_job(tmp_path=tmp_path))
        csv_path = tmp_path / "export.csv"
        await migrated_repo.export_csv(csv_path)
        assert csv_path.exists()

    @pytest.mark.asyncio
    async def test_export_has_header_row(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        await migrated_repo.add(_make_job(tmp_path=tmp_path))
        csv_path = tmp_path / "export.csv"
        await migrated_repo.export_csv(csv_path)
        content = csv_path.read_text(encoding="utf-8")
        assert "job_id" in content
        assert "url" in content
        assert "title" in content

    @pytest.mark.asyncio
    async def test_export_contains_job_data(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        job = _make_job(title="Export Test Video", tmp_path=tmp_path)
        await migrated_repo.add(job)
        csv_path = tmp_path / "export.csv"
        await migrated_repo.export_csv(csv_path)
        content = csv_path.read_text(encoding="utf-8")
        assert "Export Test Video" in content

    @pytest.mark.asyncio
    async def test_export_empty_history(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        csv_path = tmp_path / "empty.csv"
        await migrated_repo.export_csv(csv_path)
        assert csv_path.exists()
        lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1  # header only

    @pytest.mark.asyncio
    async def test_export_multiple_rows(
        self, migrated_repo: HistoryRepository, tmp_path: Path
    ) -> None:
        for i in range(5):
            await migrated_repo.add(
                _make_job(
                    url=f"https://youtube.com/watch?v={i}",
                    tmp_path=tmp_path,
                )
            )
        csv_path = tmp_path / "multi.csv"
        await migrated_repo.export_csv(csv_path)
        lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 6  # 1 header + 5 data rows
