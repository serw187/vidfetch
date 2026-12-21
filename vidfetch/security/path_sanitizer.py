# vidfetch/security/path_sanitizer.py
"""File-path sanitisation: prevents path traversal and Windows reserved names.

Rules enforced:
- Output path must remain inside the authorised base directory.
- Filename must not contain characters forbidden on Windows or Unix.
- Filename must not be a Windows reserved device name.
- Filename length must not exceed 255 characters.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from vidfetch.core.exceptions import SecurityError

logger = logging.getLogger(__name__)

# Characters forbidden on Windows in file names.
_WIN_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

# Windows reserved device names (case-insensitive).
_WIN_RESERVED = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        "COM1",
        "COM2",
        "COM3",
        "COM4",
        "COM5",
        "COM6",
        "COM7",
        "COM8",
        "COM9",
        "LPT1",
        "LPT2",
        "LPT3",
        "LPT4",
        "LPT5",
        "LPT6",
        "LPT7",
        "LPT8",
        "LPT9",
    }
)

_MAX_FILENAME_LEN = 255


class PathSanitizer:
    """Sanitises user-supplied file paths and names.

    Usage::

        sanitizer = PathSanitizer(base_dir=Path("/downloads"))
        safe_path = sanitizer.sanitize(user_path)
        safe_name = sanitizer.sanitize_filename("../../etc/passwd")
    """

    def __init__(self, base_dir: Path) -> None:
        """Initialise with the allowed base directory.

        Args:
            base_dir: The directory that all output paths must stay inside.
        """
        self._base_dir: Path = base_dir.resolve()

    def sanitize(self, path: str | Path) -> Path:
        """Resolve *path* and assert it stays within *base_dir*.

        Args:
            path: A path (absolute or relative) to validate.

        Returns:
            The resolved, safe :class:`pathlib.Path`.

        Raises:
            SecurityError: On path traversal attempt.
        """
        resolved = Path(path).resolve()
        try:
            resolved.relative_to(self._base_dir)
        except ValueError as exc:
            raise SecurityError(
                f"Path traversal detected: '{path}' resolves to '{resolved}' "
                f"which is outside the allowed base directory '{self._base_dir}'."
            ) from exc
        logger.debug("Path validated: %s -> %s", path, resolved)
        return resolved

    def sanitize_filename(self, name: str) -> str:
        """Sanitise a file name component (not a full path).

        Strips forbidden characters, truncates to 255 chars, and
        rejects Windows reserved device names.

        Args:
            name: Raw file name (without directory separators).

        Returns:
            Safe file name string.

        Raises:
            SecurityError: If the result would be empty or reserved.
        """
        # Strip leading/trailing whitespace and dots (hidden files trap)
        name = name.strip().strip(".")

        # Replace forbidden characters with underscores
        name = _WIN_FORBIDDEN.sub("_", name)

        # Replace directory separators explicitly (belt-and-suspenders)
        name = name.replace("/", "_").replace("\\", "_")

        # Truncate to max length (preserve extension if present)
        if len(name) > _MAX_FILENAME_LEN:
            stem, _, ext = name.rpartition(".")
            if ext and len(ext) <= 10:  # looks like a real extension
                max_stem = _MAX_FILENAME_LEN - len(ext) - 1
                name = f"{stem[:max_stem]}.{ext}"
            else:
                name = name[:_MAX_FILENAME_LEN]

        if not name:
            raise SecurityError("Sanitised filename is empty.")

        # Reject Windows reserved names (without extension)
        stem_upper = name.upper().split(".")[0]
        if stem_upper in _WIN_RESERVED:
            raise SecurityError(f"Filename '{name}' is a reserved Windows device name.")

        logger.debug("Filename sanitised: %s", name)
        return name
