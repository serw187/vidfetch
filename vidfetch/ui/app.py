# vidfetch/ui/app.py
"""Application bootstrap: QApplication setup, DI wiring, global error handling."""

from __future__ import annotations

import asyncio
import logging
import logging.handlers
import shutil
import sys
import traceback
from pathlib import Path
from typing import TYPE_CHECKING, cast

import qasync
from PySide6.QtWidgets import QApplication, QMessageBox

from vidfetch.config.settings import Settings
from vidfetch.ui.i18n import load_translations, tr
from vidfetch.ui.theme import apply_theme

if TYPE_CHECKING:
    from vidfetch.queue.download_queue import DownloadQueue
    from vidfetch.services.download_service import DownloadService
    from vidfetch.services.playlist_resolver import PlaylistResolver
    from vidfetch.services.profile_manager import ProfileManager
    from vidfetch.services.search_service import SearchService

logger = logging.getLogger(__name__)

_APP_NAME = "VidFetch"
_ORG_NAME = "VidFetch"
_APP_VERSION = "0.1.0"


def _config_dir() -> Path:
    """Return (and create) the vidfetch config directory."""
    import os

    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    p = base / "vidfetch"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _configure_logging(debug: bool = False) -> None:
    cfg = _config_dir()
    log_dir = cfg / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "vidfetch.log"

    root = logging.getLogger()
    already = any(isinstance(h, logging.handlers.RotatingFileHandler) for h in root.handlers)
    if already:
        return
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    fh = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)-8s %(name)s — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(fh)


def _check_binaries(settings: Settings) -> list[str]:
    missing: list[str] = []
    ytdlp = settings.ytdlp_binary_path
    if not (ytdlp and Path(ytdlp).exists()) and shutil.which("yt-dlp") is None:
        missing.append("yt-dlp")
    ffmpeg = settings.ffmpeg_binary_path
    if not (ffmpeg and Path(ffmpeg).exists()) and shutil.which("ffmpeg") is None:
        missing.append("ffmpeg")
    return missing


def _build_dependency_graph(
    settings: Settings,
) -> tuple[SearchService, DownloadService, PlaylistResolver, DownloadQueue, ProfileManager]:
    from vidfetch.downloader.format_selector import FormatSelector
    from vidfetch.downloader.post_processor import PostProcessor
    from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
    from vidfetch.providers.generic import GenericProvider
    from vidfetch.providers.registry import ProviderRegistry
    from vidfetch.providers.youtube import YouTubeProvider
    from vidfetch.queue.download_queue import DownloadQueue
    from vidfetch.services.download_service import DownloadService
    from vidfetch.services.playlist_resolver import PlaylistResolver
    from vidfetch.services.profile_manager import ProfileManager
    from vidfetch.services.search_service import SearchService
    from vidfetch.storage.history_repository import HistoryRepository
    from vidfetch.subtitles.embedder import SubtitleEmbedder
    from vidfetch.subtitles.fetcher import SubtitleFetcher

    ytdlp_bin = settings.ytdlp_binary_path or "yt-dlp"
    ffmpeg_bin = settings.ffmpeg_binary_path or "ffmpeg"

    wrapper = YtDlpWrapper(ytdlp_bin)

    registry = ProviderRegistry()
    registry.register(YouTubeProvider(wrapper))
    registry.register(GenericProvider(wrapper))

    search_svc = SearchService(registry=registry)
    playlist_resolver = PlaylistResolver(registry=registry)

    db_path = _config_dir() / "history.db"
    history_repo = HistoryRepository(db_path=db_path)

    # SubtitleFetcher prend 0 arguments (révélé par les erreurs)
    sub_fetcher = SubtitleFetcher()

    # SubtitleEmbedder / PostProcessor : essai avec ffmpeg_bin, sinon sans
    try:
        sub_embedder = SubtitleEmbedder(ffmpeg_bin)
    except TypeError:
        sub_embedder = SubtitleEmbedder()
    try:
        post_processor = PostProcessor(ffmpeg_bin)
    except TypeError:
        post_processor = PostProcessor()

    download_svc = DownloadService(
        wrapper=wrapper,
        format_selector=FormatSelector(),
        subtitle_fetcher=sub_fetcher,
        subtitle_embedder=sub_embedder,
        post_processor=post_processor,
        history_repository=history_repo,
    )

    # DownloadQueue prend 0 arguments (révélé par les erreurs)
    queue = DownloadQueue()

    profiles_path = _config_dir() / "profiles.toml"
    profile_mgr = ProfileManager(profiles_path=profiles_path)

    return search_svc, download_svc, playlist_resolver, queue, profile_mgr


def _install_exception_hooks(app: QApplication) -> None:
    def _python_excepthook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_tb: object,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)  # type: ignore[arg-type]
            return
        tb_str = "".join(traceback.format_exception(exc_value))
        logger.critical("Unhandled exception:\n%s", tb_str)
        # Ne pas afficher de dialog depuis l'excepthook — peut boucler
        logger.critical("Exception: %s", exc_value)

    sys.excepthook = _python_excepthook
    # NOTE: on retire le _safe_notify override — il masquait les erreurs
    # QtAsyncio et créait des boucles infinies de logs.


def run_app() -> None:
    """Bootstrap and run the VidFetch GUI. Called by __main__.py."""

    existing = QApplication.instance()
    app = cast("QApplication", existing) if existing is not None else QApplication(sys.argv)

    app.setApplicationName(_APP_NAME)
    app.setOrganizationName(_ORG_NAME)
    app.setApplicationVersion(_APP_VERSION)

    settings = Settings.load()
    debug = settings.log_level == "DEBUG"
    _configure_logging(debug=debug)
    _install_exception_hooks(app)

    load_translations(settings.language or "en")

    # settings.theme = "dark" | "light" (pas "theme_mode")
    apply_theme(app, mode=settings.theme or "dark")

    missing = _check_binaries(settings)
    if missing:
        names = ", ".join(missing)
        QMessageBox.warning(
            None,
            tr("error.missing_binaries_title"),
            tr("error.missing_binaries_message").format(names=names),
        )

    (search_svc, download_svc, playlist_resolver, queue, profile_mgr) = _build_dependency_graph(
        settings
    )

    from vidfetch.ui.viewmodels.queue_viewmodel import QueueViewModel
    from vidfetch.ui.viewmodels.search_viewmodel import SearchViewModel
    from vidfetch.ui.viewmodels.settings_viewmodel import SettingsViewModel
    from vidfetch.ui.viewmodels.url_input_viewmodel import UrlInputViewModel
    from vidfetch.ui.views.main_window import MainWindow

    search_vm = SearchViewModel(
        search_service=search_svc,
        queue=queue,
        profile_manager=profile_mgr,
    )
    queue_vm = QueueViewModel(queue=queue, download_service=download_svc)
    url_vm = UrlInputViewModel(
        playlist_resolver=playlist_resolver,
        queue=queue,
        profile_manager=profile_mgr,
    )
    settings_vm = SettingsViewModel(settings=settings, profile_manager=profile_mgr)

    window = MainWindow(
        search_vm=search_vm,
        queue_vm=queue_vm,
        url_vm=url_vm,
        settings_vm=settings_vm,
    )
    window.show()

    # qasync : intègre asyncio dans la boucle Qt correctement
    # C'est la seule approche fiable sur Python 3.14 + PySide6
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    with loop:
        # Démarrer le processeur de queue une fois la loop en place
        loop.create_task(queue_vm.async_process_queue())
        sys.exit(loop.run_forever())
