# vidfetch/services/search_service.py
"""Search service with LRU in-memory cache and TTL expiry."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from vidfetch.core.exceptions import ProviderError

if TYPE_CHECKING:
    from vidfetch.core.entities import VideoMetadata
    from vidfetch.providers.registry import ProviderRegistry

logger = logging.getLogger(__name__)

_CACHE_SIZE = 128
_CACHE_TTL = 300.0  # seconds


class _CacheEntry:
    __slots__ = ("value", "expires_at")

    def __init__(self, value: list[VideoMetadata], ttl: float) -> None:
        self.value = value
        self.expires_at = time.monotonic() + ttl


class SearchService:
    """Dispatches search queries to the appropriate provider with LRU caching.

    The cache key is ``(query, max_results, language)``.  Entries expire
    after :data:`_CACHE_TTL` seconds regardless of access.

    Args:
        registry: Populated provider registry.
        youtube_provider_id: Provider ID to use for search (default ``"youtube"``).
    """

    def __init__(
        self,
        registry: ProviderRegistry,
        youtube_provider_id: str = "youtube",
    ) -> None:
        self._registry = registry
        self._youtube_provider_id = youtube_provider_id
        # Ordered dict used as LRU store: key -> _CacheEntry
        self._cache: dict[tuple[str, int, str | None], _CacheEntry] = {}

    async def search(
        self,
        query: str,
        max_results: int = 10,
        language: str | None = None,
    ) -> list[VideoMetadata]:
        """Search for videos, with LRU + TTL caching.

        Args:
            query: Free-text search string.
            max_results: Maximum number of results.
            language: Optional BCP-47 language filter.

        Returns:
            List of :class:`~vidfetch.core.entities.VideoMetadata`.

        Raises:
            ProviderError: If the provider fails.
        """
        cache_key = (query.strip().lower(), max_results, language)
        cached = self._get_cached(cache_key)
        if cached is not None:
            logger.debug("Cache hit for query '%s'", query)
            return cached

        # Resolve the YouTube provider directly for search
        try:
            provider = self._registry.resolve(f"https://youtube.com/?q={query}")
        except ProviderError:
            logger.warning("No search-capable provider found; returning empty results.")
            return []

        results = await provider.search(query, max_results=max_results, language=language)
        self._put_cached(cache_key, results)
        return results

    async def fetch_metadata(self, url: str) -> VideoMetadata:
        """Fetch metadata for a single video URL via the matching provider.

        Args:
            url: Validated URL string.

        Returns:
            Populated :class:`~vidfetch.core.entities.VideoMetadata`.

        Raises:
            ProviderError: On provider failure.
        """
        provider = self._registry.resolve(url)
        return await provider.fetch_metadata(url)

    # ------------------------------------------------------------------
    # Cache internals
    # ------------------------------------------------------------------

    def _get_cached(self, key: tuple[str, int, str | None]) -> list[VideoMetadata] | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        if time.monotonic() > entry.expires_at:
            del self._cache[key]
            return None
        # Move to end (LRU)
        self._cache.pop(key)
        self._cache[key] = entry
        return entry.value

    def _put_cached(
        self,
        key: tuple[str, int, str | None],
        value: list[VideoMetadata],
    ) -> None:
        if len(self._cache) >= _CACHE_SIZE:
            # Evict oldest entry
            oldest = next(iter(self._cache))
            del self._cache[oldest]
        self._cache[key] = _CacheEntry(value, _CACHE_TTL)
