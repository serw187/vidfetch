# vidfetch/providers/youtube.py
"""YouTube provider: handles videos, playlists, channels and text search."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from vidfetch.core.entities import (
    SubtitleFormat,
    SubtitleTrack,
    VideoFormat,
    VideoMetadata,
)
from vidfetch.core.exceptions import ProviderError
from vidfetch.core.interfaces import AbstractProvider

if TYPE_CHECKING:
    from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper

logger = logging.getLogger(__name__)

# Patterns that identify YouTube URLs
_YT_DOMAINS = re.compile(r"(youtube\.com|youtu\.be|youtube-nocookie\.com)", re.IGNORECASE)
_PLAYLIST_RE = re.compile(r"[?&]list=", re.IGNORECASE)
_CHANNEL_RE = re.compile(
    r"youtube\.com/(@[\w\-]+|channel/[\w\-]+|user/[\w\-]+|c/[\w\-]+)",
    re.IGNORECASE,
)
_SHORTS_RE = re.compile(r"youtube\.com/shorts/", re.IGNORECASE)

_SUBTITLE_FMT_MAP: dict[str, SubtitleFormat] = {
    "srt": SubtitleFormat.SRT,
    "vtt": SubtitleFormat.VTT,
    "ass": SubtitleFormat.ASS,
}


def _parse_formats(raw_formats: list[dict]) -> tuple[VideoFormat, ...]:  # type: ignore[type-arg]
    """Convert yt-dlp format dicts into VideoFormat objects."""
    result: list[VideoFormat] = []
    for f in raw_formats:
        fmt_id = str(f.get("format_id", ""))
        if not fmt_id:
            continue
        result.append(
            VideoFormat(
                format_id=fmt_id,
                ext=str(f.get("ext", "mp4")),
                resolution=str(f.get("resolution") or f"{f.get('height', 0)}p"),
                filesize_approx=f.get("filesize") or f.get("filesize_approx"),
                vcodec=str(f.get("vcodec", "none")),
                acodec=str(f.get("acodec", "none")),
            )
        )
    return tuple(result)


def _parse_subtitles(
    subs_dict: dict,  # type: ignore[type-arg]
    auto_subs_dict: dict,  # type: ignore[type-arg]
) -> tuple[SubtitleTrack, ...]:
    """Convert yt-dlp subtitle dicts into SubtitleTrack objects."""
    tracks: list[SubtitleTrack] = []

    for lang_code, sub_list in subs_dict.items():
        if not isinstance(sub_list, list):
            continue
        for entry in sub_list:
            ext = entry.get("ext", "vtt")
            fmt = _SUBTITLE_FMT_MAP.get(ext, SubtitleFormat.VTT)
            tracks.append(
                SubtitleTrack(
                    language_code=lang_code,
                    language_name=entry.get("name", lang_code),
                    fmt=fmt,
                    is_auto_generated=False,
                )
            )
            break  # one track per language

    for lang_code, sub_list in auto_subs_dict.items():
        if not isinstance(sub_list, list):
            continue
        for entry in sub_list:
            ext = entry.get("ext", "vtt")
            fmt = _SUBTITLE_FMT_MAP.get(ext, SubtitleFormat.VTT)
            tracks.append(
                SubtitleTrack(
                    language_code=lang_code,
                    language_name=entry.get("name", lang_code),
                    fmt=fmt,
                    is_auto_generated=True,
                )
            )
            break

    return tuple(tracks)


def _info_to_metadata(info: dict, provider_id: str = "youtube") -> VideoMetadata:  # type: ignore[type-arg]
    """Map a yt-dlp info dict to a VideoMetadata."""
    raw_formats: list[dict] = info.get("formats", [])  # type: ignore[type-arg]
    raw_subs: dict = info.get("subtitles", {})  # type: ignore[type-arg]
    raw_auto: dict = info.get("automatic_captions", {})  # type: ignore[type-arg]

    is_playlist = info.get("_type") in ("playlist", "multi_video")
    entries = info.get("entries", [])

    return VideoMetadata(
        url=info.get("webpage_url") or info.get("url", ""),
        title=info.get("title", ""),
        description=info.get("description"),
        duration_seconds=info.get("duration"),
        thumbnail_url=info.get("thumbnail"),
        uploader=info.get("uploader") or info.get("channel"),
        upload_date=info.get("upload_date"),
        view_count=info.get("view_count"),
        formats=_parse_formats(raw_formats),
        subtitles=_parse_subtitles(raw_subs, raw_auto),
        provider_id=provider_id,
        is_playlist=is_playlist,
        playlist_count=info.get("playlist_count") or (len(entries) if entries else None),
    )


class YouTubeProvider(AbstractProvider):
    """Provider for all YouTube URL patterns.

    Handles:
    - Single videos (``/watch?v=``, ``youtu.be/``, ``/shorts/``)
    - Playlists (``/playlist?list=``)
    - Channels and handles (``/@handle``, ``/channel/…``, ``/user/…``)
    - Text search with optional BCP-47 language filter

    Args:
        wrapper: Shared :class:`~vidfetch.downloader.ytdlp_wrapper.YtDlpWrapper`
            instance.
    """

    provider_id = "youtube"

    def __init__(self, wrapper: YtDlpWrapper) -> None:
        self._wrapper = wrapper

    def can_handle(self, url: str) -> bool:
        """Return ``True`` for any YouTube URL.

        Args:
            url: Validated URL string.
        """
        return bool(_YT_DOMAINS.search(url))

    async def fetch_metadata(self, url: str) -> VideoMetadata:
        """Fetch metadata for a video, playlist, or channel.

        Args:
            url: Validated YouTube URL.

        Returns:
            Populated :class:`~vidfetch.core.entities.VideoMetadata`.

        Raises:
            ProviderError: On yt-dlp failure.
        """
        try:
            info = await self._wrapper.extract_info(url, download=False)
        except Exception as exc:
            logger.error("YouTubeProvider.fetch_metadata failed for %s: %s", url, exc)
            raise ProviderError(f"Failed to fetch metadata for {url}: {exc}") from exc

        return _info_to_metadata(info, self.provider_id)

    async def search(
        self,
        query: str,
        max_results: int = 10,
        language: str | None = None,
    ) -> list[VideoMetadata]:
        """Search YouTube using yt-dlp's ``ytsearch`` pseudo-URL.

        Args:
            query: Free-text search string.
            max_results: Maximum number of results.
            language: Optional BCP-47 language code to filter by.

        Returns:
            List of :class:`~vidfetch.core.entities.VideoMetadata`.

        Raises:
            ProviderError: On yt-dlp failure.
        """
        # Build search query; append language hint if requested
        search_query = query
        if language:
            # yt-dlp doesn't have a native language filter; we append the
            # language as a hint which works reasonably well for most searches.
            search_query = f"{query} lang:{language}"

        search_url = f"ytsearch{max_results}:{search_query}"

        try:
            info = await self._wrapper.extract_info(search_url, download=False)
        except Exception as exc:
            logger.error("YouTubeProvider.search failed for '%s': %s", query, exc)
            raise ProviderError(f"Search failed for '{query}': {exc}") from exc

        entries = info.get("entries", [])
        results: list[VideoMetadata] = []
        for entry in entries:
            if entry:
                results.append(_info_to_metadata(entry, self.provider_id))
        return results
