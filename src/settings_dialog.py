from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from src.settings import DEFAULT_SETTINGS, Settings
from src.theme import (
    check_style,
    dialog_style,
    get_color,
    group_style,
    input_style,
    primary_btn_style,
    radio_style,
    resolve_theme,
    secondary_btn_style,
)


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._theme = resolve_theme(settings.get("theme", "dark"))

        self.setWindowTitle("设置")
        self.setFixedSize(420, 530)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        self._title = QLabel("设置")
        layout.addWidget(self._title)

        layout.addWidget(self._shortcut_group())
        layout.addWidget(self._appearance_group())
        layout.addWidget(self._engine_group())
        layout.addWidget(self._notify_section())
        layout.addStretch()
        layout.addWidget(self._button_row())

        self._apply_theme()

    def _apply_theme(self):
        t = self._theme
        self.setStyleSheet(dialog_style(t))
        self._title.setStyleSheet(
            f"font-size: 16px; font-weight: bold; color: {get_color(t, 'text_primary')};"
        )
        for grp in [self._shortcut_grp, self._appearance_grp, self._engine_grp]:
            grp.setStyleSheet(group_style(t))
        for rb in self._all_radios:
            rb.setStyleSheet(radio_style(t))
        self._shortcut_edit.setStyleSheet(input_style(t))
        self._token_input.setStyleSheet(input_style(t))
        self._model_input.setStyleSheet(input_style(t))
        self._notify_check.setStyleSheet(check_style(t))
        self._version_label.setStyleSheet(f"color: {get_color(t, 'text_muted')}; font-size: 11px;")
        self._engine_label.setStyleSheet(f"color: {get_color(t, 'text_muted')}; font-size: 11px;")
        self._restore_btn.setStyleSheet(secondary_btn_style(t))
        self._cancel_btn.setStyleSheet(secondary_btn_style(t))
        self._save_btn.setStyleSheet(primary_btn_style(t))

    def _shortcut_group(self) -> QGroupBox:
        self._shortcut_grp = QGroupBox("快捷键")
        hbox = QHBoxLayout(self._shortcut_grp)
        hbox.addWidget(QLabel("截图快捷键"))
        self._shortcut_edit = QKeySequenceEdit()
        current = self._settings.get("shortcut", DEFAULT_SETTINGS["shortcut"])
        self._shortcut_edit.setKeySequence(QKeySequence(current))
        hbox.addWidget(self._shortcut_edit)
        return self._shortcut_grp

    def _appearance_group(self) -> QGroupBox:
        self._appearance_grp = QGroupBox("外观")
        vbox = QVBoxLayout(self._appearance_grp)

        theme_layout = QHBoxLayout()
        theme_layout.addWidget(QLabel("主题"))
        self._theme_dark = QRadioButton("暗色", self._appearance_grp)
        self._theme_light = QRadioButton("亮色", self._appearance_grp)
        self._theme_system = QRadioButton("跟随系统", self._appearance_grp)
        for rb in [self._theme_dark, self._theme_light, self._theme_system]:
            theme_layout.addWidget(rb)
        theme_layout.addStretch()
        vbox.addLayout(theme_layout)

        theme = self._settings.get("theme", DEFAULT_SETTINGS["theme"])
        {"dark": self._theme_dark, "light": self._theme_light, "system": self._theme_system}.get(
            theme, self._theme_dark
        ).setChecked(True)

        return self._appearance_grp

    def _engine_group(self) -> QGroupBox:
        self._engine_grp = QGroupBox("识别引擎")
        vbox = QVBoxLayout(self._engine_grp)

        backend_layout = QHBoxLayout()
        backend_layout.addWidget(QLabel("模型"))
        self._engine_local = QRadioButton("本地模型", self._engine_grp)
        self._engine_remote = QRadioButton("远程 API", self._engine_grp)
        self._engine_local.toggled.connect(self._on_engine_toggled)
        for rb in [self._engine_local, self._engine_remote]:
            backend_layout.addWidget(rb)
        backend_layout.addStretch()
        vbox.addLayout(backend_layout)

        self._remote_section = QWidget()
        remote_layout = QVBoxLayout(self._remote_section)
        remote_layout.setContentsMargins(0, 4, 0, 0)
        remote_layout.setSpacing(6)

        tok_layout = QHBoxLayout()
        tok_layout.addWidget(QLabel("Token"))
        self._token_input = QLineEdit()
        self._token_input.setEchoMode(QLineEdit.Password)
        self._token_input.setPlaceholderText("输入 API Token")
        self._token_input.setText(self._settings.get("api_token", ""))
        tok_layout.addWidget(self._token_input)
        remote_layout.addLayout(tok_layout)

        model_layout = QHBoxLayout()
        model_layout.addWidget(QLabel("模型名"))
        self._model_input = QLineEdit()
        self._model_input.setPlaceholderText("PaddleOCR-VL-1.6")
        self._model_input.setText(self._settings.get("api_model", "PaddleOCR-VL-1.6"))
        model_layout.addWidget(self._model_input)
        remote_layout.addLayout(model_layout)

        vbox.addWidget(self._remote_section)

        backend = self._settings.get("ocr_backend", "local")
        if backend == "remote":
            self._engine_remote.setChecked(True)
        else:
            self._engine_local.setChecked(True)

        return self._engine_grp

    def _on_engine_toggled(self):
        self._remote_section.setVisible(self._engine_remote.isChecked())

    def _notify_section(self) -> QWidget:
        widget = QWidget()
        hbox = QHBoxLayout(widget)
        hbox.setContentsMargins(0, 0, 0, 0)
        self._notify_check = QCheckBox("识别完成后系统通知")
        self._notify_check.setChecked(self._settings.get("notify_on_complete", True))
        hbox.addWidget(self._notify_check)
        hbox.addStretch()
        return widget

    def _button_row(self) -> QWidget:
        widget = QWidget()
        hbox = QHBoxLayout(widget)
        hbox.setContentsMargins(0, 0, 0, 0)

        self._version_label = QLabel("Z-OCR v0.1")
        hbox.addWidget(self._version_label)

        self._engine_label = QLabel("VL-only · prompt=ocr")
        hbox.addWidget(self._engine_label)
        hbox.addStretch()

        self._restore_btn = QPushButton("恢复默认")
        self._restore_btn.clicked.connect(self._restore_defaults)
        hbox.addWidget(self._restore_btn)

        self._cancel_btn = QPushButton("取消")
        self._cancel_btn.clicked.connect(self.reject)
        hbox.addWidget(self._cancel_btn)

        self._save_btn = QPushButton("保存")
        self._save_btn.clicked.connect(self._save)
        hbox.addWidget(self._save_btn)

        self._all_radios = [self._theme_dark, self._theme_light, self._theme_system,
                           self._engine_local, self._engine_remote]
        return widget

    def _save(self):
        shortcut = self._shortcut_edit.keySequence().toString()
        if shortcut:
            self._settings.set("shortcut", shortcut)

        if self._theme_dark.isChecked():
            self._settings.set("theme", "dark")
        elif self._theme_light.isChecked():
            self._settings.set("theme", "light")
        else:
            self._settings.set("theme", "system")

        self._settings.set("notify_on_complete", self._notify_check.isChecked())

        backend = "remote" if self._engine_remote.isChecked() else "local"
        self._settings.set("ocr_backend", backend)
        self._settings.set("api_token", self._token_input.text())
        self._settings.set("api_model", self._model_input.text() or "PaddleOCR-VL-1.6")
        self.accept()

    def _restore_defaults(self):
        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "恢复默认",
            "确认恢复所有设置为默认值？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._shortcut_edit.setKeySequence(QKeySequence(DEFAULT_SETTINGS["shortcut"]))
            self._theme_dark.setChecked(True)
            self._engine_local.setChecked(True)
            self._token_input.setText(DEFAULT_SETTINGS["api_token"])
            self._model_input.setText(DEFAULT_SETTINGS["api_model"])
            self._notify_check.setChecked(DEFAULT_SETTINGS["notify_on_complete"])
