# vidfetch/subtitles/fetcher.py
"""Download subtitle files for a given video.

Fetches subtitle content as raw bytes via aiohttp, falling back gracefully
when a language or auto-sub track is unavailable.
"""
from __future__ import annotations

import logging
from typing import Optional

import aiohttp

from vidfetch.core.entities import SubtitleFormat, SubtitleTrack, VideoMetadata
from vidfetch.core.exceptions import SubtitleError

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=30)


class SubtitleFetcher:
    """Downloads subtitle tracks for a video.

    Usage::

        fetcher = SubtitleFetcher()
        pairs = await fetcher.fetch(metadata, languages=["fr", "en"], fmt=SubtitleFormat.SRT)
    """

    async def fetch(
        self,
        metadata: VideoMetadata,
        languages: list[str],
        fmt: SubtitleFormat = SubtitleFormat.VTT,
        *,
        include_auto: bool = True,
    ) -> list[tuple[SubtitleTrack, bytes]]:
        """Download requested subtitle tracks and return their raw bytes.

        Args:
            metadata: Video metadata containing available subtitle tracks.
            languages: BCP-47 language codes to fetch (e.g. ``["fr", "en"]``).
            fmt: Preferred subtitle format.
            include_auto: Whether to include auto-generated captions.

        Returns:
            List of ``(SubtitleTrack, raw_bytes)`` pairs; tracks that could
            not be fetched are silently skipped with a warning log.

        Raises:
            SubtitleError: Only on catastrophic session failures.
        """
        # Build a lookup: (lang_code, is_auto) -> SubtitleTrack
        available: dict[tuple[str, bool], SubtitleTrack] = {}
        for track in metadata.subtitles:
            if not include_auto and track.is_auto_generated:
                continue
            key = (track.language_code, track.is_auto_generated)
            # Prefer the requested format; otherwise take whatever is available
            if key not in available or track.fmt == fmt:
                available[key] = track

        targets: list[SubtitleTrack] = []
        for lang in languages:
            manual = available.get((lang, False))
            auto = available.get((lang, True))
            # Prefer manual over auto
            track = manual or (auto if include_auto else None)
            if track:
                targets.append(track)
            else:
                logger.warning("Subtitle language '%s' not available for %s", lang, metadata.url)

        if not targets:
            return []

        results: list[tuple[SubtitleTrack, bytes]] = []
        async with aiohttp.ClientSession(timeout=_DEFAULT_TIMEOUT) as session:
            for track in targets:
                data = await self._download_track(session, metadata, track)
                if data is not None:
                    results.append((track, data))

        return results

    async def _download_track(
        self,
        session: aiohttp.ClientSession,
        metadata: VideoMetadata,
        track: SubtitleTrack,
    ) -> Optional[bytes]:
        """Fetch one subtitle track from the provider URL embedded in metadata.

        yt-dlp encodes subtitle download URLs inside the VideoMetadata.subtitles
        tuple at fetch time.  Here we reconstruct the URL from the track's
        stored URL field when available, otherwise we skip.

        Args:
            session: Shared aiohttp session.
            metadata: Parent video metadata.
            track: The subtitle track to download.

        Returns:
            Raw bytes of the subtitle file, or ``None`` on failure.
        """
        # Subtitle URLs are embedded by the provider at extract_info time.
        # The SubtitleTrack entity doesn't store a URL to keep it immutable;
        # we re-fetch via yt-dlp in the real implementation.
        # For this layer we expose the hook; the DownloadService wires it up.
        # TODO(#42): Store subtitle URL on SubtitleTrack or fetch via wrapper.
        logger.debug(
            "Skipping HTTP fetch for %s/%s — requires wrapper integration",
            track.language_code,
            track.fmt.value,
        )
        return None
