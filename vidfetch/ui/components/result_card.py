# vidfetch/ui/components/result_card.py
"""ResultCard: fixed-size card widget for a single search result."""
from __future__ import annotations

import logging

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from vidfetch.core.entities import VideoMetadata
from vidfetch.ui.components.thumbnail_widget import ThumbnailWidget
from vidfetch.ui.i18n import tr

logger = logging.getLogger(__name__)

_CARD_W = 220
_CARD_H = 290


class ResultCard(QFrame):
    """Compact card showing thumbnail, title, and action buttons.

    Signals:
        selected: User clicked the card body.
        download_requested: User clicked "Download".
        add_to_queue_requested: User clicked "Add to queue".
    """

    selected = Signal()
    download_requested = Signal()
    add_to_queue_requested = Signal()

    def __init__(self, metadata: VideoMetadata) -> None:
        super().__init__()
        self._meta = metadata
        self.setObjectName("card")
        self.setFixedSize(_CARD_W, _CARD_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 10)
        layout.setSpacing(6)

        # Thumbnail
        self._thumb = ThumbnailWidget(url=self._meta.thumbnail_url)
        self._thumb.setFixedSize(_CARD_W, 130)
        layout.addWidget(self._thumb)

        # Title
        self._title = QLabel(self._meta.title)
        self._title.setWordWrap(True)
        self._title.setMaximumHeight(50)
        self._title.setContentsMargins(10, 0, 10, 0)
        self._title.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._title)

        # Duration + provider
        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(10, 0, 10, 0)

        if self._meta.duration_seconds:
            m = self._meta.duration_seconds // 60
            s = self._meta.duration_seconds % 60
            dur = QLabel(f"{m}:{s:02d}")
        else:
            dur = QLabel("--:--")
        meta_row.addWidget(dur)

        provider = QLabel(self._meta.provider_id.upper())
        provider.setAlignment(Qt.AlignmentFlag.AlignRight)
        meta_row.addWidget(provider)
        layout.addLayout(meta_row)

        layout.addStretch()

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(10, 0, 10, 0)
        btn_row.setSpacing(6)

        dl_btn = QPushButton(tr("search.btn_download"))
        dl_btn.setFixedHeight(28)
        dl_btn.clicked.connect(self.download_requested)
        btn_row.addWidget(dl_btn)

        queue_btn = QPushButton(tr("search.btn_add_queue"))
        queue_btn.setObjectName("secondary")
        queue_btn.setFixedHeight(28)
        queue_btn.clicked.connect(self.add_to_queue_requested)
        btn_row.addWidget(queue_btn)

        layout.addLayout(btn_row)

    def mousePressEvent(self, event: object) -> None:  # type: ignore[override]
        self.selected.emit()
        super().mousePressEvent(event)  # type: ignore[arg-type]
