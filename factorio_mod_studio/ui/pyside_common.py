"""Shared Qt widgets and helpers for the PySide6 interface."""

from pathlib import Path
import re
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPixmap, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QApplication, QLabel, QPlainTextEdit, QTextEdit

from ..core.generator import CodeGenerator
from ..core.themes import DEFAULT_THEME, normalize_theme, theme_colors


_STYLESHEET_TEMPLATE = Template("""
QWidget {
    background-color: $background;
    color: $text;
    font-family: Sans Serif;
    font-size: 14px;
}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTreeWidget {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 4px;
    padding: 5px;
    selection-background-color: $selection_background;
    selection-color: $selection_text;
}
QPlainTextEdit, QTextEdit {
    font-family: Monospace;
}
QPushButton {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 4px;
    padding: 7px 12px;
}
QPushButton:hover {
    background-color: $border;
    border-color: $accent;
}
QPushButton:pressed {
    background-color: $surface;
}
QPushButton#primaryButton {
    background-color: $primary;
    color: $accent_text;
    border-color: $accent;
}
QPushButton#dangerButton {
    background-color: $danger;
    color: $danger_text;
    border-color: $danger_border;
}
QTabWidget::pane {
    border: 1px solid $border;
    background-color: $background;
}
QTabBar::tab {
    background-color: $surface;
    color: $muted;
    padding: 9px 16px;
    border: 1px solid $border;
}
QTabBar::tab:selected {
    color: $accent;
    background-color: $surface_alt;
}
QListWidget::item, QTreeWidget::item {
    padding: 7px;
    border-bottom: 1px solid $surface_alt;
}
QListWidget::item:selected, QTreeWidget::item:selected {
    color: $accent;
    background-color: $selection_background;
}
QLabel#titleLabel {
    color: $accent;
    font-size: 22px;
    font-weight: bold;
}
QLabel#subtitleLabel, QLabel#mutedLabel {
    color: $muted;
}
QLabel#errorLabel {
    color: $error;
}
QScrollArea {
    border: none;
}
QSplitter::handle {
    background-color: $border;
    width: 3px;
}
QCheckBox {
    spacing: 8px;
}
""")


def stylesheet_for_theme(theme_id=DEFAULT_THEME):
    return _STYLESHEET_TEMPLATE.substitute(theme_colors(theme_id))


DARK_STYLESHEET = stylesheet_for_theme()


def current_theme():
    application = QApplication.instance()
    if application is not None:
        value = application.property("fms_theme")
        if value:
            return normalize_theme(value)
    return DEFAULT_THEME


class LuaHighlighter(QSyntaxHighlighter):
    def __init__(self, document, theme=None):
        super().__init__(document)
        self.theme = normalize_theme(theme or current_theme())
        self._configure_formats()

    def _configure_formats(self):
        colors = theme_colors(self.theme)
        keyword = QTextCharFormat()
        keyword.setForeground(QColor(colors["syntax_keyword"]))
        keyword.setFontWeight(QFont.Weight.Bold)
        string = QTextCharFormat()
        string.setForeground(QColor(colors["syntax_string"]))
        comment = QTextCharFormat()
        comment.setForeground(QColor(colors["syntax_comment"]))
        comment.setFontItalic(True)
        number = QTextCharFormat()
        number.setForeground(QColor(colors["syntax_number"]))
        self.keyword_format = keyword
        self.number_format = number
        self.rules = [
            (re.compile(r"\b(?:and|break|do|else|elseif|end|false|for|function|if|in|local|nil|not|or|repeat|return|then|true|until|while|data|require)\b"), keyword),
            (re.compile(r"\b\d+(?:\.\d+)?\b"), number),
        ]
        self.string_format = string
        self.comment_format = comment

    def set_theme(self, theme):
        normalized = normalize_theme(theme)
        if normalized == self.theme:
            return
        self.theme = normalized
        self._configure_formats()
        self.rehighlight()

    def highlightBlock(self, text):
        for pattern, text_format in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), text_format)
        for match in re.finditer(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', text):
            self.setFormat(match.start(), match.end() - match.start(), self.string_format)
        comment = re.search(r"--.*$", text)
        if comment:
            self.setFormat(comment.start(), len(text) - comment.start(), self.comment_format)


def resolve_project_path(project, value):
    if not value:
        return None
    clean = str(value).replace("\\", "/")
    prefix = f"__{project.name}/"
    if clean.startswith(prefix):
        clean = clean[len(prefix):]
    elif clean.startswith("__"):
        return None
    path = Path(clean).expanduser()
    if not path.is_absolute():
        path = project.path / path
    return path


def asset_pixmap(project, asset, max_size=128):
    try:
        config = CodeGenerator(project).prepare_config(asset)
    except Exception:
        config = asset.config
    value = config.get("icon_path") or asset.icon_path
    path = resolve_project_path(project, value)
    if path is None or not path.is_file():
        return QPixmap()
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return QPixmap()
    return pixmap.scaled(
        max_size,
        max_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def image_pixmap(project, value, max_size=256):
    path = resolve_project_path(project, value)
    if path is None or not path.is_file():
        return QPixmap()
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return QPixmap()
    return pixmap.scaled(
        max_size,
        max_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def issues_text(issues):
    if not issues:
        return "[OK] Aucun problème détecté"
    lines = []
    for issue in issues:
        severity = getattr(issue, "severity", "info")
        tag = {"error": "[ERROR]", "warning": "[WARN]", "ok": "[OK]"}.get(severity, "[INFO]")
        asset = getattr(issue, "asset", "")
        message = getattr(issue, "message", str(issue))
        lines.append(f"{tag} {asset}: {message}" if asset else f"{tag} {message}")
    return "\n".join(lines)


def plain_report(text):
    return re.sub(r"\[/?(?:bold|dim|yellow|red|green|cyan)\]", "", str(text))


class PixmapLabel(QLabel):
    def __init__(self, text="Image indisponible", theme=None):
        super().__init__(text)
        self.theme = normalize_theme(theme or current_theme())
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(180, 180)
        self.set_theme(self.theme)

    def set_theme(self, theme):
        self.theme = normalize_theme(theme)
        colors = theme_colors(self.theme)
        self.setStyleSheet(
            "QLabel { background-color: %s; border: 1px solid %s; "
            "color: %s; padding: 8px; }"
            % (colors["surface"], colors["border"], colors["muted"])
        )

    def show_pixmap(self, pixmap):
        if pixmap is None or pixmap.isNull():
            self.setPixmap(QPixmap())
            self.setText("Image indisponible")
            return
        self.setText("")
        self.setPixmap(pixmap)


def apply_theme(theme_id=DEFAULT_THEME):
    normalized = normalize_theme(theme_id)
    application = QApplication.instance()
    if application is None:
        return normalized
    application.setProperty("fms_theme", normalized)
    application.setStyleSheet(stylesheet_for_theme(normalized))
    for widget in application.allWidgets():
        if isinstance(widget, PixmapLabel):
            widget.set_theme(normalized)
        if isinstance(widget, (QPlainTextEdit, QTextEdit)):
            for highlighter in widget.document().findChildren(LuaHighlighter):
                highlighter.set_theme(normalized)
    return normalized
