# vidfetch/ui/viewmodels/url_input_viewmodel.py
"""ViewModel for the multi-URL input view."""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, Slot

from vidfetch.core.entities import DownloadJob, DownloadProfile, VideoFormat
from vidfetch.core.exceptions import VidfetchError
from vidfetch.services.batch_input_parser import BatchInputParser, InputType, ParsedInput

if TYPE_CHECKING:
    from vidfetch.queue.download_queue import DownloadQueue
    from vidfetch.services.playlist_resolver import PlaylistResolver
    from vidfetch.services.profile_manager import ProfileManager

logger = logging.getLogger(__name__)


class UrlInputViewModel(QObject):
    """Mediates between UrlInputView and batch parsing / playlist resolution.

    Signals:
        line_validated: A line has been classified (index, type, display label).
        playlist_resolved: A playlist URL resolved to N videos.
        duplicates_found: List of URLs already in history.
        queue_ready: Jobs are ready to enqueue.
        error_occurred: An error message to display.
        loading_changed: Loading/resolving state toggled.
        counter_changed: URL type counts updated.
    """

    line_validated = Signal(int, str, str)   # index, InputType.value, display
    playlist_resolved = Signal(str, int)      # url, count
    duplicates_found = Signal(list)           # list[str] urls
    queue_ready = Signal(list)               # list[DownloadJob]
    error_occurred = Signal(str)
    loading_changed = Signal(bool)
    counter_changed = Signal(int, int, int, int)  # valid, playlists, channels, invalid

    def __init__(
        self,
        playlist_resolver: "PlaylistResolver",
        queue: "DownloadQueue",
        profile_manager: "ProfileManager",
    ) -> None:
        """Initialise the ViewModel.

        Args:
            playlist_resolver: Service for expanding playlists/channels.
            queue: Shared download queue.
            profile_manager: Source of download profiles.
        """
        super().__init__()
        self._resolver = playlist_resolver
        self._queue = queue
        self._profile_mgr = profile_manager
        self._parser = BatchInputParser()
        self._parsed: list[ParsedInput] = []
        self._resolved_entries: dict[str, list] = {}  # url → list[VideoMetadata]

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(str)
    def on_text_changed(self, text: str) -> None:
        """Parse all lines and emit line_validated for each.

        Args:
            text: Full content of the URL input area.
        """
        self._parsed = self._parser.parse_text(text)
        counts = self._count_types(self._parsed)
        self.counter_changed.emit(*counts)
        for i, entry in enumerate(self._parsed):
            label = _entry_display(entry)
            self.line_validated.emit(i, entry.input_type.value, label)

    @Slot()
    def on_resolve_playlists(self) -> None:
        """Async-resolve all playlist / channel entries."""
        playlist_entries = [
            p for p in self._parsed
            if p.input_type in (InputType.PLAYLIST, InputType.CHANNEL)
            and p.normalized_url is not None
        ]
        if not playlist_entries:
            return
        asyncio.ensure_future(self._resolve_all(playlist_entries))

    @Slot(object, str, list, str)
    def on_add_all_to_queue(
        self,
        profile: DownloadProfile,
        output_dir: str,
        subtitle_languages: list[str],
        format_override: str,
    ) -> None:
        """Build DownloadJob list and signal queue_ready.

        Args:
            profile: Download profile to apply.
            output_dir: Target output directory path.
            subtitle_languages: BCP-47 codes of desired subtitles.
            format_override: Format override string (empty = use profile).
        """
        asyncio.ensure_future(
            self._build_jobs(profile, Path(output_dir).resolve(), subtitle_languages)
        )

    # ------------------------------------------------------------------
    # Async internals
    # ------------------------------------------------------------------

    async def _resolve_all(self, entries: list[ParsedInput]) -> None:
        self.loading_changed.emit(True)
        try:
            for entry in entries:
                if entry.normalized_url is None:
                    continue
                try:
                    videos = await self._resolver.resolve(entry.normalized_url)
                    self._resolved_entries[entry.normalized_url] = videos
                    self.playlist_resolved.emit(entry.normalized_url, len(videos))
                except VidfetchError as exc:
                    logger.warning("Could not resolve %s: %s", entry.normalized_url, exc)
                    self.error_occurred.emit(str(exc))
        finally:
            self.loading_changed.emit(False)

    async def _build_jobs(
        self,
        profile: DownloadProfile,
        output_dir: Path,
        subtitle_languages: list[str],
    ) -> None:
        from vidfetch.downloader.format_selector import FormatSelector

        self.loading_changed.emit(True)
        selector = FormatSelector()
        jobs: list[DownloadJob] = []

        try:
            for entry in self._parsed:
                if entry.input_type == InputType.UNKNOWN:
                    continue

                if entry.input_type == InputType.SEARCH_QUERY:
                    continue  # search queries not directly downloadable

                if entry.normalized_url in self._resolved_entries:
                    metas = self._resolved_entries[entry.normalized_url]
                else:
                    metas = []
                    if entry.normalized_url:
                        # Single video — we'll need metadata; skip if not pre-fetched
                        logger.debug("No pre-fetched metadata for %s", entry.normalized_url)

                for meta in metas:
                    try:
                        fmt: VideoFormat = selector.select(meta.formats, profile.video_quality)
                        job = DownloadJob(
                            metadata=meta,
                            chosen_format=fmt,
                            output_dir=output_dir,
                        )
                        jobs.append(job)
                    except VidfetchError as exc:
                        logger.warning("Skipping %s: %s", meta.url, exc)

            self.queue_ready.emit(jobs)
        finally:
            self.loading_changed.emit(False)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _count_types(entries: list[ParsedInput]) -> tuple[int, int, int, int]:
        valid = playlists = channels = invalid = 0
        for e in entries:
            if e.input_type == InputType.SINGLE_VIDEO:
                valid += 1
            elif e.input_type == InputType.PLAYLIST:
                playlists += 1
            elif e.input_type == InputType.CHANNEL:
                channels += 1
            elif e.input_type == InputType.UNKNOWN:
                invalid += 1
        return valid, playlists, channels, invalid


def _entry_display(entry: ParsedInput) -> str:
    if entry.normalized_url:
        return entry.normalized_url
    return entry.raw
