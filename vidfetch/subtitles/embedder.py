# vidfetch/subtitles/embedder.py
"""Embed subtitle tracks into MKV containers or write sidecar files."""

from __future__ import annotations

import asyncio
import logging
from asyncio.subprocess import PIPE
from typing import TYPE_CHECKING

from vidfetch.core.exceptions import SubtitleError

if TYPE_CHECKING:
    from pathlib import Path

    from vidfetch.core.entities import SubtitleTrack

logger = logging.getLogger(__name__)

DEFAULT_FFMPEG = "ffmpeg"


class SubtitleEmbedder:
    """Muxes subtitle tracks into MKV files or writes sidecar files.

    Args:
        ffmpeg_path: Path to the ffmpeg binary.
    """

    def __init__(self, ffmpeg_path: str = DEFAULT_FFMPEG) -> None:
        self._ffmpeg = ffmpeg_path

    async def embed_in_mkv(
        self,
        video_path: Path,
        tracks: list[tuple[SubtitleTrack, bytes]],
    ) -> Path:
        """Mux subtitle tracks into an MKV container alongside *video_path*.

        Writes each track as a temporary sidecar, calls FFmpeg to mux,
        then cleans up the sidecars.

        Args:
            video_path: Path to the source video file.
            tracks: ``(SubtitleTrack, raw_bytes)`` pairs to embed.

        Returns:
            Path to the output MKV file.

        Raises:
            SubtitleError: If FFmpeg exits non-zero.
        """
        if not tracks:
            logger.debug("No subtitle tracks to embed; returning original path.")
            return video_path

        sidecar_paths: list[Path] = []
        try:
            for track, content in tracks:
                sidecar = await self.write_sidecar(video_path.parent, track, content)
                sidecar_paths.append(sidecar)

            output_path = video_path.with_suffix(".mkv")
            args = [self._ffmpeg, "-y", "-i", str(video_path)]
            for sidecar in sidecar_paths:
                args += ["-i", str(sidecar)]
            args += ["-c", "copy"]
            # Map all inputs: video (0) + each subtitle input
            for i in range(1 + len(sidecar_paths)):
                args += ["-map", str(i)]
            args.append(str(output_path))

            await self._run_ffmpeg(args)
            return output_path
        finally:
            # Clean up temp sidecar files regardless of success/failure
            for sp in sidecar_paths:
                try:
                    sp.unlink(missing_ok=True)
                except OSError as exc:
                    logger.warning("Could not delete sidecar %s: %s", sp, exc)

    async def write_sidecar(
        self,
        directory: Path,
        track: SubtitleTrack,
        content: bytes,
    ) -> Path:
        """Write subtitle bytes to a sidecar file in *directory*.

        File is named ``<stem>.<lang_code>.<ext>``; callers are
        responsible for providing an appropriate *directory*.

        Args:
            directory: Target directory (must already exist).
            track: Subtitle track metadata.
            content: Raw subtitle file bytes.

        Returns:
            Path to the written sidecar file.

        Raises:
            SubtitleError: On I/O failure.
        """
        filename = f"subtitles.{track.language_code}.{track.fmt.value}"
        path = directory / filename
        try:
            path.write_bytes(content)
        except OSError as exc:
            raise SubtitleError(f"Failed to write sidecar subtitle: {exc}") from exc
        logger.debug("Sidecar written: %s", path)
        return path

    async def _run_ffmpeg(self, args: list[str]) -> None:
        """Execute FFmpeg with *args* and raise on failure.

        Args:
            args: Complete argument list (no shell=True).

        Raises:
            SubtitleError: If FFmpeg exits non-zero.
        """
        try:
            proc = await asyncio.create_subprocess_exec(*args, stdout=PIPE, stderr=PIPE)
            _, stderr = await proc.communicate()
        except OSError as exc:
            raise SubtitleError(f"Failed to launch ffmpeg: {exc}") from exc

        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            raise SubtitleError(f"FFmpeg subtitle embed failed (code {proc.returncode}): {err}")
