"""Integrated offline guide window for the PySide6 interface."""

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from ..core.guide import guide_sections


class GuideDialog(QDialog):
    def __init__(self, language="en", parent=None, title="Guide", close_text="Close"):
        super().__init__(parent)
        self.sections = guide_sections(language)
        self.setWindowTitle(title)
        self.resize(900, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(title))
        columns = QHBoxLayout()
        self.section_list = QListWidget()
        self.section_list.setObjectName("guide-sections")
        self.section_list.setMaximumWidth(260)
        self.content = QTextBrowser()
        self.content.setObjectName("guide-content")
        for section in self.sections:
            self.section_list.addItem(section["title"])
        self.section_list.currentRowChanged.connect(self.show_section)
        columns.addWidget(self.section_list)
        columns.addWidget(self.content)
        layout.addLayout(columns)
        close = QPushButton(close_text)
        close.setObjectName("guide-close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        if self.sections:
            self.section_list.setCurrentRow(0)
            self.show_section(0)

    def show_section(self, row):
        if 0 <= row < len(self.sections):
            self.content.setPlainText(self.sections[row]["content"])
