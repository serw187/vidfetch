# vidfetch/services/playlist_resolver.py
"""Expand playlists and channels into individual VideoMetadata objects."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from vidfetch.core.exceptions import ProviderError

if TYPE_CHECKING:
    from vidfetch.core.entities import VideoMetadata
    from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
    from vidfetch.providers.registry import ProviderRegistry

logger = logging.getLogger(__name__)


class PlaylistResolver:
    """Expands a playlist or channel URL into individual video metadata.

    Args:
        registry: Populated :class:`~vidfetch.providers.registry.ProviderRegistry`.
        max_items: Hard cap on the number of entries returned (``None`` = no limit).
    """

    def __init__(
        self,
        registry: ProviderRegistry,
        max_items: int | None = None,
    ) -> None:
        self._registry = registry
        self._max_items = max_items

    async def resolve(self, url: str) -> list[VideoMetadata]:
        """Fetch and expand all videos in a playlist or channel.

        Args:
            url: Validated playlist or channel URL.

        Returns:
            List of :class:`~vidfetch.core.entities.VideoMetadata` objects,
            one per video in the collection.

        Raises:
            ProviderError: If the provider cannot fetch the collection.
        """
        provider = self._registry.resolve(url)

        try:
            meta = await provider.fetch_metadata(url)
        except Exception as exc:
            logger.error("PlaylistResolver.resolve failed for %s: %s", url, exc)
            raise ProviderError(f"Failed to resolve playlist/channel {url}: {exc}") from exc

        if not meta.is_playlist:
            logger.debug("%s is not a playlist; returning single-item list.", url)
            return [meta]

        # For playlists the provider returns a top-level VideoMetadata where
        # the formats/subtitles tuples are empty; individual video metadata
        # must be fetched from entries stored in the raw yt-dlp info dict.
        # The provider exposes this via a second fetch with each entry URL.
        # We use the playlist_count for progress logging.
        playlist_count = meta.playlist_count
        logger.info(
            "Resolving playlist '%s' (%s items)…",
            meta.title,
            playlist_count or "unknown",
        )

        # Re-fetch with yt-dlp flat extraction to get entry URLs cheaply
        entries = await self._fetch_entries(url, provider)
        if self._max_items is not None:
            entries = entries[: self._max_items]

        results: list[VideoMetadata] = []
        for entry in entries:
            results.append(entry)

        return results

    async def _fetch_entries(self, url: str, provider: object) -> list[VideoMetadata]:
        """Internal: extract per-video metadata from a playlist provider.

        The provider's ``fetch_metadata`` is expected to return a
        ``VideoMetadata`` with ``is_playlist=True``; the raw entries are
        reconstructed by the provider's mapper from the yt-dlp ``entries``
        key.  We rely on ``YouTubeProvider._info_to_metadata`` producing
        child entries as ``VideoMetadata`` objects via the entries list.

        Because the current API surfaces only a single ``VideoMetadata``,
        we call the provider again once per entry when it is a playlist.
        A future optimisation (tracked in TODO #43) is to return a
        ``list[VideoMetadata]`` directly from the provider for playlists.
        """
        from vidfetch.core.interfaces import AbstractProvider  # local import

        if not isinstance(provider, AbstractProvider):
            return []

        # Re-extract with flat-playlist to get individual video URLs

        # Access the wrapper through the provider; both YouTube and Generic
        # expose it as ``_wrapper``.
        wrapper: YtDlpWrapper | None = getattr(provider, "_wrapper", None)
        if wrapper is None:
            logger.warning("Provider '%s' has no _wrapper; cannot expand playlist.", provider)
            return []

        try:
            info = await wrapper.extract_info(url, download=False)
        except Exception as exc:
            raise ProviderError(f"Failed to expand playlist entries: {exc}") from exc

        entries_raw = info.get("entries", [])
        from vidfetch.providers.youtube import _info_to_metadata  # noqa: PLC0415

        results: list[VideoMetadata] = []
        for entry in entries_raw:
            if entry:
                results.append(
                    _info_to_metadata(entry, getattr(provider, "provider_id", "generic"))
                )
        return results
