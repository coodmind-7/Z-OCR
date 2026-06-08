import os
import subprocess
import sys

# PySide6 from conda-forge (6.4.2) has a build-time plugin prefix that
# doesn't resolve correctly at runtime on Windows.  Point it at the
# actual qt6 plugins directory inside the conda environment.
_prefix = os.environ.get("CONDA_PREFIX", "")
if _prefix:
    _plugin_dir = os.path.join(_prefix, "Library", "lib", "qt6", "plugins")
    if os.path.isdir(_plugin_dir):
        os.environ.setdefault("QT_PLUGIN_PATH", _plugin_dir)

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication

from src.ocr import RemoteVLWorker, VLWorker, qimage_to_numpy
from src.screenshot import ScreenshotOverlay
from src.settings import Settings
from src.tray import TrayIcon
from src.window import MainWindow


class HotkeyManager(QObject):
    triggered = Signal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._current_hotkey: str | None = None
        self._register()

    def _register(self):
        import keyboard
        shortcut = self._settings.get("shortcut", "Ctrl+Alt+S")
        if self._current_hotkey == shortcut:
            return
        self._unregister()
        try:
            keyboard.add_hotkey(shortcut, self._on_hotkey)
            self._current_hotkey = shortcut
        except Exception:
            pass

    def _unregister(self):
        import keyboard
        if self._current_hotkey:
            try:
                keyboard.remove_hotkey(self._current_hotkey)
            except Exception:
                pass
            self._current_hotkey = None

    def _on_hotkey(self):
        self.triggered.emit()

    def refresh(self):
        self._register()


