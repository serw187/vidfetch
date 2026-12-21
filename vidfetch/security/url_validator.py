# vidfetch/security/url_validator.py
"""URL validation with SSRF prevention.

Rejects private/loopback IP ranges and non-HTTP(S) schemes before any
network request is made.
"""

from __future__ import annotations

import ipaddress
import logging
import re
from urllib.parse import urlparse, urlunparse

from vidfetch.core.exceptions import SecurityError

logger = logging.getLogger(__name__)

# Private and reserved IPv4/IPv6 ranges that must never be reached.
_BLOCKED_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("169.254.0.0/16"),  # link-local
    ipaddress.IPv4Network("100.64.0.0/10"),  # shared address space
    ipaddress.IPv4Network("0.0.0.0/8"),
    ipaddress.IPv4Network("240.0.0.0/4"),
    ipaddress.IPv6Network("::1/128"),
    ipaddress.IPv6Network("fc00::/7"),  # ULA
    ipaddress.IPv6Network("fe80::/10"),  # link-local
    ipaddress.IPv6Network("::ffff:0:0/96"),  # IPv4-mapped
)

_ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})
# Basic check that the host looks like a valid domain or IP literal.
_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9._\-\[\]:]+$")


class URLValidator:
    """Validates and normalises URLs before any network call.

    Usage::

        validator = URLValidator()
        clean_url = validator.validate("https://youtube.com/watch?v=abc")
    """

    def validate(self, raw_url: str) -> str:
        """Validate *raw_url* and return a sanitised copy.

        Args:
            raw_url: The URL string supplied by the user.

        Returns:
            Normalised URL string safe to pass to the network layer.

        Raises:
            SecurityError: If the URL fails any security check.
        """
        raw_url = raw_url.strip()
        if not raw_url:
            raise SecurityError("URL must not be empty.")

        try:
            parsed = urlparse(raw_url)
        except ValueError as exc:
            raise SecurityError(f"Malformed URL: {exc}") from exc

        # 1. Scheme check
        scheme = parsed.scheme.lower()
        if scheme not in _ALLOWED_SCHEMES:
            raise SecurityError(
                f"URL scheme '{scheme}' is not allowed; only http and https are accepted."
            )

        # 2. Host presence
        host = parsed.hostname
        if not host:
            raise SecurityError("URL must contain a host.")

        # 3. Host character validation
        if not _DOMAIN_RE.match(host):
            raise SecurityError(f"URL host '{host}' contains invalid characters.")

        # 4. SSRF: reject IP literals in private/reserved ranges
        self._check_ssrf(host, raw_url)

        # Rebuild normalised URL (lowercase scheme + host)
        normalised = urlunparse(
            (
                scheme,
                parsed.netloc.lower() if parsed.port is None else f"{host.lower()}:{parsed.port}",
                parsed.path,
                parsed.params,
                parsed.query,
                parsed.fragment,
            )
        )
        logger.debug("URL validated: %s -> %s", raw_url, normalised)
        return normalised

    def _check_ssrf(self, host: str, raw_url: str) -> None:
        """Raise SecurityError if *host* resolves to a private/reserved IP.

        Args:
            host: Hostname or IP literal string.
            raw_url: Original URL (for error messages only).

        Raises:
            SecurityError: If *host* is or maps to a blocked address.
        """
        try:
            addr = ipaddress.ip_address(host)
        except ValueError:
            # Not an IP literal — we cannot resolve DNS here (that would be
            # a blocking call), so we skip DNS-based SSRF checks.
            # The network layer should add a DNS rebinding guard for
            # production use.
            return

        for network in _BLOCKED_NETWORKS:
            if addr in network:
                raise SecurityError(
                    f"Requests to private/reserved addresses are not allowed "
                    f"(blocked: {host} in {network})."
                )
