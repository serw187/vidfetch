"""ProfileManager : profils TOML."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from vidfetch.core.entities import DownloadProfile, VideoQuality
from vidfetch.core.exceptions import StorageError
from vidfetch.services.profile_manager import ProfileManager

if TYPE_CHECKING:
    from pathlib import Path


def test_defaults_present(tmp_path: Path) -> None:
    pm = ProfileManager(tmp_path / "profiles.toml")
    names = {p.name for p in pm.get_all()}
    assert {"Best Quality", "1080p", "720p", "Audio Only"} <= names


def test_create_persists_across_instances(tmp_path: Path) -> None:
    path = tmp_path / "profiles.toml"
    pm = ProfileManager(path)
    pm.create(DownloadProfile(name="Mine", video_quality=VideoQuality.MOBILE))
    again = ProfileManager(path)
    got = again.get("Mine")
    assert got is not None
    assert got.video_quality is VideoQuality.MOBILE


def test_create_duplicate_rejected(tmp_path: Path) -> None:
    pm = ProfileManager(tmp_path / "p.toml")
    with pytest.raises(StorageError):
        pm.create(DownloadProfile(name="720p", video_quality=VideoQuality.STANDARD))


def test_set_active_and_unknown(tmp_path: Path) -> None:
    pm = ProfileManager(tmp_path / "p.toml")
    pm.set_active("720p")
    assert pm.get_active().name == "720p"
    with pytest.raises(StorageError):
        pm.set_active("absent")


def test_update_and_delete_custom_profile(tmp_path: Path) -> None:
    pm = ProfileManager(tmp_path / "p.toml")
    pm.create(DownloadProfile(name="X", video_quality=VideoQuality.HQ))
    pm.update(DownloadProfile(name="X", video_quality=VideoQuality.BEST))
    x = pm.get("X")
    assert x is not None
    assert x.video_quality is VideoQuality.BEST
    pm.delete("X")
    assert pm.get("X") is None


def test_default_profile_cannot_be_deleted(tmp_path: Path) -> None:
    pm = ProfileManager(tmp_path / "p.toml")
    with pytest.raises(StorageError):
        pm.delete("720p")