class Application(QObject):
    def __init__(self):
        super().__init__()
        self._settings = Settings()
        self._window = MainWindow(self._settings)
        self._window.retry_requested.connect(self._on_retry)

        self._tray = TrayIcon()
        self._tray.show()
        self._tray.screenshot_triggered.connect(self._start_screenshot)
        self._tray.window_triggered.connect(self._show_window)
        self._tray.settings_triggered.connect(self._on_tray_settings)
        self._tray.restart_triggered.connect(self._restart)
        self._tray.exit_triggered.connect(self._quit)

        self._hotkey = HotkeyManager(self._settings)
        self._hotkey.triggered.connect(self._start_screenshot)

        self._settings.changed.connect(self._on_setting_changed)

        is_first = self._settings.get("_first_launch", True)
        if is_first:
            self._window.show()
            self._settings.set("_first_launch", False)

        # Start both workers — routing depends on ocr_backend setting
        self._local_worker = VLWorker()
        self._local_worker.progress.connect(self._on_progress)
        self._local_worker.finished.connect(self._on_ocr_finished)
        self._local_worker.error.connect(self._on_ocr_error)
        self._local_worker.start()

        token = self._settings.get("api_token", "")
        model = self._settings.get("api_model", "PaddleOCR-VL-1.6")
        self._remote_worker = RemoteVLWorker(token=token, model=model)
        self._remote_worker.progress.connect(self._on_progress)
        self._remote_worker.finished.connect(self._on_ocr_finished)
        self._remote_worker.error.connect(self._on_ocr_error)
        self._remote_worker.start()

    @Slot()
    def _start_screenshot(self):
        theme = self._settings.get("theme", "dark")
        self._overlay = ScreenshotOverlay(theme)
        self._overlay.confirmed.connect(self._on_screenshot_confirmed)
        self._overlay.cancelled.connect(self._overlay.close)
        self._overlay.show()

    @Slot(QPixmap)
    def _on_screenshot_confirmed(self, pixmap: QPixmap):
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()
        qimage = pixmap.toImage().convertToFormat(QImage.Format_RGBA8888)
        record_id = self._window.load_screenshot(pixmap)
        self._tray.set_ocr_state()
        image = qimage_to_numpy(qimage)
        self._active_worker().submit(record_id, image)

    @Slot(str, dict)
    def _on_ocr_finished(self, record_id: str, result: dict):
        self._window.on_ocr_finished(record_id, result)
        self._tray.set_normal_state()

        if self._settings.get("notify_on_complete", True):
            self._tray.showMessage("Z-OCR", "识别完成", QPixmap(), 2000)

    @Slot(str, str)
    def _on_ocr_error(self, record_id: str, error_msg: str):
        if record_id == "__worker__":
            self._tray.showMessage("Z-OCR", f"识别引擎启动失败: {error_msg}", QPixmap(), 5000)
            self._tray.set_error_state()
            return
        self._window.on_ocr_error(record_id, error_msg)
        self._tray.set_error_state()
        from PySide6.QtCore import QTimer
        QTimer.singleShot(3000, self._tray.set_normal_state)

        if self._settings.get("notify_on_complete", True):
            self._tray.showMessage("Z-OCR", f"识别失败: {error_msg}", QPixmap(), 3000)

    @Slot(str, str)
    def _on_progress(self, record_id: str, message: str):
        self._window.on_ocr_progress(record_id, message)

    @Slot(str, object)
    def _on_setting_changed(self, key, value):
        if key == "shortcut":
            self._hotkey.refresh()
        elif key == "theme":
            self._window.refresh_theme()
        elif key == "api_token" or key == "api_model":
            token = self._settings.get("api_token", "")
            model = self._settings.get("api_model", "PaddleOCR-VL-1.6")
            self._remote_worker.update_credentials(token, model)

    @Slot(str, QImage)
    def _on_retry(self, record_id: str, qimage: QImage):
        self._tray.set_ocr_state()
        image = qimage_to_numpy(qimage)
        self._active_worker().submit(record_id, image)

    @Slot()
    def _show_window(self):
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()

    @Slot()
    def _on_tray_settings(self):
        from src.settings_dialog import SettingsDialog

        self._window.show()
        self._window.raise_()
        dialog = SettingsDialog(self._settings, self._window)
        if dialog.exec():
            self._window.refresh_theme()

    def _active_worker(self):
        backend = self._settings.get("ocr_backend", "local")
        return self._remote_worker if backend == "remote" else self._local_worker

    @Slot()
    def _restart(self):
        self._local_worker.stop()
        self._local_worker.wait(5000)
        self._remote_worker.stop()
        self._remote_worker.wait(5000)
        self._window.clear_records()
        self._tray.hide()

        args = [sys.executable] + sys.argv
        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.DETACHED_PROCESS
        subprocess.Popen(args, **kwargs)
        QApplication.quit()

    @Slot()
    def _quit(self):
        self._local_worker.stop()
        self._local_worker.wait(5000)
        self._remote_worker.stop()
        self._remote_worker.wait(5000)
        self._window.clear_records()
        self._tray.hide()
        QApplication.quit()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Z-OCR")
    app.setOrganizationName("Z-OCR")

    # Initialize PaddlePaddle CUDA context in the main thread so that
    # worker threads can create their own contexts cleanly.  If paddle
    # is first imported inside a QThread, later threads will see
    # Place(undefined:0) because CUDA state is bound to the first thread.
    import paddle  # noqa: F401

    # PaddlePaddle 3.1.1 does not ship the fused_rms_norm_ext CUDA kernel
    # for sm_89 (RTX 4060).  Replace it with fused_rms_norm which supports
    # the same parameters and IS available on this architecture.
    from paddle.incubate.nn.functional import fused_rms_norm
    _orig = getattr(paddle.incubate.nn.functional, "fused_rms_norm_ext", None)
    if _orig is not None:
        def _vl_rms_norm(x, scale, epsilon=1e-5, name=None):
            eps = float(epsilon) if not isinstance(epsilon, (int, float)) else epsilon
            return fused_rms_norm(
                x, norm_weight=scale, norm_bias=None,
                epsilon=eps, begin_norm_axis=-1,
            )
        paddle.incubate.nn.functional.fused_rms_norm_ext = _vl_rms_norm

    application = Application()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
