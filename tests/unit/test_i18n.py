"""i18n FR + EN."""

from __future__ import annotations

import json
from importlib import resources

from vidfetch.ui.i18n import load_translations, tr


def _keys(lang: str) -> dict[str, str]:
    text = (resources.files("vidfetch.ui") / "i18n" / f"{lang}.json").read_text(encoding="utf-8")
    data: dict[str, str] = json.loads(text)
    return data


def test_fr_and_en_have_same_keys() -> None:
    assert set(_keys("fr")) == set(_keys("en"))


def test_tr_switches_language() -> None:
    en, fr = _keys("en"), _keys("fr")
    key = next(k for k in en if "{" not in en[k] and en[k] != fr[k])
    load_translations("fr")
    assert tr(key) == fr[key]
    load_translations("en")
    assert tr(key) == en[key]


def test_unknown_key_returns_key_and_unknown_language_falls_back() -> None:
    load_translations("xx")
    assert tr("does.not.exist") == "does.not.exist"
    en = _keys("en")
    key = next(iter(en))
    if "{" not in en[key]:
        assert tr(key) == en[key]


def test_format_arguments() -> None:
    load_translations("en")
    out = tr("url.duplicates", count=3, action="skip")
    assert "3" in out
    assert "skip" in out
