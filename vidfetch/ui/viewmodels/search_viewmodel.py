# vidfetch/ui/viewmodels/search_viewmodel.py
"""ViewModel for the search view.

Testable without QApplication — import no PySide6 widgets here.
"""
from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot

from vidfetch.core.entities import DownloadJob, DownloadProfile, VideoFormat, VideoMetadata
from vidfetch.core.exceptions import ProviderError, VidfetchError

if TYPE_CHECKING:
    from vidfetch.queue.download_queue import DownloadQueue
    from vidfetch.services.profile_manager import ProfileManager
    from vidfetch.services.search_service import SearchService

logger = logging.getLogger(__name__)


class SearchViewModel(QObject):
    """Mediates between SearchView and SearchService.

    Signals:
        results_changed: Emitted when search results are updated.
        loading_changed: Emitted when loading state toggles.
        error_occurred: Emitted on search failure.
        detail_changed: Emitted when a result card is selected.
    """

    results_changed = Signal(list)       # list[VideoMetadata]
    loading_changed = Signal(bool)
    error_occurred = Signal(str)
    detail_changed = Signal(object)      # VideoMetadata | None

    def __init__(
        self,
        search_service: "SearchService",
        queue: "DownloadQueue",
        profile_manager: "ProfileManager",
    ) -> None:
        """Initialise the ViewModel.

        Args:
            search_service: Service for searching and fetching metadata.
            queue: Shared download queue.
            profile_manager: Manager for download profiles.
        """
        super().__init__()
        self._search = search_service
        self._queue = queue
        self._pm = profile_manager
        self._current_results: list[VideoMetadata] = []

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def get_active_profile(self) -> DownloadProfile:
        """Return the currently active download profile.

        Returns:
            Active :class:`~vidfetch.core.entities.DownloadProfile`.
        """
        return self._pm.get_active()

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(str, str, str)
    def on_search(self, query: str, language: str, type_filter: str) -> None:
        """Trigger an async search.

        Args:
            query: Free-text search query.
            language: BCP-47 language filter (empty = no filter).
            type_filter: One of ``"all"``, ``"video"``, ``"playlist"``, ``"channel"``.
        """
        if not query.strip():
            self.results_changed.emit([])
            return
        lang = language if language else None
        asyncio.ensure_future(self._do_search(query.strip(), lang, type_filter))

    @Slot(object, object)
    def on_add_to_queue(self, metadata: VideoMetadata, profile: DownloadProfile) -> None:
        """Enqueue a download for *metadata* using *profile*.

        Args:
            metadata: Video to download.
            profile: Download profile (quality / format).
        """
        try:
            from vidfetch.downloader.format_selector import FormatSelector

            selector = FormatSelector()
            fmt: VideoFormat = selector.select(metadata.formats, profile.video_quality)
            job = DownloadJob(
                metadata=metadata,
                chosen_format=fmt,
                output_dir=_resolve_output_dir(profile),
            )
            self._queue.enqueue(job)
            logger.info("Enqueued job %s from search", job.job_id)
        except VidfetchError as exc:
            logger.error("Failed to enqueue job: %s", exc)
            self.error_occurred.emit(str(exc))

    @Slot(object)
    def on_select_result(self, metadata: VideoMetadata | None) -> None:
        """Emit detail panel update.

        Args:
            metadata: Selected VideoMetadata, or ``None`` to close detail.
        """
        self.detail_changed.emit(metadata)

    # ------------------------------------------------------------------
    # Async internals
    # ------------------------------------------------------------------

    async def _do_search(
        self, query: str, language: str | None, type_filter: str
    ) -> None:
        self.loading_changed.emit(True)
        try:
            results = await self._search.search(
                query,
                max_results=20,
                language=language,
            )
            self._current_results = results
            self.results_changed.emit(results)
        except ProviderError as exc:
            logger.warning("Search error: %s", exc)
            self.error_occurred.emit(str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.exception("Unexpected search error")
            self.error_occurred.emit(str(exc))
        finally:
            self.loading_changed.emit(False)


def _resolve_output_dir(profile: Any) -> "Path":  # type: ignore[name-defined]
    from pathlib import Path

    from vidfetch.config.settings import Settings

    s = Settings.load()
    return Path(s.output_dir).resolve()
