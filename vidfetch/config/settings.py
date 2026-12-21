# vidfetch/config/settings.py
"""Application settings with TOML persistence.

Settings are stored under:
- Linux:   $XDG_CONFIG_HOME/vidfetch/settings.toml
- Windows: %APPDATA%/vidfetch/settings.toml
"""

from __future__ import annotations

import logging
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import tomli_w

from vidfetch.core.exceptions import StorageError

try:
    import tomllib  # Python 3.11+
except ImportError:
    import tomli as tomllib  # type: ignore[no-redef]

logger = logging.getLogger(__name__)


def _default_output_dir() -> Path:
    return Path.home() / "Downloads" / "VidFetch"


def _default_ytdlp_binary() -> str:
    """Locate the yt-dlp executable installed with the ``yt-dlp`` dependency.

    The console script lives next to the running interpreter (``bin/`` or
    ``Scripts/`` of the venv). Falls back to ``PATH``, then to the bare name.
    """
    name = "yt-dlp.exe" if sys.platform == "win32" else "yt-dlp"
    beside_python = Path(sys.executable).parent / name
    if beside_python.is_file():
        return str(beside_python)
    return shutil.which("yt-dlp") or name


def config_dir() -> Path:
    """Return the per-user configuration directory of VidFetch."""
    return _config_dir()


def _config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "vidfetch"


@dataclass
class Settings:
    """All user-configurable application settings.

    Attributes:
        output_dir: Default download output directory.
        default_profile: Name of the active download profile.
        max_concurrent_downloads: How many downloads to run in parallel.
        theme: UI theme (``"light"`` or ``"dark"``).
        language: UI language code (e.g. ``"en"``, ``"fr"``).
        ytdlp_binary_path: Path to the yt-dlp binary.
        ffmpeg_binary_path: Path to the ffmpeg binary.
        log_level: Logging level string (e.g. ``"INFO"``, ``"DEBUG"``).
    """

    output_dir: Path = field(default_factory=_default_output_dir)
    default_profile: str = "Best Quality"
    max_concurrent_downloads: int = 3
    theme: str = "dark"
    language: str = "en"
    ytdlp_binary_path: str = field(default_factory=_default_ytdlp_binary)
    ffmpeg_binary_path: str = "ffmpeg"
    log_level: str = "INFO"
    profiles_path: Path = field(default_factory=lambda: _config_dir() / "profiles")

    # ------------------------------------------------------------------
    # Class methods
    # ------------------------------------------------------------------

    @classmethod
    def load(cls) -> Settings:
        """Load settings from TOML, falling back to defaults on first run.

        Returns:
            Populated :class:`Settings` instance.

        Raises:
            StorageError: If the settings file exists but is malformed.
        """
        path = _config_dir() / "settings.toml"
        if not path.exists():
            return cls()

        try:
            raw = tomllib.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise StorageError(f"Failed to parse settings: {exc}") from exc

        return cls(
            output_dir=Path(raw.get("output_dir", _default_output_dir())),
            default_profile=str(raw.get("default_profile", "Best Quality")),
            max_concurrent_downloads=int(raw.get("max_concurrent_downloads", 3)),
            theme=str(raw.get("theme", "dark")),
            language=str(raw.get("language", "en")),
            ytdlp_binary_path=str(raw.get("ytdlp_binary_path", _default_ytdlp_binary())),
            ffmpeg_binary_path=str(raw.get("ffmpeg_binary_path", "ffmpeg")),
            log_level=str(raw.get("log_level", "INFO")),
        )

    def save(self) -> None:
        """Persist current settings to TOML.

        Raises:
            StorageError: On I/O failure.
        """
        path = _config_dir() / "settings.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "output_dir": str(self.output_dir),
            "default_profile": self.default_profile,
            "max_concurrent_downloads": self.max_concurrent_downloads,
            "theme": self.theme,
            "language": self.language,
            "ytdlp_binary_path": self.ytdlp_binary_path,
            "ffmpeg_binary_path": self.ffmpeg_binary_path,
            "log_level": self.log_level,
        }
        try:
            path.write_text(tomli_w.dumps(data), encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Failed to save settings: {exc}") from exc
        logger.debug("Settings saved to %s", path)
