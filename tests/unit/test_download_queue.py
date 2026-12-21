# tests/unit/test_download_queue.py
"""Tests for DownloadQueue — enqueue, pause, cancel, retry, thread-safety."""

from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from vidfetch.core.entities import DownloadJob, DownloadStatus, VideoFormat, VideoMetadata
from vidfetch.queue.download_queue import DownloadQueue, Priority

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_metadata(url: str = "https://youtube.com/watch?v=test") -> VideoMetadata:
    fmt = VideoFormat(
        format_id="22",
        ext="mp4",
        resolution="720p",
        filesize_approx=None,
        vcodec="avc1",
        acodec="mp4a",
    )
    return VideoMetadata(
        url=url,
        title="Test Video",
        description=None,
        duration_seconds=120,
        thumbnail_url=None,
        uploader="Tester",
        upload_date="20240101",
        view_count=100,
        formats=(fmt,),
        subtitles=(),
        provider_id="youtube",
    )


def _make_job(
    url: str = "https://youtube.com/watch?v=test", tmp_path: Path | None = None
) -> DownloadJob:
    fmt = VideoFormat(
        format_id="22",
        ext="mp4",
        resolution="720p",
        filesize_approx=None,
        vcodec="avc1",
        acodec="mp4a",
    )
    return DownloadJob(
        metadata=_make_metadata(url),
        chosen_format=fmt,
        output_dir=tmp_path or Path("/tmp"),
    )


@pytest.fixture
def queue() -> DownloadQueue:
    return DownloadQueue()


@pytest.fixture
def job(tmp_path: Path) -> DownloadJob:
    return _make_job(tmp_path=tmp_path)


# ---------------------------------------------------------------------------
# enqueue
# ---------------------------------------------------------------------------


