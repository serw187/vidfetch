# vidfetch/ui/views/settings_view.py
"""Settings view with tabs: General, Downloads, Subtitles, Tools, Cookies."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from vidfetch.core.entities import DownloadProfile, SubtitleFormat, VideoQuality
from vidfetch.ui.i18n import tr

if TYPE_CHECKING:
    from vidfetch.ui.viewmodels.settings_viewmodel import SettingsViewModel

logger = logging.getLogger(__name__)


class SettingsView(QWidget):
    """Settings view with tabbed interface."""

    def __init__(self, view_model: SettingsViewModel) -> None:
        super().__init__()
        self._vm = view_model
        self._build_ui()
        self._connect_signals()
        self._load_current_settings()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), tr("settings.tab_general"))
        tabs.addTab(self._build_downloads_tab(), tr("settings.tab_download"))
        tabs.addTab(self._build_subtitles_tab(), tr("settings.tab_subtitles"))
        tabs.addTab(self._build_tools_tab(), tr("settings.tab_tools"))
        tabs.addTab(self._build_cookies_tab(), tr("settings.tab_cookies"))
        layout.addWidget(tabs)

        bottom = QHBoxLayout()
        bottom.addStretch()
        self._save_btn = QPushButton(tr("settings.btn_save"))
        self._save_btn.clicked.connect(self._on_save)
        bottom.addWidget(self._save_btn)
        layout.addLayout(bottom)

        self._status_label = QLabel("")
        layout.addWidget(self._status_label)

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(16)

        theme_group = QGroupBox(tr("settings.theme"))
        tg = QHBoxLayout(theme_group)
        self._theme_combo = QComboBox()
        # Settings.theme = "dark" | "light" — pas "auto"
        for label, val in [("Dark", "dark"), ("Light", "light")]:
            self._theme_combo.addItem(label, val)
        self._theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        tg.addWidget(self._theme_combo)
        tg.addStretch()
        layout.addWidget(theme_group)

        lang_group = QGroupBox(tr("settings.language"))
        lg = QHBoxLayout(lang_group)
        self._lang_combo = QComboBox()
        self._lang_combo.addItem("English", "en")
        self._lang_combo.addItem("Français", "fr")
        lg.addWidget(self._lang_combo)
        lg.addStretch()
        layout.addWidget(lang_group)

        self._notif_cb = QCheckBox(tr("settings.notifications"))
        layout.addWidget(self._notif_cb)
        layout.addStretch()
        return w

    def _build_downloads_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(16)

        output_group = QGroupBox(tr("settings.output_dir"))
        og = QHBoxLayout(output_group)
        self._output_dir_edit = QLineEdit()
        og.addWidget(self._output_dir_edit)
        browse = QPushButton(tr("url.btn_browse"))
        browse.setObjectName("secondary")
        browse.clicked.connect(self._on_browse_output)
        og.addWidget(browse)
        layout.addWidget(output_group)

        concurrent_group = QGroupBox(tr("settings.max_concurrent"))
        cg = QHBoxLayout(concurrent_group)
        self._concurrent_spin = QSpinBox()
        self._concurrent_spin.setRange(1, 10)
        self._concurrent_spin.setValue(3)
        cg.addWidget(self._concurrent_spin)
        cg.addStretch()
        layout.addWidget(concurrent_group)

        profiles_group = QGroupBox(tr("settings.profiles"))
        pg = QVBoxLayout(profiles_group)
        self._profiles_list = QListWidget()
        self._profiles_list.setMaximumHeight(180)
        pg.addWidget(self._profiles_list)

        profile_actions = QHBoxLayout()
        for label, cb in [
            (tr("settings.btn_add_profile"), self._on_add_profile),
            (tr("settings.btn_edit_profile"), self._on_edit_profile),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("secondary")
            btn.clicked.connect(cb)
            profile_actions.addWidget(btn)

        self._del_profile_btn = QPushButton(tr("settings.btn_delete_profile"))
        self._del_profile_btn.setObjectName("danger")
        self._del_profile_btn.clicked.connect(self._on_delete_profile)
        profile_actions.addWidget(self._del_profile_btn)

        self._default_profile_btn = QPushButton(tr("settings.btn_set_default"))
        self._default_profile_btn.clicked.connect(self._on_set_default_profile)
        profile_actions.addWidget(self._default_profile_btn)
        profile_actions.addStretch()
        pg.addLayout(profile_actions)
        layout.addWidget(profiles_group)

        self._refresh_profiles_list()
        layout.addStretch()
        return w

    def _build_subtitles_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(16)

        lang_group = QGroupBox(tr("settings.sub_languages"))
        lg = QVBoxLayout(lang_group)
        self._sub_lang_list = QListWidget()
        self._sub_lang_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        for code, name in [("en", "English"), ("fr", "Français"), ("de", "Deutsch")]:
            item = QListWidgetItem(f"{name} ({code})")
            item.setData(256, code)
            item.setCheckState(Qt.CheckState.Unchecked)
            self._sub_lang_list.addItem(item)
        lg.addWidget(self._sub_lang_list)
        layout.addWidget(lang_group)

        fmt_group = QGroupBox(tr("settings.sub_format"))
        fg = QHBoxLayout(fmt_group)
        self._sub_fmt_combo = QComboBox()
        for fmt in SubtitleFormat:
            self._sub_fmt_combo.addItem(fmt.value.upper(), fmt)
        fg.addWidget(self._sub_fmt_combo)
        fg.addStretch()
        layout.addWidget(fmt_group)

        self._sub_embed_cb = QCheckBox(tr("settings.sub_embed"))
        layout.addWidget(self._sub_embed_cb)
        layout.addStretch()
        return w

    def _build_tools_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(16)

        ytdlp_group = QGroupBox(tr("settings.ytdlp_path"))
        yg = QVBoxLayout(ytdlp_group)
        path_row = QHBoxLayout()
        self._ytdlp_path_edit = QLineEdit()
        self._ytdlp_path_edit.setPlaceholderText("yt-dlp")
        path_row.addWidget(self._ytdlp_path_edit)
        yg.addLayout(path_row)
        action_row = QHBoxLayout()
        check_yt = QPushButton(tr("settings.btn_check_ytdlp"))
        check_yt.setObjectName("secondary")
        check_yt.clicked.connect(self._vm.on_check_ytdlp)
        action_row.addWidget(check_yt)
        self._ytdlp_version_label = QLabel()
        action_row.addWidget(self._ytdlp_version_label)
        action_row.addStretch()
        yg.addLayout(action_row)
        layout.addWidget(ytdlp_group)

        ffmpeg_group = QGroupBox(tr("settings.ffmpeg_path"))
        fg = QVBoxLayout(ffmpeg_group)
        path_row2 = QHBoxLayout()
        self._ffmpeg_path_edit = QLineEdit()
        self._ffmpeg_path_edit.setPlaceholderText("ffmpeg")
        path_row2.addWidget(self._ffmpeg_path_edit)
        fg.addLayout(path_row2)
        action_row2 = QHBoxLayout()
        check_ff = QPushButton(tr("settings.btn_check_ffmpeg"))
        check_ff.setObjectName("secondary")
        check_ff.clicked.connect(self._vm.on_check_ffmpeg)
        action_row2.addWidget(check_ff)
        self._ffmpeg_version_label = QLabel()
        action_row2.addWidget(self._ffmpeg_version_label)
        action_row2.addStretch()
        fg.addLayout(action_row2)
        layout.addWidget(ffmpeg_group)

        log_group = QGroupBox(tr("settings.log_level"))
        llg = QHBoxLayout(log_group)
        self._log_combo = QComboBox()
        for lvl in ("DEBUG", "INFO", "WARNING", "ERROR"):
            self._log_combo.addItem(lvl, lvl)
        llg.addWidget(self._log_combo)
        llg.addStretch()
        layout.addWidget(log_group)
        layout.addStretch()
        return w

    def _build_cookies_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(16)

        self._cookies_status_label = QLabel(tr("settings.cookies_status"))
        layout.addWidget(self._cookies_status_label)

        import_row = QHBoxLayout()
        import_btn = QPushButton(tr("settings.cookies_import"))
        import_btn.setObjectName("secondary")
        import_btn.clicked.connect(self._on_import_cookies)
        import_row.addWidget(import_btn)
        import_row.addStretch()
        layout.addLayout(import_row)

        del_btn = QPushButton(tr("settings.btn_delete_cookies"))
        del_btn.setObjectName("danger")
        del_btn.setMaximumWidth(200)
        layout.addWidget(del_btn)
        layout.addStretch()
        return w

    def _connect_signals(self) -> None:
        self._vm.settings_saved.connect(self._on_settings_saved)
        self._vm.ytdlp_version_checked.connect(self._ytdlp_version_label.setText)
        self._vm.ffmpeg_version_checked.connect(self._ffmpeg_version_label.setText)
        self._vm.error.connect(self._on_error)
        self._vm.profiles_changed.connect(lambda _: self._refresh_profiles_list())

    def _on_save(self) -> None:
        try:
            settings = self._vm.get_settings()
            # Utilise les vrais attributs de Settings
            settings.theme = self._theme_combo.currentData()
            settings.language = self._lang_combo.currentData()
            settings.output_dir = self._output_dir_edit.text()  # type: ignore[assignment]
            settings.max_concurrent_downloads = self._concurrent_spin.value()
            settings.ytdlp_binary_path = self._ytdlp_path_edit.text()
            settings.ffmpeg_binary_path = self._ffmpeg_path_edit.text()
            settings.log_level = self._log_combo.currentData()
            self._vm.on_save(settings)
        except Exception as exc:  # noqa: BLE001
            logger.error("Save error: %s", exc)

    @Slot()
    def _on_settings_saved(self) -> None:
        self._status_label.setText(tr("settings.saved"))

    @Slot(str)
    def _on_error(self, message: str) -> None:
        self._status_label.setText(f"Error: {message}")

    def _on_theme_changed(self) -> None:
        from PySide6.QtWidgets import QApplication

        from vidfetch.ui.theme import apply_theme

        mode = self._theme_combo.currentData()
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, mode=mode)

    def _on_browse_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, tr("settings.output_dir"), self._output_dir_edit.text()
        )
        if folder:
            self._output_dir_edit.setText(folder)

    def _on_import_cookies(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("settings.cookies_import"), "", "Cookies (*.txt *.json)"
        )
        if path:
            self._vm.on_import_cookies(path)
            self._cookies_status_label.setText(
                tr("settings.cookies_loaded", filename=Path(path).name)
            )

    def _on_add_profile(self) -> None:
        name = f"Profile {self._profiles_list.count() + 1}"
        profile = DownloadProfile(name=name, video_quality=VideoQuality.HQ)
        self._vm.on_create_profile(profile)

    def _on_edit_profile(self) -> None:
        logger.debug("Edit profile dialog not yet implemented")

    def _on_delete_profile(self) -> None:
        item = self._profiles_list.currentItem()
        if item:
            # Retirer le préfixe étoile si présent
            name = item.text().lstrip("★ ")
            self._vm.on_delete_profile(name)

    def _on_set_default_profile(self) -> None:
        item = self._profiles_list.currentItem()
        if item:
            name = item.text().lstrip("★ ")
            self._vm.on_set_default_profile(name)

    def _load_current_settings(self) -> None:
        s = self._vm.get_settings()
        # settings.theme = "dark" | "light"
        idx = self._theme_combo.findData(getattr(s, "theme", "dark"))
        if idx >= 0:
            self._theme_combo.setCurrentIndex(idx)

        lang_idx = self._lang_combo.findData(getattr(s, "language", "en"))
        if lang_idx >= 0:
            self._lang_combo.setCurrentIndex(lang_idx)

        self._output_dir_edit.setText(str(getattr(s, "output_dir", "")))
        self._concurrent_spin.setValue(getattr(s, "max_concurrent_downloads", 3))
        # vrais attributs Settings
        self._ytdlp_path_edit.setText(str(getattr(s, "ytdlp_binary_path", "") or ""))
        self._ffmpeg_path_edit.setText(str(getattr(s, "ffmpeg_binary_path", "") or ""))

        log_idx = self._log_combo.findData(getattr(s, "log_level", "INFO"))
        if log_idx >= 0:
            self._log_combo.setCurrentIndex(log_idx)

    def _refresh_profiles_list(self) -> None:
        self._profiles_list.clear()
        active = self._vm.get_active_profile()
        for p in self._vm.get_profiles():
            label = f"★ {p.name}" if p.name == active.name else p.name
            self._profiles_list.addItem(label)
