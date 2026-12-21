# tests/test_search_fixes.py
"""Unit tests for search view/viewmodel fixes.

Covers:
  1. Search button exists, returnPressed wired, debounce removed.
  2. Active profile delegated to ViewModel (MVVM compliance).
  3. Translation keys present in en.json and fr.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_HERE = Path(__file__).resolve().parent.parent
_EN_JSON = _HERE / "en.json"
_FR_JSON = _HERE / "fr.json"
_SEARCH_VIEW_PY = _HERE / "search_view.py"
_SEARCH_VM_PY = _HERE / "search_viewmodel.py"


# ===================================================================
# Fix 1 — Search button + returnPressed, no debounce spam
# ===================================================================


class TestFix1SearchTrigger:
    """Verify search is triggered by button/Enter, not debounce."""

    def test_search_view_has_no_debounce_timer(self) -> None:
        """_DEBOUNCE_MS and QTimer must not appear in search_view.py."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        assert "_DEBOUNCE_MS" not in src, "Debounce constant still present"
        assert "QTimer" not in src, "QTimer still imported"

    def test_search_view_has_search_button(self) -> None:
        """QPushButton for search must be present."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        assert "QPushButton" in src, "QPushButton not imported"
        assert 'search.btn_search' in src, "search.btn_search key not used"
        assert "_search_btn" in src, "Search button widget not created"

    def test_return_pressed_connected(self) -> None:
        """returnPressed signal must be connected to _trigger_search."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        assert "returnPressed.connect(self._trigger_search)" in src, (
            "returnPressed not connected"
        )

    def test_on_text_changed_only_resets_empty(self) -> None:
        """_on_text_changed must NOT call _trigger_search or start debounce."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        # Extract _on_text_changed method body
        start = src.index("def _on_text_changed")
        # Find next def at same or lower indent level
        next_def = src.index("\n    def ", start + 1)
        method_body = src[start:next_def]
        assert "_trigger_search" not in method_body, (
            "_on_text_changed still triggers search"
        )
        assert "_debounce" not in method_body, (
            "_on_text_changed still references debounce"
        )
        assert "setCurrentIndex(0)" in method_body, (
            "_on_text_changed should reset to empty state"
        )


# ===================================================================
# Fix 2 — Profile logic moved to ViewModel (MVVM)
# ===================================================================


class TestFix2ProfileMVVM:
    """Verify active profile logic lives in ViewModel, not View."""

    def test_view_has_no_active_profile_method(self) -> None:
        """SearchView must not define _active_profile()."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        assert "def _active_profile" not in src, (
            "_active_profile method still in view"
        )

    def test_view_does_not_import_settings_or_profile_manager(self) -> None:
        """View must not import Settings or ProfileManager."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        assert "from vidfetch.config.settings import Settings" not in src
        assert "from vidfetch.services.profile_manager import ProfileManager" not in src

    def test_view_delegates_to_vm_get_active_profile(self) -> None:
        """View must call self._vm.get_active_profile()."""
        src = _SEARCH_VIEW_PY.read_text(encoding="utf-8")
        assert "self._vm.get_active_profile()" in src

    def test_viewmodel_has_profile_manager_param(self) -> None:
        """SearchViewModel.__init__ must accept profile_manager."""
        src = _SEARCH_VM_PY.read_text(encoding="utf-8")
        assert "profile_manager" in src

    def test_viewmodel_has_get_active_profile(self) -> None:
        """SearchViewModel must define get_active_profile."""
        src = _SEARCH_VM_PY.read_text(encoding="utf-8")
        assert "def get_active_profile" in src
        assert "self._pm.get_active()" in src

    def test_viewmodel_no_default_profiles_import(self) -> None:
        """Unused _DEFAULT_PROFILES import must be removed."""
        src = _SEARCH_VM_PY.read_text(encoding="utf-8")
        assert "_DEFAULT_PROFILES" not in src


# ===================================================================
# Fix 1d — Translation keys
# ===================================================================


class TestTranslationKeys:
    """Verify search.btn_search key exists in both locale files."""

    @pytest.fixture()
    def en(self) -> dict[str, str]:
        return json.loads(_EN_JSON.read_text(encoding="utf-8"))

    @pytest.fixture()
    def fr(self) -> dict[str, str]:
        return json.loads(_FR_JSON.read_text(encoding="utf-8"))

    def test_en_has_btn_search(self, en: dict[str, str]) -> None:
        assert "search.btn_search" in en
        assert en["search.btn_search"] == "Search"

    def test_fr_has_btn_search(self, fr: dict[str, str]) -> None:
        assert "search.btn_search" in fr
        assert fr["search.btn_search"] == "Rechercher"

    def test_en_json_valid(self, en: dict[str, str]) -> None:
        """en.json must parse without errors."""
        assert isinstance(en, dict)
        assert len(en) > 0

    def test_fr_json_valid(self, fr: dict[str, str]) -> None:
        """fr.json must parse without errors."""
        assert isinstance(fr, dict)
        assert len(fr) > 0


# ===================================================================
# Bonus — en.json curly quote fix
# ===================================================================


class TestEnJsonNoResults:
    """Verify the pre-existing curly-quote bug is fixed."""

    def test_no_curly_quotes_in_en(self) -> None:
        raw = _EN_JSON.read_text(encoding="utf-8")
        assert "\u201c" not in raw, "Left curly quote still present"
        assert "\u201d" not in raw, "Right curly quote still present"
