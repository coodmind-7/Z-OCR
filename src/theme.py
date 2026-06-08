"""Centralized theme system for Z-OCR.

Provides color palettes and QSS style functions for dark and light themes.
All UI code imports from here instead of hardcoding colors.
"""

# ── Color palettes ──────────────────────────────────────────────

DARK = {
    "bg_primary": "#1a1a1a",
    "bg_secondary": "#1e1e1e",
    "bg_tertiary": "#2a2a2a",
    "bg_hover": "#333",
    "bg_pressed": "#444",
    "bg_statusbar": "#161616",
    "text_primary": "#ddd",
    "text_secondary": "#ccc",
    "text_muted": "#999",
    "text_dim": "#666",
    "text_very_dim": "#555",
    "border_primary": "#2a2a2a",
    "border_secondary": "#3a3a3a",
    "accent": "#4A90D9",
    "accent_hover": "#5A9FE9",
    "accent_pressed": "#3A80C9",
    "success": "#4CAF50",
    "warning": "#FFA726",
    "error": "#F44336",
    "scrollbar_handle": "#3a3a3a",
    "scrollbar_handle_hover": "#4a4a4a",
    "splitter_handle": "#3a3a3a",
    "image_viewer_bg": "#1e1e1e",
    "radio_indicator_bg": "#2a2a2a",
    "radio_indicator_border": "#555",
    "group_title": "#aaa",
    "overlay_hint_bg": "rgba(30, 30, 30, 220)",
    "overlay_hint_text": "#CCCCCC",
    "overlay_size_bg": "rgba(30, 30, 30, 200)",
    "overlay_size_text": "#FFFFFF",
}

LIGHT = {
    "bg_primary": "#f5f5f5",
    "bg_secondary": "#ffffff",
    "bg_tertiary": "#e8e8e8",
    "bg_hover": "#ddd",
    "bg_pressed": "#ccc",
    "bg_statusbar": "#eee",
    "text_primary": "#333",
    "text_secondary": "#555",
    "text_muted": "#777",
    "text_dim": "#999",
    "text_very_dim": "#aaa",
    "border_primary": "#ddd",
    "border_secondary": "#ccc",
    "accent": "#4A90D9",
    "accent_hover": "#5A9FE9",
    "accent_pressed": "#3A80C9",
    "success": "#2E7D32",
    "warning": "#E65100",
    "error": "#C62828",
    "scrollbar_handle": "#ccc",
    "scrollbar_handle_hover": "#aaa",
    "splitter_handle": "#ccc",
    "image_viewer_bg": "#fafafa",
    "radio_indicator_bg": "#fff",
    "radio_indicator_border": "#999",
    "group_title": "#555",
    "overlay_hint_bg": "rgba(255, 255, 255, 220)",
    "overlay_hint_text": "#333",
    "overlay_size_bg": "rgba(255, 255, 255, 200)",
    "overlay_size_text": "#333",
}

THEMES = {"dark": DARK, "light": LIGHT}


def get_color(theme: str, key: str) -> str:
    """Return a single color value for the given theme."""
    return THEMES.get(theme, DARK).get(key, "#000")


def detect_system_theme() -> str:
    """Read Windows registry for the system app theme; fallback to dark."""
    import sys
    if sys.platform == "win32":
        import winreg
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            apps_use_light, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if apps_use_light else "dark"
        except Exception:
            return "dark"
    return "dark"


def resolve_theme(theme: str) -> str:
    """Resolve 'system' to a concrete theme name, pass through 'dark'/'light'."""
    if theme == "system":
        return detect_system_theme()
    return theme if theme in ("dark", "light") else "dark"


# ── Global QSS for MainWindow ───────────────────────────────────

