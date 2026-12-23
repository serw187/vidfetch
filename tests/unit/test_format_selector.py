"""FormatSelector : Mobile / 720p / 1080p / Best / Audio / Custom."""

from __future__ import annotations

import pytest

from vidfetch.core.entities import VideoFormat, VideoQuality
from vidfetch.core.exceptions import DownloaderError
from vidfetch.downloader.format_selector import FormatSelector


def _fmt(fid: str, res: str, v: str = "avc1", a: str = "mp4a", size: int = 1) -> VideoFormat:
    return VideoFormat(
        format_id=fid, ext="mp4", resolution=res, filesize_approx=size, vcodec=v, acodec=a
    )


FORMATS = (
    _fmt("18", "360p"),
    _fmt("22", "720p"),
    _fmt("137", "1080p"),
    _fmt("140", "audio only", v="none", size=5),
    _fmt("141", "audio only", v="none", size=9),
)


@pytest.mark.parametrize(
    ("quality", "expected"),
    [
        (VideoQuality.MOBILE, "18"),
        (VideoQuality.STANDARD, "22"),
        (VideoQuality.HQ, "137"),
        (VideoQuality.BEST, "137"),
        (VideoQuality.AUDIO_ONLY, "141"),
    ],
)
def test_profile_picks_expected_format(quality: VideoQuality, expected: str) -> None:
    assert FormatSelector().select(FORMATS, quality).format_id == expected


def test_custom_requires_and_finds_id() -> None:
    sel = FormatSelector()
    assert sel.select(FORMATS, VideoQuality.CUSTOM, "22").format_id == "22"
    with pytest.raises(DownloaderError):
        sel.select(FORMATS, VideoQuality.CUSTOM)
    with pytest.raises(DownloaderError):
        sel.select(FORMATS, VideoQuality.CUSTOM, "nope")


def test_empty_formats_raises() -> None:
    with pytest.raises(DownloaderError):
        FormatSelector().select((), VideoQuality.BEST)


def test_falls_back_to_lowest_when_nothing_below_cap() -> None:
    only_hd = (_fmt("137", "1080p"),)
    assert FormatSelector().select(only_hd, VideoQuality.MOBILE).format_id == "137"
