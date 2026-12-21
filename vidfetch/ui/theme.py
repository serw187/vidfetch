# vidfetch/ui/theme.py
"""Centralised theming: palette dataclass + QSS generation + live switching.

The palette is a plain dataclass of hex strings; QSS is built from it
programmatically so colours can be changed at runtime without a restart.

Usage::

    from vidfetch.ui.theme import apply_theme
    apply_theme(app, mode="auto")          # detects OS preference
    apply_theme(app, mode="dark")          # force dark
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)


class ThemeMode(str, Enum):
    """Available theme modes."""

    AUTO = "auto"
    LIGHT = "light"
    DARK = "dark"


# ---------------------------------------------------------------------------
# Palette dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Palette:
    """Complete colour palette for one theme mode.

    All values are CSS hex strings (e.g. ``"#1a1a2e"``).
    """

    # Backgrounds
    bg_base: str          # main window background
    bg_surface: str       # cards, panels
    bg_elevated: str      # tooltips, popups
    bg_hover: str         # hover state

    # Borders
    border_subtle: str    # dividers, input outlines
    border_strong: str    # focused inputs

    # Text
    text_primary: str
    text_secondary: str
    text_disabled: str
    text_inverse: str     # on accent backgrounds

    # Accent (primary action)
    accent: str           # buttons, links, progress
    accent_hover: str
    accent_pressed: str
    accent_subtle: str    # badge backgrounds, selection

    # Semantic
    success: str
    warning: str
    error: str
    info: str

    # Specific UI elements
    sidebar_bg: str
    sidebar_hover: str
    sidebar_active: str
    sidebar_text: str
    sidebar_text_active: str

    scrollbar_bg: str
    scrollbar_thumb: str
    scrollbar_thumb_hover: str

    # Status badge colours (background)
    badge_video: str      # single video — green
    badge_playlist: str   # playlist — blue
    badge_channel: str    # channel — violet
    badge_error: str      # invalid — red
    badge_pending: str    # detecting — grey

    # Progress states
    progress_running: str
    progress_done: str
    progress_failed: str
    progress_paused: str


DARK = Palette(
    bg_base="#0f0f13",
    bg_surface="#1a1a24",
    bg_elevated="#242433",
    bg_hover="#2a2a3d",
    border_subtle="#2e2e42",
    border_strong="#6c6cf0",
    text_primary="#e8e8f0",
    text_secondary="#9090aa",
    text_disabled="#50505a",
    text_inverse="#ffffff",
    accent="#6c6cf0",
    accent_hover="#7c7cf8",
    accent_pressed="#5a5adc",
    accent_subtle="#1e1e3a",
    success="#22c55e",
    warning="#f59e0b",
    error="#ef4444",
    info="#38bdf8",
    sidebar_bg="#13131b",
    sidebar_hover="#1e1e2e",
    sidebar_active="#252540",
    sidebar_text="#9090aa",
    sidebar_text_active="#e8e8f0",
    scrollbar_bg="#1a1a24",
    scrollbar_thumb="#3a3a52",
    scrollbar_thumb_hover="#5a5a7a",
    badge_video="#14532d",
    badge_playlist="#1e3a5f",
    badge_channel="#3b1f5e",
    badge_error="#450a0a",
    badge_pending="#1f1f2e",
    progress_running="#6c6cf0",
    progress_done="#22c55e",
    progress_failed="#ef4444",
    progress_paused="#f59e0b",
)

LIGHT = Palette(
    bg_base="#f5f5fa",
    bg_surface="#ffffff",
    bg_elevated="#ffffff",
    bg_hover="#eeeef8",
    border_subtle="#dddde8",
    border_strong="#6c6cf0",
    text_primary="#1a1a2e",
    text_secondary="#5a5a7a",
    text_disabled="#aaaabc",
    text_inverse="#ffffff",
    accent="#6c6cf0",
    accent_hover="#5a5adc",
    accent_pressed="#4848c0",
    accent_subtle="#eeeef8",
    success="#16a34a",
    warning="#d97706",
    error="#dc2626",
    info="#0284c7",
    sidebar_bg="#ebebf5",
    sidebar_hover="#dddde8",
    sidebar_active="#d0d0f0",
    sidebar_text="#5a5a7a",
    sidebar_text_active="#1a1a2e",
    scrollbar_bg="#f0f0f8",
    scrollbar_thumb="#c0c0d8",
    scrollbar_thumb_hover="#9090b8",
    badge_video="#dcfce7",
    badge_playlist="#dbeafe",
    badge_channel="#ede9fe",
    badge_error="#fee2e2",
    badge_pending="#f1f5f9",
    progress_running="#6c6cf0",
    progress_done="#16a34a",
    progress_failed="#dc2626",
    progress_paused="#d97706",
)


# ---------------------------------------------------------------------------
# QSS builder
# ---------------------------------------------------------------------------


def _build_qss(p: Palette) -> str:
    """Generate application-wide QSS from *p*.

    Args:
        p: Palette to render.

    Returns:
        QSS string ready to pass to ``QApplication.setStyleSheet``.
    """
    return f"""
