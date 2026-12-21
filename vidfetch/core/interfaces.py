# vidfetch/core/interfaces.py
"""Abstract interfaces — only stdlib imports allowed."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING, Optional, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vidfetch.core.entities import DownloadJob, VideoMetadata


class AbstractProvider(ABC):
    """Contract for any video-metadata provider (YouTube, Vimeo, generic…).

    Attributes:
        provider_id: Short, stable identifier used throughout the app
            (e.g. ``"youtube"``, ``"generic"``).
    """

    provider_id: str

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return ``True`` if this provider knows how to handle *url*.

        Args:
            url: Raw URL string, already schema-validated.

        Returns:
            ``True`` when this provider should be selected.
        """

    @abstractmethod
    async def fetch_metadata(self, url: str) -> "VideoMetadata":
        """Fetch full metadata for a video, playlist, or channel URL.

        Args:
            url: Validated URL string.

        Returns:
            Populated :class:`~vidfetch.core.entities.VideoMetadata`.

        Raises:
            ProviderError: On any provider-level failure.
        """

    @abstractmethod
    async def search(
        self,
        query: str,
        max_results: int = 10,
        language: Optional[str] = None,
    ) -> "list[VideoMetadata]":
        """Search for videos by text query.

        Args:
            query: Free-text search string.
            max_results: Maximum number of results to return.
            language: Optional BCP-47 language filter (e.g. ``"fr"``).

        Returns:
            List of :class:`~vidfetch.core.entities.VideoMetadata` objects.

        Raises:
            ProviderError: On any provider-level failure.
        """


class AbstractDownloader(ABC):
    """Contract for the download engine."""

    @abstractmethod
    async def download(
        self,
        job: "DownloadJob",
        on_progress: "Callable[[DownloadJob], None]",
        on_error: "Callable[[DownloadJob, Exception], None]",
    ) -> None:
        """Execute the download described by *job*.

        Args:
            job: Mutable job aggregate (modified in-place during download).
            on_progress: Callback invoked after each progress update.
            on_error: Callback invoked on non-fatal errors.

        Raises:
            DownloaderError: On unrecoverable download failure.
        """

    @abstractmethod
    def cancel(self, job_id: str) -> None:
        """Immediately cancel a running download.

        Args:
            job_id: UUID of the job to cancel.
        """


@runtime_checkable
class HistoryRepositoryProtocol(Protocol):
    """Structural protocol for history storage.

    Any class implementing ``exists`` and ``add`` satisfies this protocol,
    allowing ``DownloadService`` to be typed correctly without a circular
    import.
    """

    async def exists(self, url: str) -> bool:
        """Return ``True`` if a completed record for *url* exists.

        Args:
            url: Canonical video URL.
        """
        ...

    async def add(self, job: "DownloadJob") -> None:
        """Persist *job* to storage.

        Args:
            job: Completed download job.
        """
        ...
