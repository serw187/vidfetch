# vidfetch/downloader/post_processor.py
"""FFmpeg post-processing: remux to MKV and audio-only conversion.

All subprocess calls use a list of args and shell=False (the default).
"""
from __future__ import annotations

import asyncio
import logging
from asyncio.subprocess import PIPE
from pathlib import Path

from vidfetch.core.entities import SubtitleTrack
from vidfetch.core.exceptions import DownloaderError

logger = logging.getLogger(__name__)

DEFAULT_FFMPEG = "ffmpeg"


class PostProcessor:
    """Wraps FFmpeg for post-download processing.

    Args:
        ffmpeg_path: Path to the ffmpeg binary (defaults to ``"ffmpeg"``
            which relies on ``$PATH``).
    """

    def __init__(self, ffmpeg_path: str = DEFAULT_FFMPEG) -> None:
        self._ffmpeg = ffmpeg_path

    async def remux_to_mkv(
        self, video_path: Path, subtitle_tracks: list[SubtitleTrack]
    ) -> Path:
        """Remux *video_path* to MKV, optionally muxing subtitle tracks.

        Args:
            video_path: Path to the source video file.
            subtitle_tracks: Subtitle tracks already written as sidecar files
                in the same directory (``<stem>.<lang>.srt``).

        Returns:
            Path to the output MKV file.

        Raises:
            DownloaderError: If FFmpeg exits non-zero.
        """
        output_path = video_path.with_suffix(".mkv")
        args = [self._ffmpeg, "-y", "-i", str(video_path)]

        # Add subtitle inputs
        for track in subtitle_tracks:
            sidecar = video_path.with_suffix(f".{track.language_code}.{track.fmt.value}")
            if sidecar.exists():
                args += ["-i", str(sidecar)]

        args += ["-c", "copy"]

        # Map all streams
        num_inputs = 1 + len(subtitle_tracks)
        for i in range(num_inputs):
            args += ["-map", str(i)]

        args.append(str(output_path))
        await self._run(args, "remux_to_mkv")
        return output_path

    async def convert_to_audio(
        self, video_path: Path, fmt: str = "mp3"
    ) -> Path:
        """Extract and convert audio from *video_path*.

        Args:
            video_path: Path to the source video or audio file.
            fmt: Target audio format/codec (e.g. ``"mp3"``, ``"aac"``,
                ``"opus"``).

        Returns:
            Path to the output audio file.

        Raises:
            DownloaderError: If FFmpeg exits non-zero.
        """
        output_path = video_path.with_suffix(f".{fmt}")
        args = [
            self._ffmpeg, "-y",
            "-i", str(video_path),
            "-vn",               # no video
            "-acodec", fmt,
            str(output_path),
        ]
        await self._run(args, "convert_to_audio")
        return output_path

    async def _run(self, args: list[str], operation: str) -> None:
        """Run an FFmpeg command and raise on failure.

        Args:
            args: Fully-formed argument list (no shell=True).
            operation: Human-readable name for logging.

        Raises:
            DownloaderError: If FFmpeg exits non-zero.
        """
        logger.debug("FFmpeg %s: %s", operation, args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *args, stdout=PIPE, stderr=PIPE
            )
            _, stderr = await proc.communicate()
        except OSError as exc:
            raise DownloaderError(f"Failed to launch ffmpeg for {operation}: {exc}") from exc

        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            raise DownloaderError(
                f"FFmpeg {operation} failed (code {proc.returncode}): {err}"
            )
