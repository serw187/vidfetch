# vidfetch/ui/views/main_window.py
"""Main application window with sidebar navigation and status bar."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from vidfetch.ui.i18n import tr

if TYPE_CHECKING:
    from vidfetch.ui.viewmodels.queue_viewmodel import QueueViewModel
    from vidfetch.ui.viewmodels.search_viewmodel import SearchViewModel
    from vidfetch.ui.viewmodels.settings_viewmodel import SettingsViewModel
    from vidfetch.ui.viewmodels.url_input_viewmodel import UrlInputViewModel

logger = logging.getLogger(__name__)

_SIDEBAR_WIDTH = 200
_WIN_MIN_WIDTH = 1024
_WIN_MIN_HEIGHT = 680
_NAV_ITEMS = [
    ("nav.search", "search", "Ctrl+F"),
    ("nav.urls", "urls", "Ctrl+U"),
    ("nav.queue", "queue", "Ctrl+Q"),
    ("nav.history", "history", "Ctrl+H"),
    ("nav.settings", "settings", "Ctrl+,"),
]


class MainWindow(QMainWindow):
    """VidFetch main window.

    Args:
        search_vm: Search view model.
        queue_vm: Queue view model.
        url_vm: URL input view model.
        settings_vm: Settings view model.
    """

    def __init__(
        self,
        search_vm: "SearchViewModel",
        queue_vm: "QueueViewModel",
        url_vm: "UrlInputViewModel",
        settings_vm: "SettingsViewModel",
    ) -> None:
        super().__init__()
        self._search_vm = search_vm
        self._queue_vm = queue_vm
        self._url_vm = url_vm
        self._settings_vm = settings_vm

        self._nav_buttons: list[QPushButton] = []
        self._queue_badge_count = 0

        self._setup_window()
        self._build_ui()
        self._setup_shortcuts()
        self._setup_status_bar()
        self._connect_signals()
        self._start_status_timer()
        # Start on search view
        self._navigate(0)

    # ------------------------------------------------------------------
    # Window setup
    # ------------------------------------------------------------------

    def _setup_window(self) -> None:
        self.setWindowTitle(tr("app.name"))
        self.setMinimumSize(_WIN_MIN_WIDTH, _WIN_MIN_HEIGHT)
        self.resize(1200, 760)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Build sidebar + stacked views."""
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Sidebar
        self._sidebar = self._build_sidebar()
        root_layout.addWidget(self._sidebar)

        # Content area
        self._stack = QStackedWidget()
        self._stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root_layout.addWidget(self._stack)

        # Build and register views (lazy import to keep file short)
        self._build_views()

    def _build_sidebar(self) -> QWidget:
        """Construct the left navigation sidebar.

        Returns:
            Configured sidebar widget.
        """
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(_SIDEBAR_WIDTH)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 20, 12, 20)
        layout.setSpacing(4)

        # App logo / title
        title = QLabel(tr("app.name"))
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setContentsMargins(8, 0, 0, 12)
        layout.addWidget(title)

        # Nav buttons
        for i, (key, _name, shortcut) in enumerate(_NAV_ITEMS):
            btn = QPushButton(tr(key))
            btn.setObjectName("nav_btn")
            btn.setProperty("active", False)
            btn.setToolTip(shortcut)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setMinimumHeight(40)
            btn.clicked.connect(lambda checked=False, idx=i: self._navigate(idx))
            self._nav_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        # Version label at bottom
        version_label = QLabel("v0.1.0")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version_label)

        return sidebar

    def _build_views(self) -> None:
        """Instantiate all views and add them to the stacked widget."""
        from vidfetch.ui.views.history_view import HistoryView
        from vidfetch.ui.views.queue_view import QueueView
        from vidfetch.ui.views.search_view import SearchView
        from vidfetch.ui.views.settings_view import SettingsView
        from vidfetch.ui.views.url_input_view import UrlInputView

        self._search_view = SearchView(self._search_vm)
        self._url_view = UrlInputView(self._url_vm, self._queue_vm)
        self._queue_view = QueueView(self._queue_vm)
        self._history_view = HistoryView()
        self._settings_view = SettingsView(self._settings_vm)

        for view in (
            self._search_view,
            self._url_view,
            self._queue_view,
            self._history_view,
            self._settings_view,
        ):
            self._stack.addWidget(view)

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def _navigate(self, index: int) -> None:
        """Switch to the view at *index* and update the active nav button.

        Args:
            index: Index into :data:`_NAV_ITEMS`.
        """
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Clear queue badge when navigating to queue
        if index == 2:
            self._queue_badge_count = 0
            self._update_queue_badge()

    # ------------------------------------------------------------------
    # Shortcuts
    # ------------------------------------------------------------------

    def _setup_shortcuts(self) -> None:
        for i, (_key, _name, shortcut) in enumerate(_NAV_ITEMS):
            sc = QShortcut(QKeySequence(shortcut), self)
            sc.activated.connect(lambda idx=i: self._navigate(idx))  # type: ignore[misc]

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------

    def _setup_status_bar(self) -> None:
        status_bar = QStatusBar()
        self.setStatusBar(status_bar)

        self._status_jobs = QLabel(tr("status.active_jobs", count=0))
        self._status_speed = QLabel("")
        self._status_disk = QLabel("")

        for w in (self._status_jobs, self._status_speed, self._status_disk):
            status_bar.addWidget(w)

    def _start_status_timer(self) -> None:
        """Refresh disk space label every 10 seconds."""
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(10_000)
        self._status_timer.timeout.connect(self._refresh_disk_space)
        self._status_timer.start()
        self._refresh_disk_space()

    @Slot()
    def _refresh_disk_space(self) -> None:
        try:
            from vidfetch.config.settings import Settings
            settings = Settings.load()
            output = Path(settings.output_dir)
            usage = shutil.disk_usage(output)
            free_gb = usage.free / (1024 ** 3)
            self._status_disk.setText(tr("status.disk_free", size=f"{free_gb:.1f} GB"))
        except Exception as exc:  # noqa: BLE001
            logger.debug("Disk space check failed: %s", exc)

    # ------------------------------------------------------------------
    # Signal connections
    # ------------------------------------------------------------------

    def _connect_signals(self) -> None:
        self._queue_vm.active_count_changed.connect(self._on_active_count_changed)
        self._queue_vm.total_speed_changed.connect(self._on_speed_changed)
        self._queue_vm.job_updated.connect(self._on_job_updated)

    @Slot(int)
    def _on_active_count_changed(self, count: int) -> None:
        self._status_jobs.setText(tr("status.active_jobs", count=count))

    @Slot(float)
    def _on_speed_changed(self, speed_bps: float) -> None:
        if speed_bps > 0:
            mb = speed_bps / (1024 * 1024)
            self._status_speed.setText(tr("queue.speed_total", speed=f"{mb:.1f} MB/s"))
        else:
            self._status_speed.setText("")

    @Slot(object)
    def _on_job_updated(self, job: object) -> None:
        from vidfetch.core.entities import DownloadStatus

        if hasattr(job, "status") and job.status == DownloadStatus.DONE:  # type: ignore[union-attr]
            # Only badge when not on queue view
            if self._stack.currentIndex() != 2:
                self._queue_badge_count += 1
                self._update_queue_badge()

    def _update_queue_badge(self) -> None:
        label = tr("nav.queue")
        if self._queue_badge_count > 0:
            label = f"{label} ({self._queue_badge_count})"
        self._nav_buttons[2].setText(label)
