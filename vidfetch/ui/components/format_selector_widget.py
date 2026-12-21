# vidfetch/ui/components/format_selector_widget.py
"""FormatSelectorWidget: profile dropdown + optional custom format controls."""

from __future__ import annotations

import logging

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from vidfetch.core.entities import DownloadProfile, VideoQuality
from vidfetch.ui.i18n import tr

logger = logging.getLogger(__name__)

_QUALITY_OPTIONS: list[tuple[str, VideoQuality]] = [
    ("Best", VideoQuality.BEST),
    ("1080p", VideoQuality.HQ),
    ("720p", VideoQuality.STANDARD),
    ("Mobile (≤480p)", VideoQuality.MOBILE),
    ("Audio only", VideoQuality.AUDIO_ONLY),
]


class FormatSelectorWidget(QWidget):
    """Combined profile selector and quality picker.

    Signals:
        profile_changed: Emitted with the selected :class:`DownloadProfile`.
    """

    profile_changed = Signal(object)  # DownloadProfile

    def __init__(self, profiles: list[DownloadProfile] | None = None) -> None:
        """Initialise the widget.

        Args:
            profiles: Optional initial list of profiles.
        """
        super().__init__()
        self._profiles: list[DownloadProfile] = profiles or []
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        layout.addWidget(QLabel(tr("url.quality_label")))

        self._profile_combo = QComboBox()
        self._profile_combo.setMinimumWidth(150)
        self._refresh_combo()
        self._profile_combo.currentIndexChanged.connect(self._on_changed)
        layout.addWidget(self._profile_combo)

        self._size_label = QLabel()
        layout.addWidget(self._size_label)
        layout.addStretch()

    def set_profiles(self, profiles: list[DownloadProfile]) -> None:
        """Replace the profile list.

        Args:
            profiles: New list of profiles.
        """
        self._profiles = profiles
        self._refresh_combo()

    def current_profile(self) -> DownloadProfile | None:
        """Return the currently selected profile.

        Returns:
            Selected :class:`~vidfetch.core.entities.DownloadProfile` or ``None``.
        """
        data = self._profile_combo.currentData()
        return data if isinstance(data, DownloadProfile) else None

    def _refresh_combo(self) -> None:
        self._profile_combo.blockSignals(True)
        self._profile_combo.clear()
        for p in self._profiles:
            self._profile_combo.addItem(p.name, p)
        self._profile_combo.blockSignals(False)

    def _on_changed(self) -> None:
        profile = self._profile_combo.currentData()
        if profile is not None:
            self.profile_changed.emit(profile)
