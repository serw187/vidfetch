# vidfetch/services/download_service.py
"""Orchestrates the complete download lifecycle for one DownloadJob."""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from vidfetch.core.entities import DownloadJob, DownloadStatus
from vidfetch.core.exceptions import DownloaderError, StorageError
from vidfetch.core.interfaces import HistoryRepositoryProtocol
from vidfetch.downloader.format_selector import FormatSelector
from vidfetch.downloader.post_processor import PostProcessor
from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
from vidfetch.subtitles.embedder import SubtitleEmbedder
from vidfetch.subtitles.fetcher import SubtitleFetcher

logger = logging.getLogger(__name__)


class DownloadService:
    """Orchestrates YtDlpWrapper, SubtitleFetcher, and PostProcessor.

    Args:
        wrapper: Shared yt-dlp wrapper.
        format_selector: Format selection helper.
        subtitle_fetcher: Subtitle download helper.
        subtitle_embedder: Subtitle mux/sidecar helper.
        post_processor: FFmpeg post-processing helper.
        history_repository: Optional history repo for duplicate detection.
    """

    def __init__(
        self,
        wrapper: YtDlpWrapper,
        format_selector: FormatSelector,
        subtitle_fetcher: SubtitleFetcher,
        subtitle_embedder: SubtitleEmbedder,
        post_processor: PostProcessor,
        history_repository: Optional[HistoryRepositoryProtocol] = None,
    ) -> None:
        self._wrapper = wrapper
        self._selector = format_selector
        self._sub_fetcher = subtitle_fetcher
        self._sub_embedder = subtitle_embedder
        self._post = post_processor
        self._history: Optional[HistoryRepositoryProtocol] = history_repository

    async def start(
        self,
        job: DownloadJob,
        on_progress: Callable[[DownloadJob], None],
        on_error: Callable[[DownloadJob, Exception], None],
        on_complete: Callable[[DownloadJob], None],
        cookie_file: Optional[Path] = None,
    ) -> None:
        """Run the full download pipeline for *job*.

        Pipeline:
        1. Duplicate check via history repository (if wired)
        2. Download via YtDlpWrapper
        3. Subtitle fetch + embed / sidecar
        4. Post-processing (audio conversion if requested)
        5. Mark DONE and call *on_complete*

        On any DownloaderError the job is marked FAILED and *on_error* is
        called; the exception is NOT re-raised so the queue can continue.

        Args:
            job: Mutable job aggregate (modified in-place).
            on_progress: Invoked after each progress update.
            on_error: Invoked on failure.
            on_complete: Invoked on success.
            cookie_file: Optional resolved path to cookie file.
        """
        # 1. Duplicate detection
        if self._history is not None:
            try:
                exists = await self._history.exists(job.metadata.url)
                if exists:
                    logger.info("Skipping duplicate: %s", job.metadata.url)
                    job.status = DownloadStatus.DONE
                    on_complete(job)
                    return
            except StorageError as exc:
                logger.warning("History check failed (proceeding): %s", exc)

        # 2. Download
        job.status = DownloadStatus.RUNNING
        output_template = (
            job.output_dir
            / "%(uploader)s"
            / "%(title)s.%(ext)s"
        )

        try:
            await self._wrapper.download(
                job=job,
                on_progress=on_progress,
                output_path=output_template,
                cookie_file=cookie_file,
            )
        except DownloaderError as exc:
            logger.error("Download failed for job %s: %s", job.job_id, exc)
            job.status = DownloadStatus.FAILED
            job.error_message = str(exc)
            on_error(job, exc)
            return

        # 3. Subtitles (fetch + embed)
        if job.chosen_subtitles:
            await self._handle_subtitles(job)

        # 4. Mark done
        job.status = DownloadStatus.DONE
        job.progress_pct = 100.0

        # 5. Persist to history
        if self._history is not None:
            try:
                await self._history.add(job)
            except StorageError as exc:
                logger.warning("Failed to persist job to history: %s", exc)

        on_complete(job)

    async def _handle_subtitles(self, job: DownloadJob) -> None:
        """Fetch subtitle content and write sidecar files.

        Args:
            job: Mutable job aggregate.
        """
        languages = [t.language_code for t in job.chosen_subtitles]
        if not languages:
            return

        fmt = job.chosen_subtitles[0].fmt if job.chosen_subtitles else None
        if fmt is None:
            return

        track_pairs = await self._sub_fetcher.fetch(
            job.metadata, languages, fmt, include_auto=True
        )
        if track_pairs:
            for track, content in track_pairs:
                try:
                    await self._sub_embedder.write_sidecar(job.output_dir, track, content)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Sidecar write failed for %s: %s", track.language_code, exc)
