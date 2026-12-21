# vidfetch/ui/i18n.py
"""Minimal i18n system: loads a JSON translation file and provides tr().

Usage::

    from vidfetch.ui.i18n import load_translations, tr
    load_translations("fr")
    label = tr("search.placeholder")
    msg = tr("queue.jobs_count", count=3)
"""

from __future__ import annotations

import json
import logging
from importlib import resources
from typing import Any

logger = logging.getLogger(__name__)

_translations: dict[str, str] = {}
_fallback: dict[str, str] = {}


def load_translations(language: str) -> None:
    """Load the translation file for *language*.

    Falls back to English if the requested language file is not found.

    Args:
        language: BCP-47 language code (e.g. ``"fr"``, ``"en"``).
    """
    global _translations, _fallback  # noqa: PLW0603

    _fallback = _load_file("en")
    if language != "en":
        _translations = _load_file(language)
        if not _translations:
            logger.warning("No translations found for '%s', falling back to English.", language)
            _translations = _fallback
    else:
        _translations = _fallback


def _load_file(language: str) -> dict[str, str]:
    """Load and return the raw translation dict for *language*.

    Args:
        language: Language code.

    Returns:
        Flat dict of translation keys → strings.
    """
    try:
        pkg = resources.files("vidfetch.ui") / "i18n" / f"{language}.json"
        data = pkg.read_text(encoding="utf-8")
        result: dict[str, str] = json.loads(data)
        return result
    except (FileNotFoundError, ModuleNotFoundError, json.JSONDecodeError) as exc:
        logger.debug("Could not load translation '%s': %s", language, exc)
        return {}


def tr(key: str, **kwargs: Any) -> str:
    """Look up *key* in the loaded translations.

    Args:
        key: Dot-separated translation key (e.g. ``"search.placeholder"``).
        **kwargs: Format arguments interpolated with ``str.format(**kwargs)``.

    Returns:
        Translated string with substitutions applied, or *key* if not found.
    """
    template = _translations.get(key) or _fallback.get(key) or key
    if kwargs:
        try:
            return template.format(**kwargs)
        except KeyError as exc:
            logger.warning("tr('%s') missing format key: %s", key, exc)
            return template
    return template
