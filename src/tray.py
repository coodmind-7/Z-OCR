from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QMessageBox, QSystemTrayIcon


def _make_icon(color: str = "#4A90D9", size: int = 64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.NoPen)
    margin = size * 0.15
    painter.drawRoundedRect(margin, margin, size - 2 * margin, size - 2 * margin, size * 0.18, size * 0.18)
    painter.setBrush(QColor("#FFFFFF"))
    bar_w = (size - 2 * margin) * 0.55
    bar_h = bar_w * 0.28
    bar_x = (size - bar_w) / 2
    gap = bar_h * 1.2
    y_start = size * 0.32
    painter.drawRoundedRect(bar_x, y_start, bar_w, bar_h, bar_h / 2, bar_h / 2)
    painter.drawRoundedRect(bar_x, y_start + gap, bar_w * 0.7, bar_h, bar_h / 2, bar_h / 2)
    painter.drawRoundedRect(bar_x, y_start + 2 * gap, bar_w * 0.85, bar_h, bar_h / 2, bar_h / 2)
    painter.end()
    return QIcon(pixmap)


class TrayIcon(QSystemTrayIcon):
    screenshot_triggered = Signal()
    window_triggered = Signal()
    settings_triggered = Signal()
    restart_triggered = Signal()
    exit_triggered = Signal()

    def __init__(self, parent=None):
        self._icon_normal = _make_icon("#4A90D9")
        self._icon_ocr = _make_icon("#4CAF50")
        self._icon_error = _make_icon("#F44336")
        super().__init__(self._icon_normal, parent)
        self.setToolTip("Z-OCR | Ctrl+Alt+S 截图")
        self._build_menu()
        self.activated.connect(self._on_activated)

    def _build_menu(self):
        menu = QMenu()
        action_screenshot = QAction("截图", menu)
        action_screenshot.triggered.connect(self.screenshot_triggered.emit)
        menu.addAction(action_screenshot)
        action_window = QAction("打开主窗口", menu)
        action_window.triggered.connect(self.window_triggered.emit)
        menu.addAction(action_window)
        menu.addSeparator()
        action_settings = QAction("设置", menu)
        action_settings.triggered.connect(self.settings_triggered.emit)
        menu.addAction(action_settings)
        menu.addSeparator()
        action_restart = QAction("重启", menu)
        action_restart.triggered.connect(self.restart_triggered.emit)
        menu.addAction(action_restart)
        action_exit = QAction("退出", menu)
        action_exit.triggered.connect(self._confirm_exit)
        menu.addAction(action_exit)
        self.setContextMenu(menu)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.window_triggered.emit()

    def _confirm_exit(self):
        reply = QMessageBox.question(
            None,
            "退出 Z-OCR",
            "退出将清空所有识别记录，确认退出？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.exit_triggered.emit()

    def set_ocr_state(self):
        self.setIcon(self._icon_ocr)

    def set_normal_state(self):
        self.setIcon(self._icon_normal)

    def set_error_state(self):
        self.setIcon(self._icon_error)
