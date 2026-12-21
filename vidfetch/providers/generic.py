# vidfetch/providers/generic.py
"""Generic fallback provider for any URL yt-dlp can handle."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from vidfetch.core.exceptions import ProviderError
from vidfetch.core.interfaces import AbstractProvider
from vidfetch.providers.youtube import _info_to_metadata  # reuse mapper

if TYPE_CHECKING:
    from vidfetch.core.entities import VideoMetadata
    from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper

logger = logging.getLogger(__name__)


class GenericProvider(AbstractProvider):
    """Fallback provider that delegates to YtDlpWrapper for any URL.

    ``can_handle`` always returns ``True`` so this provider must be
    registered *last* in the :class:`~vidfetch.providers.registry.ProviderRegistry`.

    Args:
        wrapper: Shared :class:`~vidfetch.downloader.ytdlp_wrapper.YtDlpWrapper`.
    """

    provider_id = "generic"

    def __init__(self, wrapper: YtDlpWrapper) -> None:
        self._wrapper = wrapper

    def can_handle(self, url: str) -> bool:  # noqa: ARG002
        """Always returns ``True`` — this is the fallback provider."""
        return True

    async def fetch_metadata(self, url: str) -> VideoMetadata:
        """Delegate metadata extraction to yt-dlp.

        Args:
            url: Validated URL string.

        Returns:
            Populated :class:`~vidfetch.core.entities.VideoMetadata`.

        Raises:
            ProviderError: On yt-dlp failure.
        """
        try:
            info = await self._wrapper.extract_info(url, download=False)
        except Exception as exc:
            logger.error("GenericProvider.fetch_metadata failed for %s: %s", url, exc)
            raise ProviderError(f"Failed to fetch metadata for {url}: {exc}") from exc

        return _info_to_metadata(info, self.provider_id)

    async def search(
        self,
        query: str,  # noqa: ARG002
        max_results: int = 10,  # noqa: ARG002
        language: str | None = None,  # noqa: ARG002
    ) -> list[VideoMetadata]:
        """Text search is not supported by the generic provider.

        Returns:
            Always an empty list.
        """
        logger.debug("GenericProvider does not support text search.")
        return []
