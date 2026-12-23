"""Visual editor for recipe and technology list fields."""

from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core.factorio_assets import FactorioAssetIndex
from ..core.visual import (
    add_visual_entry,
    format_visual_entries,
    move_visual_entry,
    parse_visual_entries,
    visual_entry_label,
    visual_field_kind,
)
from .pyside_common import PixmapLabel


class _AssetListWidget(QListWidget):
    def mimeData(self, items):
        if not items:
            return None
        mime = QMimeData()
        mime.setText(str(items[0].data(Qt.ItemDataRole.UserRole) or items[0].text()))
        return mime


class _EntryListWidget(QListWidget):
    def __init__(self, dialog):
        super().__init__()
        self.dialog = dialog

    def dropEvent(self, event):
        text = event.mimeData().text().strip()
        if not text:
            event.ignore()
            return
        self.dialog.add_asset_name(text.splitlines()[0])
        event.accept()


class VisualEntriesDialog(QDialog):
    def __init__(self, preferences, field_key, text="", parent=None):
        super().__init__(parent)
        self.preferences = preferences
        self.field_key = field_key
        self.kind = visual_field_kind(field_key)
        self.initial_text = text
        self.initial_error = ""
        try:
            self.entries = parse_visual_entries(field_key, text)
        except ValueError as error:
            self.entries = []
            self.initial_error = str(error)
        self.assets = []
        self._visible = {}
        self.selected_asset = None
        self.result_text = ""
        self.setWindowTitle(f"Éditeur visuel — {field_key}")
        self.resize(1050, 700)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("visual-search")
        self.search_edit.setPlaceholderText("Rechercher un asset...")
        self.search_edit.textChanged.connect(self.refresh_assets)
        controls.addWidget(self.search_edit)
        self.type_combo = QComboBox()
        self.type_combo.setObjectName("visual-type")
        wanted = {"amounts": "item", "names": "technology", "effects": "recipe"}[self.kind]
        self.type_combo.addItem("Tous", "all")
        self.type_combo.addItem(wanted.capitalize(), wanted)
        self.type_combo.currentIndexChanged.connect(self.refresh_assets)
        controls.addWidget(self.type_combo)
        reload_button = QPushButton("Recharger")
        reload_button.setObjectName("visual-reload")
        reload_button.clicked.connect(self.load_assets)
        controls.addWidget(reload_button)
        layout.addLayout(controls)
        self.status = QLabel()
        self.status.setObjectName("visual-status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("Assets du jeu de base"))
        self.asset_list = _AssetListWidget()
        self.asset_list.setObjectName("visual-assets")
        self.asset_list.setDragEnabled(True)
        self.asset_list.setDragDropMode(QAbstractItemView.DragOnly)
        self.asset_list.currentItemChanged.connect(self.show_asset)
        self.asset_list.itemDoubleClicked.connect(lambda item: self.add_asset_name(item.data(Qt.ItemDataRole.UserRole)))
        left_layout.addWidget(self.asset_list)
        self.preview = PixmapLabel("Sélectionne un asset")
        self.preview.setObjectName("visual-preview")
        left_layout.addWidget(self.preview)
        self.preview_name = QLabel()
        self.preview_name.setWordWrap(True)
        left_layout.addWidget(self.preview_name)
        splitter.addWidget(left)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Entrées de la configuration"))
        self.entry_list = _EntryListWidget(self)
        self.entry_list.setObjectName("visual-entries")
        self.entry_list.setAcceptDrops(True)
        self.entry_list.setDropIndicatorShown(True)
        right_layout.addWidget(self.entry_list)
        quantity_row = QHBoxLayout()
        quantity_row.addWidget(QLabel("Quantité"))
        self.quantity = QSpinBox()
        self.quantity.setObjectName("visual-quantity")
        self.quantity.setRange(1, 1000000)
        self.quantity.setValue(1)
        self.quantity.valueChanged.connect(self.change_quantity)
        quantity_row.addWidget(self.quantity)
        quantity_row.addStretch()
        right_layout.addLayout(quantity_row)
        entry_buttons = QHBoxLayout()
        self.add_button = QPushButton("Ajouter")
        self.add_button.setObjectName("visual-add")
        self.add_button.clicked.connect(self.add_selected)
        entry_buttons.addWidget(self.add_button)
        self.remove_button = QPushButton("Retirer")
        self.remove_button.setObjectName("visual-remove")
        self.remove_button.clicked.connect(self.remove_selected)
        entry_buttons.addWidget(self.remove_button)
        up_button = QPushButton("Monter")
        up_button.setObjectName("visual-up")
        up_button.clicked.connect(lambda: self.move_selected(-1))
        entry_buttons.addWidget(up_button)
        down_button = QPushButton("Descendre")
        down_button.setObjectName("visual-down")
        down_button.clicked.connect(lambda: self.move_selected(1))
        entry_buttons.addWidget(down_button)
        right_layout.addLayout(entry_buttons)
        splitter.addWidget(right)
        splitter.setSizes([500, 500])
        layout.addWidget(splitter, 1)
        manual_row = QHBoxLayout()
        self.manual_edit = QLineEdit()
        self.manual_edit.setObjectName("visual-manual-name")
        self.manual_edit.setPlaceholderText("Ou saisis un nom manuellement...")
        self.manual_edit.returnPressed.connect(self.add_manual)
        manual_row.addWidget(self.manual_edit)
        manual_button = QPushButton("Ajouter le nom")
        manual_button.setObjectName("visual-manual-add")
        manual_button.clicked.connect(self.add_manual)
        manual_row.addWidget(manual_button)
        layout.addLayout(manual_row)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("visual-save")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName("visual-cancel")
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.load_assets()
        self.refresh_entries()
        if self.initial_error:
            self.status.setText(self.initial_error)

    def load_assets(self):
        self.assets = []
        folder = self.preferences.factorio_data_folder
        if not folder:
            self.status.setText(
                "Aucun dossier Factorio configuré. Tu peux toujours saisir des noms manuellement."
            )
        else:
            try:
                self.assets = FactorioAssetIndex(folder).scan()
                self.status.clear()
            except (OSError, ValueError) as error:
                self.status.setText(str(error))
        self.refresh_assets()

    def refresh_assets(self, *args):
        self.asset_list.clear()
        self._visible = {}
        query = self.search_edit.text().strip().lower()
        selected_type = self.type_combo.currentData()
        wanted = {"amounts": "item", "names": "technology", "effects": "recipe"}[self.kind]
        for asset in self.assets:
            if asset.asset_type != wanted:
                continue
            if selected_type != "all" and asset.asset_type != selected_type:
                continue
            if query and query not in asset.name.lower():
                continue
            key = f"{asset.asset_type}:{asset.name}"
            self._visible[key] = asset
            item = QListWidgetItem(f"{asset.name}  [{asset.asset_type}]")
            item.setData(Qt.ItemDataRole.UserRole, asset.name)
            item.setData(Qt.ItemDataRole.UserRole + 1, key)
            if asset.icon_path and asset.icon_path.is_file():
                item.setIcon(QIcon(str(asset.icon_path)))
            self.asset_list.addItem(item)

    def show_asset(self, item=None, previous=None):
        if item is None:
            return
        asset = self._visible.get(item.data(Qt.ItemDataRole.UserRole + 1))
        if asset is None:
            return
        self.selected_asset = asset
        pixmap = QPixmap()
        if asset.icon_path and asset.icon_path.is_file():
            pixmap = QPixmap(str(asset.icon_path))
        self.preview.show_pixmap(
            pixmap.scaled(160, 160, Qt.AspectRatioMode.KeepAspectRatio)
            if not pixmap.isNull() else pixmap
        )
        self.preview_name.setText(f"{asset.name}\n{asset.source_path}")

    def add_selected(self):
        if self.selected_asset is None:
            self.status.setText("Sélectionne d'abord un asset ou saisis un nom manuel.")
            return
        self.add_asset_name(self.selected_asset.name)

    def add_asset_name(self, name):
        try:
            added = add_visual_entry(
                self.entries, self.kind, str(name), self.quantity.value()
            )
        except (TypeError, ValueError) as error:
            self.status.setText(str(error))
            return
        self.refresh_entries()
        self.status.setText(
            "Entrée ajoutée." if added else "Entrée existante mise à jour."
        )

    def add_manual(self):
        name = self.manual_edit.text().strip()
        if not name:
            self.status.setText("Renseigne un nom avant d'ajouter.")
            return
        self.add_asset_name(name)
        self.manual_edit.clear()

    def selected_index(self):
        item = self.entry_list.currentItem()
        if item is None:
            return -1
        return int(item.data(Qt.ItemDataRole.UserRole))

    def refresh_entries(self, select=None):
        self.entry_list.clear()
        for index, entry in enumerate(self.entries):
            item = QListWidgetItem(visual_entry_label(entry, self.kind))
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.entry_list.addItem(item)
        if select is not None and self.entry_list.count():
            self.entry_list.setCurrentRow(max(0, min(select, self.entry_list.count() - 1)))
        index = self.selected_index()
        if index >= 0 and self.kind == "amounts":
            self.quantity.blockSignals(True)
            self.quantity.setValue(int(self.entries[index].get("amount", 1)))
            self.quantity.blockSignals(False)

    def change_quantity(self, value):
        index = self.selected_index()
        if index < 0 or self.kind != "amounts":
            return
        self.entries[index]["amount"] = value
        self.refresh_entries(select=index)

    def remove_selected(self):
        index = self.selected_index()
        if index < 0:
            self.status.setText("Sélectionne une entrée à retirer.")
            return
        self.entries.pop(index)
        self.refresh_entries(select=min(index, len(self.entries) - 1))

    def move_selected(self, offset):
        index = self.selected_index()
        if index < 0:
            return
        move_visual_entry(self.entries, index, offset)
        self.refresh_entries(select=index + offset)

    def save(self):
        if self.initial_error and not self.entries:
            self.result_text = self.initial_text
        else:
            self.result_text = format_visual_entries(self.field_key, self.entries)
        self.accept()
