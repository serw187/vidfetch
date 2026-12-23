"""Widgets PySide6 en mode offscreen : construction + une interaction par vue."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication

from vidfetch.config.settings import Settings
from vidfetch.queue.download_queue import DownloadQueue
from vidfetch.services.profile_manager import ProfileManager
from vidfetch.ui.components.format_selector_widget import FormatSelectorWidget
from vidfetch.ui.components.progress_widget import ProgressWidget
from vidfetch.ui.components.result_card import ResultCard
from vidfetch.ui.components.subtitle_picker_widget import SubtitlePickerWidget
from vidfetch.ui.components.thumbnail_widget import ThumbnailWidget
from vidfetch.ui.i18n import load_translations
from vidfetch.ui.theme import apply_theme, current_palette
from vidfetch.ui.viewmodels.queue_viewmodel import QueueViewModel
from vidfetch.ui.viewmodels.search_viewmodel import SearchViewModel
from vidfetch.ui.viewmodels.settings_viewmodel import SettingsViewModel
from vidfetch.ui.viewmodels.url_input_viewmodel import UrlInputViewModel
from vidfetch.ui.views.main_window import MainWindow
from vidfetch.ui.views.queue_view import QueueView
from vidfetch.ui.views.search_view import SearchView
from vidfetch.ui.views.settings_view import SettingsView
from vidfetch.ui.views.url_input_view import UrlInputView

if TYPE_CHECKING:
    from pathlib import Path

    from vidfetch.core.entities import DownloadJob, VideoMetadata


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Aucun appel réseau réel : le téléchargement de vignette est neutralisé."""
    monkeypatch.setattr(ThumbnailWidget, "_fetch_network", lambda self, url, key: None)


@pytest.fixture(scope="module")
def app() -> QApplication:
    existing = QApplication.instance()
    return existing if isinstance(existing, QApplication) else QApplication([])


def test_theme_light_and_dark_differ(app: QApplication) -> None:
    apply_theme(app, "light")
    light = current_palette()
    apply_theme(app, "dark")
    dark = current_palette()
    assert light != dark
    assert app.styleSheet()


def test_components_build(app: QApplication, sample_metadata: VideoMetadata) -> None:
    load_translations("en")
    ResultCard(sample_metadata)
    ThumbnailWidget()
    SubtitlePickerWidget()
    FormatSelectorWidget()
    bar = ProgressWidget()
    from vidfetch.core.entities import DownloadStatus

    bar.set_progress(50.0, DownloadStatus.RUNNING)
    assert bar.value() > 0


def test_views_and_main_window(app: QApplication, tmp_path: Path, sample_job: DownloadJob) -> None:
    load_translations("en")
    queue = DownloadQueue()
    pm = ProfileManager(tmp_path / "profiles.toml")
    queue_vm = QueueViewModel(queue, MagicMock())
    search_vm = SearchViewModel(MagicMock(), queue, pm)
    url_vm = UrlInputViewModel(MagicMock(), queue, pm)
    settings_vm = SettingsViewModel(Settings(), pm)

    SearchView(search_vm)
    UrlInputView(url_vm, queue_vm)
    SettingsView(settings_vm)
    qv = QueueView(queue_vm)
    queue.enqueue(sample_job)
    assert sample_job.job_id in qv._job_widgets  # noqa: SLF001

    win = MainWindow(search_vm, queue_vm, url_vm, settings_vm)
    win.show()
    win._navigate(1)  # noqa: SLF001
    assert win._stack.currentIndex() == 1  # noqa: SLF001
    assert win.isVisible()
    win.close()
