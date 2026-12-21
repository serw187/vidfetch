# vidfetch/queue/download_queue.py
"""Thread-safe download queue with priorities, pause/cancel/retry, and observers."""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from enum import IntEnum
from pathlib import Path
from typing import Optional

from vidfetch.core.entities import DownloadJob, DownloadStatus
from vidfetch.core.exceptions import DownloaderError

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_BACKOFF_BASE = 2.0  # seconds; retry wait = base ** attempt


class Priority(IntEnum):
    """Job priority levels (lower integer = higher priority)."""

    HIGH = 0
    NORMAL = 1
    LOW = 2


class _QueueEntry:
    """Internal wrapper pairing a job with scheduling metadata."""

    __slots__ = ("job", "priority", "retry_count", "next_retry_at")

    def __init__(self, job: DownloadJob, priority: Priority) -> None:
        self.job = job
        self.priority = priority
        self.retry_count: int = 0
        self.next_retry_at: float = 0.0


ObserverCallback = Callable[[DownloadJob], None]


class DownloadQueue:
    """Thread-safe queue that manages the full lifecycle of DownloadJobs.

    Usage::

        queue = DownloadQueue()
        queue.subscribe(my_ui_callback)
        job = queue.enqueue(my_job)
        # ... later ...
        queue.cancel(job.job_id)

    Observer callbacks are dispatched synchronously from the queue's internal
    lock; keep them fast (hand off to another thread if needed).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, _QueueEntry] = {}      # job_id -> entry
        self._observers: list[ObserverCallback] = []

    # ------------------------------------------------------------------
    # Public queue API
    # ------------------------------------------------------------------

    def enqueue(
        self, job: DownloadJob, priority: Priority = Priority.NORMAL
    ) -> DownloadJob:
        """Add *job* to the queue with *priority*.

        Args:
            job: The :class:`~vidfetch.core.entities.DownloadJob` to enqueue.
            priority: Scheduling priority.

        Returns:
            The same *job* instance (for chaining).
        """
        entry = _QueueEntry(job, priority)
        with self._lock:
            self._entries[job.job_id] = entry
            job.status = DownloadStatus.PENDING
        logger.info("Enqueued job %s (priority=%s)", job.job_id, priority.name)
        self._notify(job)
        return job

    def pause(self, job_id: str) -> None:
        """Pause a PENDING or RUNNING job.

        Args:
            job_id: UUID of the job to pause.
        """
        with self._lock:
            entry = self._get_entry(job_id)
            if entry.job.status in (DownloadStatus.PENDING, DownloadStatus.RUNNING):
                entry.job.status = DownloadStatus.PAUSED
                logger.info("Paused job %s", job_id)
                self._notify(entry.job)

    def resume(self, job_id: str) -> None:
        """Resume a PAUSED job.

        Args:
            job_id: UUID of the job to resume.
        """
        with self._lock:
            entry = self._get_entry(job_id)
            if entry.job.status == DownloadStatus.PAUSED:
                entry.job.status = DownloadStatus.PENDING
                logger.info("Resumed job %s", job_id)
                self._notify(entry.job)

    def cancel(self, job_id: str) -> None:
        """Cancel a job and clean up partial files if possible.

        Args:
            job_id: UUID of the job to cancel.
        """
        with self._lock:
            entry = self._get_entry(job_id)
            if entry.job.status not in (DownloadStatus.DONE, DownloadStatus.CANCELLED):
                entry.job.status = DownloadStatus.CANCELLED
                logger.info("Cancelled job %s", job_id)
                self._cleanup_partial(entry.job)
                self._notify(entry.job)

    def pause_all(self) -> None:
        """Pause every active job in the queue."""
        with self._lock:
            for entry in self._entries.values():
                if entry.job.status in (DownloadStatus.PENDING, DownloadStatus.RUNNING):
                    entry.job.status = DownloadStatus.PAUSED
                    self._notify(entry.job)
        logger.info("All jobs paused.")

    def resume_all(self) -> None:
        """Resume every paused job in the queue."""
        with self._lock:
            for entry in self._entries.values():
                if entry.job.status == DownloadStatus.PAUSED:
                    entry.job.status = DownloadStatus.PENDING
                    self._notify(entry.job)
        logger.info("All paused jobs resumed.")

    def mark_failed(self, job_id: str, error: Exception) -> bool:
        """Mark a job as FAILED and optionally schedule a retry.

        Args:
            job_id: UUID of the failed job.
            error: The exception that caused the failure.

        Returns:
            ``True`` if the job was scheduled for retry, ``False`` if it
            is permanently FAILED.
        """
        with self._lock:
            entry = self._entries.get(job_id)
            if entry is None:
                return False

            entry.retry_count += 1
            if entry.retry_count <= _MAX_RETRIES:
                wait = _BACKOFF_BASE ** entry.retry_count
                entry.next_retry_at = time.monotonic() + wait
                entry.job.status = DownloadStatus.PENDING
                logger.warning(
                    "Job %s will retry (attempt %d/%d) in %.0fs",
                    job_id, entry.retry_count, _MAX_RETRIES, wait,
                )
                self._notify(entry.job)
                return True

            entry.job.status = DownloadStatus.FAILED
            entry.job.error_message = str(error)
            logger.error("Job %s permanently failed after %d retries", job_id, _MAX_RETRIES)
            self._notify(entry.job)
            return False

    def mark_done(self, job_id: str) -> None:
        """Mark a job as DONE.

        Args:
            job_id: UUID of the completed job.
        """
        with self._lock:
            entry = self._entries.get(job_id)
            if entry:
                entry.job.status = DownloadStatus.DONE
                entry.job.progress_pct = 100.0
                self._notify(entry.job)

    def next_ready(self) -> Optional[DownloadJob]:
        """Return the highest-priority PENDING job that is ready to run.

        Returns:
            A :class:`~vidfetch.core.entities.DownloadJob` or ``None``.
        """
        now = time.monotonic()
        with self._lock:
            candidates = [
                e for e in self._entries.values()
                if e.job.status == DownloadStatus.PENDING
                and e.next_retry_at <= now
            ]
            if not candidates:
                return None
            candidates.sort(key=lambda e: (e.priority, e.next_retry_at))
            chosen = candidates[0]
            chosen.job.status = DownloadStatus.RUNNING
            return chosen.job

    def all_jobs(self) -> list[DownloadJob]:
        """Return a snapshot of all jobs in insertion order.

        Returns:
            List of :class:`~vidfetch.core.entities.DownloadJob`.
        """
        with self._lock:
            return [e.job for e in self._entries.values()]

    # ------------------------------------------------------------------
    # Observer pattern
    # ------------------------------------------------------------------

    def subscribe(self, callback: ObserverCallback) -> None:
        """Register an observer callback for job state changes.

        Args:
            callback: Callable accepting a single :class:`DownloadJob` argument.
        """
        with self._lock:
            self._observers.append(callback)

    def unsubscribe(self, callback: ObserverCallback) -> None:
        """Deregister a previously subscribed observer.

        Args:
            callback: The same callable object passed to :meth:`subscribe`.
        """
        with self._lock:
            try:
                self._observers.remove(callback)
            except ValueError:
                logger.debug("Observer not found; nothing to unsubscribe.")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_entry(self, job_id: str) -> _QueueEntry:
        """Return the entry for *job_id* or raise KeyError."""
        entry = self._entries.get(job_id)
        if entry is None:
            raise KeyError(f"Job '{job_id}' not found in queue.")
        return entry

    def _notify(self, job: DownloadJob) -> None:
        """Call all observers with a copy of *job* (called under lock)."""
        for cb in self._observers:
            try:
                cb(job)
            except Exception as exc:
                logger.exception("Observer raised an exception: %s", exc)

    def _cleanup_partial(self, job: DownloadJob) -> None:
        """Delete any partially downloaded files for *job*.

        Args:
            job: The cancelled job.
        """
        # yt-dlp uses a .part suffix for in-progress files
        try:
            for part_file in job.output_dir.glob("*.part"):
                part_file.unlink(missing_ok=True)
                logger.debug("Deleted partial file: %s", part_file)
        except OSError as exc:
            logger.warning("Cleanup failed for job %s: %s", job.job_id, exc)
