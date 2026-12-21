# vidfetch/core/exceptions.py
"""Custom exception hierarchy for VidFetch — zero external dependencies."""

from __future__ import annotations


class VidfetchError(Exception):
    """Base exception for all VidFetch errors.

    All domain exceptions inherit from this class so callers can catch
    the entire hierarchy with a single ``except VidfetchError`` clause.
    """


class ProviderError(VidfetchError):
    """Raised when a provider fails to fetch metadata or search results.

    Examples: network timeout, unsupported URL, rate-limiting.
    """


class DownloaderError(VidfetchError):
    """Raised when the download engine encounters an unrecoverable error.

    Examples: yt-dlp subprocess crash, format unavailable.
    """


class SubtitleError(VidfetchError):
    """Raised when subtitle fetching or embedding fails.

    Examples: language not available, FFmpeg mux error.
    """


class SecurityError(VidfetchError):
    """Raised when a security validation check fails.

    Examples: SSRF-blocked IP, path traversal attempt, invalid URL scheme.
    """


class StorageError(VidfetchError):
    """Raised when reading from or writing to persistent storage fails.

    Examples: SQLite I/O error, TOML parse error, keyring access denied.
    """
