# vidfetch/ui/views/url_input_view.py
"""URL input view: multi-line paste, drag & drop .txt, per-line type badges."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from vidfetch.core.entities import DownloadJob, DownloadProfile
from vidfetch.services.batch_input_parser import InputType
from vidfetch.ui.i18n import tr
from vidfetch.ui.theme import current_palette

if TYPE_CHECKING:
    from vidfetch.ui.viewmodels.queue_viewmodel import QueueViewModel
    from vidfetch.ui.viewmodels.url_input_viewmodel import UrlInputViewModel

logger = logging.getLogger(__name__)

_DEBOUNCE_MS = 400

_TYPE_BADGE_KEYS: dict[str, str] = {
    InputType.SINGLE_VIDEO.value: "url.badge_video",
    InputType.PLAYLIST.value: "url.badge_playlist",
    InputType.CHANNEL.value: "url.badge_channel",
    InputType.UNKNOWN.value: "url.badge_invalid",
    InputType.SEARCH_QUERY.value: "url.badge_search",
}


class UrlInputView(QWidget):
    """Multi-URL input view."""

    def __init__(self, view_model: UrlInputViewModel, queue_vm: QueueViewModel) -> None:
        super().__init__()
        self._vm = view_model
        self._queue_vm = queue_vm
        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._parse_text)

        self.setAcceptDrops(True)
        self._build_ui()
        self._connect_signals()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        top_row = QHBoxLayout()
        self._counter_label = QLabel(tr("url.counter", valid=0, playlists=0, channels=0, invalid=0))
        top_row.addWidget(self._counter_label)
        top_row.addStretch()
        self._paste_btn = QPushButton(tr("url.btn_paste"))
        self._paste_btn.setObjectName("secondary")
        self._paste_btn.clicked.connect(self._on_paste)
        top_row.addWidget(self._paste_btn)
        layout.addLayout(top_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)
        self._text_edit = QPlainTextEdit()
        self._text_edit.setPlaceholderText(tr("url.placeholder"))
        self._text_edit.textChanged.connect(self._on_text_changed)
        left_layout.addWidget(self._text_edit)
        drop_hint = QLabel(tr("url.drop_hint"))
        drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left_layout.addWidget(drop_hint)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(QLabel("Line types"))
        self._badge_list = QListWidget()
        self._badge_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_layout.addWidget(self._badge_list)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, stretch=1)

        options_group = QGroupBox("Options")
        options_layout = QVBoxLayout(options_group)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel(tr("url.quality_label")))
        self._profile_combo = QComboBox()
        self._refresh_profiles()
        row1.addWidget(self._profile_combo)
        row1.addWidget(QLabel(tr("url.output_label")))
        self._output_edit = QLineEdit()
        self._output_edit.setText(str(self._default_output_dir()))
        row1.addWidget(self._output_edit)
        browse_btn = QPushButton(tr("url.btn_browse"))
        browse_btn.setObjectName("secondary")
        browse_btn.clicked.connect(self._on_browse)
        row1.addWidget(browse_btn)
        options_layout.addLayout(row1)
        layout.addWidget(options_group)

        bottom_row = QHBoxLayout()
        self._resolve_btn = QPushButton(tr("url.btn_resolve"))
        self._resolve_btn.setObjectName("secondary")
        self._resolve_btn.clicked.connect(self._on_resolve)
        bottom_row.addWidget(self._resolve_btn)
        self._duplicates_label = QLabel("")
        bottom_row.addWidget(self._duplicates_label)
        bottom_row.addStretch()
        self._add_all_btn = QPushButton(tr("url.btn_add_all"))
        self._add_all_btn.clicked.connect(self._on_add_all)
        bottom_row.addWidget(self._add_all_btn)
        layout.addLayout(bottom_row)

    def _connect_signals(self) -> None:
        self._vm.line_validated.connect(self._on_line_validated)
        self._vm.playlist_resolved.connect(self._on_playlist_resolved)
        self._vm.duplicates_found.connect(self._on_duplicates_found)
        self._vm.queue_ready.connect(self._on_queue_ready)
        self._vm.error_occurred.connect(self._on_error)
        self._vm.loading_changed.connect(self._on_loading)
        self._vm.counter_changed.connect(self._on_counter_changed)

    # Drag & drop
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().endswith(".txt"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            fpath = Path(url.toLocalFile())
            if fpath.suffix == ".txt" and fpath.exists():
                try:
                    content = fpath.read_text(encoding="utf-8")
                    existing = self._text_edit.toPlainText()
                    sep = "\n" if existing.strip() else ""
                    self._text_edit.setPlainText(existing + sep + content)
                except OSError as exc:
                    logger.warning("Could not read dropped file: %s", exc)
        event.acceptProposedAction()

    # Slots
    def _on_text_changed(self) -> None:
        self._debounce.stop()
        self._debounce.start()

    def _parse_text(self) -> None:
        self._badge_list.clear()
        self._vm.on_text_changed(self._text_edit.toPlainText())

    @Slot(int, str, str)
    def _on_line_validated(self, index: int, type_value: str, display: str) -> None:
        item = QListWidgetItem()
        badge_key = _TYPE_BADGE_KEYS.get(type_value, "url.badge_detecting")
        badge_text = tr(badge_key)
        short = display[:40] + "…" if len(display) > 40 else display
        item.setText(f"{badge_text}  {short}")
        p = current_palette()
        color_map = {
            InputType.SINGLE_VIDEO.value: p.badge_video,
            InputType.PLAYLIST.value: p.badge_playlist,
            InputType.CHANNEL.value: p.badge_channel,
            InputType.UNKNOWN.value: p.badge_error,
            InputType.SEARCH_QUERY.value: p.badge_pending,
        }
        item.setBackground(QColor(color_map.get(type_value, p.badge_pending)))
        if self._badge_list.count() <= index:
            self._badge_list.addItem(item)
        else:
            self._badge_list.takeItem(index)
            self._badge_list.insertItem(index, item)

    @Slot(str, int)
    def _on_playlist_resolved(self, url: str, count: int) -> None:
        logger.info("Resolved %s → %d videos", url, count)

    @Slot(list)
    def _on_duplicates_found(self, urls: list[str]) -> None:
        if urls:
            self._duplicates_label.setText(
                tr("url.duplicates", count=len(urls), action=tr("url.duplicates_skip"))
            )

    @Slot(list)
    def _on_queue_ready(self, jobs: list[DownloadJob]) -> None:
        for job in jobs:
            self._queue_vm._queue.enqueue(job)
        logger.info("Enqueued %d jobs", len(jobs))

    @Slot(str)
    def _on_error(self, message: str) -> None:
        logger.warning("URL input error: %s", message)

    @Slot(bool)
    def _on_loading(self, loading: bool) -> None:
        self._resolve_btn.setEnabled(not loading)
        self._add_all_btn.setEnabled(not loading)

    @Slot(int, int, int, int)
    def _on_counter_changed(self, valid: int, playlists: int, channels: int, invalid: int) -> None:
        self._counter_label.setText(
            tr("url.counter", valid=valid, playlists=playlists, channels=channels, invalid=invalid)
        )

    def _on_paste(self) -> None:
        from PySide6.QtGui import QGuiApplication

        text = QGuiApplication.clipboard().text()
        if text:
            existing = self._text_edit.toPlainText()
            sep = "\n" if existing.strip() else ""
            self._text_edit.setPlainText(existing + sep + text)

    def _on_browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, tr("url.output_label"), self._output_edit.text()
        )
        if folder:
            self._output_edit.setText(folder)

    def _on_resolve(self) -> None:
        self._vm.on_resolve_playlists()

    def _on_add_all(self) -> None:
        profile = self._current_profile()
        if profile is None:
            return
        output_dir = self._output_edit.text() or str(self._default_output_dir())
        self._vm.on_add_all_to_queue(profile, output_dir, [], "")

    def _refresh_profiles(self) -> None:
        from vidfetch.services.profile_manager import ProfileManager
        from vidfetch.ui.app import _config_dir

        profiles_path = _config_dir() / "profiles.toml"
        pm = ProfileManager(profiles_path=profiles_path)
        self._profile_combo.clear()
        for p in pm.get_all():
            self._profile_combo.addItem(p.name, p)

    def _current_profile(self) -> DownloadProfile | None:
        data = self._profile_combo.currentData()
        return data if isinstance(data, DownloadProfile) else None

    @staticmethod
    def _default_output_dir() -> Path:
        from vidfetch.config.settings import Settings

        return Path(Settings.load().output_dir).resolve()
