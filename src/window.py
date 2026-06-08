import uuid
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from src.settings import Settings
from src.theme import (
    btn_style,
    copy_all_style,
    get_color,
    global_qss,
    resolve_theme,
    toolbar_btn_style,
)

RECORD_LIMIT = 50
WINDOW_MIN_W = 900
WINDOW_MIN_H = 550


class ImageViewer(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = "dark"
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pixmap_item: QGraphicsPixmapItem | None = None
        self.setObjectName("ImageViewer")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self._empty_label = QLabel("按 Ctrl+Alt+S 开始截图", self)
        self._empty_label.setAlignment(Qt.AlignCenter)
        self._apply_style()

    def _apply_style(self):
        self.setStyleSheet(
            f"background-color: {get_color(self._theme, 'image_viewer_bg')}; border: none;"
        )
        self._empty_label.setStyleSheet(
            f"color: {get_color(self._theme, 'text_dim')}; font-size: 14px;"
        )
        self._scene.setBackgroundBrush(QColor(get_color(self._theme, "image_viewer_bg")))

    def apply_theme(self, theme: str):
        self._theme = theme
        self._apply_style()

    def set_image(self, pixmap: QPixmap):
        self._empty_label.hide()
        self._scene.clear()
        self._pixmap_item = QGraphicsPixmapItem(pixmap)
        self._scene.addItem(self._pixmap_item)
        self._scene.setSceneRect(self._pixmap_item.boundingRect())
        self.resetTransform()

    def clear_image(self):
        self._scene.clear()
        self._pixmap_item = None
        self._empty_label.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._empty_label.setGeometry(self.rect())

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def show_empty(self):
        self.clear_image()
        self._empty_label.show()


class RecordCard(QFrame):
    copy_clicked = Signal(str, str)
    delete_clicked = Signal(str)
    retry_clicked = Signal(str)

    def __init__(self, record_id: str, timestamp: datetime, dimensions: tuple, parent=None):
        super().__init__(parent)
        self._id = record_id
        self._expanded = False
        self._full_content = ""
        self._preview_lines = ""
        self._result_type = "text"
        self._markdown = ""
        self._latex = ""
        self._theme = "dark"
        self._status = "loading"

        self.setObjectName("RecordCard")
        self.setFrameShape(QFrame.StyledPanel)
        self.setCursor(Qt.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        header = QHBoxLayout()
        time_str = timestamp.strftime("%H:%M")
        w, h = dimensions
        self._header_label = QLabel(f"{time_str}  {w}x{h}")
        header.addWidget(self._header_label)
        header.addStretch()

        self._status_label = QLabel("")
        header.addWidget(self._status_label)
        layout.addLayout(header)

        self._content_label = QLabel("")
        self._content_label.setWordWrap(True)
        self._content_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        layout.addWidget(self._content_label)

        actions = QHBoxLayout()
        actions.addStretch()

        self._retry_btn = QPushButton("重试")
        self._retry_btn.setFixedSize(50, 26)
        self._retry_btn.clicked.connect(lambda: self.retry_clicked.emit(self._id))
        self._retry_btn.hide()
        actions.addWidget(self._retry_btn)

        self._copy_btn = QPushButton("复制")
        self._copy_btn.setFixedSize(50, 26)
        self._copy_btn.clicked.connect(lambda: self.copy_clicked.emit(self._id, "auto"))
        actions.addWidget(self._copy_btn)

        self._copy_menu = self._build_copy_menu()
        self._copy_menu_btn = QPushButton("▾")
        self._copy_menu_btn.setFixedSize(24, 26)
        self._copy_menu_btn.setToolTip("选择复制格式")
        self._copy_menu_btn.clicked.connect(self._show_copy_menu)
        actions.addWidget(self._copy_menu_btn)

        self._delete_btn = QPushButton("删除")
        self._delete_btn.setFixedSize(50, 26)
        self._delete_btn.clicked.connect(lambda: self.delete_clicked.emit(self._id))
        actions.addWidget(self._delete_btn)

        layout.addLayout(actions)

    def _build_copy_menu(self) -> QMenu:
        menu = QMenu(self)
        for label, copy_format in [
            ("复制 Markdown", "markdown"),
            ("复制 LaTeX", "latex"),
            ("复制纯文本", "plain"),
        ]:
            action = QAction(label, menu)
            action.triggered.connect(
                lambda checked=False, fmt=copy_format: self.copy_clicked.emit(self._id, fmt)
            )
            menu.addAction(action)
        return menu

    def _show_copy_menu(self):
        pos = self._copy_menu_btn.mapToGlobal(self._copy_menu_btn.rect().bottomLeft())
        self._copy_menu.popup(pos)

    def apply_theme(self, theme: str):
        self._theme = theme
        self._restyle()

    def _restyle(self):
        t = self._theme
        self._header_label.setStyleSheet(
            f"color: {get_color(t, 'text_muted')}; font-size: 11px;"
        )
        self._content_label.setStyleSheet(
            f"color: {get_color(t, 'text_primary')}; font-size: 12px; line-height: 1.5;"
        )
        status_colors = {
            "loading": get_color(t, "warning"),
            "success": get_color(t, "success"),
            "error": get_color(t, "error"),
            "empty": get_color(t, "text_muted"),
        }
        self._status_label.setStyleSheet(
            f"color: {status_colors.get(self._status, get_color(t, 'text_muted'))}; font-size: 11px;"
        )
        btn_qss = btn_style(t)
        self._retry_btn.setStyleSheet(btn_qss)
        self._copy_btn.setStyleSheet(btn_qss)
        self._copy_menu_btn.setStyleSheet(btn_qss)
        self._delete_btn.setStyleSheet(btn_qss)

    def set_loading(self):
        self._status = "loading"
        self._status_label.setText("正在识别...")
        self._content_label.setText("")
        self._retry_btn.hide()
        self._copy_btn.hide()
        self._copy_menu_btn.hide()
        self._restyle()

    def set_progress(self, message: str):
        if self._status != "success":
            self._status = "loading"
            self._status_label.setText(message)
            self._restyle()

    def set_result(self, result: dict):
        self._full_content = result.get("plain_text", "")
        self._result_type = result.get("type", "text")
        self._markdown = result.get("markdown", "")
        self._latex = result.get("latex", "")

        if not self._full_content.strip() and not self._markdown.strip() and not self._latex.strip():
            self._status = "empty"
            self._status_label.setText("未检测到文字")
            self._content_label.setText("")
            self._copy_btn.hide()
            self._copy_menu_btn.hide()
            self._retry_btn.hide()
            self._restyle()
            return

        type_labels = {"text": "文字", "table": "表格", "formula": "公式", "mixed": "混合"}
        type_str = type_labels.get(self._result_type, "文字")
        device = result.get("device", "")
        suffix = f" / {device}" if device else ""
        self._status = "success"
        self._status_label.setText(f"OK {type_str}{suffix}")

        preview = self._build_preview()
        self._preview_lines = preview
        self._content_label.setText(preview)
        self._retry_btn.hide()
        self._copy_btn.show()
        self._copy_menu_btn.show()
        self._restyle()

    def set_error(self, message: str):
        self._status = "error"
        self._status_label.setText(f"识别失败: {message}")
        self._content_label.setText("")
        self._retry_btn.show()
        self._copy_btn.hide()
        self._copy_menu_btn.hide()
        self._restyle()

    def _build_preview(self) -> str:
        if self._result_type == "table" and self._markdown:
            return self._markdown
        if self._result_type == "formula" and self._latex:
            preview = self._latex
            if len(preview) > 200:
                preview = preview[:200] + "..."
            return preview
        text = self._full_content or self._markdown or self._latex
        lines = text.split("\n")
        if len(lines) > 3:
            text = "\n".join(lines[:3]) + f"\n... (共 {len(lines)} 行，点击展开)"
        elif len(text) > 300:
            text = text[:300] + "..."
        return text

    def get_copy_text(self, copy_format: str = "auto") -> str:
        if copy_format == "markdown":
            return self._markdown or self._full_content or self._latex
        if copy_format == "latex":
            return self._latex or self._markdown or self._full_content
        if copy_format == "plain":
            return self._full_content or self._markdown or self._latex
        return self._markdown or self._full_content or self._latex

    def id(self) -> str:
        return self._id

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._expanded = not self._expanded
            if self._expanded:
                self._content_label.setText(self.get_copy_text("auto"))
            else:
                self._content_label.setText(self._preview_lines)
        super().mousePressEvent(event)


class RecordList(QWidget):
    copy_all_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = "dark"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._container = QWidget()
        self._container.setObjectName("RecordContainer")
        self._card_layout = QVBoxLayout(self._container)
        self._card_layout.setContentsMargins(8, 8, 8, 8)
        self._card_layout.setSpacing(6)
        self._card_layout.addStretch()

        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll)

        self._copy_all_btn = QPushButton("复制全部记录")
        self._copy_all_btn.setFixedHeight(36)
        self._copy_all_btn.clicked.connect(self.copy_all_clicked.emit)
        self._copy_all_btn.hide()
        layout.addWidget(self._copy_all_btn)

        self._empty_label = QLabel("识别结果将显示在此处")
        self._empty_label.setAlignment(Qt.AlignCenter)
        self._empty_label.setParent(self)
        self._cards: dict[str, RecordCard] = {}

    def _apply_style(self):
        self._scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self._copy_all_btn.setStyleSheet(copy_all_style(self._theme))
        self._empty_label.setStyleSheet(
            f"color: {get_color(self._theme, 'text_very_dim')}; font-size: 13px;"
        )

    def apply_theme(self, theme: str):
        self._theme = theme
        self._apply_style()
        for card in self._cards.values():
            card.apply_theme(theme)

    def add_card(self, card: RecordCard):
        self._empty_label.hide()
        self._cards[card.id()] = card
        self._card_layout.insertWidget(0, card)
        self._copy_all_btn.show()
        while len(self._cards) > RECORD_LIMIT:
            oldest_id = list(self._cards.keys())[-1]
            self.remove_card(oldest_id)

    def remove_card(self, record_id: str):
        card = self._cards.pop(record_id, None)
        if card:
            self._card_layout.removeWidget(card)
            card.deleteLater()
        if not self._cards:
            self._empty_label.show()
            self._copy_all_btn.hide()

    def get_card(self, record_id: str) -> RecordCard | None:
        return self._cards.get(record_id)

    def all_copy_texts(self) -> str:
        texts = []
        for cid in self._cards:
            text = self._cards[cid].get_copy_text("auto")
            if text.strip():
                texts.append(text)
        return "\n\n---\n\n".join(texts)

    def clear(self):
        for cid in list(self._cards.keys()):
            self.remove_card(cid)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._empty_label.setGeometry(self.rect())


class MainWindow(QMainWindow):
    retry_requested = Signal(str, QImage)

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self._theme = "dark"

        self.setWindowTitle("Z-OCR")
        self.setMinimumSize(WINDOW_MIN_W, WINDOW_MIN_H)
        self.resize(1100, 680)

        self._build_toolbar()
        self._build_splitter()
        self._build_statusbar()
        self._setup_shortcuts()
        self._apply_theme()

        self._current_pixmap: QPixmap | None = None
        self._pending_records: dict[str, dict] = {}

    def refresh_theme(self):
        self._apply_theme()

    def _apply_theme(self):
        theme = resolve_theme(self._settings.get("theme", "dark"))
        self._theme = theme
        self.setStyleSheet(global_qss(theme))
        self._image_viewer.apply_theme(theme)
        self._record_list.apply_theme(theme)
        self._toolbar_settings_btn.setStyleSheet(toolbar_btn_style(theme))
        self._toolbar_copy_all_btn.setStyleSheet(toolbar_btn_style(theme))

    def _build_toolbar(self):
        toolbar = QWidget()
        toolbar.setFixedHeight(44)
        toolbar.setObjectName("Toolbar")
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(12, 0, 12, 0)

        layout.addStretch()

        self._toolbar_settings_btn = QPushButton("设置")
        self._toolbar_settings_btn.setFixedSize(70, 30)
        self._toolbar_settings_btn.clicked.connect(self._on_settings)
        layout.addWidget(self._toolbar_settings_btn)

        self._toolbar_copy_all_btn = QPushButton("复制全部")
        self._toolbar_copy_all_btn.setFixedSize(90, 30)
        self._toolbar_copy_all_btn.clicked.connect(self._copy_all)
        layout.addWidget(self._toolbar_copy_all_btn)

        bar = QToolBar()
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.addWidget(toolbar)
        self.addToolBar(Qt.TopToolBarArea, bar)

    def _build_splitter(self):
        self._splitter = QSplitter(Qt.Horizontal)

        self._image_viewer = ImageViewer()
        self._record_list = RecordList()
        self._record_list.copy_all_clicked.connect(self._copy_all)

        self._splitter.addWidget(self._image_viewer)
        self._splitter.addWidget(self._record_list)
        self._splitter.setSizes([500, 500])
        self._splitter.setHandleWidth(2)
        self._splitter.setCollapsible(0, False)
        self._splitter.setCollapsible(1, False)
        self._image_viewer.setMinimumWidth(200)
        self._record_list.setMinimumWidth(200)

        self.setCentralWidget(self._splitter)

    def _build_statusbar(self):
        self._status_bar = QStatusBar()
        self._status_bar.setFixedHeight(28)
        self._status_label = QLabel("就绪")
        self._count_label = QLabel("共 0 条记录")
        self._status_bar.addWidget(self._status_label)
        self._status_bar.addPermanentWidget(self._count_label)
        self.setStatusBar(self._status_bar)

    def _setup_shortcuts(self):
        close_shortcut = QShortcut(QKeySequence("Ctrl+W"), self)
        close_shortcut.activated.connect(self.hide)

    def _on_settings(self):
        from src.settings_dialog import SettingsDialog

        dialog = SettingsDialog(self._settings, self)
        if dialog.exec():
            self._apply_theme()

    def _copy_all(self):
        text = self._record_list.all_copy_texts()
        if not text.strip():
            return
        QApplication.clipboard().setText(text)
        self._flash_status("已复制全部记录", 2000)

    def load_screenshot(self, pixmap: QPixmap):
        self._current_pixmap = pixmap
        self._image_viewer.set_image(pixmap)
        record_id = str(uuid.uuid4())
        timestamp = datetime.now()
        dimensions = (pixmap.width(), pixmap.height())

        card = RecordCard(record_id, timestamp, dimensions)
        card.apply_theme(self._theme)
        card.copy_clicked.connect(self._copy_single)
        card.delete_clicked.connect(self._delete_single)
        card.retry_clicked.connect(self._retry_single)
        card.set_loading()

        self._record_list.add_card(card)
        self._pending_records[record_id] = {
            "pixmap": pixmap,
            "card": card,
        }
        self._update_count()
        return record_id

    def last_pending_id(self) -> str | None:
        if self._pending_records:
            return list(self._pending_records.keys())[-1]
        return None

    def on_ocr_progress(self, record_id: str, message: str):
        self._status_label.setText(message)
        card = self._record_list.get_card(record_id)
        if card:
            card.set_progress(message)

    def on_ocr_finished(self, record_id: str, result: dict):
        pending = self._pending_records.pop(record_id, None)
        if pending is None:
            return
        pending["card"].set_result(result)
        self._update_count()
        self._flash_status("识别完成", 1500)

    def on_ocr_error(self, record_id: str, error_msg: str):
        pending = self._pending_records.get(record_id)
        if pending is None:
            return
        pending["card"].set_error(error_msg)
        self._update_count()

    def _copy_single(self, record_id: str, copy_format: str):
        card = self._record_list.get_card(record_id)
        if card:
            text = card.get_copy_text(copy_format)
            if text.strip():
                QApplication.clipboard().setText(text)
                self._flash_status("已复制", 1500)

    def _delete_single(self, record_id: str):
        self._record_list.remove_card(record_id)
        self._pending_records.pop(record_id, None)
        self._update_count()

    def _retry_single(self, record_id: str):
        pending = self._pending_records.get(record_id)
        if pending is None:
            return
        card = self._record_list.get_card(record_id)
        if not card:
            return
        card.set_loading()
        image = pending["pixmap"].toImage().convertToFormat(QImage.Format_RGBA8888)
        self.retry_requested.emit(record_id, image)

    def _flash_status(self, message: str, ms: int):
        self._status_label.setText(message)
        QTimer.singleShot(ms, lambda: self._status_label.setText("就绪"))

    def _update_count(self):
        count = len(self._record_list._cards)
        self._count_label.setText(f"共 {count} 条记录")

    def clear_records(self):
        self._record_list.clear()
        self._pending_records.clear()
        self._image_viewer.show_empty()
        self._current_pixmap = None
        self._update_count()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
