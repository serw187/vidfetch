# vidfetch/ui/views/queue_view.py
"""Download queue view with per-job progress widgets."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from vidfetch.core.entities import DownloadJob, DownloadStatus
from vidfetch.ui.components.progress_widget import ProgressWidget
from vidfetch.ui.i18n import tr

if TYPE_CHECKING:
    from vidfetch.ui.viewmodels.queue_viewmodel import QueueViewModel

logger = logging.getLogger(__name__)


class QueueView(QWidget):
    """Queue view: list of download jobs with live progress.

    Args:
        view_model: QueueViewModel instance.
    """

    def __init__(self, view_model: QueueViewModel) -> None:
        super().__init__()
        self._vm = view_model
        self._job_widgets: dict[str, _JobWidget] = {}
        self._build_ui()
        self._connect_signals()
        self._refresh_all()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        # Toolbar
        toolbar = QHBoxLayout()

        self._pause_all_btn = QPushButton(tr("queue.btn_pause_all"))
        self._pause_all_btn.setObjectName("secondary")
        self._pause_all_btn.clicked.connect(self._vm.on_pause_all)
        toolbar.addWidget(self._pause_all_btn)

        self._resume_all_btn = QPushButton(tr("queue.btn_resume_all"))
        self._resume_all_btn.setObjectName("secondary")
        self._resume_all_btn.clicked.connect(self._vm.on_resume_all)
        toolbar.addWidget(self._resume_all_btn)

        self._clear_btn = QPushButton(tr("queue.btn_clear_done"))
        self._clear_btn.setObjectName("secondary")
        self._clear_btn.clicked.connect(self._vm.on_clear_done)
        toolbar.addWidget(self._clear_btn)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Job list (drag & drop for reorder)
        self._list = QListWidget()
        self._list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._list.setSpacing(4)
        self._list.model().rowsMoved.connect(self._on_rows_moved)
        layout.addWidget(self._list)

        # Empty state overlay (shown inside list when empty)
        self._empty_label = QLabel(tr("queue.empty"))
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._empty_label)
        self._empty_label.hide()

    # ------------------------------------------------------------------
    # Signal connections
    # ------------------------------------------------------------------

    def _connect_signals(self) -> None:
        self._vm.job_updated.connect(self._on_job_updated)
        self._vm.job_added.connect(self._on_job_added)
        self._vm.job_removed.connect(self._on_job_removed)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(object)
    def _on_job_updated(self, job: DownloadJob) -> None:
        if job.job_id in self._job_widgets:
            self._job_widgets[job.job_id].update_job(job)
        else:
            self._add_job(job)
        self._update_empty_state()

    @Slot(object)
    def _on_job_added(self, job: DownloadJob) -> None:
        self._add_job(job)
        self._update_empty_state()

    @Slot(str)
    def _on_job_removed(self, job_id: str) -> None:
        if job_id in self._job_widgets:
            widget = self._job_widgets.pop(job_id)
            for i in range(self._list.count()):
                item = self._list.item(i)
                if item and self._list.itemWidget(item) is widget:
                    self._list.takeItem(i)
                    break
        self._update_empty_state()

    def _on_rows_moved(self, *_args: object) -> None:
        # Notify ViewModel of new order after drag & drop
        for i in range(self._list.count()):
            item = self._list.item(i)
            if item is None:
                continue
            widget = self._list.itemWidget(item)
            if isinstance(widget, _JobWidget):
                self._vm.on_reorder(widget.job_id, i)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _add_job(self, job: DownloadJob) -> None:
        widget = _JobWidget(job, self._vm)
        self._job_widgets[job.job_id] = widget

        item = QListWidgetItem(self._list)
        item.setSizeHint(widget.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, widget)

    def _refresh_all(self) -> None:
        for job in self._vm.get_all_jobs():
            self._add_job(job)
        self._update_empty_state()

    def _update_empty_state(self) -> None:
        empty = self._list.count() == 0
        self._list.setVisible(not empty)
        self._empty_label.setVisible(empty)


# ---------------------------------------------------------------------------
# Per-job widget
# ---------------------------------------------------------------------------


class _JobWidget(QWidget):
    """Widget representing a single DownloadJob in the queue list.

    Args:
        job: Initial job state.
        vm: Queue ViewModel for action callbacks.
    """

    def __init__(self, job: DownloadJob, vm: QueueViewModel) -> None:
        super().__init__()
        self._vm = vm
        self.job_id = job.job_id
        self._build_ui(job)
        self.update_job(job)

    def _build_ui(self, job: DownloadJob) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        # Title + provider
        info = QVBoxLayout()
        self._title_label = QLabel()
        self._title_label.setMaximumWidth(400)
        font = self._title_label.font()
        font.setBold(True)
        self._title_label.setFont(font)
        info.addWidget(self._title_label)

        self._status_label = QLabel()
        info.addWidget(self._status_label)

        layout.addLayout(info, stretch=2)

        # Progress + ETA
        progress_col = QVBoxLayout()
        self._progress = ProgressWidget()
        progress_col.addWidget(self._progress)

        self._eta_label = QLabel()
        progress_col.addWidget(self._eta_label)

        layout.addLayout(progress_col, stretch=2)

        # Action buttons
        self._pause_btn = QPushButton(tr("queue.job_pause"))
        self._pause_btn.setObjectName("secondary")
        self._pause_btn.setFixedWidth(80)
        self._pause_btn.clicked.connect(lambda: self._vm.on_pause(self.job_id))
        layout.addWidget(self._pause_btn)

        self._cancel_btn = QPushButton(tr("queue.job_cancel"))
        self._cancel_btn.setObjectName("danger")
        self._cancel_btn.setFixedWidth(80)
        self._cancel_btn.clicked.connect(lambda: self._vm.on_cancel(self.job_id))
        layout.addWidget(self._cancel_btn)

        self._open_btn = QPushButton(tr("queue.job_open_folder"))
        self._open_btn.setObjectName("ghost")
        self._open_btn.setFixedWidth(100)
        self._open_btn.clicked.connect(self._open_folder)
        self._open_btn.hide()
        layout.addWidget(self._open_btn)

    def update_job(self, job: DownloadJob) -> None:
        """Refresh displayed state from *job*.

        Args:
            job: Updated job snapshot.
        """
        title = job.metadata.title
        self._title_label.setText(title[:60] + "…" if len(title) > 60 else title)

        status_key = f"queue.status_{job.status.value.lower()}"
        self._status_label.setText(tr(status_key))
        self._progress.set_progress(job.progress_pct, job.status)

        if job.speed_bps and job.status == DownloadStatus.RUNNING:
            mb = job.speed_bps / (1024 * 1024)
            eta_str = _format_eta(job.eta_seconds)
            self._eta_label.setText(f"{mb:.1f} MB/s  {eta_str}")
        else:
            self._eta_label.setText("")

        is_done = job.status in (
            DownloadStatus.DONE,
            DownloadStatus.FAILED,
            DownloadStatus.CANCELLED,
        )
        is_running = job.status == DownloadStatus.RUNNING
        is_paused = job.status == DownloadStatus.PAUSED

        self._pause_btn.setText(tr("queue.job_resume") if is_paused else tr("queue.job_pause"))
        self._pause_btn.setEnabled(is_running or is_paused)
        self._cancel_btn.setEnabled(not is_done)
        self._open_btn.setVisible(job.status == DownloadStatus.DONE)

    def _open_folder(self) -> None:
        import subprocess

        # Get job from queue — just open the output_dir
        try:
            jobs = self._vm.get_all_jobs()
            job = next((j for j in jobs if j.job_id == self.job_id), None)
            if job:
                folder = str(job.output_dir)
                import sys

                if sys.platform == "win32":
                    subprocess.Popen(["explorer", folder])  # noqa: S603, S607 (OS file opener, resolved from PATH)
                else:
                    subprocess.Popen(["xdg-open", folder])  # noqa: S603, S607 (OS file opener, resolved from PATH)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not open folder: %s", exc)


def _format_eta(seconds: int | None) -> str:
    if seconds is None:
        return ""
    if seconds < 60:
        return f"~{seconds}s"
    m = seconds // 60
    s = seconds % 60
    return f"~{m}m {s}s"
