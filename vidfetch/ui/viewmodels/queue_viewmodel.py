# vidfetch/ui/viewmodels/queue_viewmodel.py
"""ViewModel for the download queue view."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, Slot

from vidfetch.core.entities import DownloadJob, DownloadStatus
from vidfetch.core.exceptions import VidfetchError

if TYPE_CHECKING:
    from vidfetch.queue.download_queue import DownloadQueue
    from vidfetch.services.download_service import DownloadService

logger = logging.getLogger(__name__)


class QueueViewModel(QObject):
    """Bridges DownloadQueue events to the QueueView."""

    job_updated = Signal(object)
    job_added = Signal(object)
    job_removed = Signal(str)
    active_count_changed = Signal(int)
    total_speed_changed = Signal(float)

    def __init__(self, queue: DownloadQueue, download_service: DownloadService) -> None:
        super().__init__()
        self._queue = queue
        self._service = download_service
        self._queue.subscribe(self._on_queue_event)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(str)
    def on_pause(self, job_id: str) -> None:
        try:
            self._queue.pause(job_id)
        except (VidfetchError, KeyError) as exc:
            logger.warning("Pause failed for %s: %s", job_id, exc)

    @Slot(str)
    def on_resume(self, job_id: str) -> None:
        try:
            self._queue.resume(job_id)
        except (VidfetchError, KeyError) as exc:
            logger.warning("Resume failed for %s: %s", job_id, exc)

    @Slot(str)
    def on_cancel(self, job_id: str) -> None:
        try:
            self._queue.cancel(job_id)
        except (VidfetchError, KeyError) as exc:
            logger.warning("Cancel failed for %s: %s", job_id, exc)

    @Slot()
    def on_pause_all(self) -> None:
        self._queue.pause_all()

    @Slot()
    def on_resume_all(self) -> None:
        self._queue.resume_all()

    @Slot()
    def on_clear_done(self) -> None:
        """Remove completed/cancelled/failed jobs — protégé si méthode absente."""
        # DownloadQueue peut exposer clear_done() ou une variante
        for method in ("clear_done", "clear_finished", "remove_done"):
            fn = getattr(self._queue, method, None)
            if fn is not None:
                try:
                    fn()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("clear_done failed: %s", exc)
                return
        # Fallback : annuler manuellement tous les jobs terminés
        for job in self.get_all_jobs():
            if job.status in (DownloadStatus.DONE, DownloadStatus.FAILED, DownloadStatus.CANCELLED):
                try:
                    self._queue.cancel(job.job_id)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("cancel of finished job %s failed: %s", job.job_id, exc)

    @Slot(str, int)
    def on_reorder(self, job_id: str, new_position: int) -> None:
        for method in ("reorder", "move"):
            fn = getattr(self._queue, method, None)
            if fn is not None:
                try:
                    fn(job_id, new_position)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Reorder failed: %s", exc)
                return

    def get_all_jobs(self) -> list[DownloadJob]:
        for method in ("all_jobs", "jobs", "get_jobs"):
            fn = getattr(self._queue, method, None)
            if fn is not None:
                result = fn()
                if isinstance(result, list):
                    return result
        # Fallback : attribut direct
        jobs_attr = getattr(self._queue, "_jobs", getattr(self._queue, "jobs", []))
        if isinstance(jobs_attr, dict):
            return list(jobs_attr.values())
        return list(jobs_attr) if jobs_attr else []

    # ------------------------------------------------------------------
    # Queue subscription callback (appelé depuis n'importe quel thread)
    # ------------------------------------------------------------------

    def _on_queue_event(self, job: DownloadJob) -> None:
        self.job_updated.emit(job)
        all_jobs = self.get_all_jobs()
        active = sum(1 for j in all_jobs if j.status == DownloadStatus.RUNNING)
        self.active_count_changed.emit(active)
        speeds = [
            j.speed_bps
            for j in all_jobs
            if j.speed_bps is not None and j.status == DownloadStatus.RUNNING
        ]
        self.total_speed_changed.emit(sum(speeds))

    # ------------------------------------------------------------------
    # Async queue processor — lancé par app.py via loop.create_task()
    # ------------------------------------------------------------------

    async def async_process_queue(self) -> None:
        """Drain pending jobs and start downloads. Run via qasync loop."""
        while True:
            job = self._queue.next_ready()
            if job is not None:
                logger.debug("Starting download for job %s", job.job_id)
                asyncio.ensure_future(
                    self._service.start(
                        job=job,
                        on_progress=self._on_progress,
                        on_error=self._on_error,
                        on_complete=self._on_complete,
                    )
                )
            await asyncio.sleep(0.5)

    def _on_progress(self, job: DownloadJob) -> None:
        self.job_updated.emit(job)

    def _on_error(self, job: DownloadJob, exc: Exception) -> None:
        logger.error("Job %s failed: %s", job.job_id, exc)
        self.job_updated.emit(job)

    def _on_complete(self, job: DownloadJob) -> None:
        logger.info("Job %s complete", job.job_id)
        self.job_updated.emit(job)
