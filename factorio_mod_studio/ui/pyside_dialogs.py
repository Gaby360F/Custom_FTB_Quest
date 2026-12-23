"""PySide6 dialogs for projects, assets, preferences and base-game assets."""

from pathlib import Path
import shutil

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core.assets import AssetDetector
from ..core.base_templates import create_base_item_template
from ..core.factorio_assets import FactorioAssetIndex
from ..core.fieldspec import DESCRIPTION_TYPES, FIELD_SPECS, build_config
from ..core.generator import CodeGenerator, create_asset
from ..core.i18n import LANGUAGE_NAMES, TranslationManager
from ..core.preferences import StudioPreferences
from ..core.project import create_project, sanitize_name
from ..core.validator import validate_asset
from .pyside_common import LuaHighlighter, PixmapLabel, issues_text


ASSET_TYPE_LABELS = {
    "item": "📦 Item",
    "tool": "🔧 Outil",
    "item_group": "🗂️ Groupe d'items",
    "recipe": "⚗️ Recette",
    "technology": "🔬 Technologie",
    "entity": "🏭 Entité / Machine",
    "enemy": "👹 Monstre",
}


def _warning(parent, message):
    QMessageBox.warning(parent, "Factorio Mod Studio", str(message))


def _button_box(parent, save_text="Save"):
    box = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
        parent=parent,
    )
    box.button(QDialogButtonBox.StandardButton.Save).setText(save_text)
    box.button(QDialogButtonBox.StandardButton.Save).setObjectName("dialog-save")
    box.button(QDialogButtonBox.StandardButton.Cancel).setObjectName("dialog-cancel")
    return box


def _relative_image(project, selected):
    path = Path(selected).expanduser()
    try:
        return path.relative_to(project.path).as_posix()
    except ValueError:
        destination = project.path / "graphics" / "icons"
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / path.name
        if path.resolve() != target.resolve():
            shutil.copy2(path, target)
        return target.relative_to(project.path).as_posix()


class NewProjectDialog(QDialog):
    def __init__(self, projects_root, parent=None):
        super().__init__(parent)
        self.projects_root = Path(projects_root)
        self.created_project = None
        self.setWindowTitle("Nouveau projet Factorio")
        self.resize(560, 360)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("np-name")
        self.title_edit = QLineEdit()
        self.title_edit.setObjectName("np-title")
        self.author_edit = QLineEdit()
        self.author_edit.setObjectName("np-author")
        self.description_edit = QLineEdit()
        self.description_edit.setObjectName("np-description")
        form.addRow("Nom interne *", self.name_edit)
        form.addRow("Titre", self.title_edit)
        form.addRow("Auteur", self.author_edit)
        form.addRow("Description", self.description_edit)
        layout.addLayout(form)
        layout.addWidget(QLabel("Le dossier du mod et les fichiers Factorio seront créés automatiquement."))
        self.buttons = _button_box(self, "Create")
        self.buttons.setObjectName("np-buttons")
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self.create)
        self.buttons.rejected.connect(self.reject)

    def create(self):
        name = sanitize_name(self.name_edit.text())
        if not name:
            _warning(self, "Renseigne un nom de projet valide.")
            return
        if (self.projects_root / name).exists():
            _warning(self, f"Le projet '{name}' existe déjà.")
            return
        try:
            self.created_project = create_project(
                self.projects_root,
                name,
                title=self.title_edit.text().strip() or self.name_edit.text().strip(),
                author=self.author_edit.text().strip(),
                description=self.description_edit.text().strip(),
            )
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.accept()


