# tests/unit/test_batch_input_parser.py
"""Tests for BatchInputParser — multi-URL, .txt, dedup, type detection."""
from __future__ import annotations

from pathlib import Path

import pytest

from vidfetch.services.batch_input_parser import BatchInputParser, InputType, ParsedInput


@pytest.fixture
def parser() -> BatchInputParser:
    return BatchInputParser()


# ---------------------------------------------------------------------------
# parse_text — basic classification
# ---------------------------------------------------------------------------

class TestParseText:
    def test_single_youtube_video(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert len(results) == 1
        assert results[0].input_type == InputType.SINGLE_VIDEO
        assert results[0].provider_id == "youtube"

    def test_playlist_detection(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("https://www.youtube.com/playlist?list=PLxxx")
        assert results[0].input_type == InputType.PLAYLIST

    def test_channel_handle_detection(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("https://www.youtube.com/@RickAstleyYT")
        assert results[0].input_type == InputType.CHANNEL

    def test_channel_path_detection(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("https://www.youtube.com/channel/UCxxx")
        assert results[0].input_type == InputType.CHANNEL

    def test_search_query_no_url(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("rick astley never gonna give you up")
        assert results[0].input_type == InputType.SEARCH_QUERY
        assert results[0].normalized_url is None

    def test_blank_lines_ignored(self, parser: BatchInputParser) -> None:
        text = "\n\nhttps://youtube.com/watch?v=abc\n\n"
        results = parser.parse_text(text)
        assert len(results) == 1

    def test_comment_lines_ignored(self, parser: BatchInputParser) -> None:
        text = "# this is a comment\nhttps://youtube.com/watch?v=abc"
        results = parser.parse_text(text)
        assert len(results) == 1

    def test_multiple_urls(self, parser: BatchInputParser) -> None:
        text = (
            "https://youtube.com/watch?v=abc\n"
            "https://youtube.com/watch?v=def\n"
            "https://youtube.com/watch?v=ghi"
        )
        results = parser.parse_text(text)
        assert len(results) == 3

    def test_mixed_urls_and_queries(self, parser: BatchInputParser) -> None:
        text = "https://youtube.com/watch?v=abc\nbest python tutorial 2024"
        results = parser.parse_text(text)
        types = {r.input_type for r in results}
        assert InputType.SINGLE_VIDEO in types
        assert InputType.SEARCH_QUERY in types

    def test_invalid_url_classified_unknown(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("http://192.168.1.1/admin")
        assert results[0].input_type == InputType.UNKNOWN
        assert results[0].normalized_url is None


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class TestDeduplication:
    def test_exact_duplicates_removed(self, parser: BatchInputParser) -> None:
        text = (
            "https://youtube.com/watch?v=abc\n"
            "https://youtube.com/watch?v=abc\n"
            "https://youtube.com/watch?v=abc"
        )
        results = parser.parse_text(text)
        assert len(results) == 1

    def test_case_insensitive_dedup(self, parser: BatchInputParser) -> None:
        text = (
            "https://YouTube.com/watch?v=abc\n"
            "https://youtube.com/watch?v=abc"
        )
        results = parser.parse_text(text)
        assert len(results) == 1

    def test_different_urls_not_deduped(self, parser: BatchInputParser) -> None:
        text = (
            "https://youtube.com/watch?v=abc\n"
            "https://youtube.com/watch?v=def"
        )
        results = parser.parse_text(text)
        assert len(results) == 2


# ---------------------------------------------------------------------------
# parse_file
# ---------------------------------------------------------------------------

class TestParseFile:
    def test_reads_txt_file(self, parser: BatchInputParser, tmp_path: Path) -> None:
        f = tmp_path / "urls.txt"
        f.write_text(
            "https://youtube.com/watch?v=abc\nhttps://youtube.com/watch?v=def\n",
            encoding="utf-8",
        )
        results = parser.parse_file(f)
        assert len(results) == 2

    def test_file_deduplication(self, parser: BatchInputParser, tmp_path: Path) -> None:
        f = tmp_path / "urls.txt"
        f.write_text(
            "https://youtube.com/watch?v=abc\nhttps://youtube.com/watch?v=abc\n",
            encoding="utf-8",
        )
        results = parser.parse_file(f)
        assert len(results) == 1

    def test_file_with_comments(self, parser: BatchInputParser, tmp_path: Path) -> None:
        f = tmp_path / "urls.txt"
        f.write_text(
            "# download list\nhttps://youtube.com/watch?v=abc\n",
            encoding="utf-8",
        )
        results = parser.parse_file(f)
        assert len(results) == 1
        assert results[0].input_type == InputType.SINGLE_VIDEO


# ---------------------------------------------------------------------------
# ParsedInput attributes
# ---------------------------------------------------------------------------

class TestParsedInputAttributes:
    def test_raw_is_preserved(self, parser: BatchInputParser) -> None:
        url = "https://youtube.com/watch?v=abc"
        results = parser.parse_text(url)
        assert results[0].raw == url

    def test_normalized_url_set_for_valid_url(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("https://youtube.com/watch?v=abc")
        assert results[0].normalized_url is not None

    def test_provider_id_set_for_youtube(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("https://youtube.com/watch?v=abc")
        assert results[0].provider_id == "youtube"

    def test_provider_id_none_for_search(self, parser: BatchInputParser) -> None:
        results = parser.parse_text("some search query")
        assert results[0].provider_id is None
