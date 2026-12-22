"""Shared Qt widgets and helpers for the PySide6 interface."""

from pathlib import Path
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPixmap, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QLabel

from ..core.generator import CodeGenerator


DARK_STYLESHEET = """
QWidget {
    background-color: #11151c;
    color: #e6edf3;
    font-family: Sans Serif;
    font-size: 14px;
}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTreeWidget {
    background-color: #1b2330;
    border: 1px solid #33415c;
    border-radius: 4px;
    padding: 5px;
    selection-background-color: #24324a;
    selection-color: #f0a35e;
}
QPlainTextEdit, QTextEdit {
    font-family: Monospace;
}
QPushButton {
    background-color: #24324a;
    border: 1px solid #33415c;
    border-radius: 4px;
    padding: 7px 12px;
}
QPushButton:hover {
    background-color: #33415c;
    border-color: #f0a35e;
}
QPushButton:pressed {
    background-color: #1b2330;
}
QPushButton#primaryButton {
    background-color: #9a5b2e;
    color: #fff4e8;
    border-color: #f0a35e;
}
QPushButton#dangerButton {
    background-color: #6e3038;
    border-color: #b85c68;
}
QTabWidget::pane {
    border: 1px solid #33415c;
    background-color: #11151c;
}
QTabBar::tab {
    background-color: #1b2330;
    color: #9aa7b8;
    padding: 9px 16px;
    border: 1px solid #33415c;
}
QTabBar::tab:selected {
    color: #f0a35e;
    background-color: #24324a;
}
QListWidget::item, QTreeWidget::item {
    padding: 7px;
    border-bottom: 1px solid #24324a;
}
QListWidget::item:selected, QTreeWidget::item:selected {
    color: #f0a35e;
    background-color: #24324a;
}
QLabel#titleLabel {
    color: #f0a35e;
    font-size: 22px;
    font-weight: bold;
}
QLabel#subtitleLabel, QLabel#mutedLabel {
    color: #9aa7b8;
}
QLabel#errorLabel {
    color: #ff7b72;
}
QScrollArea {
    border: none;
}
QSplitter::handle {
    background-color: #33415c;
    width: 3px;
}
QCheckBox {
    spacing: 8px;
}
"""


class LuaHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        keyword = QTextCharFormat()
        keyword.setForeground(QColor("#ff7b72"))
        keyword.setFontWeight(QFont.Weight.Bold)
        string = QTextCharFormat()
        string.setForeground(QColor("#a5d6a7"))
        comment = QTextCharFormat()
        comment.setForeground(QColor("#7d8590"))
        comment.setFontItalic(True)
        number = QTextCharFormat()
        number.setForeground(QColor("#79c0ff"))
        self.rules = [
            (re.compile(r"\b(?:and|break|do|else|elseif|end|false|for|function|if|in|local|nil|not|or|repeat|return|then|true|until|while|data|require)\b"), keyword),
            (re.compile(r"\b\d+(?:\.\d+)?\b"), number),
        ]
        self.string_format = string
        self.comment_format = comment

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
    def __init__(self, text="Image indisponible"):
        super().__init__(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(180, 180)
        self.setStyleSheet(
            "QLabel { background-color: #1b2330; border: 1px solid #33415c; "
            "color: #9aa7b8; padding: 8px; }"
        )

    def show_pixmap(self, pixmap):
        if pixmap is None or pixmap.isNull():
            self.setPixmap(QPixmap())
            self.setText("Image indisponible")
            return
        self.setText("")
        self.setPixmap(pixmap)