class AddAssetDialog(QDialog):
    def __init__(self, project, preferences=None, parent=None):
        super().__init__(parent)
        self.project = project
        self.preferences = preferences or StudioPreferences()
        self.created_asset = None
        self.fields = {}
        self._template_extra = {}
        self._retired_widgets = []
        self.highlighters = []
        self.setWindowTitle(f"Ajouter un asset — {project.name}")
        self.resize(760, 720)
        layout = QVBoxLayout(self)
        common = QFormLayout()
        self.type_combo = QComboBox()
        self.type_combo.setObjectName("aa-type")
        for key, label in ASSET_TYPE_LABELS.items():
            self.type_combo.addItem(label, key)
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("aa-name")
        self.locale_edit = QLineEdit()
        self.locale_edit.setObjectName("aa-locale")
        self.description_edit = QLineEdit()
        self.description_edit.setObjectName("aa-description")
        self.icon_edit = QLineEdit()
        self.icon_edit.setObjectName("aa-icon")
        icon_row = QHBoxLayout()
        icon_row.addWidget(self.icon_edit)
        self.icon_browse = QPushButton("Parcourir")
        self.icon_browse.setObjectName("aa-icon-browse")
        self.icon_browse.clicked.connect(self.browse_icon)
        icon_row.addWidget(self.icon_browse)
        common.addRow("Type *", self.type_combo)
        common.addRow("Nom interne *", self.name_edit)
        common.addRow("Nom affiché", self.locale_edit)
        common.addRow("Description", self.description_edit)
        common.addRow("Icône / image", icon_row)
        layout.addLayout(common)

        detected_row = QHBoxLayout()
        self.detected_combo = QComboBox()
        self.detected_combo.setObjectName("aa-detected")
        for info in AssetDetector(project.path).scan():
            self.detected_combo.addItem(info["path"], info["path"])
        detected_row.addWidget(self.detected_combo)
        self.detected_button = QPushButton("Utiliser le fichier")
        self.detected_button.setObjectName("aa-use-detected")
        self.detected_button.clicked.connect(self.use_detected)
        detected_row.addWidget(self.detected_button)
        layout.addLayout(detected_row)

        self.base_button = QPushButton("Assets du jeu de base")
        self.base_button.setObjectName("aa-base")
        self.base_button.clicked.connect(self.open_base_assets)
        layout.addWidget(self.base_button)
        self.template_button = QPushButton("Template item du jeu de base")
        self.template_button.setObjectName("aa-template-base")
        self.template_button.clicked.connect(self.open_base_template)
        layout.addWidget(self.template_button)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.dynamic_widget = QWidget()
        self.dynamic_form = QFormLayout(self.dynamic_widget)
        self.scroll.setWidget(self.dynamic_widget)
        layout.addWidget(self.scroll)
        self.buttons = _button_box(self, "Add asset")
        self.buttons.setObjectName("aa-buttons")
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        self.type_combo.currentIndexChanged.connect(self.rebuild_fields)
        self.rebuild_fields()

    def rebuild_fields(self):
        while self.dynamic_form.count():
            item = self.dynamic_form.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                self._retired_widgets.append(widget)
        self.fields = {}
        self._template_extra = {}
        asset_type = self.type_combo.currentData()
        self.base_button.setVisible(asset_type in {"recipe", "technology"})
        self.template_button.setVisible(asset_type in {"item", "tool"})
        for spec in FIELD_SPECS.get(asset_type, []):
            key = spec["key"]
            kind = spec["kind"]
            if kind == "bool":
                editor = QCheckBox()
                editor.setChecked(bool(spec.get("default", False)))
            elif kind == "code":
                editor = QPlainTextEdit()
                editor.setPlainText(str(spec.get("default", "")))
                editor.setMaximumHeight(120)
                self.highlighters.append(LuaHighlighter(editor.document()))
            else:
                editor = QLineEdit(str(spec.get("default", "")))
                if spec.get("placeholder"):
                    editor.setPlaceholderText(spec["placeholder"])
            editor.setObjectName(f"aa-{key}")
            self.fields[key] = editor
            self.dynamic_form.addRow(spec["label"], editor)
            if kind in {"text", "int", "float", "names", "amounts", "loot", "effects"} and key.endswith("path"):
                browse = QPushButton("Parcourir")
                browse.setObjectName(f"aa-{key}-browse")
                browse.clicked.connect(lambda checked=False, field=key: self.browse_field(field))
                self.dynamic_form.addRow("", browse)

    def browse_icon(self):
        selected, _ = QFileDialog.getOpenFileName(
            self, "Choisir une image", str(self.project.path), "Images (*.png *.jpg *.jpeg *.webp)"
        )
        if selected:
            self.icon_edit.setText(_relative_image(self.project, selected))

    def browse_field(self, key):
        selected, _ = QFileDialog.getOpenFileName(
            self, "Choisir une image", str(self.project.path), "Images (*.png *.jpg *.jpeg *.webp)"
        )
        if selected:
            self.fields[key].setText(_relative_image(self.project, selected))

    def use_detected(self):
        path = self.detected_combo.currentData()
        if path:
            self.icon_edit.setText(path)

    def open_base_assets(self):
        dialog = BaseAssetsDialog(self.preferences, target_fields=True, parent=self)
        asset_type = self.type_combo.currentData()
        preferred_target = "unit_ingredients" if asset_type == "technology" else "ingredients"
        dialog.target_combo.setCurrentIndex(dialog.target_combo.findData(preferred_target))
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_asset:
            target = dialog.selected_target
            editor = self.fields.get(target)
            if editor is not None:
                value = f"{dialog.selected_asset.name}:1"
                editor.setText(f"{editor.text().strip()}, {value}" if editor.text().strip() else value)

    def open_base_template(self):
        dialog = BaseAssetsDialog(
            self.preferences, parent=self, template_only=True
        )
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_asset:
            self.apply_base_template(dialog.selected_asset)

    def apply_base_template(self, asset):
        template = create_base_item_template(
            self.project, asset, self.name_edit.text().strip() or asset.name
        )
        self.icon_edit.setText(template.icon_path)
        self._template_extra = dict(template.config.get("extra_fields", {}))
        for key, value in template.config.items():
            if key == "extra_fields" or key not in self.fields:
                continue
            editor = self.fields[key]
            if isinstance(editor, QCheckBox):
                editor.setChecked(bool(value))
            elif isinstance(editor, QPlainTextEdit):
                editor.setPlainText(str(value))
            else:
                if isinstance(value, list):
                    value = ", ".join(str(entry) for entry in value)
                editor.setText(str(value))
        return template

    def save(self):
        name = self.name_edit.text().strip()
        if not name:
            _warning(self, "Renseigne un nom d'asset.")
            return
        safe_name = name.lower().replace(" ", "-").replace("_", "-")
        if any(asset.name == safe_name for asset in self.project.assets):
            _warning(self, f"L'asset '{safe_name}' existe déjà.")
            return
        asset_type = self.type_combo.currentData()
        values = {}
        for key, editor in self.fields.items():
            if isinstance(editor, QCheckBox):
                values[key] = editor.isChecked()
            elif isinstance(editor, QPlainTextEdit):
                values[key] = editor.toPlainText()
            else:
                values[key] = editor.text()
        try:
            config = build_config(asset_type, values)
            if self._template_extra:
                config.setdefault("extra_fields", {}).update(self._template_extra)
            if asset_type in DESCRIPTION_TYPES:
                config["description"] = self.description_edit.text().strip()
            self.created_asset = create_asset(
                self.project,
                asset_type,
                name,
                locale_name=self.locale_edit.text().strip(),
                icon_path=self.icon_edit.text().strip(),
                config=config,
            )
        except (OSError, ValueError, TypeError) as error:
            _warning(self, error)
            return
        self.accept()


