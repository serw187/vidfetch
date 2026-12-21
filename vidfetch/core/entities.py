# vidfetch/core/entities.py
"""Immutable domain entities — zero external dependencies."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class DownloadStatus(str, Enum):
    """Lifecycle states for a DownloadJob."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    DONE = "DONE"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class SubtitleFormat(str, Enum):
    """Subtitle file formats supported by the application."""

    SRT = "srt"
    VTT = "vtt"
    ASS = "ass"


class VideoQuality(str, Enum):
    """Named quality presets for video downloads."""

    MOBILE = "mobile"        # ≤ 480p
    STANDARD = "standard"    # 720p
    HQ = "hq"                # 1080p
    BEST = "best"            # highest available
    AUDIO_ONLY = "audio"     # no video track
    CUSTOM = "custom"        # caller-specified format_id


# ---------------------------------------------------------------------------
# Value objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VideoFormat:
    """A single downloadable format offered by a provider.

    Attributes:
        format_id: Provider-specific identifier (e.g. ``"137"``).
        ext: File extension without leading dot (e.g. ``"mp4"``).
        resolution: Human-readable resolution string (e.g. ``"1080p"``).
        filesize_approx: Approximate file size in bytes, or ``None``.
        vcodec: Video codec string, or ``"none"`` for audio-only streams.
        acodec: Audio codec string, or ``"none"`` for video-only streams.
    """

    format_id: str
    ext: str
    resolution: str
    filesize_approx: Optional[int]
    vcodec: str
    acodec: str


@dataclass(frozen=True)
class SubtitleTrack:
    """Metadata describing one subtitle track.

    Attributes:
        language_code: BCP-47 language tag (e.g. ``"fr"``, ``"en"``).
        language_name: Human-readable name (e.g. ``"French"``).
        fmt: Subtitle format (SRT / VTT / ASS).
        is_auto_generated: ``True`` for auto-caption tracks.
    """

    language_code: str
    language_name: str
    fmt: SubtitleFormat
    is_auto_generated: bool = False


@dataclass(frozen=True)
class VideoMetadata:
    """All metadata associated with a single video or playlist.

    Attributes:
        url: Canonical URL of the video or playlist.
        title: Display title.
        description: Full description text, or ``None``.
        duration_seconds: Duration in seconds, or ``None`` for live streams.
        thumbnail_url: URL of the best-quality thumbnail, or ``None``.
        uploader: Channel / uploader name, or ``None``.
        upload_date: Upload date string as ``YYYYMMDD``, or ``None``.
        view_count: View count, or ``None`` if unavailable.
        formats: Available download formats.
        subtitles: Available subtitle tracks.
        provider_id: Identifier of the provider (e.g. ``"youtube"``).
        is_playlist: ``True`` when this metadata represents a playlist.
        playlist_count: Number of items in the playlist, or ``None``.
    """

    url: str
    title: str
    description: Optional[str]
    duration_seconds: Optional[int]
    thumbnail_url: Optional[str]
    uploader: Optional[str]
    upload_date: Optional[str]
    view_count: Optional[int]
    formats: tuple[VideoFormat, ...]
    subtitles: tuple[SubtitleTrack, ...]
    provider_id: str
    is_playlist: bool = False
    playlist_count: Optional[int] = None


@dataclass(frozen=True)
class DownloadProfile:
    """Persisted user preference for how to download content.

    Attributes:
        name: Unique profile name.
        video_quality: Quality preset.
        audio_format: Audio container/codec (e.g. ``"mp3"``), or ``None``.
        embed_subtitles: Whether to mux subtitles into the output file.
        subtitle_languages: BCP-47 codes of requested subtitle languages.
        output_template: yt-dlp output template string.
    """

    name: str
    video_quality: VideoQuality
    audio_format: Optional[str] = None
    embed_subtitles: bool = False
    subtitle_languages: tuple[str, ...] = ()
    output_template: str = "%(uploader)s/%(title)s.%(ext)s"


# ---------------------------------------------------------------------------
# Mutable aggregate root
# ---------------------------------------------------------------------------


@dataclass
class DownloadJob:
    """Mutable aggregate that tracks one download's full lifecycle.

    Attributes:
        job_id: Unique identifier (UUID4 string).
        metadata: Immutable video metadata snapshot.
        chosen_format: Format selected for this job.
        chosen_subtitles: Subtitle tracks to download (may be empty).
        output_dir: Target directory as a resolved Path.
        status: Current lifecycle state.
        progress_pct: Download progress in [0, 100].
        speed_bps: Current speed in bytes/second, or ``None``.
        eta_seconds: Estimated seconds remaining, or ``None``.
        error_message: Human-readable error string if FAILED.
        created_at: UTC timestamp of job creation.
    """

    metadata: VideoMetadata
    chosen_format: VideoFormat
    output_dir: Path
    chosen_subtitles: tuple[SubtitleTrack, ...] = field(default_factory=tuple)
    status: DownloadStatus = DownloadStatus.PENDING
    progress_pct: float = 0.0
    speed_bps: Optional[float] = None
    eta_seconds: Optional[int] = None
    error_message: Optional[str] = None
    job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.utcnow)
