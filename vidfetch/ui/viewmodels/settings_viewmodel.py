# vidfetch/ui/viewmodels/settings_viewmodel.py
"""ViewModel for the settings view."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, SignalInstance, Slot

from vidfetch.core.entities import DownloadProfile
from vidfetch.core.exceptions import StorageError, VidfetchError

if TYPE_CHECKING:
    from vidfetch.config.settings import Settings
    from vidfetch.services.profile_manager import ProfileManager

logger = logging.getLogger(__name__)


class SettingsViewModel(QObject):
    """Mediates between SettingsView and Settings/ProfileManager.

    Signals:
        settings_saved: Settings persisted successfully.
        ytdlp_version_checked: Version string from yt-dlp.
        ffmpeg_version_checked: Version string from FFmpeg.
        error: An error message to display.
        profiles_changed: Profile list updated.
    """

    settings_saved = Signal()
    ytdlp_version_checked = Signal(str)
    ffmpeg_version_checked = Signal(str)
    error = Signal(str)
    profiles_changed = Signal(list)  # list[DownloadProfile]

    def __init__(
        self,
        settings: Settings,
        profile_manager: ProfileManager,
    ) -> None:
        """Initialise the ViewModel.

        Args:
            settings: Loaded application settings.
            profile_manager: Profile CRUD manager.
        """
        super().__init__()
        self._settings = settings
        self._pm = profile_manager

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(object)
    def on_save(self, new_settings: Settings) -> None:
        """Persist updated settings.

        Args:
            new_settings: Settings object with user changes applied.
        """
        try:
            new_settings.save()
            self._settings = new_settings
            self.settings_saved.emit()
        except StorageError as exc:
            logger.error("Failed to save settings: %s", exc)
            self.error.emit(str(exc))

    @Slot()
    def on_check_ytdlp(self) -> None:
        """Check yt-dlp version asynchronously."""
        asyncio.ensure_future(
            self._check_binary(self._settings.ytdlp_binary_path, self.ytdlp_version_checked)
        )

    @Slot()
    def on_check_ffmpeg(self) -> None:
        """Check FFmpeg version asynchronously."""
        asyncio.ensure_future(
            self._check_binary(self._settings.ffmpeg_binary_path, self.ffmpeg_version_checked)
        )

    @Slot(str)
    def on_import_cookies(self, path_str: str) -> None:
        """Import a cookies file.

        Args:
            path_str: Absolute path to the cookies file (Netscape or JSON).
        """
        asyncio.ensure_future(self._import_cookies(Path(path_str).resolve()))

    @Slot(object)
    def on_create_profile(self, profile: DownloadProfile) -> None:
        """Create a new download profile.

        Args:
            profile: Profile to create.
        """
        try:
            self._pm.create(profile)
            self.profiles_changed.emit(self._pm.get_all())
        except StorageError as exc:
            self.error.emit(str(exc))

    @Slot(object)
    def on_update_profile(self, profile: DownloadProfile) -> None:
        """Update an existing profile.

        Args:
            profile: Updated profile.
        """
        try:
            self._pm.update(profile)
            self.profiles_changed.emit(self._pm.get_all())
        except StorageError as exc:
            self.error.emit(str(exc))

    @Slot(str)
    def on_delete_profile(self, name: str) -> None:
        """Delete a profile.

        Args:
            name: Profile name to delete.
        """
        try:
            self._pm.delete(name)
            self.profiles_changed.emit(self._pm.get_all())
        except StorageError as exc:
            self.error.emit(str(exc))

    @Slot(str)
    def on_set_default_profile(self, name: str) -> None:
        """Set the active/default profile.

        Args:
            name: Profile name to activate.
        """
        try:
            self._pm.set_active(name)
        except StorageError as exc:
            self.error.emit(str(exc))

    def get_profiles(self) -> list[DownloadProfile]:
        """Return all profiles.

        Returns:
            List of :class:`~vidfetch.core.entities.DownloadProfile`.
        """
        return self._pm.get_all()

    def get_active_profile(self) -> DownloadProfile:
        """Return the currently active profile.

        Returns:
            Active :class:`~vidfetch.core.entities.DownloadProfile`.
        """
        return self._pm.get_active()

    def get_settings(self) -> Settings:
        """Return the current settings snapshot.

        Returns:
            Current :class:`~vidfetch.config.settings.Settings`.
        """
        return self._settings

    # ------------------------------------------------------------------
    # Async internals
    # ------------------------------------------------------------------

    async def _check_binary(self, name: str, signal: SignalInstance) -> None:
        """Run ``<name> --version`` and emit the version string.

        Args:
            name: Binary name (``"yt-dlp"`` or ``"ffmpeg"``).
            signal: Signal to emit with the version string.
        """
        import asyncio.subprocess as asp

        try:
            proc = await asyncio.create_subprocess_exec(
                name,
                "--version",
                stdout=asp.PIPE,
                stderr=asp.PIPE,
            )
            stdout, _ = await proc.communicate()
            version = stdout.decode().strip().splitlines()[0] if stdout else "unknown"
            signal.emit(version)
        except FileNotFoundError:
            self.error.emit(f"{name} not found in PATH.")
        except Exception as exc:  # noqa: BLE001
            logger.error("Binary check failed for %s: %s", name, exc)
            self.error.emit(str(exc))

    async def _import_cookies(self, path: Path) -> None:
        """Import a cookies file via CookieManager.

        Args:
            path: Resolved path to the cookies file.
        """
        try:
            from vidfetch.storage.cookie_manager import CookieManager

            mgr = CookieManager()
            if path.suffix.lower() == ".json":
                mgr.import_json(path)
            else:
                mgr.import_netscape(path)
            logger.info("Cookies imported from %s", path)
        except VidfetchError as exc:
            logger.error("Cookie import failed: %s", exc)
            self.error.emit(str(exc))