class AssetDetailDialog(QDialog):
    def __init__(self, project, asset, parent=None):
        super().__init__(parent)
        self.project = project
        self.asset = asset
        self.deleted = False
        self.setWindowTitle(f"{asset.locale_name or asset.name} — code Lua")
        self.resize(850, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{asset.locale_name or asset.name}  [{asset.asset_type}]"))
        self.code_edit = QPlainTextEdit()
        self.code_edit.setObjectName("ad-code")
        self.code_edit.setReadOnly(True)
        self.code_edit.setPlainText(CodeGenerator(project).preview_asset_lua(asset))
        self.highlighter = LuaHighlighter(self.code_edit.document())
        layout.addWidget(self.code_edit)
        row = QHBoxLayout()
        self.copy_button = QPushButton("Copy code")
        self.copy_button.setObjectName("ad-copy")
        self.copy_button.clicked.connect(self.copy_code)
        self.test_button = QPushButton("Tester")
        self.test_button.setObjectName("ad-test")
        self.test_button.clicked.connect(self.test_asset)
        self.viewer_button = QPushButton("Viewer")
        self.viewer_button.setObjectName("ad-viewer")
        self.viewer_button.clicked.connect(self.open_viewer)
        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("ad-delete")
        self.delete_button.setProperty("class", "dangerButton")
        self.delete_button.clicked.connect(self.delete_asset)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.reject)
        for button in (self.copy_button, self.test_button, self.viewer_button, self.delete_button, close_button):
            row.addWidget(button)
        layout.addLayout(row)

    def copy_code(self):
        QGuiApplication.clipboard().setText(self.code_edit.toPlainText())

    def test_asset(self):
        ReportDialog("Validation graphique", issues_text(validate_asset(self.project, self.asset)), self).exec()

    def open_viewer(self):
        from .pyside_tools import AssetViewerDialog

        AssetViewerDialog(self.project, self.asset, self).exec()

    def delete_asset(self):
        answer = QMessageBox.question(
            self,
            "Supprimer l'asset",
            f"Supprimer '{self.asset.locale_name or self.asset.name}' ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.project.remove_asset(self.asset.id)
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.deleted = True
        self.accept()


class PreferencesDialog(QDialog):
    def __init__(self, preferences, settings_path, parent=None, translator=None):
        super().__init__(parent)
        self.preferences = preferences
        self.settings_path = Path(settings_path)
        self.translator = translator or TranslationManager(preferences.language)
        self._initial_language = preferences.language
        self.saved = False
        self.language_changed = False
        self.setWindowTitle(self.tr("preferences.title"))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.language_combo = QComboBox()
        self.language_combo.setObjectName("preferences-language")
        for code in self.translator.available_languages:
            label = LANGUAGE_NAMES.get(code, code)
            self.language_combo.addItem(f"{label} ({code})", code)
        language_index = self.language_combo.findData(preferences.language)
        if language_index >= 0:
            self.language_combo.setCurrentIndex(language_index)
        form.addRow(self.tr("preferences.language"), self.language_combo)
        self.folder_edit = QLineEdit(preferences.factorio_data_folder)
        self.folder_edit.setObjectName("preferences-folder")
        row = QHBoxLayout()
        row.addWidget(self.folder_edit)
        browse = QPushButton(self.tr("preferences.browse"))
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        form.addRow(self.tr("preferences.factorio_folder"), row)
        layout.addLayout(form)
        layout.addWidget(QLabel(self.tr("preferences.examples")))
        self.status = QLabel()
        self.status.setObjectName("preferences-status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        test_button = QPushButton(self.tr("preferences.verify"))
        test_button.setObjectName("preferences-test")
        test_button.clicked.connect(self.test_folder)
        self.buttons = _button_box(self, self.tr("preferences.save"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.tr("preferences.cancel"))
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        row.addWidget(test_button)
        row.addWidget(self.buttons)
        layout.addLayout(row)

    def tr(self, key, **values):
        return self.translator.tr(key, **values)

    def browse(self):
        selected = QFileDialog.getExistingDirectory(
            self, self.tr("preferences.factorio_folder"), self.folder_edit.text()
        )
        if selected:
            self.folder_edit.setText(selected)

    def test_folder(self):
        folder = self.folder_edit.text().strip()
        if not folder:
            self.status.setText(self.tr("preferences.folder_required"))
            return
        try:
            assets = FactorioAssetIndex(Path(folder).expanduser()).scan()
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        items = sum(asset.asset_type == "item" for asset in assets)
        self.status.setText(self.tr(
            "preferences.assets_indexed", count=len(assets), items=items, folder=folder
        ))

    def save(self):
        self.preferences.factorio_data_folder = self.folder_edit.text().strip()
        self.preferences.language = self.language_combo.currentData() or self.preferences.language
        self.language_changed = self.preferences.language != self._initial_language
        try:
            self.preferences.save(self.settings_path)
        except OSError as error:
            _warning(self, error)
            return
        self.saved = True
        self.accept()


class BaseAssetsDialog(QDialog):
    def __init__(self, preferences, target_fields=False, parent=None, translator=None,
                 template_only=False):
        super().__init__(parent)
        self.preferences = preferences
        self.translator = translator or TranslationManager(preferences.language)
        self.target_fields = target_fields
        self.template_only = template_only
        self.assets = []
        self._visible = {}
        self.selected_asset = None
        self.selected_target = "ingredients"
        self.setWindowTitle(self.tr("base.template_title" if template_only else "base.title"))
        self.resize(900, 650)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("base-search")
        self.search_edit.setPlaceholderText(self.tr("base.search_placeholder"))
        self.search_edit.textChanged.connect(self.refresh_list)
        controls.addWidget(self.search_edit)
        self.type_combo = QComboBox()
        self.type_combo.setObjectName("base-type")
        for label_key, key in (
            ("base.type_items", "item"),
            ("base.type_recipes", "recipe"),
            ("base.type_technologies", "technology"),
            ("base.type_entities", "entity"),
            ("base.type_all", "all"),
        ):
            self.type_combo.addItem(self.tr(label_key), key)
        self.type_combo.currentIndexChanged.connect(self.refresh_list)
        controls.addWidget(self.type_combo)
        self.target_combo = QComboBox()
        self.target_combo.setObjectName("base-target")
        if target_fields:
            for label_key, key in (
                ("base.target_ingredients", "ingredients"),
                ("base.target_results", "results"),
                ("base.target_unit_ingredients", "unit_ingredients"),
            ):
                self.target_combo.addItem(self.tr(label_key), key)
            controls.addWidget(self.target_combo)
        reload_button = QPushButton(self.tr("base.reload"))
        reload_button.clicked.connect(self.load_assets)
        controls.addWidget(reload_button)
        layout.addLayout(controls)
        self.error_label = QLabel()
        self.error_label.setObjectName("base-error")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        splitter = QSplitter()
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("base-list")
        self.list_widget.currentItemChanged.connect(self.show_asset)
        splitter.addWidget(self.list_widget)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.preview = PixmapLabel(self.tr("base.select_asset"))
        self.preview.setObjectName("base-preview")
        self.preview_name = QLabel()
        self.preview_name.setWordWrap(True)
        right_layout.addWidget(self.preview)
        right_layout.addWidget(self.preview_name)
        splitter.addWidget(right)
        splitter.setSizes([520, 340])
        layout.addWidget(splitter)
        self.buttons = _button_box(
            self, self.tr("base.use_template" if template_only else "base.use_selected")
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("base-use")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.tr("base.close"))
        self.buttons.accepted.connect(self.use_asset)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.load_assets()

    def tr(self, key, **values):
        return self.translator.tr(key, **values)

    def load_assets(self):
        self.assets = []
        self.error_label.clear()
        folder = self.preferences.factorio_data_folder
        if not folder:
            self.error_label.setText(self.tr("base.no_folder"))
        else:
            try:
                self.assets = FactorioAssetIndex(Path(folder).expanduser()).scan()
            except (OSError, ValueError) as error:
                self.error_label.setText(str(error))
        if self.template_only:
            self.assets = [asset for asset in self.assets if asset.asset_type == "item"]
        self.refresh_list()

    def refresh_list(self):
        self.list_widget.clear()
        self._visible = {}
        query = self.search_edit.text().strip().lower()
        asset_type = self.type_combo.currentData()
        for asset in self.assets:
            if asset_type != "all":
                wanted = "entity" if asset_type == "entity" else asset_type
                if asset.asset_type != wanted and not (asset_type == "entity" and asset.asset_type == "enemy"):
                    continue
            if query and query not in asset.name.lower():
                continue
            key = f"{asset.asset_type}:{asset.name}"
            self._visible[key] = asset
            item = QListWidgetItem(f"{asset.name}  [{asset.asset_type}]")
            if asset.icon_path and asset.icon_path.is_file():
                item.setIcon(QIcon(str(asset.icon_path)))
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.list_widget.addItem(item)

    def show_asset(self, item):
        if item is None:
            return
        asset = self._visible.get(item.data(Qt.ItemDataRole.UserRole))
        if asset is None:
            return
        self.selected_asset = asset
        pixmap = QPixmap()
        if asset.icon_path and asset.icon_path.is_file():
            pixmap = QPixmap(str(asset.icon_path))
        self.preview.show_pixmap(pixmap.scaled(192, 192, Qt.AspectRatioMode.KeepAspectRatio) if not pixmap.isNull() else pixmap)
        self.preview_name.setText(f"{asset.name}\n{asset.asset_type}\n{asset.source_path}")

    def use_asset(self):
        if self.selected_asset is None:
            _warning(self, self.tr("base.select_first"))
            return
        if self.target_fields:
            self.selected_target = self.target_combo.currentData()
        self.accept()


class DetectedFilesDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Fichiers détectés")
        self.resize(700, 500)
        layout = QVBoxLayout(self)
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("detected-files")
        for info in AssetDetector(project.path).scan():
            item = QListWidgetItem(f"{info['path']}  —  {info['suggested_use']}")
            item.setData(Qt.ItemDataRole.UserRole, info["path"])
            self.list_widget.addItem(item)
        self.list_widget.itemDoubleClicked.connect(self.copy_path)
        layout.addWidget(self.list_widget)
        row = QHBoxLayout()
        copy = QPushButton("Copy Factorio path")
        copy.setObjectName("detected-copy")
        copy.clicked.connect(self.copy_path)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        row.addWidget(copy)
        row.addWidget(close)
        layout.addLayout(row)

    def copy_path(self, item=None):
        if not isinstance(item, QListWidgetItem):
            item = self.list_widget.currentItem()
        if item is None:
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        factorio_path = f"__{self.project.name}/{path}"
        QGuiApplication.clipboard().setText(factorio_path)


class ReportDialog(QDialog):
    def __init__(self, title, text, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 520)
        layout = QVBoxLayout(self)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setObjectName("report-text")
        self.text_edit.setReadOnly(True)
        self.text_edit.setPlainText(str(text))
        layout.addWidget(self.text_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.clicked.connect(self.reject)
        layout.addWidget(buttons)