class TestEnqueue:
    def test_enqueue_sets_pending(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        assert job.status == DownloadStatus.PENDING

    def test_enqueue_returns_job(self, queue: DownloadQueue, job: DownloadJob) -> None:
        returned = queue.enqueue(job)
        assert returned is job

    def test_all_jobs_returns_enqueued(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        assert job in queue.all_jobs()

    def test_multiple_jobs_all_tracked(self, queue: DownloadQueue, tmp_path: Path) -> None:
        jobs = [_make_job(f"https://youtube.com/watch?v={i}", tmp_path) for i in range(5)]
        for j in jobs:
            queue.enqueue(j)
        assert len(queue.all_jobs()) == 5


# ---------------------------------------------------------------------------
# pause / resume
# ---------------------------------------------------------------------------


class TestPauseResume:
    def test_pause_pending_job(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.pause(job.job_id)
        assert job.status == DownloadStatus.PAUSED

    def test_resume_paused_job(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.pause(job.job_id)
        queue.resume(job.job_id)
        assert job.status == DownloadStatus.PENDING

    def test_pause_all(self, queue: DownloadQueue, tmp_path: Path) -> None:
        jobs = [_make_job(f"https://youtube.com/watch?v={i}", tmp_path) for i in range(3)]
        for j in jobs:
            queue.enqueue(j)
        queue.pause_all()
        assert all(j.status == DownloadStatus.PAUSED for j in jobs)

    def test_resume_all(self, queue: DownloadQueue, tmp_path: Path) -> None:
        jobs = [_make_job(f"https://youtube.com/watch?v={i}", tmp_path) for i in range(3)]
        for j in jobs:
            queue.enqueue(j)
        queue.pause_all()
        queue.resume_all()
        assert all(j.status == DownloadStatus.PENDING for j in jobs)

    def test_cannot_resume_done_job(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.mark_done(job.job_id)
        queue.resume(job.job_id)
        assert job.status == DownloadStatus.DONE  # unchanged


# ---------------------------------------------------------------------------
# cancel
# ---------------------------------------------------------------------------


class TestCancel:
    def test_cancel_pending_job(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.cancel(job.job_id)
        assert job.status == DownloadStatus.CANCELLED

    def test_cancel_twice_is_idempotent(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.cancel(job.job_id)
        queue.cancel(job.job_id)  # should not raise
        assert job.status == DownloadStatus.CANCELLED

    def test_cancel_does_not_affect_done(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.mark_done(job.job_id)
        queue.cancel(job.job_id)
        assert job.status == DownloadStatus.DONE

    def test_unknown_job_id_raises(self, queue: DownloadQueue) -> None:
        with pytest.raises(KeyError):
            queue.cancel("nonexistent-uuid")


# ---------------------------------------------------------------------------
# retry / mark_failed
# ---------------------------------------------------------------------------


class TestRetry:
    def test_first_failure_schedules_retry(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        retrying = queue.mark_failed(job.job_id, RuntimeError("oops"))
        assert retrying is True
        assert job.status == DownloadStatus.PENDING

    def test_exceeds_max_retries_marks_failed(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        for _ in range(4):  # MAX_RETRIES = 3; 4th call permanently fails
            result = queue.mark_failed(job.job_id, RuntimeError("repeated"))
        assert result is False
        assert job.status == DownloadStatus.FAILED

    def test_failed_error_message_set(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        for _ in range(4):
            queue.mark_failed(job.job_id, RuntimeError("disk full"))
        assert "disk full" in (job.error_message or "")


# ---------------------------------------------------------------------------
# next_ready / priority
# ---------------------------------------------------------------------------


class TestNextReady:
    def test_next_ready_returns_pending_job(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        ready = queue.next_ready()
        assert ready is job

    def test_next_ready_sets_running(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        queue.next_ready()
        assert job.status == DownloadStatus.RUNNING

    def test_high_priority_first(self, queue: DownloadQueue, tmp_path: Path) -> None:
        low_job = _make_job("https://youtube.com/watch?v=low", tmp_path)
        high_job = _make_job("https://youtube.com/watch?v=high", tmp_path)
        queue.enqueue(low_job, Priority.LOW)
        queue.enqueue(high_job, Priority.HIGH)
        ready = queue.next_ready()
        assert ready is high_job

    def test_empty_queue_returns_none(self, queue: DownloadQueue) -> None:
        assert queue.next_ready() is None


# ---------------------------------------------------------------------------
# Observer pattern
# ---------------------------------------------------------------------------


class TestObserver:
    def test_observer_called_on_enqueue(self, queue: DownloadQueue, job: DownloadJob) -> None:
        callback = MagicMock()
        queue.subscribe(callback)
        queue.enqueue(job)
        callback.assert_called_once_with(job)

    def test_observer_called_on_cancel(self, queue: DownloadQueue, job: DownloadJob) -> None:
        queue.enqueue(job)
        callback = MagicMock()
        queue.subscribe(callback)
        queue.cancel(job.job_id)
        callback.assert_called()

    def test_unsubscribe_stops_notifications(self, queue: DownloadQueue, job: DownloadJob) -> None:
        callback = MagicMock()
        queue.subscribe(callback)
        queue.unsubscribe(callback)
        queue.enqueue(job)
        callback.assert_not_called()

    def test_faulty_observer_does_not_crash_queue(
        self, queue: DownloadQueue, job: DownloadJob
    ) -> None:
        def bad_callback(j: DownloadJob) -> None:
            raise ValueError("observer error")

        queue.subscribe(bad_callback)
        queue.enqueue(job)  # must not raise
        assert job in queue.all_jobs()


# ---------------------------------------------------------------------------
# Thread safety
# ---------------------------------------------------------------------------


class TestThreadSafety:
    def test_concurrent_enqueue(self, queue: DownloadQueue, tmp_path: Path) -> None:
        errors: list[Exception] = []

        def enqueue_many(start: int) -> None:
            try:
                for i in range(start, start + 20):
                    queue.enqueue(_make_job(f"https://youtube.com/watch?v={i}", tmp_path))
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=enqueue_many, args=(i * 20,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        assert len(queue.all_jobs()) == 100

    def test_concurrent_pause_resume(self, queue: DownloadQueue, tmp_path: Path) -> None:
        jobs = [_make_job(f"https://youtube.com/watch?v={i}", tmp_path) for i in range(20)]
        for j in jobs:
            queue.enqueue(j)

        errors: list[Exception] = []

        def toggle(j: DownloadJob) -> None:
            try:
                for _ in range(10):
                    queue.pause(j.job_id)
                    queue.resume(j.job_id)
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=toggle, args=(j,)) for j in jobs]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
