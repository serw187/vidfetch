# vidfetch/__main__.py
"""CLI entry point for VidFetch.

Usage (headless):
    python -m vidfetch --cli <url> [--audio] [--subs fr,en] [--quality 1080p] [--output DIR]

Launches the GUI when called without --cli.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vidfetch",
        description="VidFetch — download videos, audio and subtitles.",
    )
    parser.add_argument("url", nargs="?", help="Video/playlist URL to download")
    parser.add_argument("--cli", action="store_true", help="Run in headless CLI mode")
    parser.add_argument("--audio", action="store_true", help="Download audio only")
    parser.add_argument(
        "--subs", metavar="LANGS",
        help="Comma-separated subtitle language codes (e.g. fr,en)",
    )
    parser.add_argument(
        "--quality",
        choices=["mobile", "720p", "1080p", "best", "audio"],
        default="best",
        help="Video quality preset",
    )
    parser.add_argument(
        "--output", metavar="DIR",
        help="Output directory (defaults to ~/Downloads/VidFetch)",
    )
    return parser


def _db_path(settings: object) -> Path:
    """Return the SQLite DB path derived from the config directory."""
    import os
    import sys as _sys
    if _sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "vidfetch" / "history.db"


async def _cli_download(args: argparse.Namespace) -> int:
    """Run a single headless download and return an exit code."""
    from vidfetch.config.settings import Settings
    from vidfetch.core.entities import DownloadJob, SubtitleTrack, VideoQuality
    from vidfetch.downloader.format_selector import FormatSelector
    from vidfetch.downloader.post_processor import PostProcessor
    from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
    from vidfetch.providers.generic import GenericProvider
    from vidfetch.providers.registry import ProviderRegistry
    from vidfetch.providers.youtube import YouTubeProvider
    from vidfetch.security.url_validator import URLValidator
    from vidfetch.services.download_service import DownloadService
    from vidfetch.storage.history_repository import HistoryRepository
    from vidfetch.subtitles.embedder import SubtitleEmbedder
    from vidfetch.subtitles.fetcher import SubtitleFetcher

    settings = Settings.load()
    validator = URLValidator()

    url = args.url
    if not url:
        print("Error: URL is required in --cli mode.", file=sys.stderr)
        return 1

    try:
        url = validator.validate(url)
    except Exception as exc:
        print(f"Invalid URL: {exc}", file=sys.stderr)
        return 1

    output_dir = Path(args.output).resolve() if args.output else settings.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    # --- History: initialise DB on every startup ---
    history = HistoryRepository(_db_path(settings))
    try:
        await history.migrate()
    except Exception as exc:
        logging.warning("History DB init failed (continuing): %s", exc)
        history = None  # type: ignore[assignment]

    quality_map = {
        "mobile": VideoQuality.MOBILE,
        "720p": VideoQuality.STANDARD,
        "1080p": VideoQuality.HQ,
        "best": VideoQuality.BEST,
        "audio": VideoQuality.AUDIO_ONLY,
    }
    quality = quality_map.get(args.quality, VideoQuality.BEST)
    if args.audio:
        quality = VideoQuality.AUDIO_ONLY

    wrapper = YtDlpWrapper(settings.ytdlp_binary_path)
    registry = ProviderRegistry()
    registry.register(YouTubeProvider(wrapper))
    registry.register(GenericProvider(wrapper))

    provider = registry.resolve(url)
    print(f"Fetching metadata for: {url}")
    metadata = await provider.fetch_metadata(url)
    print(f"Title: {metadata.title}")

    selector = FormatSelector()
    fmt = selector.select(metadata.formats, quality)
    print(f"Selected format: {fmt.format_id} ({fmt.resolution} .{fmt.ext})")

    chosen_subs: tuple[SubtitleTrack, ...] = ()
    if args.subs:
        langs = [ln.strip() for ln in args.subs.split(",") if ln.strip()]
        chosen_subs = tuple(
            t for t in metadata.subtitles
            if t.language_code in langs and not t.is_auto_generated
        )

    job = DownloadJob(
        metadata=metadata,
        chosen_format=fmt,
        output_dir=output_dir,
        chosen_subtitles=chosen_subs,
    )

    service = DownloadService(
        wrapper=wrapper,
        format_selector=selector,
        subtitle_fetcher=SubtitleFetcher(),
        subtitle_embedder=SubtitleEmbedder(settings.ffmpeg_binary_path),
        post_processor=PostProcessor(settings.ffmpeg_binary_path),
        history_repository=history,   # <-- branché ici
    )

    def on_progress(j: DownloadJob) -> None:
        speed = f"{j.speed_bps/1024/1024:.1f} MiB/s" if j.speed_bps else "?"
        eta = f"{j.eta_seconds}s" if j.eta_seconds else "?"
        print(f"\r  {j.progress_pct:.1f}% | {speed} | ETA {eta}", end="", flush=True)

    def on_error(j: DownloadJob, exc: Exception) -> None:
        print(f"\nError: {exc}", file=sys.stderr)

    def on_complete(j: DownloadJob) -> None:
        print(f"\nDone → {j.output_dir}")

    await service.start(job, on_progress, on_error, on_complete)
    return 0 if job.status.value == "DONE" else 1


def cli_main() -> None:
    """Entry point for ``vidfetch-cli`` script."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    parser = _build_parser()
    args = parser.parse_args()
    args.cli = True
    sys.exit(asyncio.run(_cli_download(args)))


def main() -> None:
    """Entry point for ``vidfetch`` script (GUI or CLI)."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    parser = _build_parser()
    args = parser.parse_args()

    if args.cli or args.url:
        args.cli = True
        sys.exit(asyncio.run(_cli_download(args)))

    try:
        from vidfetch.ui.app import run_app  # type: ignore[import]
        run_app()
    except ImportError:
        print(
            "GUI not available. Install PySide6 or use --cli mode.",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