def global_qss(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QMainWindow {{ background: {c("bg_primary")}; }}
        QWidget {{ background: {c("bg_primary")}; color: {c("text_primary")}; font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }}
        QToolBar {{ background: {c("bg_secondary")}; border-bottom: 1px solid {c("border_primary")}; border: none; spacing: 0; }}
        QSplitter {{ background: {c("bg_primary")}; }}
        QSplitter::handle {{ background: {c("splitter_handle")}; }}
        QScrollArea {{ background: transparent; border: none; }}
        QScrollBar:vertical {{
            background: {c("bg_primary")}; width: 8px; margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {c("scrollbar_handle")}; border-radius: 4px; min-height: 30px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {c("scrollbar_handle_hover")}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
        QScrollBar:horizontal {{
            background: {c("bg_primary")}; height: 8px; margin: 0;
        }}
        QScrollBar::handle:horizontal {{
            background: {c("scrollbar_handle")}; border-radius: 4px; min-width: 30px;
        }}
        QScrollBar::handle:horizontal:hover {{ background: {c("scrollbar_handle_hover")}; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        QStatusBar {{ background: {c("bg_statusbar")}; color: {c("text_muted")}; border-top: 1px solid {c("border_primary")}; font-size: 11px; }}
        #RecordCard {{
            background: {c("bg_secondary")}; border: 1px solid {c("border_primary")};
            border-radius: 6px;
        }}
        #RecordCard:hover {{ border-color: {c("border_secondary")}; }}
        #RecordContainer {{ background: transparent; }}
        #ImageViewer {{ background-color: {c("image_viewer_bg")}; border: none; }}
    """


# ── Component style functions ───────────────────────────────────

def btn_style(theme: str) -> str:
    """Small action buttons inside RecordCard (copy, delete, retry)."""
    c = lambda k: get_color(theme, k)
    return f"""
        QPushButton {{
            background: {c("bg_tertiary")}; color: {c("text_secondary")}; border: none;
            border-radius: 4px; padding: 2px 8px; font-size: 11px;
        }}
        QPushButton:hover {{ background: {c("bg_hover")}; }}
        QPushButton:pressed {{ background: {c("bg_pressed")}; }}
    """


def copy_all_style(theme: str) -> str:
    """The 'Copy All' button in the record list."""
    c = lambda k: get_color(theme, k)
    return f"""
        QPushButton {{
            background: {c("bg_tertiary")}; color: {c("accent")}; border: 1px solid {c("border_secondary")};
            border-radius: 6px; font-size: 13px; font-weight: bold;
        }}
        QPushButton:hover {{ background: {c("bg_hover")}; border-color: {c("accent")}; }}
        QPushButton:pressed {{ background: {c("bg_pressed")}; }}
    """


def toolbar_btn_style(theme: str) -> str:
    """Toolbar buttons (settings, copy all)."""
    c = lambda k: get_color(theme, k)
    return f"""
        QPushButton {{
            background: {c("bg_tertiary")}; color: {c("text_secondary")}; border: 1px solid {c("border_secondary")};
            border-radius: 5px; font-size: 12px;
        }}
        QPushButton:hover {{ background: {c("bg_hover")}; }}
        QPushButton:pressed {{ background: {c("bg_pressed")}; }}
    """


def combo_style(theme: str) -> str:
    """Language combo box."""
    c = lambda k: get_color(theme, k)
    return f"""
        QComboBox {{
            background: {c("bg_tertiary")}; color: {c("text_secondary")}; border: 1px solid {c("border_secondary")};
            border-radius: 5px; padding: 4px 8px; font-size: 12px;
        }}
        QComboBox:hover {{ border-color: {c("accent")}; }}
        QComboBox::drop-down {{ border: none; width: 20px; }}
        QComboBox QAbstractItemView {{
            background: {c("bg_tertiary")}; color: {c("text_secondary")}; selection-background-color: {c("accent")};
            border: 1px solid {c("border_secondary")}; outline: none;
        }}
    """


# ── Settings dialog style functions ─────────────────────────────

def dialog_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QDialog {{ background: {c("bg_secondary")}; }}
        QLabel {{ color: {c("text_secondary")}; font-size: 12px; }}
    """


def group_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QGroupBox {{
            color: {c("group_title")}; font-size: 12px; font-weight: bold;
            border: 1px solid {c("border_primary")}; border-radius: 6px;
            margin-top: 8px; padding-top: 14px;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin; left: 12px; padding: 0 4px;
        }}
        QGroupBox QLabel {{
            color: {c("text_secondary")}; font-size: 12px;
        }}
    """


def radio_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QRadioButton {{ color: {c("text_secondary")}; font-size: 12px; spacing: 4px; }}
        QRadioButton::indicator {{
            width: 14px; height: 14px;
            border: 2px solid {c("radio_indicator_border")}; border-radius: 7px;
            background: {c("radio_indicator_bg")};
        }}
        QRadioButton::indicator:checked {{
            border-color: {c("accent")};
            background: qradialgradient(cx:0.5, cy:0.5, radius:0.4,
                fx:0.5, fy:0.5, stop:0 {c("accent")}, stop:1 {c("radio_indicator_bg")});
        }}
        QRadioButton::indicator:hover {{ border-color: {c("text_muted")}; }}
    """


def check_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QCheckBox {{ color: {c("text_secondary")}; font-size: 12px; spacing: 6px; }}
        QCheckBox::indicator {{ width: 14px; height: 14px; }}
    """


def input_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QKeySequenceEdit {{
            background: {c("bg_tertiary")}; color: {c("text_primary")}; border: 1px solid {c("border_secondary")};
            border-radius: 4px; padding: 4px 8px; font-size: 12px; min-width: 120px;
        }}
        QKeySequenceEdit:focus {{ border-color: {c("accent")}; }}
    """


def primary_btn_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QPushButton {{
            background: {c("accent")}; color: #fff; border: none;
            border-radius: 5px; padding: 6px 20px; font-size: 12px; font-weight: bold;
        }}
        QPushButton:hover {{ background: {c("accent_hover")}; }}
        QPushButton:pressed {{ background: {c("accent_pressed")}; }}
    """


def secondary_btn_style(theme: str) -> str:
    c = lambda k: get_color(theme, k)
    return f"""
        QPushButton {{
            background: {c("bg_tertiary")}; color: {c("text_secondary")}; border: 1px solid {c("border_secondary")};
            border-radius: 5px; padding: 6px 16px; font-size: 12px;
        }}
        QPushButton:hover {{ background: {c("bg_hover")}; }}
        QPushButton:pressed {{ background: {c("bg_pressed")}; }}
    """
