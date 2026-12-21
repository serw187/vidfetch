# vidfetch/storage/cookie_manager.py
"""Encrypted cookie storage using Fernet (AES-128) and the OS keyring.

Cookies are NEVER written to logs at any level.
The decrypted cookie file lives only in a tempdir and must be deleted
by the caller as soon as yt-dlp has finished using it.
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional

import keyring
from cryptography.fernet import Fernet, InvalidToken

from vidfetch.core.exceptions import StorageError

logger = logging.getLogger(__name__)

_KEYRING_SERVICE = "vidfetch"
_KEYRING_KEY_NAME = "cookie_encryption_key"


class CookieManager:
    """Stores browser cookies encrypted at rest, decrypts to temp files on demand.

    The encryption key is stored in the OS keyring (libsecret on Linux,
    Windows Credential Manager on Windows, Keychain on macOS).

    Usage::

        mgr = CookieManager()
        mgr.import_netscape(Path("cookies.txt"))
        cookie_path = mgr.get_cookie_file()
        try:
            # pass cookie_path to YtDlpWrapper.download()
            ...
        finally:
            cookie_path.unlink(missing_ok=True)
            cookie_path.parent.rmdir()
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        """Initialise the manager.

        Args:
            storage_path: Path to the encrypted cookie blob on disk.
                Defaults to a platform-appropriate config directory.
        """
        self._storage_path = storage_path or self._default_storage_path()
        self._fernet: Optional[Fernet] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def import_netscape(self, path: Path) -> None:
        """Encrypt and store a Netscape-format cookie file.

        Args:
            path: Path to the plain-text Netscape cookie file.

        Raises:
            StorageError: On I/O or encryption failure.
        """
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise StorageError(f"Cannot read cookie file: {exc}") from exc
        self._store_encrypted(raw)
        logger.info("Netscape cookies imported from %s", path)
        # NOT logging raw cookie content

    def import_json(self, path: Path) -> None:
        """Encrypt and store a JSON-format cookie file.

        Args:
            path: Path to the JSON cookie file (e.g. from a browser extension).

        Raises:
            StorageError: On I/O or encryption failure.
        """
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise StorageError(f"Cannot read cookie file: {exc}") from exc
        self._store_encrypted(raw)
        logger.info("JSON cookies imported from %s", path)

    def get_cookie_file(self) -> Path:
        """Decrypt cookies to a secure temporary file.

        The caller **must** delete the returned file after use.

        Returns:
            Path to a temporary file containing decrypted Netscape cookies.

        Raises:
            StorageError: If no cookies are stored or decryption fails.
        """
        raw = self._load_encrypted()
        tmp_dir = Path(tempfile.mkdtemp())
        cookie_file = tmp_dir / "cookies.txt"
        try:
            cookie_file.write_bytes(raw)
            cookie_file.chmod(0o600)
        except OSError as exc:
            raise StorageError(f"Failed to write temp cookie file: {exc}") from exc
        return cookie_file

    def has_cookies(self) -> bool:
        """Return ``True`` if encrypted cookies are stored on disk."""
        return self._storage_path.exists()

    def clear(self) -> None:
        """Delete stored cookies from disk (does not touch the keyring key)."""
        if self._storage_path.exists():
            self._storage_path.unlink()
        logger.info("Stored cookies cleared.")

    # ------------------------------------------------------------------
    # Key management
    # ------------------------------------------------------------------

    def _get_or_create_key(self) -> bytes:
        """Load the Fernet key from the OS keyring, creating it on first use.

        Returns:
            Raw URL-safe base64-encoded Fernet key bytes.

        Raises:
            StorageError: If keyring access fails.
        """
        try:
            stored = keyring.get_password(_KEYRING_SERVICE, _KEYRING_KEY_NAME)
        except Exception as exc:
            raise StorageError(f"Keyring read failed: {exc}") from exc

        if stored:
            return stored.encode()

        key = Fernet.generate_key()
        try:
            keyring.set_password(_KEYRING_SERVICE, _KEYRING_KEY_NAME, key.decode())
        except Exception as exc:
            raise StorageError(f"Keyring write failed: {exc}") from exc
        logger.info("Generated new cookie encryption key and stored in keyring.")
        return key

    def _get_fernet(self) -> Fernet:
        if self._fernet is None:
            key = self._get_or_create_key()
            self._fernet = Fernet(key)
        return self._fernet

    # ------------------------------------------------------------------
    # Encryption helpers
    # ------------------------------------------------------------------

    def _store_encrypted(self, raw: bytes) -> None:
        """Encrypt *raw* and write to disk.

        Args:
            raw: Plaintext cookie bytes.

        Raises:
            StorageError: On encryption or I/O failure.
        """
        try:
            token = self._get_fernet().encrypt(raw)
        except Exception as exc:
            raise StorageError(f"Encryption failed: {exc}") from exc
        try:
            self._storage_path.parent.mkdir(parents=True, exist_ok=True)
            self._storage_path.write_bytes(token)
            self._storage_path.chmod(0o600)
        except OSError as exc:
            raise StorageError(f"Failed to write encrypted cookies: {exc}") from exc

    def _load_encrypted(self) -> bytes:
        """Read and decrypt the cookie blob.

        Returns:
            Plaintext cookie bytes.

        Raises:
            StorageError: If no cookies are stored or decryption fails.
        """
        if not self._storage_path.exists():
            raise StorageError("No cookies stored. Import a cookie file first.")
        try:
            token = self._storage_path.read_bytes()
            return self._get_fernet().decrypt(token)
        except InvalidToken as exc:
            raise StorageError(
                "Cookie decryption failed — the key or file may be corrupt."
            ) from exc
        except OSError as exc:
            raise StorageError(f"Failed to read encrypted cookies: {exc}") from exc

    # ------------------------------------------------------------------
    # Platform helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _default_storage_path() -> Path:
        """Return the platform-appropriate path for the encrypted cookie blob."""
        import os
        import sys

        if sys.platform == "win32":
            base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        else:
            base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        return base / "vidfetch" / "cookies.bin"
