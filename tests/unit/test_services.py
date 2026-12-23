"""SearchService (cache, filtre langue) et PlaylistResolver, sans réseau."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from tests.conftest import load_fixture

from vidfetch.core.exceptions import ProviderError
from vidfetch.providers.registry import ProviderRegistry
from vidfetch.providers.youtube import YouTubeProvider
from vidfetch.services.playlist_resolver import PlaylistResolver
from vidfetch.services.search_service import SearchService

if TYPE_CHECKING:
    from vidfetch.core.entities import VideoMetadata


def _registry(provider: Any) -> ProviderRegistry:
    reg = ProviderRegistry()
    reg.register(provider)
    return reg


@pytest.mark.asyncio
async def test_search_passes_language_and_caches(sample_metadata: VideoMetadata) -> None:
    provider = MagicMock()
    provider.can_handle.return_value = True
    provider.search = AsyncMock(return_value=[sample_metadata])
    svc = SearchService(_registry(provider))

    first = await svc.search("Rick", max_results=5, language="fr")
    second = await svc.search("rick ", max_results=5, language="fr")

    assert first == second == [sample_metadata]
    provider.search.assert_awaited_once_with("Rick", max_results=5, language="fr")


@pytest.mark.asyncio
async def test_search_cache_key_includes_language(sample_metadata: VideoMetadata) -> None:
    provider = MagicMock()
    provider.can_handle.return_value = True
    provider.search = AsyncMock(return_value=[sample_metadata])
    svc = SearchService(_registry(provider))
    await svc.search("a", language="fr")
    await svc.search("a", language="en")
    assert provider.search.await_count == 2


@pytest.mark.asyncio
async def test_search_without_provider_returns_empty() -> None:
    assert await SearchService(ProviderRegistry()).search("x") == []


@pytest.mark.asyncio
async def test_fetch_metadata_unknown_url_raises() -> None:
    with pytest.raises(ProviderError):
        await SearchService(ProviderRegistry()).fetch_metadata("https://example.com/v")


@pytest.mark.asyncio
async def test_playlist_resolver_expands_entries(mock_wrapper: MagicMock) -> None:
    mock_wrapper.extract_info.return_value = load_fixture("youtube_playlist")
    provider = YouTubeProvider(mock_wrapper)
    url = "https://www.youtube.com/playlist?list=PLx"
    items = await PlaylistResolver(_registry(provider)).resolve(url)
    expected = len([e for e in load_fixture("youtube_playlist")["entries"] if e])
    assert len(items) == expected > 1
    capped = await PlaylistResolver(_registry(provider), max_items=1).resolve(url)
    assert len(capped) == 1


@pytest.mark.asyncio
async def test_playlist_resolver_single_video_is_one_item(
    mock_wrapper_with_video: MagicMock,
) -> None:
    provider = YouTubeProvider(mock_wrapper_with_video)
    items = await PlaylistResolver(_registry(provider)).resolve(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )
    assert len(items) == 1
