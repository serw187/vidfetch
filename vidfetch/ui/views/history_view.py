# vidfetch/ui/views/history_view.py
"""History view: filterable table with CSV export and row actions."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from vidfetch.core.entities import DownloadJob, DownloadStatus
from vidfetch.ui.i18n import tr

logger = logging.getLogger(__name__)

_COLUMNS = [
    "history.col_title",
    "history.col_provider",
    "history.col_date",
    "history.col_format",
    "history.col_quality",
    "history.col_status",
    "history.col_path",
]


class HistoryView(QWidget):
    """Download history view."""

    def __init__(self) -> None:
        super().__init__()
        # TODO: Refactor to accept db_path via constructor
        # instead of importing _config_dir from app.py (layer violation)
        self._all_jobs: list[DownloadJob] = []
        self._build_ui()
        # Différer le chargement après que la qasync loop soit en place
        QTimer.singleShot(500, self._schedule_load)

    def _schedule_load(self) -> None:
        """Planifie _load_history une fois la loop asyncio disponible."""
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(self._load_history())
        except RuntimeError:
            # Pas encore de loop — réessayer dans 500ms
            QTimer.singleShot(500, self._schedule_load)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        filter_row = QHBoxLayout()

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(tr("history.search_placeholder"))
        self._search_input.textChanged.connect(self._apply_filters)
        filter_row.addWidget(self._search_input)

        self._status_combo = QComboBox()
        self._status_combo.addItem("All", None)
        for s in DownloadStatus:
            self._status_combo.addItem(s.value.capitalize(), s)
        self._status_combo.currentIndexChanged.connect(self._apply_filters)
        filter_row.addWidget(self._status_combo)

        filter_row.addWidget(QLabel(tr("history.filter_date_from")))
        self._date_from = QDateEdit()
        self._date_from.setCalendarPopup(True)
        self._date_from.setDate(QDate.currentDate().addDays(-90))
        filter_row.addWidget(self._date_from)

        filter_row.addWidget(QLabel(tr("history.filter_date_to")))
        self._date_to = QDateEdit()
        self._date_to.setCalendarPopup(True)
        self._date_to.setDate(QDate.currentDate())
        filter_row.addWidget(self._date_to)

        filter_row.addStretch()

        self._export_btn = QPushButton(tr("history.btn_export_csv"))
        self._export_btn.setObjectName("secondary")
        self._export_btn.clicked.connect(self._on_export_csv)
        filter_row.addWidget(self._export_btn)

        layout.addLayout(filter_row)

        self._table = QTableWidget()
        self._table.setColumnCount(len(_COLUMNS) + 1)
        headers = [tr(c) for c in _COLUMNS] + ["Actions"]
        self._table.setHorizontalHeaderLabels(headers)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        layout.addWidget(self._table)

        self._empty_label = QLabel(tr("history.empty"))
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.hide()
        layout.addWidget(self._empty_label)

    async def _load_history(self) -> None:
        try:
            from vidfetch.storage.history_repository import HistoryRepository
            from vidfetch.ui.app import _config_dir

            db_path = _config_dir() / "history.db"
            repo = HistoryRepository(db_path=db_path)
            await repo.migrate()
            self._all_jobs = await repo.search()
            self._apply_filters()
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to load history: %s", exc)

    def _apply_filters(self) -> None:
        query = self._search_input.text().lower()
        status_filter: DownloadStatus | None = self._status_combo.currentData()

        filtered = self._all_jobs
        if query:
            filtered = [j for j in filtered if query in j.metadata.title.lower()]
        if status_filter is not None:
            filtered = [j for j in filtered if j.status == status_filter]

        self._populate_table(filtered)

    def _populate_table(self, jobs: list[DownloadJob]) -> None:
        self._table.setRowCount(0)
        for job in jobs:
            row = self._table.rowCount()
            self._table.insertRow(row)
            cells = [
                job.metadata.title,
                job.metadata.provider_id,
                job.created_at.strftime("%Y-%m-%d %H:%M"),
                job.chosen_format.ext,
                job.chosen_format.resolution,
                job.status.value,
                str(job.output_dir),
            ]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self._table.setItem(row, col, item)

            actions = _RowActions(job)
            self._table.setCellWidget(row, len(_COLUMNS), actions)

        has = self._table.rowCount() > 0
        self._table.setVisible(has)
        self._empty_label.setVisible(not has)

    def _on_export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, tr("history.btn_export_csv"), "history.csv", "CSV (*.csv)"
        )
        if path:
            try:
                loop = asyncio.get_event_loop()
                loop.create_task(self._export_csv(Path(path).resolve()))
            except RuntimeError as exc:
                logger.error("No event loop for CSV export: %s", exc)

    async def _export_csv(self, dest: Path) -> None:
        try:
            from vidfetch.storage.history_repository import HistoryRepository
            from vidfetch.ui.app import _config_dir

            repo = HistoryRepository(db_path=_config_dir() / "history.db")
            await repo.export_csv(dest)
            logger.info("History exported to %s", dest)
        except Exception as exc:  # noqa: BLE001
            logger.error("CSV export failed: %s", exc)


class _RowActions(QWidget):
    def __init__(self, job: DownloadJob) -> None:
        super().__init__()
        self._job = job
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)
        for label, callback in [
            (tr("history.btn_open_folder"), self._open_folder),
            (tr("history.btn_delete"), self._delete),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("ghost")
            btn.setFixedHeight(26)
            btn.clicked.connect(callback)
            layout.addWidget(btn)

    def _open_folder(self) -> None:
        import subprocess
        import sys

        folder = str(self._job.output_dir)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", folder])  # noqa: S603, S607 (OS file opener, resolved from PATH)
        else:
            subprocess.Popen(["xdg-open", folder])  # noqa: S603, S607 (OS file opener, resolved from PATH)

    def _delete(self) -> None:
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(self._do_delete())
        except RuntimeError as exc:
            logger.error("No event loop for delete: %s", exc)

    async def _do_delete(self) -> None:
        try:
            from vidfetch.storage.history_repository import HistoryRepository
            from vidfetch.ui.app import _config_dir

            repo = HistoryRepository(db_path=_config_dir() / "history.db")
            await repo.delete(self._job.job_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to delete history entry: %s", exc)
