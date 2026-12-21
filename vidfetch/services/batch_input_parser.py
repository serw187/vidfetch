# vidfetch/services/batch_input_parser.py
"""Parse and classify multi-URL input (text block or .txt file).

Each line is classified as one of: SINGLE_VIDEO, PLAYLIST, CHANNEL,
SEARCH_QUERY, or UNKNOWN.  Duplicate URLs are removed; all URLs are
validated via URLValidator before being returned.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from vidfetch.core.exceptions import SecurityError
from vidfetch.security.url_validator import URLValidator

if TYPE_CHECKING:
    from pathlib import Path

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Classification patterns
# --------------------------------------------------------------------------
_PLAYLIST_RE = re.compile(r"[?&]list=", re.IGNORECASE)
_CHANNEL_RE = re.compile(
    r"youtube\.com/(@[\w\-]+|channel/[\w\-]+|user/[\w\-]+|c/[\w\-]+)",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


class InputType(str, Enum):
    """Classification for a single parsed input entry."""

    SINGLE_VIDEO = "SINGLE_VIDEO"
    PLAYLIST = "PLAYLIST"
    CHANNEL = "CHANNEL"
    SEARCH_QUERY = "SEARCH_QUERY"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ParsedInput:
    """One validated and classified input entry.

    Attributes:
        raw: The original line as supplied by the user.
        normalized_url: Validated and normalised URL, or ``None`` for search queries.
        input_type: Semantic classification.
        provider_id: Provider identifier if detected, else ``None``.
    """

    raw: str
    normalized_url: str | None
    input_type: InputType
    provider_id: str | None


class BatchInputParser:
    """Parses, deduplicates and classifies multi-URL input.

    Args:
        validator: :class:`~vidfetch.security.url_validator.URLValidator` instance.
    """

    def __init__(self, validator: URLValidator | None = None) -> None:
        self._validator = validator or URLValidator()

    def parse_text(self, text: str) -> list[ParsedInput]:
        """Parse a newline-separated block of URLs or search queries.

        Args:
            text: Multi-line string; one entry per line.  Blank lines and
                lines starting with ``#`` are ignored.

        Returns:
            Deduplicated list of :class:`ParsedInput` objects.
        """
        lines = [ln.strip() for ln in text.splitlines()]
        return self._process_lines(lines)

    def parse_file(self, path: Path) -> list[ParsedInput]:
        """Parse a ``.txt`` file of URLs or search queries.

        Args:
            path: Path to a plain-text file; one entry per line.

        Returns:
            Deduplicated list of :class:`ParsedInput` objects.

        Raises:
            OSError: If the file cannot be read.
        """
        lines = path.read_text(encoding="utf-8").splitlines()
        return self._process_lines(lines)

    def _process_lines(self, lines: list[str]) -> list[ParsedInput]:
        """Core dedup + classify pipeline.

        Args:
            lines: Raw lines from text or file input.

        Returns:
            Deduplicated, classified list.
        """
        seen: set[str] = set()
        results: list[ParsedInput] = []

        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            # Deduplication key (case-insensitive for URLs)
            dedup_key = line.lower()
            if dedup_key in seen:
                logger.debug("Duplicate skipped: %s", line)
                continue
            seen.add(dedup_key)

            parsed = self._classify(line)
            results.append(parsed)

        return results

    def _classify(self, raw: str) -> ParsedInput:
        """Classify and validate one entry.

        Args:
            raw: A single stripped, non-empty line.

        Returns:
            :class:`ParsedInput` with classification and normalised URL.
        """
        if not _URL_RE.match(raw):
            # Looks like a free-text search query
            return ParsedInput(
                raw=raw,
                normalized_url=None,
                input_type=InputType.SEARCH_QUERY,
                provider_id=None,
            )

        # Try to validate the URL
        try:
            norm_url = self._validator.validate(raw)
        except SecurityError as exc:
            logger.warning("URL validation failed for '%s': %s", raw, exc)
            return ParsedInput(
                raw=raw,
                normalized_url=None,
                input_type=InputType.UNKNOWN,
                provider_id=None,
            )

        input_type, provider_id = self._detect_type(norm_url)
        return ParsedInput(
            raw=raw,
            normalized_url=norm_url,
            input_type=input_type,
            provider_id=provider_id,
        )

    def _detect_type(self, url: str) -> tuple[InputType, str | None]:
        """Detect the semantic type and provider of a validated URL.

        Args:
            url: Normalised URL string.

        Returns:
            ``(InputType, provider_id_or_None)`` tuple.
        """
        from vidfetch.providers.youtube import _YT_DOMAINS  # local to avoid circular

        is_youtube = bool(_YT_DOMAINS.search(url))

        if _CHANNEL_RE.search(url):
            return InputType.CHANNEL, "youtube" if is_youtube else None
        if _PLAYLIST_RE.search(url):
            return InputType.PLAYLIST, "youtube" if is_youtube else None
        if is_youtube:
            return InputType.SINGLE_VIDEO, "youtube"

        return InputType.SINGLE_VIDEO, None
