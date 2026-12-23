"""Lua snippet browser dialog."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core.snippets import get_snippet, get_snippets, render_snippet, snippet_categories
from .pyside_common import LuaHighlighter


class SnippetsDialog(QDialog):
    def __init__(self, asset_name="", project_name="", parent=None):
        super().__init__(parent)
        self.asset_name = asset_name
        self.project_name = project_name
        self.selected_snippet = None
        self.selected_code = ""
        self.setWindowTitle("Bibliothèque de snippets Lua")
        self.resize(900, 650)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Catégorie"))
        self.category_combo = QComboBox()
        self.category_combo.setObjectName("snippets-category")
        for category in snippet_categories():
            self.category_combo.addItem(category, category)
        self.category_combo.currentIndexChanged.connect(self.reload_snippets)
        controls.addWidget(self.category_combo)
        controls.addStretch()
        layout.addLayout(controls)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("snippets-list")
        self.list_widget.currentItemChanged.connect(self.show_snippet)
        splitter.addWidget(self.list_widget)
        right_widget = QWidget()
        right = QVBoxLayout(right_widget)
        self.description = QLabel()
        self.description.setObjectName("snippets-description")
        self.description.setWordWrap(True)
        right.addWidget(self.description)
        self.code_edit = QPlainTextEdit()
        self.code_edit.setObjectName("snippets-code")
        self.code_edit.setReadOnly(True)
        self.highlighter = LuaHighlighter(self.code_edit.document())
        right.addWidget(self.code_edit)
        splitter.addWidget(right_widget)
        splitter.setSizes([300, 600])
        layout.addWidget(splitter, 1)
        buttons = QHBoxLayout()
        self.insert_button = QPushButton("Insérer le snippet")
        self.insert_button.setObjectName("snippets-insert")
        self.insert_button.clicked.connect(self.insert)
        buttons.addWidget(self.insert_button)
        close = QPushButton("Fermer")
        close.setObjectName("snippets-close")
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.reload_snippets()

    def reload_snippets(self, *args):
        self.list_widget.clear()
        category = self.category_combo.currentData()
        for snippet in get_snippets(category):
            item = QListWidgetItem(snippet["title"])
            item.setData(Qt.ItemDataRole.UserRole, snippet["id"])
            self.list_widget.addItem(item)
        if self.list_widget.count():
            self.list_widget.setCurrentRow(0)

    def show_snippet(self, item=None, previous=None):
        if item is None:
            return
        snippet_id = item.data(Qt.ItemDataRole.UserRole)
        if not snippet_id:
            return
        self.selected_snippet = get_snippet(snippet_id)
        self.description.setText(self.selected_snippet["description"])
        self.code_edit.setPlainText(
            render_snippet(self.selected_snippet, self.asset_name, self.project_name)
        )

    def insert(self):
        if self.selected_snippet is None:
            return
        self.selected_code = self.code_edit.toPlainText()
        self.accept()
