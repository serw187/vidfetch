# tests/unit/test_path_sanitizer.py
"""Tests for PathSanitizer — path traversal, reserved names, unicode."""

from __future__ import annotations

import pytest

from vidfetch.core.exceptions import SecurityError
from vidfetch.security.path_sanitizer import PathSanitizer

# ---------------------------------------------------------------------------
# sanitize() — full path validation
# ---------------------------------------------------------------------------


class TestSanitizePath:
    def test_accepts_path_inside_base(self, tmp_path: object) -> None:
        from pathlib import Path

        base = Path(str(tmp_path))
        sanitizer = PathSanitizer(base)
        result = sanitizer.sanitize(base / "subdir" / "file.mp4")
        assert result.is_relative_to(base)  # type: ignore[attr-defined]

    def test_rejects_parent_traversal(self, tmp_path: object) -> None:
        from pathlib import Path

        base = Path(str(tmp_path)) / "downloads"
        base.mkdir()
        sanitizer = PathSanitizer(base)
        with pytest.raises(SecurityError, match="traversal"):
            sanitizer.sanitize(base / ".." / ".." / "etc" / "passwd")

    def test_rejects_absolute_escape(self, tmp_path: object) -> None:
        from pathlib import Path

        sanitizer = PathSanitizer(Path(str(tmp_path)))
        with pytest.raises(SecurityError, match="traversal"):
            sanitizer.sanitize("/etc/passwd")

    def test_resolves_symlink_components(self, tmp_path: object) -> None:
        """Even if intermediate components don't exist, resolve() is called."""
        from pathlib import Path

        base = Path(str(tmp_path))
        sanitizer = PathSanitizer(base)
        # A path that stays inside base even after resolve
        result = sanitizer.sanitize(base / "a" / "b" / "file.mkv")
        assert str(result).startswith(str(base))

    def test_accepts_nested_valid_path(self, tmp_path: object) -> None:
        from pathlib import Path

        base = Path(str(tmp_path))
        sanitizer = PathSanitizer(base)
        deep = base / "Rick Astley" / "1989" / "video.mp4"
        result = sanitizer.sanitize(deep)
        assert str(result).startswith(str(base))


# ---------------------------------------------------------------------------
# sanitize_filename() — filename component only
# ---------------------------------------------------------------------------


class TestSanitizeFilename:
    def setup_method(self) -> None:
        from pathlib import Path

        self.sanitizer = PathSanitizer(base_dir=Path("/tmp"))

    def test_clean_filename_unchanged(self) -> None:
        assert self.sanitizer.sanitize_filename("video.mp4") == "video.mp4"

    def test_strips_leading_dots(self) -> None:
        result = self.sanitizer.sanitize_filename("...hidden")
        assert not result.startswith(".")

    def test_replaces_windows_forbidden_chars(self) -> None:
        result = self.sanitizer.sanitize_filename("my:video<>|file?.mp4")
        assert ":" not in result
        assert "<" not in result
        assert ">" not in result
        assert "|" not in result
        assert "?" not in result

    def test_replaces_directory_separators(self) -> None:
        result = self.sanitizer.sanitize_filename("path/to\\file.mp4")
        assert "/" not in result
        assert "\\" not in result

    def test_truncates_long_filename(self) -> None:
        long_name = "a" * 300 + ".mp4"
        result = self.sanitizer.sanitize_filename(long_name)
        assert len(result) <= 255

    def test_preserves_extension_after_truncation(self) -> None:
        long_stem = "b" * 300
        result = self.sanitizer.sanitize_filename(f"{long_stem}.mp4")
        assert result.endswith(".mp4")
        assert len(result) <= 255

    @pytest.mark.parametrize(
        "reserved",
        [
            "CON",
            "PRN",
            "AUX",
            "NUL",
            "COM1",
            "COM9",
            "LPT1",
            "LPT9",
            "con.mp4",
            "nul.txt",
            "COM3.mkv",
        ],
    )
    def test_rejects_windows_reserved_names(self, reserved: str) -> None:
        with pytest.raises(SecurityError, match="reserved"):
            self.sanitizer.sanitize_filename(reserved)

    def test_rejects_empty_result(self) -> None:
        with pytest.raises(SecurityError):
            self.sanitizer.sanitize_filename("...")  # all dots stripped → empty

    def test_unicode_filename_allowed(self) -> None:
        result = self.sanitizer.sanitize_filename("Vidéo très bien — 日本語.mp4")
        assert result.endswith(".mp4")
        assert len(result) <= 255

    def test_control_characters_removed(self) -> None:
        result = self.sanitizer.sanitize_filename("file\x00name\x1f.mp4")
        assert "\x00" not in result
        assert "\x1f" not in result
