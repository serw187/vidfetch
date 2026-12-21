# vidfetch/ui/views/search_view.py
"""Search view: query bar, filters, scrollable results grid, detail panel."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLayoutItem,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vidfetch.core.entities import VideoMetadata
from vidfetch.ui.components.result_card import ResultCard
from vidfetch.ui.i18n import tr

if TYPE_CHECKING:
    from vidfetch.ui.viewmodels.search_viewmodel import SearchViewModel

logger = logging.getLogger(__name__)

_GRID_COLS = 4
_CARD_WIDTH = 220
_CARD_HEIGHT = 290


class SearchView(QWidget):
    """Search view widget.

    Args:
        view_model: SearchViewModel instance.
    """

    def __init__(self, view_model: SearchViewModel) -> None:
        super().__init__()
        self._vm = view_model
        self._cards: list[ResultCard] = []

        self._build_ui()
        self._connect_signals()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # --- Top bar: search input + filters ---
        top_bar = QWidget()
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(10)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(tr("search.placeholder"))
        self._search_input.setClearButtonEnabled(True)
        self._search_input.setMinimumHeight(38)
        self._search_input.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._search_input.textChanged.connect(self._on_text_changed)
        self._search_input.returnPressed.connect(self._trigger_search)
        top_layout.addWidget(self._search_input)

        self._search_btn = QPushButton(tr("search.btn_search"))
        self._search_btn.setMinimumHeight(38)
        self._search_btn.clicked.connect(self._trigger_search)
        top_layout.addWidget(self._search_btn)

        self._lang_combo = QComboBox()
        self._lang_combo.setToolTip(tr("search.language_filter"))
        self._lang_combo.setMinimumWidth(120)
        self._lang_combo.addItem(tr("format.unknown"), "")
        for code, name in _LANG_OPTIONS:
            self._lang_combo.addItem(name, code)
        self._lang_combo.currentIndexChanged.connect(lambda _: self._trigger_search())
        top_layout.addWidget(self._lang_combo)

        self._type_combo = QComboBox()
        self._type_combo.setToolTip(tr("search.type_filter"))
        self._type_combo.setMinimumWidth(110)
        for key, value in [
            ("search.type_all", "all"),
            ("search.type_video", "video"),
            ("search.type_playlist", "playlist"),
            ("search.type_channel", "channel"),
        ]:
            self._type_combo.addItem(tr(key), value)
        self._type_combo.currentIndexChanged.connect(lambda _: self._trigger_search())
        top_layout.addWidget(self._type_combo)

        layout.addWidget(top_bar)

        # --- Splitter: results | detail panel ---
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setHandleWidth(1)

        # Results area
        results_container = QWidget()
        results_layout = QVBoxLayout(results_container)
        results_layout.setContentsMargins(0, 0, 0, 0)

        self._state_stack = QStackedWidget()

        # Empty state
        empty = QLabel(tr("search.empty"))
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._state_stack.addWidget(empty)  # index 0

        # Loading state
        loading = QLabel(tr("search.loading"))
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._state_stack.addWidget(loading)  # index 1

        # Results grid (scrollable)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._grid_container = QWidget()
        self._grid_layout = _WrapLayout(self._grid_container, spacing=12)
        self._grid_container.setLayout(self._grid_layout)
        scroll.setWidget(self._grid_container)
        self._state_stack.addWidget(scroll)  # index 2

        # Error state
        self._error_label = QLabel()
        self._error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._error_label.setWordWrap(True)
        self._state_stack.addWidget(self._error_label)  # index 3

        results_layout.addWidget(self._state_stack)
        self._splitter.addWidget(results_container)

        # Detail panel
        self._detail_panel = _DetailPanel()
        self._detail_panel.setVisible(False)
        self._splitter.addWidget(self._detail_panel)
        self._splitter.setStretchFactor(0, 3)
        self._splitter.setStretchFactor(1, 1)

        layout.addWidget(self._splitter)

    # ------------------------------------------------------------------
    # Signal connections
    # ------------------------------------------------------------------

    def _connect_signals(self) -> None:
        self._vm.results_changed.connect(self._on_results)
        self._vm.loading_changed.connect(self._on_loading)
        self._vm.error_occurred.connect(self._on_error)
        self._vm.detail_changed.connect(self._on_detail_changed)

    # ------------------------------------------------------------------
    # Slots / handlers
    # ------------------------------------------------------------------

    def _on_text_changed(self, text: str) -> None:
        if not text.strip():
            self._state_stack.setCurrentIndex(0)

    def _trigger_search(self) -> None:
        query = self._search_input.text().strip()
        if not query:
            return
        lang = self._lang_combo.currentData() or ""
        type_filter = self._type_combo.currentData() or "all"
        self._vm.on_search(query, lang, type_filter)

    @Slot(list)
    def _on_results(self, results: list[VideoMetadata]) -> None:
        # Clear existing cards
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        self._cards.clear()

        if not results:
            self._state_stack.setCurrentIndex(0)
            return

        for meta in results:
            card = ResultCard(meta)
            card.download_requested.connect(lambda m=meta: self._vm.on_select_result(m))
            card.add_to_queue_requested.connect(
                lambda m=meta: self._vm.on_add_to_queue(m, self._vm.get_active_profile())
            )
            card.selected.connect(lambda m=meta: self._vm.on_select_result(m))
            self._grid_layout.addWidget(card)
            self._cards.append(card)

        self._state_stack.setCurrentIndex(2)

    @Slot(bool)
    def _on_loading(self, loading: bool) -> None:
        if loading:
            self._state_stack.setCurrentIndex(1)

    @Slot(str)
    def _on_error(self, message: str) -> None:
        self._error_label.setText(tr("search.error", error=message))
        self._state_stack.setCurrentIndex(3)

    @Slot(object)
    def _on_detail_changed(self, meta: VideoMetadata | None) -> None:
        if meta is None:
            self._detail_panel.setVisible(False)
        else:
            self._detail_panel.load(meta)
            self._detail_panel.setVisible(True)


# ---------------------------------------------------------------------------
# Simple wrapping flow layout
# ---------------------------------------------------------------------------


class _WrapLayout(QVBoxLayout):
    """Simple vertical layout that holds rows of cards.

    Not a true flow layout, but simple and correct.
    """

    def __init__(self, parent: QWidget, spacing: int = 8) -> None:
        super().__init__(parent)
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)
        self._row: QHBoxLayout | None = None
        self._row_widget: QWidget | None = None
        self._col = 0

    def addWidget(self, widget: QWidget) -> None:  # type: ignore[override]
        if self._col == 0 or self._row is None:
            self._row_widget = QWidget()
            self._row = QHBoxLayout(self._row_widget)
            self._row.setContentsMargins(0, 0, 0, 0)
            self._row.setSpacing(12)
            super().addWidget(self._row_widget)

        self._row.addWidget(widget)
        self._col += 1
        if self._col >= _GRID_COLS:
            self._row.addStretch()
            self._row = None
            self._col = 0

    def takeAt(self, index: int) -> QLayoutItem | None:
        # Remove entire row widgets from super
        item = super().takeAt(index)
        self._row = None
        self._col = 0
        return item


# ---------------------------------------------------------------------------
# Detail panel
# ---------------------------------------------------------------------------


class _DetailPanel(QWidget):
    """Side panel showing metadata details for a selected search result."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumWidth(280)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self._title = QLabel()
        self._title.setWordWrap(True)
        title_font = self._title.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        self._title.setFont(title_font)
        layout.addWidget(self._title)

        self._duration = QLabel()
        self._views = QLabel()
        self._provider = QLabel()

        for lbl in (self._duration, self._views, self._provider):
            layout.addWidget(lbl)

        self._formats_label = QLabel(tr("search.detail_formats"))
        self._formats_label.setWordWrap(True)
        layout.addWidget(self._formats_label)

        layout.addStretch()

    def load(self, meta: VideoMetadata) -> None:
        """Populate the panel with *meta*.

        Args:
            meta: Video metadata to display.
        """
        self._title.setText(meta.title)

        if meta.duration_seconds:
            h = meta.duration_seconds // 3600
            m = (meta.duration_seconds % 3600) // 60
            s = meta.duration_seconds % 60
            self._duration.setText(
                f"{tr('search.detail_duration')}: {tr('format.duration', h=h, m=m, s=s)}"
            )
        else:
            self._duration.setText("")

        if meta.view_count:
            count = meta.view_count
            if count >= 1_000_000:
                display = f"{count / 1_000_000:.1f}M"
            elif count >= 1_000:
                display = f"{count / 1_000:.0f}K"
            else:
                display = str(count)
            self._views.setText(f"{tr('search.detail_views')}: {display}")
        else:
            self._views.setText("")

        self._provider.setText(f"Provider: {meta.provider_id}")

        fmt_strs = [f"{f.resolution} ({f.ext})" for f in meta.formats[:5]]
        self._formats_label.setText(f"{tr('search.detail_formats')}:\n" + "\n".join(fmt_strs))


# ---------------------------------------------------------------------------
# Language options
# ---------------------------------------------------------------------------

_LANG_OPTIONS: list[tuple[str, str]] = [
    ("en", "English"),
    ("fr", "Français"),
    ("de", "Deutsch"),
    ("es", "Español"),
    ("it", "Italiano"),
    ("pt", "Português"),
    ("ja", "日本語"),
    ("ko", "한국어"),
    ("zh", "中文"),
    ("ar", "العربية"),
    ("ru", "Русский"),
]
