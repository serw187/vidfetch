# tests/conftest.py
"""Shared pytest fixtures — zero real network calls."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from vidfetch.core.entities import (
    DownloadJob,
    DownloadProfile,
    DownloadStatus,
    SubtitleFormat,
    SubtitleTrack,
    VideoFormat,
    VideoMetadata,
    VideoQuality,
)
from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
from vidfetch.security.path_sanitizer import PathSanitizer
from vidfetch.security.url_validator import URLValidator

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Fixture data helpers
# ---------------------------------------------------------------------------

def load_fixture(name: str) -> dict[str, Any]:
    """Load a JSON fixture file by name (without extension)."""
    return json.loads((FIXTURES_DIR / f"{name}.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Entity fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_format() -> VideoFormat:
    return VideoFormat(
        format_id="22",
        ext="mp4",
        resolution="720p",
        filesize_approx=56_623_104,
        vcodec="avc1.64001F",
        acodec="mp4a.40.2",
    )


@pytest.fixture
def sample_audio_format() -> VideoFormat:
    return VideoFormat(
        format_id="140",
        ext="m4a",
        resolution="audio only",
        filesize_approx=3_670_016,
        vcodec="none",
        acodec="mp4a.40.2",
    )


@pytest.fixture
def sample_subtitle() -> SubtitleTrack:
    return SubtitleTrack(
        language_code="fr",
        language_name="French",
        fmt=SubtitleFormat.VTT,
        is_auto_generated=False,
    )


@pytest.fixture
def sample_metadata(sample_format: VideoFormat, sample_subtitle: SubtitleTrack) -> VideoMetadata:
    return VideoMetadata(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="Never Gonna Give You Up",
        description="Official music video",
        duration_seconds=213,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
        uploader="Rick Astley",
        upload_date="20091025",
        view_count=1_400_000_000,
        formats=(sample_format,),
        subtitles=(sample_subtitle,),
        provider_id="youtube",
    )


@pytest.fixture
def sample_job(sample_metadata: VideoMetadata, sample_format: VideoFormat, tmp_path: Path) -> DownloadJob:
    return DownloadJob(
        metadata=sample_metadata,
        chosen_format=sample_format,
        output_dir=tmp_path,
    )


# ---------------------------------------------------------------------------
# Security fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def url_validator() -> URLValidator:
    return URLValidator()


@pytest.fixture
def path_sanitizer(tmp_path: Path) -> PathSanitizer:
    return PathSanitizer(base_dir=tmp_path)


# ---------------------------------------------------------------------------
# Mock YtDlpWrapper
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_wrapper() -> MagicMock:
    """A MagicMock for YtDlpWrapper with extract_info as an AsyncMock."""
    wrapper = MagicMock(spec=YtDlpWrapper)
    wrapper.extract_info = AsyncMock()
    wrapper.download = AsyncMock()
    wrapper.cancel = MagicMock()
    return wrapper


@pytest.fixture
def mock_wrapper_with_video(mock_wrapper: MagicMock) -> MagicMock:
    """Mock wrapper pre-configured to return the youtube_video fixture."""
    mock_wrapper.extract_info.return_value = load_fixture("youtube_video")
    return mock_wrapper


@pytest.fixture
def mock_wrapper_with_playlist(mock_wrapper: MagicMock) -> MagicMock:
    """Mock wrapper pre-configured to return the youtube_playlist fixture."""
    mock_wrapper.extract_info.return_value = load_fixture("youtube_playlist")
    return mock_wrapper


@pytest.fixture
def mock_wrapper_with_channel(mock_wrapper: MagicMock) -> MagicMock:
    """Mock wrapper pre-configured to return the youtube_channel fixture."""
    mock_wrapper.extract_info.return_value = load_fixture("youtube_channel")
    return mock_wrapper
