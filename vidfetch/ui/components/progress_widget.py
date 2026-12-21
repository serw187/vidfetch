# vidfetch/ui/components/progress_widget.py
"""ProgressWidget: custom progress bar with status-aware colour."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QProgressBar, QWidget

from vidfetch.core.entities import DownloadStatus
from vidfetch.ui.theme import current_palette


class ProgressWidget(QProgressBar):
    """Styled progress bar whose colour reflects the job status.

    Usage::

        pw = ProgressWidget()
        pw.set_progress(42.5, DownloadStatus.RUNNING)
    """

    def __init__(self) -> None:
        super().__init__()
        self.setRange(0, 1000)  # use 1000 steps for smooth float display
        self.setValue(0)
        self.setTextVisible(False)
        self.setFixedHeight(8)
        self._status = DownloadStatus.PENDING

    def set_progress(self, pct: float, status: DownloadStatus) -> None:
        """Update the bar.

        Args:
            pct: Progress percentage in [0, 100].
            status: Current job status (controls bar colour via QSS).
        """
        self._status = status
        self.setValue(int(pct * 10))
        p = current_palette()

        colour_map = {
            DownloadStatus.RUNNING: p.progress_running,
            DownloadStatus.DONE: p.progress_done,
            DownloadStatus.FAILED: p.progress_failed,
            DownloadStatus.PAUSED: p.progress_paused,
            DownloadStatus.PENDING: p.border_subtle,
            DownloadStatus.CANCELLED: p.text_disabled,
        }
        colour = colour_map.get(status, p.progress_running)
        self.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {colour}; border-radius: 4px; }}"
        )
