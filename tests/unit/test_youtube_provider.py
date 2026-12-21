# tests/unit/test_youtube_provider.py
"""Tests for YouTubeProvider — video, playlist, channel, search, can_handle."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from vidfetch.core.entities import VideoMetadata
from vidfetch.core.exceptions import ProviderError
from vidfetch.providers.youtube import YouTubeProvider

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text())


# ---------------------------------------------------------------------------
# can_handle
# ---------------------------------------------------------------------------


class TestCanHandle:
    def setup_method(self) -> None:
        wrapper = MagicMock()
        self.provider = YouTubeProvider(wrapper)

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://youtube.com/shorts/abc123",
            "https://www.youtube.com/playlist?list=PLxxx",
            "https://www.youtube.com/@RickAstleyYT",
            "https://www.youtube.com/channel/UCxxx",
            "https://www.youtube.com/user/RickAstley",
            "https://youtube-nocookie.com/embed/abc",
        ],
    )
    def test_handles_youtube_urls(self, url: str) -> None:
        assert self.provider.can_handle(url) is True

    @pytest.mark.parametrize(
        "url",
        [
            "https://vimeo.com/12345",
            "https://dailymotion.com/video/x123",
            "https://twitch.tv/user",
            "https://example.com/video.mp4",
        ],
    )
    def test_rejects_non_youtube_urls(self, url: str) -> None:
        assert self.provider.can_handle(url) is False


# ---------------------------------------------------------------------------
# fetch_metadata — single video
# ---------------------------------------------------------------------------


class TestFetchMetadataVideo:
    @pytest.fixture(autouse=True)
    def setup(self) -> None:
        self.wrapper = MagicMock()
        self.wrapper.extract_info = AsyncMock(return_value=_load("youtube_video"))
        self.provider = YouTubeProvider(self.wrapper)

    @pytest.mark.asyncio
    async def test_returns_video_metadata(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/watch?v=dQw4w9WgXcQ")
        assert isinstance(meta, VideoMetadata)
        assert meta.title == "Rick Astley - Never Gonna Give You Up (Official Music Video)"
        assert meta.provider_id == "youtube"

    @pytest.mark.asyncio
    async def test_maps_duration(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/watch?v=x")
        assert meta.duration_seconds == 213

    @pytest.mark.asyncio
    async def test_maps_formats(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/watch?v=x")
        assert len(meta.formats) > 0
        fmt_ids = {f.format_id for f in meta.formats}
        assert "22" in fmt_ids

    @pytest.mark.asyncio
    async def test_maps_subtitles(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/watch?v=x")
        langs = {t.language_code for t in meta.subtitles}
        assert "en" in langs
        assert "fr" in langs

    @pytest.mark.asyncio
    async def test_maps_auto_captions(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/watch?v=x")
        auto = [t for t in meta.subtitles if t.is_auto_generated]
        assert any(t.language_code == "de" for t in auto)

    @pytest.mark.asyncio
    async def test_is_not_playlist(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/watch?v=x")
        assert meta.is_playlist is False

    @pytest.mark.asyncio
    async def test_raises_provider_error_on_failure(self) -> None:
        self.wrapper.extract_info.side_effect = RuntimeError("network error")
        with pytest.raises(ProviderError):
            await self.provider.fetch_metadata("https://youtube.com/watch?v=x")


# ---------------------------------------------------------------------------
# fetch_metadata — playlist
# ---------------------------------------------------------------------------


class TestFetchMetadataPlaylist:
    @pytest.fixture(autouse=True)
    def setup(self) -> None:
        self.wrapper = MagicMock()
        self.wrapper.extract_info = AsyncMock(return_value=_load("youtube_playlist"))
        self.provider = YouTubeProvider(self.wrapper)

    @pytest.mark.asyncio
    async def test_detects_playlist(self) -> None:
        meta = await self.provider.fetch_metadata(
            "https://youtube.com/playlist?list=PLbpi6ZahtOH6Ar_3GPy3worklfAV3WT7u"
        )
        assert meta.is_playlist is True

    @pytest.mark.asyncio
    async def test_playlist_count(self) -> None:
        meta = await self.provider.fetch_metadata(
            "https://youtube.com/playlist?list=PLbpi6ZahtOH6Ar_3GPy3worklfAV3WT7u"
        )
        assert meta.playlist_count == 2


# ---------------------------------------------------------------------------
# fetch_metadata — channel
# ---------------------------------------------------------------------------


class TestFetchMetadataChannel:
    @pytest.fixture(autouse=True)
    def setup(self) -> None:
        self.wrapper = MagicMock()
        self.wrapper.extract_info = AsyncMock(return_value=_load("youtube_channel"))
        self.provider = YouTubeProvider(self.wrapper)

    @pytest.mark.asyncio
    async def test_detects_channel_as_playlist(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/@RickAstleyYT")
        assert meta.is_playlist is True

    @pytest.mark.asyncio
    async def test_channel_entry_count(self) -> None:
        meta = await self.provider.fetch_metadata("https://youtube.com/@RickAstleyYT")
        assert meta.playlist_count == 3


# ---------------------------------------------------------------------------
# search
# ---------------------------------------------------------------------------


class TestSearch:
    @pytest.fixture(autouse=True)
    def setup(self) -> None:
        self.wrapper = MagicMock()
        search_result = {
            "_type": "playlist",
            "entries": [_load("youtube_video")],
            "playlist_count": 1,
        }
        self.wrapper.extract_info = AsyncMock(return_value=search_result)
        self.provider = YouTubeProvider(self.wrapper)

    @pytest.mark.asyncio
    async def test_search_returns_results(self) -> None:
        results = await self.provider.search("rick astley", max_results=5)
        assert len(results) == 1
        assert results[0].title != ""

    @pytest.mark.asyncio
    async def test_search_uses_ytsearch_prefix(self) -> None:
        await self.provider.search("test query", max_results=3)
        call_args = self.wrapper.extract_info.call_args[0][0]
        assert call_args.startswith("ytsearch3:")

    @pytest.mark.asyncio
    async def test_search_with_language_filter(self) -> None:
        await self.provider.search("test", max_results=5, language="fr")
        call_args = self.wrapper.extract_info.call_args[0][0]
        assert "lang:fr" in call_args

    @pytest.mark.asyncio
    async def test_search_raises_provider_error_on_failure(self) -> None:
        self.wrapper.extract_info.side_effect = RuntimeError("timeout")
        with pytest.raises(ProviderError):
            await self.provider.search("query")

    @pytest.mark.asyncio
    async def test_search_empty_entries(self) -> None:
        self.wrapper.extract_info.return_value = {"_type": "playlist", "entries": []}
        results = await self.provider.search("nothing")
        assert results == []
