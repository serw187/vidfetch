# vidfetch/downloader/format_selector.py
"""Maps quality profiles to concrete VideoFormat objects.

Selection strategy per profile:
- MOBILE   : highest format with height ≤ 480, progressive preferred
- STANDARD : highest format with height ≤ 720
- HQ       : highest format with height ≤ 1080
- BEST     : highest available (combined video+audio)
- AUDIO_ONLY: best audio-only stream
- CUSTOM   : caller supplies a specific format_id
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from vidfetch.core.entities import VideoFormat, VideoQuality
from vidfetch.core.exceptions import DownloaderError

logger = logging.getLogger(__name__)

_HEIGHT_RE = re.compile(r"(\d+)p?", re.IGNORECASE)


def _extract_height(resolution: str) -> int:
    """Parse the numeric height from a resolution string like '1080p' or '720'.

    Returns 0 if the string cannot be parsed.
    """
    m = _HEIGHT_RE.search(resolution)
    return int(m.group(1)) if m else 0


def _has_video(fmt: VideoFormat) -> bool:
    return fmt.vcodec.lower() not in ("none", "")


def _has_audio(fmt: VideoFormat) -> bool:
    return fmt.acodec.lower() not in ("none", "")


class FormatSelector:
    """Selects the best :class:`~vidfetch.core.entities.VideoFormat` for a given profile.

    Usage::

        selector = FormatSelector()
        fmt = selector.select(metadata.formats, VideoQuality.HQ)
    """

    def select(
        self,
        formats: tuple[VideoFormat, ...],
        profile: VideoQuality,
        custom_format_id: Optional[str] = None,
    ) -> VideoFormat:
        """Choose the best format matching *profile*.

        Args:
            formats: All formats reported by the provider.
            profile: Quality preset.
            custom_format_id: Required when *profile* is ``CUSTOM``.

        Returns:
            The selected :class:`~vidfetch.core.entities.VideoFormat`.

        Raises:
            DownloaderError: If no suitable format can be found.
        """
        if not formats:
            raise DownloaderError("No formats available for this video.")

        if profile == VideoQuality.CUSTOM:
            return self._select_custom(formats, custom_format_id)
        if profile == VideoQuality.AUDIO_ONLY:
            return self._select_audio(formats)
        if profile == VideoQuality.BEST:
            return self._select_best(formats)

        max_height = {
            VideoQuality.MOBILE: 480,
            VideoQuality.STANDARD: 720,
            VideoQuality.HQ: 1080,
        }[profile]
        return self._select_by_height(formats, max_height)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _select_custom(
        self,
        formats: tuple[VideoFormat, ...],
        format_id: Optional[str],
    ) -> VideoFormat:
        if not format_id:
            raise DownloaderError("custom_format_id must be provided for CUSTOM profile.")
        for fmt in formats:
            if fmt.format_id == format_id:
                return fmt
        raise DownloaderError(f"Format ID '{format_id}' not found in available formats.")

    def _select_audio(self, formats: tuple[VideoFormat, ...]) -> VideoFormat:
        """Best audio-only stream, ranked by filesize_approx."""
        audio_only = [f for f in formats if _has_audio(f) and not _has_video(f)]
        if audio_only:
            return max(audio_only, key=lambda f: f.filesize_approx or 0)
        # Fall back: any format with audio
        with_audio = [f for f in formats if _has_audio(f)]
        if with_audio:
            logger.warning("No audio-only streams found; using combined format.")
            return max(with_audio, key=lambda f: f.filesize_approx or 0)
        raise DownloaderError("No audio stream available.")

    def _select_best(self, formats: tuple[VideoFormat, ...]) -> VideoFormat:
        """Highest-quality combined format (video + audio preferred)."""
        combined = [f for f in formats if _has_video(f) and _has_audio(f)]
        pool = combined or list(formats)
        return max(pool, key=lambda f: (_extract_height(f.resolution), f.filesize_approx or 0))

    def _select_by_height(
        self, formats: tuple[VideoFormat, ...], max_height: int
    ) -> VideoFormat:
        """Best format at or below *max_height*."""
        candidates = [
            f for f in formats
            if _extract_height(f.resolution) <= max_height and _has_video(f)
        ]
        if not candidates:
            # Fallback: just pick the lowest available height
            logger.warning(
                "No format ≤ %dp found; falling back to lowest available.", max_height
            )
            candidates = [f for f in formats if _has_video(f)]
        if not candidates:
            raise DownloaderError(f"No video format available for height ≤ {max_height}p.")
        return max(
            candidates,
            key=lambda f: (_extract_height(f.resolution), f.filesize_approx or 0),
        )
