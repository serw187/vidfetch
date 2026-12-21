# vidfetch/ui/components/subtitle_picker_widget.py
"""SubtitlePickerWidget: language checklist + format + embed option."""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vidfetch.core.entities import SubtitleFormat, SubtitleTrack
from vidfetch.ui.i18n import tr

logger = logging.getLogger(__name__)


class SubtitlePickerWidget(QWidget):
    """Widget for selecting subtitle tracks, format, and embed mode.

    Signals:
        selection_changed: Emitted with the current selection state.
    """

    selection_changed = Signal(list, object, bool)  # list[str], SubtitleFormat, embed:bool

    def __init__(self) -> None:
        super().__init__()
        self._tracks: list[SubtitleTrack] = []
        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Language list
        lang_group = QGroupBox(tr("settings.sub_languages"))
        lg = QVBoxLayout(lang_group)
        self._lang_list = QListWidget()
        self._lang_list.setMaximumHeight(180)
        self._lang_list.itemChanged.connect(self._on_changed)
        lg.addWidget(self._lang_list)
        layout.addWidget(lang_group)

        # Format + embed row
        options_row = QHBoxLayout()

        options_row.addWidget(QLabel(tr("settings.sub_format")))
        self._fmt_combo = QComboBox()
        for fmt in SubtitleFormat:
            self._fmt_combo.addItem(fmt.value.upper(), fmt)
        self._fmt_combo.currentIndexChanged.connect(self._on_changed)
        options_row.addWidget(self._fmt_combo)

        self._embed_cb = QCheckBox(tr("settings.sub_embed"))
        self._embed_cb.stateChanged.connect(self._on_changed)
        options_row.addWidget(self._embed_cb)

        options_row.addStretch()
        layout.addLayout(options_row)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_tracks(self, tracks: list[SubtitleTrack]) -> None:
        """Populate the language list from available *tracks*.

        Args:
            tracks: Available subtitle tracks for the current video.
        """
        self._tracks = tracks
        self._lang_list.blockSignals(True)
        self._lang_list.clear()
        for track in tracks:
            item = QListWidgetItem()
            label = track.language_name
            if track.is_auto_generated:
                label += "  [auto]"
            item.setText(label)
            item.setData(Qt.ItemDataRole.UserRole, track.language_code)
            item.setCheckState(Qt.CheckState.Unchecked)
            self._lang_list.addItem(item)
        self._lang_list.blockSignals(False)

    def selected_languages(self) -> list[str]:
        """Return BCP-47 codes of checked languages.

        Returns:
            List of language code strings.
        """
        codes: list[str] = []
        for i in range(self._lang_list.count()):
            item = self._lang_list.item(i)
            if item and item.checkState() == Qt.CheckState.Checked:
                codes.append(item.data(Qt.ItemDataRole.UserRole))
        return codes

    def selected_format(self) -> SubtitleFormat:
        """Return the selected subtitle format.

        Returns:
            Selected :class:`~vidfetch.core.entities.SubtitleFormat`.
        """
        return SubtitleFormat(self._fmt_combo.currentData())

    def embed_enabled(self) -> bool:
        """Return whether MKV embedding is requested.

        Returns:
            ``True`` when the embed checkbox is checked.
        """
        return self._embed_cb.isChecked()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_changed(self) -> None:
        self.selection_changed.emit(
            self.selected_languages(),
            self.selected_format(),
            self.embed_enabled(),
        )
