"""Main PySide6 application for Factorio Mod Studio."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core.i18n import TranslationManager
from ..core.preferences import StudioPreferences, default_preferences_path
from ..core.project import ModProject, list_projects
from ..core.validator import validate_asset
from .pyside_common import PixmapLabel, apply_theme, asset_pixmap, issues_text
from .pyside_dialogs import (
    AddAssetDialog,
    AssetDetailDialog,
    DetectedFilesDialog,
    NewProjectDialog,
    PreferencesDialog,
    ReportDialog,
)
from .pyside_guide import GuideDialog
from .pyside_tools import AssetViewerDialog, DeployDialog, ImportDialog, ToolsDialog


DEFAULT_PROJECTS_ROOT = Path.home() / "factorio-mods"


class MainWindow(QMainWindow):
    def __init__(self, projects_root=None, settings_path=None, parent=None):
        super().__init__(parent)
        self.projects_root = Path(projects_root) if projects_root else DEFAULT_PROJECTS_ROOT
        self.projects_root.mkdir(parents=True, exist_ok=True)
        self.settings_path = Path(settings_path) if settings_path else default_preferences_path()
        self.preferences = StudioPreferences.load(self.settings_path)
        apply_theme(self.preferences.theme)
        self.translator = TranslationManager(self.preferences.language)
        self.current_project = None
        self.setWindowTitle(self.tr("app.window_title"))
        self.resize(1200, 800)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.dashboard = self._build_dashboard()
        self.project_page = self._build_project_page()
        self.stack.addWidget(self.dashboard)
        self.stack.addWidget(self.project_page)
        self.show_dashboard()

    def tr(self, key, **values):
        return self.translator.tr(key, **values)

    def _build_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.dashboard_title = QLabel(self.tr("app.title"))
        self.dashboard_title.setObjectName("titleLabel")
        layout.addWidget(self.dashboard_title)
        self.dashboard_path = QLabel(self.tr("dashboard.projects_path", path=self.projects_root))
        self.dashboard_path.setObjectName("subtitleLabel")
        layout.addWidget(self.dashboard_path)
        actions = QHBoxLayout()
        self._dashboard_action_keys = {}
        for key, name, callback in (
            ("dashboard.new_project", "new-project-btn", self.new_project),
            ("dashboard.import", "import-project-btn", self.import_project),
            ("dashboard.settings", "app-settings-btn", self.open_preferences),
            ("dashboard.guide", "guide-btn", self.open_guide),
            ("dashboard.refresh", "refresh-btn", self.refresh_dashboard),
        ):
            button = QPushButton(self.tr(key))
            button.setObjectName(name)
            button.clicked.connect(callback)
            self._dashboard_action_keys[name] = key
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        self.dashboard_hint = QLabel(self.tr("dashboard.hint"))
        layout.addWidget(self.dashboard_hint)
        self.project_list = QListWidget()
        self.project_list.setObjectName("project-list")
        self.project_list.itemDoubleClicked.connect(self.open_project_item)
        layout.addWidget(self.project_list)
        row = QHBoxLayout()
        self.open_project_button = QPushButton(self.tr("dashboard.open"))
        self.open_project_button.setObjectName("open-project-btn")
        self.open_project_button.clicked.connect(self.open_selected_project)
        row.addWidget(self.open_project_button)
        row.addStretch()
        layout.addLayout(row)
        return page

    def _build_project_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        header = QHBoxLayout()
        self.back_button = QPushButton(self.tr("project.back"))
        self.back_button.setObjectName("back-dashboard-btn")
        self.back_button.clicked.connect(self.show_dashboard)
        header.addWidget(self.back_button)
        self.project_title = QLabel()
        self.project_title.setObjectName("titleLabel")
        header.addWidget(self.project_title)
        header.addStretch()
        layout.addLayout(header)
        self.project_path_label = QLabel()
        self.project_path_label.setObjectName("subtitleLabel")
        layout.addWidget(self.project_path_label)
        actions = QHBoxLayout()
        self._project_action_keys = {}
        for key, name, callback in (
            ("project.add_asset", "add-asset-btn", self.add_asset),
            ("project.browse_files", "browse-btn", self.browse_files),
            ("project.deploy", "deploy-btn", self.deploy),
            ("project.tools", "tools-btn", self.tools),
            ("dashboard.guide", "project-guide-btn", self.open_guide),
            ("project.refresh", "project-refresh-btn", self.refresh_assets),
        ):
            button = QPushButton(self.tr(key))
            button.setObjectName(name)
            button.clicked.connect(callback)
            self._project_action_keys[name] = key
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.asset_list = QListWidget()
        self.asset_list.setObjectName("asset-list")
        self.asset_list.currentItemChanged.connect(self.show_asset_preview)
        self.asset_list.itemDoubleClicked.connect(self.open_details)
        splitter.addWidget(self.asset_list)
        details = QWidget()
        details_layout = QVBoxLayout(details)
        self.asset_preview = PixmapLabel(self.tr("project.select_asset"))
        self.asset_preview.setObjectName("asset-preview")
        details_layout.addWidget(self.asset_preview)
        self.asset_name = QLabel()
        self.asset_name.setObjectName("asset-name")
        self.asset_name.setWordWrap(True)
        details_layout.addWidget(self.asset_name)
        self.asset_meta = QLabel()
        self.asset_meta.setObjectName("subtitleLabel")
        self.asset_meta.setWordWrap(True)
        details_layout.addWidget(self.asset_meta)
        detail_actions = QHBoxLayout()
        self._asset_action_keys = {}
        for key, name, callback in (
            ("project.edit_asset", "asset-edit-btn", self.edit_asset),
            ("project.details_code", "asset-details-btn", self.open_details),
            ("project.test", "asset-test-btn", self.test_asset),
            ("project.viewer", "asset-viewer-btn", self.open_viewer),
            ("project.delete", "asset-delete-btn", self.delete_asset),
        ):
            button = QPushButton(self.tr(key))
            button.setObjectName(name)
            button.clicked.connect(callback)
            self._asset_action_keys[name] = key
            detail_actions.addWidget(button)
        details_layout.addLayout(detail_actions)
        details_layout.addStretch()
        splitter.addWidget(details)
        splitter.setSizes([500, 650])
        layout.addWidget(splitter)
        return page

    def show_dashboard(self):
        self.current_project = None
        self.refresh_dashboard()
        self.stack.setCurrentWidget(self.dashboard)

    def refresh_dashboard(self):
        selected = self.project_list.currentItem()
        selected_path = selected.data(Qt.ItemDataRole.UserRole) if selected else ""
        self.project_list.clear()
        for project in list_projects(self.projects_root):
            item = QListWidgetItem(
                f"{project.title or project.name}\n"
                f"{project.name}  |  v{project.version}  |  {len(project.assets)} assets"
            )
            item.setData(Qt.ItemDataRole.UserRole, str(project.path))
            self.project_list.addItem(item)
            if str(project.path) == selected_path:
                self.project_list.setCurrentItem(item)
        self.dashboard_path.setText(self.tr("dashboard.projects_path", path=self.projects_root))

    def open_project_item(self, item):
        if item is not None:
            self.open_project_path(Path(item.data(Qt.ItemDataRole.UserRole)))

    def open_selected_project(self):
        self.open_project_item(self.project_list.currentItem())

    def open_project_path(self, path):
        project = ModProject.load(path)
        if project is None:
            QMessageBox.warning(self, "Factorio Mod Studio", f"Projet introuvable : {path}")
            return
        self.open_project(project)

    def open_project(self, project):
        self.current_project = project
        self.project_title.setText(project.title or project.name)
        self.project_path_label.setText(str(project.path))
        self.refresh_assets()
        self.stack.setCurrentWidget(self.project_page)

    def refresh_assets(self):
        if self.current_project is None:
            return
        self.current_project = ModProject.load(self.current_project.path) or self.current_project
        selected_id = self.asset_list.currentItem().data(Qt.ItemDataRole.UserRole) if self.asset_list.currentItem() else ""
        self.asset_list.clear()
        for asset in self.current_project.assets:
            item = QListWidgetItem(f"{asset.locale_name or asset.name}  [{asset.asset_type}]")
            item.setData(Qt.ItemDataRole.UserRole, asset.id)
            icon = asset_pixmap(self.current_project, asset)
            if not icon.isNull():
                item.setIcon(QIcon(icon))
            self.asset_list.addItem(item)
            if asset.id == selected_id:
                self.asset_list.setCurrentItem(item)
        if self.asset_list.count() and not self.asset_list.currentItem():
            self.asset_list.setCurrentRow(0)
        elif not self.asset_list.count():
            self.asset_preview.show_pixmap(None)
            self.asset_name.setText(self.tr("project.no_assets"))
            self.asset_meta.setText(self.tr("project.add_first"))

    def selected_asset(self):
        item = self.asset_list.currentItem()
        if item is None or self.current_project is None:
            return None
        asset_id = item.data(Qt.ItemDataRole.UserRole)
        return next((asset for asset in self.current_project.assets if asset.id == asset_id), None)

    def show_asset_preview(self, item=None, previous=None):
        asset = self.selected_asset()
        if asset is None:
            return
        self.asset_preview.show_pixmap(asset_pixmap(self.current_project, asset, max_size=256))
        self.asset_name.setText(asset.locale_name or asset.name)
        self.asset_meta.setText(
            f"Type: {asset.asset_type}\nNom Factorio: {self.current_project.name}-{asset.name}"
        )

    def new_project(self):
        dialog = NewProjectDialog(self.projects_root, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.created_project:
            self.refresh_dashboard()

    def import_project(self):
        dialog = ImportDialog(self.projects_root, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.imported_project:
            self.refresh_dashboard()

    def open_guide(self):
        GuideDialog(
            self.translator.language,
            self,
            title=self.tr("guide.title"),
            close_text=self.tr("guide.close"),
        ).exec()

    def open_preferences(self):
        dialog = PreferencesDialog(
            self.preferences, self.settings_path, self, translator=self.translator
        )
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.saved:
            self.translator.set_language(self.preferences.language)
            apply_theme(self.preferences.theme)
            self.retranslate_ui()

    def retranslate_ui(self):
        self.setWindowTitle(self.tr("app.window_title"))
        self.dashboard_title.setText(self.tr("app.title"))
        self.dashboard_hint.setText(self.tr("dashboard.hint"))
        self.open_project_button.setText(self.tr("dashboard.open"))
        self.back_button.setText(self.tr("project.back"))
        for mapping in (
            self._dashboard_action_keys,
            self._project_action_keys,
            self._asset_action_keys,
        ):
            for name, key in mapping.items():
                button = self.findChild(QPushButton, name)
                if button is not None:
                    button.setText(self.tr(key))
        self.refresh_dashboard()
        if self.current_project is not None:
            self.refresh_assets()

    def add_asset(self):
        if self.current_project is None:
            return
        dialog = AddAssetDialog(self.current_project, self.preferences, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.created_asset:
            self.refresh_assets()
            self.asset_list.setCurrentRow(self.asset_list.count() - 1)

    def edit_asset(self):
        if self.current_project is None:
            return
        asset = self.selected_asset()
        if asset is None:
            return
        dialog = AddAssetDialog(
            self.current_project, self.preferences, self, asset=asset
        )
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.updated_asset:
            edited_id = dialog.updated_asset.id
            self.refresh_assets()
            for row in range(self.asset_list.count()):
                item = self.asset_list.item(row)
                if item.data(Qt.ItemDataRole.UserRole) == edited_id:
                    self.asset_list.setCurrentRow(row)
                    break

    def browse_files(self):
        if self.current_project is not None:
            DetectedFilesDialog(self.current_project, self).exec()

    def open_details(self, item=None):
        asset = self.selected_asset()
        if asset is None:
            return
        dialog = AssetDetailDialog(
            self.current_project, asset, self, preferences=self.preferences
        )
        dialog.exec()
        self.refresh_assets()

    def test_asset(self):
        asset = self.selected_asset()
        if asset is None:
            return
        ReportDialog("Validation graphique", issues_text(validate_asset(self.current_project, asset)), self).exec()

    def open_viewer(self, item=None):
        asset = self.selected_asset()
        if asset is not None:
            AssetViewerDialog(self.current_project, asset, self).exec()

    def delete_asset(self):
        asset = self.selected_asset()
        if asset is None:
            return
        answer = QMessageBox.question(
            self,
            "Supprimer l'asset",
            f"Supprimer '{asset.locale_name or asset.name}' ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.current_project.remove_asset(asset.id)
            self.refresh_assets()

    def deploy(self):
        if self.current_project is None:
            return
        dialog = DeployDialog(self.current_project, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.destination:
            ReportDialog("Déploiement terminé", f"Mod copié dans :\n{dialog.destination}", self).exec()

    def tools(self):
        if self.current_project is None:
            return
        dialog = ToolsDialog(self.current_project, self)
        dialog.exec()
        if self.current_project is not None:
            self.current_project = ModProject.load(self.current_project.path) or self.current_project
            self.refresh_assets()


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    application = QApplication.instance()
    owns_application = application is None
    if owns_application:
        application = QApplication(sys.argv)
    apply_theme("dark")
    window = MainWindow(projects_root=root)
    application._fms_window = window
    window.show()
    if owns_application:
        return application.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