/* ── Global ───────────────────────────────────────────── */
QWidget {{
    background-color: {p.bg_base};
    color: {p.text_primary};
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    font-size: 13px;
    selection-background-color: {p.accent_subtle};
    selection-color: {p.text_primary};
}}

/* ── Main Window ─────────────────────────────────────── */
QMainWindow {{
    background-color: {p.bg_base};
}}

QStatusBar {{
    background-color: {p.bg_surface};
    border-top: 1px solid {p.border_subtle};
    color: {p.text_secondary};
    font-size: 12px;
    padding: 2px 8px;
}}

QStatusBar::item {{
    border: none;
}}

/* ── Sidebar (custom object name) ────────────────────── */
QWidget#sidebar {{
    background-color: {p.sidebar_bg};
    border-right: 1px solid {p.border_subtle};
}}

QPushButton#nav_btn {{
    background-color: transparent;
    color: {p.sidebar_text};
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}}

QPushButton#nav_btn:hover {{
    background-color: {p.sidebar_hover};
    color: {p.sidebar_text_active};
}}

QPushButton#nav_btn[active="true"] {{
    background-color: {p.sidebar_active};
    color: {p.sidebar_text_active};
    font-weight: 600;
}}

/* ── Cards / Surfaces ────────────────────────────────── */
QFrame#card {{
    background-color: {p.bg_surface};
    border: 1px solid {p.border_subtle};
    border-radius: 10px;
}}

QFrame#card:hover {{
    border-color: {p.accent};
}}

/* ── Buttons ─────────────────────────────────────────── */
QPushButton {{
    background-color: {p.accent};
    color: {p.text_inverse};
    border: none;
    border-radius: 6px;
    padding: 7px 16px;
    font-weight: 600;
    font-size: 13px;
}}

QPushButton:hover {{
    background-color: {p.accent_hover};
}}

QPushButton:pressed {{
    background-color: {p.accent_pressed};
}}

QPushButton:disabled {{
    background-color: {p.bg_elevated};
    color: {p.text_disabled};
}}

QPushButton#secondary {{
    background-color: {p.bg_elevated};
    color: {p.text_primary};
    border: 1px solid {p.border_subtle};
}}

QPushButton#secondary:hover {{
    background-color: {p.bg_hover};
    border-color: {p.accent};
}}

QPushButton#ghost {{
    background-color: transparent;
    color: {p.accent};
    border: none;
    padding: 4px 8px;
    font-weight: 500;
}}

QPushButton#ghost:hover {{
    background-color: {p.accent_subtle};
    border-radius: 4px;
}}

QPushButton#danger {{
    background-color: {p.error};
    color: {p.text_inverse};
}}

QPushButton#danger:hover {{
    background-color: #b91c1c;
}}

/* ── Inputs ──────────────────────────────────────────── */
QLineEdit, QPlainTextEdit, QTextEdit {{
    background-color: {p.bg_surface};
    color: {p.text_primary};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    padding: 7px 10px;
    selection-background-color: {p.accent_subtle};
}}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
    border-color: {p.border_strong};
    background-color: {p.bg_surface};
    outline: none;
}}

QLineEdit:disabled, QPlainTextEdit:disabled {{
    background-color: {p.bg_elevated};
    color: {p.text_disabled};
}}

/* ── ComboBox ────────────────────────────────────────── */
QComboBox {{
    background-color: {p.bg_surface};
    color: {p.text_primary};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    padding: 6px 10px;
    min-width: 120px;
}}

