"""Project tools and native image viewer for the PySide6 interface."""

from pathlib import Path

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)

from ..core.balance import balance_project, format_balance_report
from ..core.backup import create_backup, restore_project
from ..core.dependencies import build_dependency_graph, graph_summary
from ..core.deploy import default_mods_folder, deploy_project
from ..core.documentation import write_documentation
from ..core.editing import read_settings, save_project_files
from ..core.generator import CodeGenerator
from ..core.importer import import_project
from ..core.locale import locale_path
from ..core.packaging import export_mod
from ..core.presets import apply_preset, preset_options
from ..core.project import ModProject
from ..core.validator import validate_asset, validate_mod
from .pyside_common import LuaHighlighter, PixmapLabel, image_pixmap, issues_text, plain_report, resolve_project_path
from .pyside_dialogs import ReportDialog


def _warning(parent, message):
    QMessageBox.warning(parent, "Factorio Mod Studio", str(message))


def _save_buttons(dialog, text="Save"):
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
        parent=dialog,
    )
    buttons.button(QDialogButtonBox.StandardButton.Save).setText(text)
    buttons.accepted.connect(dialog.save)
    buttons.rejected.connect(dialog.reject)
    return buttons


class EditFilesDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.saved = False
        self.highlighters = []
        self.setWindowTitle("Settings et locales")
        self.resize(850, 650)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        self.settings_edit = QPlainTextEdit(read_settings(project))
        self.settings_edit.setObjectName("edit-settings")
        self.highlighters.append(LuaHighlighter(self.settings_edit.document()))
        tabs.addTab(self.settings_edit, "settings.lua")
        self.locale_edits = {}
        for language in ("en", "fr"):
            path = locale_path(project, language)
            editor = QPlainTextEdit(path.read_text(encoding="utf-8") if path.exists() else "")
            editor.setObjectName(f"edit-locale-{language}")
            self.locale_edits[language] = editor
            tabs.addTab(editor, f"locale/{language}")
        layout.addWidget(tabs)
        self.buttons = _save_buttons(self)
        layout.addWidget(self.buttons)

    def save(self):
        locales = {language: editor.toPlainText() for language, editor in self.locale_edits.items()}
        issues = save_project_files(
            self.project,
            settings_text=self.settings_edit.toPlainText(),
            locales=locales,
        )
        if any(issue.severity == "error" for issue in issues):
            ReportDialog("Erreurs de validation", issues_text(issues), self).exec()
            return
        self.saved = True
        self.accept()


class AssetViewerDialog(QDialog):
    def __init__(self, project, asset, parent=None):
        super().__init__(parent)
        self.project = project
        self.asset = asset
        self.generator = CodeGenerator(project)
        self.animation_source = QPixmap()
        self.animation_width = 0
        self.animation_height = 0
        self.animation_frames = 1
        self.animation_index = 0
        self.setWindowTitle(f"Viewer — {asset.locale_name or asset.name}")
        self.resize(1000, 700)
        layout = QVBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel(f"{asset.locale_name or asset.name}  [{asset.asset_type}]"))
        try:
            self.config = self.generator.prepare_config(asset)
        except Exception as error:
            self.config = asset.config
            left_layout.addWidget(QLabel(str(error)))
        self.image_labels = {}
        for key, title in (("icon_path", "Icône"), ("picture_path", "Picture")):
            left_layout.addWidget(QLabel(title))
            label = PixmapLabel()
            label.setObjectName(f"viewer-{key}")
            label.show_pixmap(image_pixmap(project, self.config.get(key), max_size=256))
            self.image_labels[key] = label
            left_layout.addWidget(label)
        animation_key = "animation_path" if asset.asset_type == "entity" else "run_animation_path"
        left_layout.addWidget(QLabel("Animation — frames"))
        self.animation_label = PixmapLabel()
        self.animation_label.setObjectName("viewer-animation")
        self.image_labels[animation_key] = self.animation_label
        left_layout.addWidget(self.animation_label)
        self._load_animation(animation_key)
        left_layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(left)
        splitter.addWidget(scroll)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Tests en temps réel"))
        self.results_edit = QPlainTextEdit()
        self.results_edit.setObjectName("viewer-results")
        self.results_edit.setReadOnly(True)
        right_layout.addWidget(self.results_edit)
        splitter.addWidget(right)
        splitter.setSizes([650, 350])
        layout.addWidget(splitter)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self.refresh_results()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(700)

    def _load_animation(self, key):
        value = self.config.get(key)
        path = resolve_project_path(self.project, value)
        if path is None or not path.is_file():
            self.animation_label.show_pixmap(QPixmap())
            return
        self.animation_source = QPixmap(str(path))
        if self.animation_source.isNull():
            self.animation_label.show_pixmap(QPixmap())
            return
        self.animation_frames = max(1, int(self.config.get("animation_frame_count", self.config.get("run_animation_frame_count", 1))))
        self.animation_width = int(self.config.get("animation_width", self.config.get("run_animation_width", 0)) or self.animation_source.width() // self.animation_frames)
        self.animation_height = int(self.config.get("animation_height", self.config.get("run_animation_height", 0)) or self.animation_source.height())
        self.animation_index = 0
        self._show_animation_frame()

    def _show_animation_frame(self):
        if self.animation_source.isNull() or not self.animation_width or not self.animation_height:
            self.animation_label.show_pixmap(QPixmap())
            return
        frame = self.animation_source.copy(
            QRect(self.animation_index * self.animation_width, 0, self.animation_width, self.animation_height)
        )
        self.animation_label.show_pixmap(
            frame.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )

    def refresh_results(self):
        self.results_edit.setPlainText(issues_text(validate_asset(self.project, self.asset)))

    def advance(self):
        self.refresh_results()
        if not self.animation_source.isNull() and self.animation_frames > 1:
            self.animation_index = (self.animation_index + 1) % self.animation_frames
            self._show_animation_frame()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)


