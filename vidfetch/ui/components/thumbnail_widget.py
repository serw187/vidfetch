# vidfetch/ui/components/thumbnail_widget.py
"""ThumbnailWidget: async image loading with memory + disk LRU cache."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import ClassVar

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QLabel

logger = logging.getLogger(__name__)

_MEMORY_CACHE_MAX = 128
_DISK_CACHE_MAX_BYTES = 500 * 1024 * 1024  # 500 MB
_PLACEHOLDER_COLOR = "#2a2a3d"


class ThumbnailWidget(QLabel):
    """Async-loading thumbnail with two-level cache.

    Args:
        url: HTTPS URL of the thumbnail image, or ``None`` for placeholder.
    """

    _manager: ClassVar[QNetworkAccessManager | None] = None
    _memory_cache: ClassVar[dict[str, QPixmap]] = {}
    _memory_order: ClassVar[list[str]] = []
    _cache_dir: ClassVar[Path | None] = None

    def __init__(self, url: str | None = None) -> None:
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setScaledContents(True)
        self._url = url
        self._show_placeholder()
        if url:
            self._load(url)

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def _load(self, url: str) -> None:
        key = _url_key(url)

        # 1. Memory cache
        if key in self._memory_cache:
            self.setPixmap(self._memory_cache[key])
            return

        # 2. Disk cache
        disk_path = self._disk_path(key)
        if disk_path and disk_path.exists():
            px = QPixmap(str(disk_path))
            if not px.isNull():
                self._cache_memory(key, px)
                self.setPixmap(px)
                return

        # 3. Network fetch
        self._fetch_network(url, key)

    def _fetch_network(self, url: str, key: str) -> None:
        if ThumbnailWidget._manager is None:
            ThumbnailWidget._manager = QNetworkAccessManager()

        request = QNetworkRequest(QUrl(url))
        reply: QNetworkReply = self._manager.get(request)  # type: ignore[union-attr]
        reply.finished.connect(lambda: self._on_reply_finished(reply, key))

    def _on_reply_finished(self, reply: QNetworkReply, key: str) -> None:
        if reply.error() != QNetworkReply.NetworkError.NoError:
            logger.debug("Thumbnail fetch error: %s", reply.errorString())
            reply.deleteLater()
            return

        data = reply.readAll()
        reply.deleteLater()

        px = QPixmap()
        if px.loadFromData(data):
            self._cache_memory(key, px)
            self._save_disk(key, bytes(data.data()))
            self.setPixmap(px)

    # ------------------------------------------------------------------
    # Placeholder
    # ------------------------------------------------------------------

    def _show_placeholder(self) -> None:
        px = QPixmap(self.width() or 220, self.height() or 130)
        px.fill(QColor(_PLACEHOLDER_COLOR))
        self.setPixmap(px)

    # ------------------------------------------------------------------
    # Cache management
    # ------------------------------------------------------------------

    def _cache_memory(self, key: str, px: QPixmap) -> None:
        if key in self._memory_order:
            self._memory_order.remove(key)
        self._memory_order.append(key)
        self._memory_cache[key] = px
        if len(self._memory_order) > _MEMORY_CACHE_MAX:
            oldest = self._memory_order.pop(0)
            self._memory_cache.pop(oldest, None)

    def _disk_path(self, key: str) -> Path | None:
        if ThumbnailWidget._cache_dir is None:
            try:
                from vidfetch.config.settings import config_dir

                ThumbnailWidget._cache_dir = config_dir() / "thumb_cache"
                ThumbnailWidget._cache_dir.mkdir(parents=True, exist_ok=True)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Could not resolve thumbnail cache dir: %s", exc)
                return None
        return ThumbnailWidget._cache_dir / f"{key}.jpg"

    def _save_disk(self, key: str, data: bytes) -> None:
        path = self._disk_path(key)
        if path is None:
            return
        try:
            path.write_bytes(bytes(data))
        except OSError as exc:
            logger.debug("Could not save thumbnail to disk: %s", exc)


def _url_key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()  # noqa: S324
