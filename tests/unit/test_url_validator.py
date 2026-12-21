# tests/unit/test_url_validator.py
"""Tests for URLValidator — schemes, private IPs, SSRF prevention."""

from __future__ import annotations

import pytest

from vidfetch.core.exceptions import SecurityError
from vidfetch.security.url_validator import URLValidator

validator = URLValidator()


# ---------------------------------------------------------------------------
# Valid URLs
# ---------------------------------------------------------------------------


class TestValidURLs:
    def test_simple_https(self) -> None:
        result = validator.validate("https://www.youtube.com/watch?v=abc123")
        assert result.startswith("https://")

    def test_simple_http(self) -> None:
        result = validator.validate("http://example.com/video")
        assert result.startswith("http://")

    def test_preserves_query_string(self) -> None:
        url = "https://youtube.com/watch?v=abc&list=PL123"
        result = validator.validate(url)
        assert "v=abc" in result
        assert "list=PL123" in result

    def test_normalises_scheme_to_lowercase(self) -> None:
        result = validator.validate("HTTPS://youtube.com/watch?v=x")
        assert result.startswith("https://")

    def test_normalises_host_to_lowercase(self) -> None:
        result = validator.validate("https://YouTube.COM/watch?v=x")
        assert "youtube.com" in result

    def test_url_with_port(self) -> None:
        result = validator.validate("https://example.com:8080/path")
        assert "8080" in result

    def test_youtu_be_short_url(self) -> None:
        result = validator.validate("https://youtu.be/dQw4w9WgXcQ")
        assert "youtu.be" in result

    def test_strips_whitespace(self) -> None:
        result = validator.validate("  https://youtube.com/watch?v=abc  ")
        assert result.startswith("https://")


# ---------------------------------------------------------------------------
# Forbidden schemes
# ---------------------------------------------------------------------------


class TestForbiddenSchemes:
    @pytest.mark.parametrize(
        "url",
        [
            "ftp://example.com/file.mp4",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "data:text/html,<h1>XSS</h1>",
            "ssh://user@host",
            "rtmp://stream.example.com/live",
        ],
    )
    def test_rejects_forbidden_scheme(self, url: str) -> None:
        with pytest.raises(SecurityError, match="scheme"):
            validator.validate(url)


# ---------------------------------------------------------------------------
# Private / reserved IP addresses (SSRF)
# ---------------------------------------------------------------------------


class TestPrivateIPs:
    @pytest.mark.parametrize(
        "url",
        [
            "http://127.0.0.1/",
            "http://127.1.2.3/path",
            "http://10.0.0.1/admin",
            "http://10.255.255.255/",
            "http://172.16.0.1/",
            "http://172.31.255.255/",
            "http://192.168.1.1/router",
            "http://192.168.0.1/",
            "http://169.254.169.254/latest/meta-data/",  # AWS metadata
            "http://100.64.0.1/",  # shared address space
        ],
    )
    def test_rejects_private_ipv4(self, url: str) -> None:
        with pytest.raises(SecurityError, match="private"):
            validator.validate(url)

    def test_rejects_loopback_ipv6(self) -> None:
        with pytest.raises(SecurityError, match="private"):
            validator.validate("http://[::1]/")

    def test_rejects_ula_ipv6(self) -> None:
        with pytest.raises(SecurityError, match="private"):
            validator.validate("http://[fc00::1]/")

    def test_allows_public_ipv4(self) -> None:
        # 8.8.8.8 is Google DNS — public, not private
        result = validator.validate("http://8.8.8.8/")
        assert "8.8.8.8" in result


# ---------------------------------------------------------------------------
# Malformed inputs
# ---------------------------------------------------------------------------


class TestMalformedURLs:
    def test_empty_string(self) -> None:
        with pytest.raises(SecurityError):
            validator.validate("")

    def test_whitespace_only(self) -> None:
        with pytest.raises(SecurityError):
            validator.validate("   ")

    def test_no_host(self) -> None:
        with pytest.raises(SecurityError, match="host"):
            validator.validate("https:///path")

    def test_scheme_only(self) -> None:
        with pytest.raises(SecurityError):
            validator.validate("https://")