class ImportDialog(QDialog):
    def __init__(self, projects_root, parent=None):
        super().__init__(parent)
        self.projects_root = Path(projects_root)
        self.imported_project = None
        self.setWindowTitle("Importer un mod existant")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.source_edit = QLineEdit()
        self.source_edit.setObjectName("import-source")
        row = QHBoxLayout()
        row.addWidget(self.source_edit)
        browse = QPushButton("Parcourir")
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        form.addRow("Dossier du mod", row)
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("import-name")
        form.addRow("Nom du projet (optionnel)", self.name_edit)
        layout.addLayout(form)
        layout.addWidget(QLabel("Le data.lua d'origine sera conservé dans custom-data.lua."))
        self.buttons = _save_buttons(self, "Import")
        layout.addWidget(self.buttons)

    def browse(self):
        selected = QFileDialog.getExistingDirectory(self, "Dossier du mod", self.source_edit.text())
        if selected:
            self.source_edit.setText(selected)

    def save(self):
        try:
            self.imported_project = import_project(
                Path(self.source_edit.text().strip()), self.projects_root, self.name_edit.text().strip()
            )
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.accept()


class DeployDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.destination = None
        self.setWindowTitle("Déployer dans Factorio")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.folder_edit = QLineEdit(str(default_mods_folder()))
        self.folder_edit.setObjectName("deploy-folder")
        row = QHBoxLayout()
        row.addWidget(self.folder_edit)
        browse = QPushButton("Parcourir")
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        form.addRow("Dossier mods Factorio", row)
        layout.addLayout(form)
        self.buttons = _save_buttons(self, "Deploy")
        layout.addWidget(self.buttons)

    def browse(self):
        selected = QFileDialog.getExistingDirectory(self, "Dossier mods", self.folder_edit.text())
        if selected:
            self.folder_edit.setText(selected)

    def save(self):
        try:
            self.destination = deploy_project(self.project, Path(self.folder_edit.text().strip()))
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.accept()


class BackupDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Sauvegardes et restauration")
        layout = QVBoxLayout(self)
        self.status = QPlainTextEdit()
        self.status.setObjectName("backup-status")
        self.status.setReadOnly(True)
        layout.addWidget(self.status)
        create = QPushButton("Create backup")
        create.setObjectName("backup-create")
        create.clicked.connect(self.create)
        layout.addWidget(create)
        self.replace_check = QCheckBox("Remplacer le projet après création d'une sauvegarde de sécurité")
        layout.addWidget(self.replace_check)
        restore = QPushButton("Restore depuis une archive ZIP")
        restore.setObjectName("backup-restore")
        restore.clicked.connect(self.restore)
        layout.addWidget(restore)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def create(self):
        try:
            archive = create_backup(self.project)
        except OSError as error:
            _warning(self, error)
            return
        self.status.setPlainText(f"Sauvegarde créée : {archive}")

    def restore(self):
        archive, _ = QFileDialog.getOpenFileName(self, "Sauvegarde ZIP", str(self.project.path.parent), "ZIP (*.zip)")
        if not archive:
            return
        try:
            if self.replace_check.isChecked():
                destination = restore_project(self.project, Path(archive), replace=True)
            else:
                destination = restore_project(self.project, Path(archive))
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.status.setPlainText(f"Projet restauré : {destination}")


class DependencyGraphDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.graph = build_dependency_graph(project)
        self.setWindowTitle("Graphe de dépendances")
        self.resize(850, 600)
        layout = QVBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setObjectName("dependency-tree")
        self.tree.setHeaderLabels(["Asset", "Type", "Relation"])
        for edge in self.graph.edges:
            source = self.graph.nodes[edge.source]
            target = self.graph.nodes[edge.target]
            items = self.tree.findItems(source.display_name, Qt.MatchFlag.MatchExactly, 0)
            if items:
                parent = items[0]
            else:
                parent = QTreeWidgetItem([source.display_name, source.asset_type, ""])
                self.tree.addTopLevelItem(parent)
            child = QTreeWidgetItem([target.display_name, target.asset_type, edge.kind])
            parent.addChild(child)
        self.tree.expandAll()
        layout.addWidget(self.tree)
        summary = QLabel(graph_summary(self.graph))
        summary.setWordWrap(True)
        layout.addWidget(summary)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)


class ToolsDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.changed = False
        self.setWindowTitle(f"Outils — {project.name}")
        self.resize(560, 600)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Validation, templates, édition, export et analyses :"))
        actions = (
            ("Validate complete mod", "tools-validate", self.validate),
            ("Apply a ready-made preset", "tools-presets", self.presets),
            ("Edit settings & locales", "tools-edit", self.edit),
            ("Export ZIP / version / changelog", "tools-export", self.export),
            ("Balance report", "tools-balance", self.balance),
            ("Generate documentation", "tools-docs", self.docs),
            ("Dependency graph", "tools-graph", self.graph),
            ("Backups & restore", "tools-backups", self.backups),
        )
        for label, name, callback in actions:
            button = QPushButton(label)
            button.setObjectName(name)
            button.clicked.connect(callback)
            layout.addWidget(button)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def reload(self):
        loaded = ModProject.load(self.project.path)
        if loaded:
            self.project = loaded
            self.changed = True

    def report(self, title, text):
        ReportDialog(title, plain_report(text), self).exec()

    def validate(self):
        self.report("Validation complète", issues_text(validate_mod(self.project)))

    def presets(self):
        options = preset_options()
        labels = [label for label, key in options]
        selected, accepted = QInputDialog.getItem(self, "Preset", "Choisis un preset", labels, 0, False)
        if not accepted:
            return
        preset_id = dict(options)[selected]
        try:
            created = apply_preset(self.project, preset_id)
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.reload()
        self.report("Preset appliqué", f"{len(created)} assets créés.")

    def edit(self):
        dialog = EditFilesDialog(self.project, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.saved:
            self.changed = True

    def export(self):
        part, accepted = QInputDialog.getItem(self, "Export ZIP", "Incrément de version", ["none", "patch", "minor", "major"], 1, False)
        if not accepted:
            return
        entry, accepted = QInputDialog.getText(self, "Export ZIP", "Entrée du changelog")
        if not accepted:
            return
        destination = QFileDialog.getExistingDirectory(self, "Dossier de destination", str(self.project.path.parent / "dist"))
        if not destination:
            return
        try:
            archive = export_mod(self.project, Path(destination), bump=part, changelog_entry=entry)
        except (OSError, ValueError) as error:
            _warning(self, error)
            return
        self.reload()
        self.report("Export terminé", f"Archive créée : {archive}")

    def balance(self):
        self.report("Balance", format_balance_report(balance_project(self.project)))

    def docs(self):
        try:
            path = write_documentation(self.project)
        except OSError as error:
            _warning(self, error)
            return
        self.report("Documentation", f"Document écrit : {path}\n\n{path.read_text(encoding='utf-8')}")

    def graph(self):
        DependencyGraphDialog(self.project, self).exec()

    def backups(self):
        BackupDialog(self.project, self).exec()
