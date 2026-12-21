# vidfetch/services/profile_manager.py
"""Manages user download profiles persisted as TOML."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import tomli_w

from vidfetch.core.entities import DownloadProfile, VideoQuality
from vidfetch.core.exceptions import StorageError

try:
    import tomllib  # Python 3.11+
except ImportError:
    import tomli as tomllib  # type: ignore[no-redef]

logger = logging.getLogger(__name__)

_DEFAULT_PROFILES: tuple[DownloadProfile, ...] = (
    DownloadProfile(
        name="Best Quality",
        video_quality=VideoQuality.BEST,
        embed_subtitles=False,
    ),
    DownloadProfile(
        name="1080p",
        video_quality=VideoQuality.HQ,
        embed_subtitles=True,
    ),
    DownloadProfile(
        name="720p",
        video_quality=VideoQuality.STANDARD,
    ),
    DownloadProfile(
        name="Audio Only",
        video_quality=VideoQuality.AUDIO_ONLY,
        audio_format="mp3",
    ),
)

_DEFAULT_PROFILE_NAMES: frozenset[str] = frozenset(p.name for p in _DEFAULT_PROFILES)


class ProfileManager:
    """CRUD manager for :class:`~vidfetch.core.entities.DownloadProfile` objects.

    Profiles are persisted to a TOML file.  The built-in default profiles
    cannot be deleted.

    Args:
        profiles_path: Path to the TOML profiles file.
    """

    def __init__(self, profiles_path: Path) -> None:
        self._path = profiles_path
        self._profiles: dict[str, DownloadProfile] = {}
        self._active_name: str = _DEFAULT_PROFILES[0].name
        self._load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_all(self) -> list[DownloadProfile]:
        """Return all profiles (defaults first, then user-defined).

        Returns:
            List of :class:`~vidfetch.core.entities.DownloadProfile`.
        """
        return list(self._profiles.values())

    def get(self, name: str) -> Optional[DownloadProfile]:
        """Return the profile named *name*, or ``None`` if not found.

        Args:
            name: Profile name.
        """
        return self._profiles.get(name)

    def get_active(self) -> DownloadProfile:
        """Return the currently active profile.

        Returns:
            Active :class:`~vidfetch.core.entities.DownloadProfile`.
        """
        profile = self._profiles.get(self._active_name)
        if profile is None:
            profile = _DEFAULT_PROFILES[0]
        return profile

    def set_active(self, name: str) -> None:
        """Set the active profile by name.

        Args:
            name: Name of an existing profile.

        Raises:
            StorageError: If *name* does not exist.
        """
        if name not in self._profiles:
            raise StorageError(f"Profile '{name}' does not exist.")
        self._active_name = name
        self._save()

    def create(self, profile: DownloadProfile) -> None:
        """Add a new user-defined profile.

        Args:
            profile: Profile to create.

        Raises:
            StorageError: If the name already exists.
        """
        if profile.name in self._profiles:
            raise StorageError(f"Profile '{profile.name}' already exists.")
        self._profiles[profile.name] = profile
        self._save()

    def update(self, profile: DownloadProfile) -> None:
        """Replace an existing profile.

        Args:
            profile: Updated profile (matched by name).

        Raises:
            StorageError: If the name is a default profile or does not exist.
        """
        if profile.name in _DEFAULT_PROFILE_NAMES:
            raise StorageError(f"Default profile '{profile.name}' cannot be modified.")
        if profile.name not in self._profiles:
            raise StorageError(f"Profile '{profile.name}' does not exist.")
        self._profiles[profile.name] = profile
        self._save()

    def delete(self, name: str) -> None:
        """Delete a user-defined profile.

        Args:
            name: Profile name to delete.

        Raises:
            StorageError: If *name* is a default profile or does not exist.
        """
        if name in _DEFAULT_PROFILE_NAMES:
            raise StorageError(f"Default profile '{name}' cannot be deleted.")
        if name not in self._profiles:
            raise StorageError(f"Profile '{name}' does not exist.")
        del self._profiles[name]
        if self._active_name == name:
            self._active_name = _DEFAULT_PROFILES[0].name
        self._save()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """Load profiles from TOML, seeding defaults if the file is absent."""
        for p in _DEFAULT_PROFILES:
            self._profiles[p.name] = p

        if not self._path.exists():
            return

        try:
            raw = tomllib.loads(self._path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise StorageError(f"Failed to parse profiles file: {exc}") from exc

        self._active_name = raw.get("active_profile", self._active_name)
        for name, data in raw.get("profiles", {}).items():
            if name in _DEFAULT_PROFILE_NAMES:
                continue
            try:
                self._profiles[name] = DownloadProfile(
                    name=name,
                    video_quality=VideoQuality(data.get("video_quality", "best")),
                    audio_format=data.get("audio_format") or None,
                    embed_subtitles=bool(data.get("embed_subtitles", False)),
                    subtitle_languages=tuple(data.get("subtitle_languages", [])),
                    output_template=data.get(
                        "output_template", "%(uploader)s/%(title)s.%(ext)s"
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not load profile '%s': %s", name, exc)

    def _save(self) -> None:
        """Persist current user-defined profiles to TOML."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        profile_data: dict[str, dict[str, object]] = {
            name: {
                "video_quality": p.video_quality.value,
                "audio_format": p.audio_format or "",
                "embed_subtitles": p.embed_subtitles,
                "subtitle_languages": list(p.subtitle_languages),
                "output_template": p.output_template,
            }
            for name, p in self._profiles.items()
            if name not in _DEFAULT_PROFILE_NAMES
        }
        data: dict[str, object] = {
            "active_profile": self._active_name,
            "profiles": profile_data,
        }
        try:
            self._path.write_text(tomli_w.dumps(data), encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Failed to save profiles: {exc}") from exc