QComboBox:focus {{
    border-color: {p.border_strong};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox::down-arrow {{
    width: 10px;
    height: 10px;
}}

QComboBox QAbstractItemView {{
    background-color: {p.bg_elevated};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    selection-background-color: {p.accent_subtle};
    selection-color: {p.text_primary};
    padding: 4px;
}}

/* ── CheckBox & RadioButton ──────────────────────────── */
QCheckBox, QRadioButton {{
    color: {p.text_primary};
    spacing: 8px;
}}

QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border: 1.5px solid {p.border_subtle};
    border-radius: 4px;
    background-color: {p.bg_surface};
}}

QCheckBox::indicator:checked {{
    background-color: {p.accent};
    border-color: {p.accent};
}}

QRadioButton::indicator {{
    border-radius: 8px;
}}

QRadioButton::indicator:checked {{
    background-color: {p.accent};
    border-color: {p.accent};
}}

/* ── Scroll Bars ─────────────────────────────────────── */
QScrollBar:vertical {{
    background-color: {p.scrollbar_bg};
    width: 8px;
    border-radius: 4px;
    margin: 0;
}}

QScrollBar::handle:vertical {{
    background-color: {p.scrollbar_thumb};
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {p.scrollbar_thumb_hover};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar:horizontal {{
    background-color: {p.scrollbar_bg};
    height: 8px;
    border-radius: 4px;
    margin: 0;
}}

QScrollBar::handle:horizontal {{
    background-color: {p.scrollbar_thumb};
    border-radius: 4px;
    min-width: 24px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {p.scrollbar_thumb_hover};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* ── Progress Bar ────────────────────────────────────── */
QProgressBar {{
    background-color: {p.bg_elevated};
    border: none;
    border-radius: 4px;
    height: 6px;
    text-align: center;
    color: transparent;
}}

QProgressBar::chunk {{
    background-color: {p.progress_running};
    border-radius: 4px;
}}

/* ── Tab Widget ──────────────────────────────────────── */
QTabWidget::pane {{
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
    background-color: {p.bg_surface};
    top: -1px;
}}

QTabBar::tab {{
    background-color: transparent;
    color: {p.text_secondary};
    padding: 8px 18px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}}

QTabBar::tab:selected {{
    color: {p.text_primary};
    border-bottom-color: {p.accent};
}}

QTabBar::tab:hover:!selected {{
    color: {p.text_primary};
    background-color: {p.bg_hover};
    border-radius: 6px 6px 0 0;
}}

/* ── Table / List ────────────────────────────────────── */
QTableWidget, QListWidget, QTreeWidget {{
    background-color: {p.bg_surface};
    alternate-background-color: {p.bg_base};
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
    gridline-color: {p.border_subtle};
    outline: none;
}}

QTableWidget::item, QListWidget::item, QTreeWidget::item {{
    padding: 6px 8px;
    border: none;
}}

QTableWidget::item:selected, QListWidget::item:selected,
QTreeWidget::item:selected {{
    background-color: {p.accent_subtle};
    color: {p.text_primary};
}}

QHeaderView::section {{
    background-color: {p.bg_elevated};
    color: {p.text_secondary};
    border: none;
    border-right: 1px solid {p.border_subtle};
    border-bottom: 1px solid {p.border_subtle};
    padding: 6px 10px;
    font-weight: 600;
    font-size: 12px;
}}

/* ── Splitter ────────────────────────────────────────── */
QSplitter::handle {{
    background-color: {p.border_subtle};
    width: 1px;
    height: 1px;
}}

/* ── Tooltips ────────────────────────────────────────── */
QToolTip {{
    background-color: {p.bg_elevated};
    color: {p.text_primary};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
}}

/* ── Group Box ───────────────────────────────────────── */
QGroupBox {{
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
    margin-top: 8px;
    padding-top: 8px;
    font-weight: 600;
    color: {p.text_secondary};
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 4px;
    color: {p.text_secondary};
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

/* ── Slider ──────────────────────────────────────────── */
QSlider::groove:horizontal {{
    background-color: {p.border_subtle};
    height: 4px;
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    background-color: {p.accent};
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -5px 0;
}}

QSlider::sub-page:horizontal {{
    background-color: {p.accent};
    border-radius: 2px;
}}

/* ── Spin Box ────────────────────────────────────────── */
QSpinBox, QDoubleSpinBox {{
    background-color: {p.bg_surface};
    color: {p.text_primary};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    padding: 5px 8px;
}}

QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {p.border_strong};
}}

/* ── Menu ────────────────────────────────────────────── */
QMenu {{
    background-color: {p.bg_elevated};
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 20px 6px 12px;
    border-radius: 4px;
    color: {p.text_primary};
}}

QMenu::item:selected {{
    background-color: {p.accent_subtle};
}}

QMenu::separator {{
    height: 1px;
    background-color: {p.border_subtle};
    margin: 4px 0;
}}
"""


# ---------------------------------------------------------------------------
# QPalette sync (for native controls that ignore QSS)
# ---------------------------------------------------------------------------


def _apply_qpalette(app: QApplication, p: Palette) -> None:
    """Sync the Qt QPalette with the custom palette so native controls match.

    Args:
        app: Running QApplication.
        p: Palette to apply.
    """
    palette = QPalette()

    def c(hex_color: str) -> QColor:
        return QColor(hex_color)

    palette.setColor(QPalette.ColorRole.Window, c(p.bg_base))
    palette.setColor(QPalette.ColorRole.WindowText, c(p.text_primary))
    palette.setColor(QPalette.ColorRole.Base, c(p.bg_surface))
    palette.setColor(QPalette.ColorRole.AlternateBase, c(p.bg_elevated))
    palette.setColor(QPalette.ColorRole.Text, c(p.text_primary))
    palette.setColor(QPalette.ColorRole.PlaceholderText, c(p.text_disabled))
    palette.setColor(QPalette.ColorRole.Button, c(p.accent))
    palette.setColor(QPalette.ColorRole.ButtonText, c(p.text_inverse))
    palette.setColor(QPalette.ColorRole.Highlight, c(p.accent))
    palette.setColor(QPalette.ColorRole.HighlightedText, c(p.text_inverse))
    palette.setColor(QPalette.ColorRole.Link, c(p.accent))
    palette.setColor(QPalette.ColorRole.ToolTipBase, c(p.bg_elevated))
    palette.setColor(QPalette.ColorRole.ToolTipText, c(p.text_primary))

    # Disabled group
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, c(p.text_disabled))
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, c(p.text_disabled)
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, c(p.text_disabled)
    )

    app.setPalette(palette)


# ---------------------------------------------------------------------------
# OS dark-mode detection
# ---------------------------------------------------------------------------


def _os_prefers_dark() -> bool:
    """Return True if the OS reports a dark colour scheme preference.

    Returns:
        ``True`` when the OS is in dark mode.
    """
    settings = QSettings("HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion"
                         "\\Themes\\Personalize", QSettings.Format.NativeFormat)
    use_light = settings.value("AppsUseLightTheme", 1)
    if use_light is not None:
        return str(use_light) == "0"

    # Fallback: check Qt style hints
    app = QApplication.instance()
    if app is not None:
        style_hints = app.styleHints()
        scheme = style_hints.colorScheme()
        from PySide6.QtCore import Qt
        return scheme == Qt.ColorScheme.Dark  # type: ignore[attr-defined]
    return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


_CURRENT_PALETTE: Palette = DARK


def current_palette() -> Palette:
    """Return the currently active palette.

    Returns:
        Active :class:`Palette` instance.
    """
    return _CURRENT_PALETTE


def apply_theme(app: QApplication, mode: str = "auto") -> None:
    """Apply the requested theme to *app*.

    Can be called multiple times to switch themes at runtime.

    Args:
        app: Running QApplication instance.
        mode: One of ``"auto"``, ``"light"``, or ``"dark"``.
            ``"auto"`` detects the OS preference.
    """
    global _CURRENT_PALETTE  # noqa: PLW0603

    resolved = ThemeMode(mode)
    if resolved == ThemeMode.AUTO:
        resolved = ThemeMode.DARK if _os_prefers_dark() else ThemeMode.LIGHT

    palette = DARK if resolved == ThemeMode.DARK else LIGHT
    _CURRENT_PALETTE = palette

    qss = _build_qss(palette)
    app.setStyleSheet(qss)
    _apply_qpalette(app, palette)

    logger.debug("Theme applied: %s", resolved.value)
