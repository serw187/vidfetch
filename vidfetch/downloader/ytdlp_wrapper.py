# vidfetch/downloader/ytdlp_wrapper.py
"""The ONLY module that knows yt-dlp exists.

All interaction with the yt-dlp binary happens here via
``asyncio.create_subprocess_exec`` — never via ``import yt_dlp``,
never with ``shell=True``.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import tempfile
from asyncio.subprocess import PIPE
from pathlib import Path
from typing import Callable, Optional

from vidfetch.core.entities import DownloadJob, DownloadStatus
from vidfetch.core.exceptions import DownloaderError

logger = logging.getLogger(__name__)

# Matches yt-dlp progress lines such as:
#   [download]  42.3% of   10.00MiB at    1.23MiB/s ETA 00:08
_PROGRESS_RE = re.compile(
    r"\[download\]\s+(?P<pct>[\d.]+)%\s+of\s+[\d.]+\S+\s+"
    r"at\s+(?P<speed>[\d.]+)(?P<unit>\S+)/s\s+ETA\s+(?P<eta>\S+)"
)
_SPEED_UNITS: dict[str, float] = {
    "B": 1.0,
    "KiB": 1024.0,
    "MiB": 1024.0 ** 2,
    "GiB": 1024.0 ** 3,
    "KB": 1_000.0,
    "MB": 1_000_000.0,
    "GB": 1_000_000_000.0,
}

DEFAULT_TIMEOUT = 3600  # 1 hour


def _parse_eta(eta_str: str) -> Optional[int]:
    """Convert yt-dlp ETA string (``HH:MM:SS`` or ``MM:SS``) to seconds."""
    parts = eta_str.split(":")
    try:
        if len(parts) == 3:  # noqa: PLR2004
            h, m, s = parts
            return int(h) * 3600 + int(m) * 60 + int(s)
        if len(parts) == 2:  # noqa: PLR2004
            m, s = parts
            return int(m) * 60 + int(s)
    except ValueError:
        pass
    return None


def _parse_speed(speed: str, unit: str) -> Optional[float]:
    """Convert yt-dlp speed value + unit to bytes/second."""
    try:
        multiplier = _SPEED_UNITS.get(unit, 1.0)
        return float(speed) * multiplier
    except ValueError:
        return None


class YtDlpWrapper:
    """Async subprocess wrapper for the yt-dlp binary.

    Args:
        binary_path: Absolute path to the yt-dlp executable.
        timeout: Maximum seconds to wait for a subprocess to complete.
    """

    def __init__(self, binary_path: str, timeout: int = DEFAULT_TIMEOUT) -> None:
        self._binary = Path(binary_path).resolve()
        self._timeout = timeout
        # Maps job_id -> running subprocess for cancellation
        self._procs: dict[str, asyncio.subprocess.Process] = {}

    async def extract_info(self, url: str, *, download: bool = False) -> dict:  # type: ignore[type-arg]
        """Run yt-dlp ``--dump-json`` and return parsed metadata dict(s).

        For playlists, yt-dlp emits one JSON object per line; this method
        merges them into a ``{"entries": [...]}`` shape so callers see a
        consistent structure.

        Args:
            url: Validated URL to inspect.
            download: Pass ``True`` to also trigger download (rarely needed
                outside tests).

        Returns:
            Parsed JSON dict from yt-dlp.

        Raises:
            DownloaderError: If yt-dlp exits non-zero or produces no JSON.
        """
        args = [str(self._binary), "--dump-json", "--no-warnings", "--quiet"]
        if not download:
            args.append("--skip-download")
        args.append(url)

        logger.debug("extract_info args: %s", args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *args, stdout=PIPE, stderr=PIPE
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=self._timeout
            )
        except TimeoutError as exc:
            raise DownloaderError(f"yt-dlp timed out after {self._timeout}s for {url}") from exc
        except OSError as exc:
            raise DownloaderError(f"Failed to launch yt-dlp: {exc}") from exc

        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            raise DownloaderError(f"yt-dlp exited with code {proc.returncode}: {err}")

        raw = stdout.decode(errors="replace").strip()
        if not raw:
            raise DownloaderError("yt-dlp returned no output.")

        lines = [ln for ln in raw.splitlines() if ln.strip()]
        if len(lines) == 1:
            return json.loads(lines[0])  # type: ignore[no-any-return]

        # Playlist: multiple JSON lines → synthetic wrapper
        entries = [json.loads(ln) for ln in lines]
        return {"_type": "playlist", "entries": entries, "playlist_count": len(entries)}

    async def download(
        self,
        job: DownloadJob,
        on_progress: Callable[[DownloadJob], None],
        output_path: Path,
        cookie_file: Optional[Path] = None,
    ) -> None:
        """Download the video described by *job* to *output_path*.

        Progress lines are parsed and *job* is mutated in place; *on_progress*
        is called after each update.

        Args:
            job: Mutable job aggregate.
            on_progress: Callback invoked on each progress update.
            output_path: Directory + filename template for output.
            cookie_file: Optional path to a Netscape-format cookie file.
                Must be a temp file managed by the caller; it is never
                passed directly from user input.

        Raises:
            DownloaderError: On yt-dlp failure.
        """
        args = [
            str(self._binary),
            "--format", job.chosen_format.format_id,
            "--output", str(output_path),
            "--newline",          # one progress line per update
            "--no-warnings",
        ]
        if cookie_file is not None:
            # cookie_file must already be validated/resolved by the caller
            args += ["--cookies", str(cookie_file)]
        args.append(job.metadata.url)

        logger.debug("download args: %s", args)
        try:
            proc = await asyncio.create_subprocess_exec(
                *args, stdout=PIPE, stderr=PIPE
            )
        except OSError as exc:
            raise DownloaderError(f"Failed to launch yt-dlp: {exc}") from exc

        self._procs[job.job_id] = proc
        try:
            await self._read_progress(proc, job, on_progress)
        finally:
            self._procs.pop(job.job_id, None)

        if proc.returncode != 0:
            stderr_out = b""
            if proc.stderr:
                stderr_out = await proc.stderr.read()
            err = stderr_out.decode(errors="replace").strip()
            raise DownloaderError(f"yt-dlp download failed (code {proc.returncode}): {err}")

    async def _read_progress(
        self,
        proc: asyncio.subprocess.Process,
        job: DownloadJob,
        on_progress: Callable[[DownloadJob], None],
    ) -> None:
        """Read stdout line by line and update job progress.

        Args:
            proc: Running subprocess.
            job: Job to update in-place.
            on_progress: Callback after each update.
        """
        if proc.stdout is None:
            await proc.wait()
            return

        async for raw_line in proc.stdout:
            line = raw_line.decode(errors="replace").rstrip()
            m = _PROGRESS_RE.search(line)
            if m:
                job.progress_pct = float(m.group("pct"))
                job.speed_bps = _parse_speed(m.group("speed"), m.group("unit"))
                job.eta_seconds = _parse_eta(m.group("eta"))
                on_progress(job)

        await proc.wait()

    def cancel(self, job_id: str) -> None:
        """Kill the subprocess associated with *job_id*, if running.

        Args:
            job_id: UUID of the job to cancel.
        """
        proc = self._procs.pop(job_id, None)
        if proc is not None:
            try:
                proc.kill()
                logger.info("Cancelled yt-dlp subprocess for job %s", job_id)
            except ProcessLookupError:
                logger.debug("Process for job %s already finished", job_id)

    async def fetch_cookie_file(self, encrypted_cookies: bytes) -> Path:
        """Write decrypted cookies to a secure temporary file.

        The returned path must be deleted by the caller after use.
        Cookies are NEVER logged.

        Args:
            encrypted_cookies: Raw decrypted cookie bytes (Netscape format).

        Returns:
            Path to a temporary file containing the cookie data.
        """
        tmp_dir = Path(tempfile.mkdtemp())
        cookie_path = tmp_dir / "cookies.txt"
        cookie_path.write_bytes(encrypted_cookies)
        cookie_path.chmod(0o600)
        return cookie_path
