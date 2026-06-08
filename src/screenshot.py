from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget

from src.theme import get_color, resolve_theme

OVERLAY_COLOR = QColor(0, 0, 0, 120)
BORDER_COLOR = QColor("#4A90D9")
BORDER_WIDTH = 2
ANCHOR_SIZE = 8


class ScreenshotOverlay(QWidget):
    confirmed = Signal(QPixmap)
    cancelled = Signal()

    def __init__(self, theme: str = "dark"):
        super().__init__()
        self._theme = resolve_theme(theme)
        self._full_screenshot: QPixmap | None = None
        self._dpr: float = 1.0
        self._start = QPoint()
        self._end = QPoint()
        self._selecting = False
        self._has_selection = False
        self._set_font()
        self._setup_ui()
        self._capture()

    def _set_font(self):
        font = QFont("Microsoft YaHei", 11)
        if not QFontDatabase.hasFamily("Microsoft YaHei"):
            font = QFont("Segoe UI", 11)
        self._font = font
        self._font_small = QFont(font)
        self._font_small.setPointSize(9)

    def _setup_ui(self):
        screens = QApplication.screens()
        self._virtual_geo = screens[0].virtualGeometry()
        for s in screens:
            sgeo = s.geometry()
            self._virtual_geo = self._virtual_geo.united(sgeo)
        self.setGeometry(self._virtual_geo)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)

    def _capture(self):
        self._full_screenshot = QApplication.primaryScreen().grabWindow(0)
        self._dpr = self._full_screenshot.devicePixelRatio()

    def _get_screenshot_region(self, rect: QRect) -> QPixmap:
        if self._dpr != 1.0:
            device_rect = QRect(
                int(rect.x() * self._dpr),
                int(rect.y() * self._dpr),
                int(rect.width() * self._dpr),
                int(rect.height() * self._dpr),
            )
            return self._full_screenshot.copy(device_rect)
        return self._full_screenshot.copy(rect)

    def selection_rect(self) -> QRect:
        if not self._has_selection:
            return QRect()
        return QRect(
            min(self._start.x(), self._end.x()),
            min(self._start.y(), self._end.y()),
            abs(self._end.x() - self._start.x()),
            abs(self._end.y() - self._start.y()),
        )

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._start = event.globalPosition().toPoint()
            self._end = self._start
            self._selecting = True
            self._has_selection = False
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._selecting:
            self._end = event.globalPosition().toPoint()
            self._has_selection = True
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self._selecting:
            self._end = event.globalPosition().toPoint()
            self._selecting = False
            self._has_selection = True
            self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self._has_selection:
            self._confirm()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
            self.close()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if self._has_selection:
                self._confirm()

    def _confirm(self):
        rect = self.selection_rect()
        if rect.width() < 5 or rect.height() < 5:
            return
        pixmap = self._get_screenshot_region(rect)
        self.confirmed.emit(pixmap)
        self.close()

    def paintEvent(self, event):
        t = self._theme
        hint_bg = QColor(get_color(t, "overlay_hint_bg"))
        hint_text = QColor(get_color(t, "overlay_hint_text"))
        size_bg = QColor(get_color(t, "overlay_size_bg"))
        size_text = QColor(get_color(t, "overlay_size_text"))

        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._full_screenshot)
        painter.fillRect(self.rect(), OVERLAY_COLOR)

        if self._has_selection:
            sel = self.selection_rect()

            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.drawPixmap(sel, self._get_screenshot_region(sel))
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

            pen = QPen(BORDER_COLOR, BORDER_WIDTH)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(sel)

            anchor = QColor("#FFFFFF")
            anchor_border = QColor("#4A90D9")
            painter.setBrush(anchor)
            pen.setWidth(1)
            painter.setPen(anchor_border)
            half = ANCHOR_SIZE // 2
            corners = [
                sel.topLeft(), sel.topRight(),
                sel.bottomLeft(), sel.bottomRight(),
                QPoint(sel.center().x(), sel.top()),
                QPoint(sel.center().x(), sel.bottom()),
                QPoint(sel.left(), sel.center().y()),
                QPoint(sel.right(), sel.center().y()),
            ]
            for c in corners:
                painter.drawRect(c.x() - half, c.y() - half, ANCHOR_SIZE, ANCHOR_SIZE)

            size_label = f"{sel.width()} × {sel.height()}"
            painter.setFont(self._font_small)
            fm = painter.fontMetrics()
            text_rect = fm.boundingRect(size_label)
            text_w = text_rect.width() + 12
            text_h = text_rect.height() + 8

            tx = sel.x() + 4
            ty = sel.y() - text_h - 4
            if ty < self._virtual_geo.y():
                ty = sel.bottom() + 4

            painter.setPen(Qt.NoPen)
            painter.setBrush(size_bg)
            painter.drawRoundedRect(tx, ty, text_w, text_h, 4, 4)
            painter.setPen(size_text)
            painter.drawText(tx + 6, ty + text_h - 5, size_label)

        hint = "拖拽框选截图区域 | ESC 取消 | Enter 确认"
        painter.setFont(self._font)
        fm = painter.fontMetrics()
        hint_w = fm.horizontalAdvance(hint) + 24
        hint_h = fm.height() + 14
        hx = (self.width() - hint_w) // 2
        hy = self.height() - hint_h - 20

        painter.setPen(Qt.NoPen)
        painter.setBrush(hint_bg)
        painter.drawRoundedRect(hx, hy, hint_w, hint_h, 6, 6)
        painter.setPen(hint_text)
        painter.drawText(hx + 12, hy + hint_h - 6, hint)

        painter.end()
