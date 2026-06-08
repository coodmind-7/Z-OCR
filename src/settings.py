import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, Signal

DEFAULT_SETTINGS = {
    "shortcut": "Ctrl+Alt+S",
    "theme": "dark",
    "notify_on_complete": True,
    "ocr_backend": "local",
    "api_token": "4ae8fee8b8e52f0ce7fc5615ac2bf69325b51c0d",
    "api_model": "PaddleOCR-VL-1.6",
}


class Settings(QObject):
    changed = Signal(str, object)

    def __init__(self):
        super().__init__()
        self._dir = Path(os.environ.get("APPDATA", os.path.expanduser("~"))) / "Z-OCR"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._file = self._dir / "settings.json"
        self._data = dict(DEFAULT_SETTINGS)
        self._load()

    def _load(self):
        if self._file.exists():
            try:
                with open(self._file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                self._data.update(loaded)
            except (json.JSONDecodeError, OSError):
                pass

    def save(self):
        try:
            with open(self._file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def get(self, key, default=None):
        return self._data.get(key, default or DEFAULT_SETTINGS.get(key))

    def set(self, key, value):
        if self._data.get(key) != value:
            self._data[key] = value
            self.save()
            self.changed.emit(key, value)
