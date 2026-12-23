"""Shared crafting-category combo boxes and project option dialog."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ..core.crafting import (
    add_project_crafting_category,
    crafting_category_options,
    normalize_crafting_category,
    project_crafting_categories,
    scan_base_crafting_categories,
)


class CraftingCategoryComboBox(QComboBox):
    textChanged = Signal(str)

    def __init__(self, multiple=False, parent=None):
        super().__init__(parent)
        self.multiple = multiple
        self._last_text = ""
        self._multiple_text = ""
        self._options = []
        self._selected_option = ""
        self._handling = False
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.currentTextChanged.connect(self._handle_text)
        self.editTextChanged.connect(self._handle_text)

    def _handle_text(self, text):
        if self._handling:
            return
        if not self.multiple:
            if text != self._last_text:
                self._last_text = text
                self.textChanged.emit(text)
            return
        entries = [entry.strip() for entry in self._multiple_text.split(",") if entry.strip()]
        if text in self._options:
            self._selected_option = text
        if text == self._multiple_text:
            self._last_text = text
            return
        if text in self._options and text != self._multiple_text:
            if text not in entries:
                entries.append(text)
            self._set_multiple_text(", ".join(entries), emit=True)
        elif text in entries and self._multiple_text:
            self._set_multiple_text(self._multiple_text, emit=False)
        else:
            self._selected_option = ""
            self._set_multiple_text(text, emit=True)

    def _set_multiple_text(self, text, emit=True):
        previous = self._multiple_text
        self._handling = True
        self.setEditText(text)
        self._handling = False
        self._multiple_text = text
        self._last_text = text
        if emit and text != previous:
            self.textChanged.emit(text)

    def text(self):
        return self._multiple_text if self.multiple else self.currentText()

    def setText(self, text):
        text = str(text or "")
        if self.multiple:
            self._selected_option = ""
            self._set_multiple_text(text)
            return
        index = self.findText(text)
        if index < 0:
            self.addItem(text, text)
            index = self.count() - 1
        self.setCurrentIndex(index)
        if self.currentText() != text:
            self.setEditText(text)

    def set_categories(self, categories, current=""):
        self._options = list(categories)
        self._selected_option = ""
        self.blockSignals(True)
        self.clear()
        for category in self._options:
            self.addItem(category, category)
        self.blockSignals(False)
        self._handling = True
        if current:
            if self.multiple:
                self.setEditText(current)
            elif self.findText(current) >= 0:
                self.setCurrentIndex(self.findText(current))
            else:
                self.addItem(current, current)
                self.setCurrentIndex(self.count() - 1)
        self._handling = False
        self._multiple_text = current if self.multiple else self._multiple_text
        self._last_text = self.text()

    def selected_value(self):
        if self.multiple and self._selected_option:
            return self._selected_option
        index = self.currentIndex()
        if index >= 0 and self.currentText() == self.itemText(index):
            return self.itemData(index) or self.currentText()
        return self.currentText()

    def append_text(self, value):
        value = str(value or "").strip()
        if not self.multiple:
            self.setText(value)
            return
        if "," in value:
            self._selected_option = ""
            self._set_multiple_text(value)
            return
        entries = [entry.strip() for entry in self._multiple_text.split(",") if entry.strip()]
        if value and value not in entries:
            entries.append(value)
        self._set_multiple_text(", ".join(entries))


class CraftingCategoryDialog(QDialog):
    def __init__(self, project, preferences, parent=None):
        super().__init__(parent)
        self.project = project
        self.preferences = preferences
        self.base_categories = scan_base_crafting_categories(
            preferences.factorio_data_folder
        )
        self.options = crafting_category_options(project, preferences)
        self.project_categories = project_crafting_categories(project)
        self.result_category = ""
        self.setWindowTitle("Ajouter une catégorie de craft")
        self.resize(520, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Catégories du jeu de base, puis catégories du projet :"))
        self.options_list = QListWidget()
        self.options_list.setObjectName("crafting-options")
        for category in self.base_categories:
            self._add_option(category, "jeu de base")
        for category in self.project_categories:
            if category not in self.base_categories:
                self._add_option(category, "projet")
        layout.addWidget(self.options_list)
        self.status = QLabel()
        self.status.setObjectName("crafting-status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("crafting-name")
        self.name_edit.setPlaceholderText("Nouvelle catégorie, ex. mon-usine")
        self.name_edit.returnPressed.connect(self.add_category)
        row.addWidget(self.name_edit)
        self.add_button = QPushButton("Ajouter l’option")
        self.add_button.setObjectName("crafting-add")
        self.add_button.clicked.connect(self.add_category)
        row.addWidget(self.add_button)
        layout.addLayout(row)
        cancel = QPushButton("Fermer")
        cancel.setObjectName("crafting-cancel")
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)

    def _add_option(self, category, source):
        item = QListWidgetItem(f"{category}  [{source}]")
        item.setData(Qt.ItemDataRole.UserRole, category)
        item.setData(Qt.ItemDataRole.UserRole + 1, source)
        self.options_list.addItem(item)

    def add_category(self):
        clean = normalize_crafting_category(self.name_edit.text())
        if not clean:
            self.status.setText("Renseigne un nom de catégorie.")
            return None
        if clean in self.options:
            self.status.setText(f"La catégorie '{clean}' est déjà disponible.")
            return None
        try:
            add_project_crafting_category(self.project, clean)
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return None
        self.result_category = clean
        self.accept()
        return clean
