"""Offscreen Qt tests for the PySide6 Factorio Mod Studio interface."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

LIVE_QT = "--live" in sys.argv or bool(os.environ.get("FMS_LIVE_CHILD"))
_QT_DISPLAY = bool(
    os.environ.get("DISPLAY")
    or os.environ.get("WAYLAND_DISPLAY")
    or (sys.stdin.isatty() and sys.stdout.isatty())
)
if not LIVE_QT or not _QT_DISPLAY:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPixmap
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QPushButton
except ImportError as error:
    PYSIDE_AVAILABLE = False
    PYSIDE_ERROR = error
else:
    PYSIDE_AVAILABLE = True
    from .core.generator import create_asset
    from .core.placeholders import placeholder_png_bytes
    from .core.preferences import StudioPreferences
    from .core.project import create_project
    from .ui.pyside_app import MainWindow
    from .ui.pyside_common import DARK_STYLESHEET, PixmapLabel, apply_theme
    from .ui.pyside_guide import GuideDialog
    from .ui.pyside_dialogs import (
        ASSET_TYPE_LABELS,
        AddAssetDialog,
        AssetDetailDialog,
        BaseAssetsDialog,
        DetectedFilesDialog,
        NewProjectDialog,
        PreferencesDialog,
    )
    from .ui.pyside_tools import (
        AssetViewerDialog,
        BackupDialog,
        DeployDialog,
        ImportDialog,
        ToolsDialog,
    )


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is required for the Qt interface tests")
class PySideInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if getattr(cls, "_fms_qapplication_ready", False):
            return
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(DARK_STYLESHEET)
        cls._fms_qapplication_ready = True

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="fms-pyside-test-")
        self.root = Path(self.temporary.name)
        self.settings_path = self.root / "settings.json"
        apply_theme("dark")
        self.project = create_project(self.root, "demo-mod", title="Demo Mod")
        create_asset(self.project, "item", "iron-gear", locale_name="Iron Gear")
        self.widgets = []

    def tearDown(self):
        for widget in reversed(self.widgets):
            widget.close()
        self.app.processEvents()
        self.temporary.cleanup()

    def track(self, widget):
        self.widgets.append(widget)
        if LIVE_QT:
            widget.show()
            self.app.processEvents()
            QTest.qWait(250)
        return widget

    def test_dashboard_mouse_navigation_and_asset_list(self):
        window = self.track(MainWindow(self.root, self.settings_path))
        window.show()
        self.app.processEvents()
        self.assertEqual(window.project_list.count(), 1)
        self.assertIsNotNone(window.findChild(QPushButton, "guide-btn"))
        item = window.project_list.item(0)
        window.project_list.setCurrentItem(item)
        rectangle = window.project_list.visualItemRect(item)
        QTest.mouseClick(window.project_list.viewport(), Qt.MouseButton.LeftButton, pos=rectangle.center())
        QTest.mouseDClick(window.project_list.viewport(), Qt.MouseButton.LeftButton, pos=rectangle.center())
        self.app.processEvents()
        self.assertIs(window.stack.currentWidget(), window.project_page)
        self.assertEqual(window.asset_list.count(), 1)
        self.assertIsNotNone(window.findChild(QPushButton, "asset-edit-btn"))
        back = window.findChild(QPushButton, "back-dashboard-btn")
        QTest.mouseClick(back, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertIs(window.stack.currentWidget(), window.dashboard)

    def test_new_project_dialog_creates_factorio_project(self):
        dialog = self.track(NewProjectDialog(self.root))
        dialog.name_edit.setText("second-mod")
        dialog.title_edit.setText("Second Mod")
        dialog.create()
        self.assertIsNotNone(dialog.created_project)
        self.assertTrue((self.root / "second-mod" / "info.json").is_file())
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)

    def test_add_asset_dialog_supports_every_asset_type(self):
        project = create_project(self.root, "types")
        for index, asset_type in enumerate(ASSET_TYPE_LABELS):
            dialog = self.track(AddAssetDialog(project))
            dialog.type_combo.setCurrentIndex(dialog.type_combo.findData(asset_type))
            dialog.name_edit.setText(f"asset-{index}")
            dialog.save()
            self.assertIsNotNone(dialog.created_asset, asset_type)
            self.assertEqual(dialog.created_asset.asset_type, asset_type)
            dialog.close()
        self.assertEqual(len(project.assets), len(ASSET_TYPE_LABELS))

    def test_asset_detail_has_selectable_lua_and_copy(self):
        dialog = self.track(AssetDetailDialog(self.project, self.project.assets[0]))
        self.assertIn("data:extend", dialog.code_edit.toPlainText())
        self.assertTrue(dialog.code_edit.isReadOnly())
        self.assertIsNotNone(dialog.findChild(QPushButton, "ad-edit"))
        dialog.copy_code()
        self.assertEqual(self.app.clipboard().text(), dialog.code_edit.toPlainText())

    def test_detected_files_copy_uses_current_row(self):
        dialog = self.track(DetectedFilesDialog(self.project))
        self.assertGreater(dialog.list_widget.count(), 0)
        dialog.list_widget.setCurrentRow(0)
        dialog.copy_path(False)
        path = dialog.list_widget.currentItem().data(Qt.ItemDataRole.UserRole)
        self.assertEqual(self.app.clipboard().text(), f"__demo-mod/{path}")

    def test_viewer_uses_native_pixmaps_and_live_validation(self):
        asset = create_asset(self.project, "entity", "assembler", locale_name="Assembler")
        dialog = self.track(AssetViewerDialog(self.project, asset))
        self.app.processEvents()
        self.assertFalse(dialog.image_labels["icon_path"].pixmap().isNull())
        self.assertTrue(dialog.results_edit.toPlainText())
        dialog.advance()
        self.assertTrue(dialog.results_edit.toPlainText())

    def test_preferences_dialog_persists_factorio_folder(self):
        preferences = StudioPreferences()
        dialog = self.track(PreferencesDialog(preferences, self.settings_path))
        dialog.folder_edit.setText(str(self.root))
        dialog.language_combo.setCurrentIndex(dialog.language_combo.findData("fr"))
        dialog.save()
        self.assertTrue(dialog.saved)
        loaded = StudioPreferences.load(self.settings_path)
        self.assertEqual(loaded.factorio_data_folder, str(self.root))
        self.assertEqual(loaded.language, "fr")
        translated = self.track(PreferencesDialog(loaded, self.settings_path))
        self.assertEqual(translated.windowTitle(), "Paramètres de Factorio Mod Studio")
        self.assertEqual(translated.language_combo.currentData(), "fr")
        window = self.track(MainWindow(self.root, self.settings_path))
        settings_button = window.findChild(QPushButton, "app-settings-btn")
        self.assertEqual(settings_button.text(), "Paramètres")
        window.translator.set_language("en")
        window.retranslate_ui()
        self.assertEqual(settings_button.text(), "Settings")
        window.translator.set_language("fr")
        window.retranslate_ui()
        self.assertEqual(settings_button.text(), "Paramètres")

    def test_settings_folder_enables_base_item_search(self):
        factorio = self.root / "factorio-install"
        icons = factorio / "data" / "base" / "graphics" / "icons"
        icons.mkdir(parents=True)
        (icons / "iron-plate.png").write_bytes(placeholder_png_bytes(32))
        prototypes = factorio / "data" / "base" / "prototypes"
        prototypes.mkdir(parents=True)
        (prototypes / "items.lua").write_text(
            "data:extend({\n"
            "  {\n"
            "    type = \"item\",\n"
            "    name = \"iron-plate\",\n"
            "    icon = \"__base__/graphics/icons/iron-plate.png\"\n"
            "  }\n"
            "})\n",
            encoding="utf-8",
        )
        preferences = StudioPreferences()
        settings = self.track(PreferencesDialog(preferences, self.settings_path))
        settings.folder_edit.setText(str(factorio))
        settings.test_folder()
        self.assertIn("1 items", settings.status.text())
        settings.save()
        browser = self.track(BaseAssetsDialog(StudioPreferences.load(self.settings_path)))
        self.assertEqual(len(browser.assets), 1)
        browser.search_edit.setText("iron")
        self.assertEqual(browser.list_widget.count(), 1)
        browser.list_widget.setCurrentRow(0)
        self.app.processEvents()
        self.assertEqual(browser.selected_asset.name, "iron-plate")
        self.assertEqual(browser.selected_asset.asset_type, "item")

    def test_base_asset_browser_filters_and_previews_icon(self):
        factorio = self.root / "factorio"
        icons = factorio / "graphics" / "icons"
        icons.mkdir(parents=True)
        (icons / "iron-plate.png").write_bytes(placeholder_png_bytes(32))
        (factorio / "data.lua").write_text(
            "data:extend({\n"
            "  {\n"
            "    type = \"item\",\n"
            "    name = \"iron-plate\",\n"
            "    icon = \"__base__/graphics/icons/iron-plate.png\"\n"
            "  }\n"
            "})\n",
            encoding="utf-8",
        )
        dialog = self.track(BaseAssetsDialog(StudioPreferences(str(factorio)), target_fields=True))
        self.assertEqual(len(dialog.assets), 1)
        dialog.search_edit.setText("iron")
        self.assertEqual(dialog.list_widget.count(), 1)
        dialog.list_widget.setCurrentRow(0)
        self.app.processEvents()
        self.assertEqual(dialog.selected_asset.name, "iron-plate")
        self.assertFalse(dialog.preview.pixmap().isNull())
        dialog.use_asset()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)

    def test_base_item_template_form_copies_icon_and_fields(self):
        factorio = self.root / "template-factorio"
        icons = factorio / "data" / "base" / "graphics" / "icons"
        icons.mkdir(parents=True)
        (icons / "iron-plate.png").write_bytes(placeholder_png_bytes(32))
        prototypes = factorio / "data" / "base" / "prototypes"
        prototypes.mkdir(parents=True)
        (prototypes / "items.lua").write_text(
            "data:extend({\n"
            "  {\n"
            "    type = \"item\", name = \"iron-plate\",\n"
            "    icon = \"__base__/graphics/icons/iron-plate.png\",\n"
            "    subgroup = \"raw-material\", order = \"a\", stack_size = 50,\n"
            "    flags = { \"player-creation\" }\n"
            "  }\n"
            "})\n",
            encoding="utf-8",
        )
        preferences = StudioPreferences(factorio_data_folder=str(factorio))
        browser = self.track(BaseAssetsDialog(preferences, template_only=True))
        self.assertEqual(len(browser.assets), 1)
        browser.list_widget.setCurrentRow(0)
        self.app.processEvents()
        project = create_project(self.root, "template-project")
        dialog = self.track(AddAssetDialog(project, preferences))
        dialog.name_edit.setText("copper-plate")
        template = dialog.apply_base_template(browser.selected_asset)
        self.assertTrue(dialog.icon_edit.text().endswith(".png"))
        self.assertEqual(dialog.fields["subgroup"].text(), "raw-material")
        self.assertEqual(dialog.fields["order"].text(), "a")
        self.assertEqual(dialog.fields["stack_size"].text(), "50")
        self.assertIn("player-creation", template.config["extra_fields"]["flags"])
        dialog.save()
        self.assertIsNotNone(dialog.created_asset)
        self.assertTrue((project.path / dialog.created_asset.icon_path).is_file())
        self.assertIn("player-creation", dialog.created_asset.config["extra_fields"]["flags"])

    def test_edit_asset_dialog_updates_existing_asset(self):
        asset = self.project.assets[0]
        original_id = asset.id
        dialog = self.track(AddAssetDialog(self.project, asset=asset))
        self.assertEqual(dialog.name_edit.text(), asset.name)
        self.assertEqual(dialog.fields["stack_size"].text(), "50")
        dialog.locale_edit.setText("Updated gear")
        dialog.fields["stack_size"].setText("75")
        dialog.save()
        self.assertIsNotNone(dialog.updated_asset)
        self.assertEqual(dialog.updated_asset.id, original_id)
        self.assertEqual(len(self.project.assets), 1)
        self.assertEqual(self.project.assets[0].config["stack_size"], 75)
        self.assertIn("stack_size = 75", self.project.data_lua_path.read_text())

    def test_add_asset_dialog_preview_tracks_icon_and_type(self):
        icon = self.project.path / "graphics" / "icons" / "preview.png"
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.GlobalColor.red)
        self.assertTrue(pixmap.save(str(icon)))
        dialog = self.track(AddAssetDialog(self.project))
        dialog.name_edit.setText("preview-item")
        dialog.icon_edit.setText("graphics/icons/preview.png")
        self.app.processEvents()
        self.assertFalse(dialog.preview.pixmap().isNull())
        image = dialog.preview.pixmap().toImage()
        self.assertEqual(
            image.pixelColor(image.width() // 2, image.height() // 2),
            QColor(Qt.GlobalColor.red),
        )
        self.assertIn("preview-item", dialog.preview_name.text())
        dialog.type_combo.setCurrentIndex(dialog.type_combo.findData("entity"))
        self.app.processEvents()
        self.assertIn("Entité", dialog.preview_name.text())

    def test_base_recipe_template_fills_all_fields(self):
        factorio = self.root / "recipe-factorio"
        icons = factorio / "data" / "base" / "graphics" / "icons"
        icons.mkdir(parents=True)
        (icons / "iron-plate.png").write_bytes(placeholder_png_bytes(32))
        prototypes = factorio / "data" / "base" / "prototypes"
        prototypes.mkdir(parents=True)
        (prototypes / "recipes.lua").write_text(
            "data:extend({\n"
            "  { type = \"recipe\", name = \"iron-gear-recipe\",\n"
            "    icon = \"__base__/graphics/icons/iron-plate.png\",\n"
            "    category = \"advanced-crafting\", energy_required = 2.5, enabled = true,\n"
            "    ingredients = { { type = \"item\", name = \"iron-plate\", amount = 2 } },\n"
            "    results = { { type = \"item\", name = \"iron-gear\", amount = 1 } } }\n"
            "})\n",
            encoding="utf-8",
        )
        preferences = StudioPreferences(factorio_data_folder=str(factorio))
        browser = self.track(BaseAssetsDialog(
            preferences, template_only=True, asset_type="recipe"
        ))
        self.assertEqual(len(browser.assets), 1)
        browser.list_widget.setCurrentRow(0)
        self.app.processEvents()
        project = create_project(self.root, "recipe-project")
        dialog = self.track(AddAssetDialog(project, preferences))
        dialog.type_combo.setCurrentIndex(dialog.type_combo.findData("recipe"))
        dialog.name_edit.setText("custom-recipe")
        dialog.apply_base_template(browser.selected_asset)
        self.assertEqual(dialog.fields["category"].text(), "advanced-crafting")
        self.assertEqual(dialog.fields["energy"].text(), "2.5")
        self.assertTrue(dialog.fields["enabled"].isChecked())
        self.assertEqual(dialog.fields["ingredients"].text(), "iron-plate:2")
        self.assertEqual(dialog.fields["results"].text(), "iron-gear:1")
        dialog.save()
        self.assertIsNotNone(dialog.created_asset)
        self.assertIn("energy_required = 2.5", project.data_lua_path.read_text())
        self.assertIn("name=\"iron-plate\", amount=2", project.data_lua_path.read_text())

    def test_visual_entries_editor_adds_and_formats_assets(self):
        from .ui.pyside_list_editor import VisualEntriesDialog

        factorio = self.root / "visual-factorio"
        icons = factorio / "data" / "base" / "graphics" / "icons"
        icons.mkdir(parents=True)
        (icons / "iron-plate.png").write_bytes(placeholder_png_bytes(32))
        prototypes = factorio / "data" / "base" / "prototypes"
        prototypes.mkdir(parents=True)
        (prototypes / "items.lua").write_text(
            "data:extend({ { type = \"item\", name = \"iron-plate\", "
            "icon = \"__base__/graphics/icons/iron-plate.png\" } })\n",
            encoding="utf-8",
        )
        preferences = StudioPreferences(factorio_data_folder=str(factorio))
        dialog = self.track(VisualEntriesDialog(preferences, "ingredients", "iron-plate:2"))
        self.assertEqual(dialog.asset_list.count(), 1)
        dialog.asset_list.setCurrentRow(0)
        self.app.processEvents()
        self.assertFalse(dialog.preview.pixmap().isNull())
        dialog.entry_list.setCurrentRow(0)
        dialog.quantity.setValue(3)
        dialog.manual_edit.setText("copper-plate")
        dialog.add_manual()
        dialog.entry_list.setCurrentRow(1)
        dialog.quantity.setValue(4)
        dialog.save()
        self.assertEqual(dialog.result_text, "iron-plate:3, copper-plate:4")

    def test_animation_editor_previews_and_extracts_frames(self):
        from .ui.pyside_animation_editor import AnimationEditorDialog

        add_dialog = self.track(AddAssetDialog(self.project))
        add_dialog.type_combo.setCurrentIndex(add_dialog.type_combo.findData("entity"))
        self.assertIsNotNone(add_dialog.findChild(QPushButton, "aa-animation_path-animation"))
        sheet = self.project.path / "graphics" / "entities" / "machine-sheet.png"
        sheet.parent.mkdir(parents=True, exist_ok=True)
        pixmap = QPixmap(128, 64)
        pixmap.fill(Qt.GlobalColor.red)
        self.assertTrue(pixmap.save(str(sheet)))
        add_dialog.fields["animation_path"].setText("graphics/entities/machine-sheet.png")
        dialog = self.track(AnimationEditorDialog(
            self.project, "animation_path", add_dialog.fields
        ))
        self.assertEqual(dialog.available_frames, 2)
        dialog.next_frame()
        self.assertEqual(dialog.frame_label.text(), "Frame 2/2")
        extracted = dialog.extract_frames()
        self.assertEqual(len(extracted), 2)
        self.assertTrue(all(path.is_file() for path in extracted))
        dialog.save()
        self.assertEqual(dialog.result_values["animation_frame_count"], "2")
        self.assertEqual(
            dialog.result_values["animation_path"],
            "graphics/entities/machine-sheet.png",
        )

    def test_snippets_dialog_inserts_without_losing_code(self):
        from .ui.pyside_snippets import SnippetsDialog

        add_dialog = self.track(AddAssetDialog(self.project))
        add_dialog.type_combo.setCurrentIndex(add_dialog.type_combo.findData("entity"))
        add_dialog.name_edit.setText("my-machine")
        editor = add_dialog.fields["custom_lua"]
        editor.setPlainText("-- keep this code")
        original_exec = SnippetsDialog.exec

        def fake_exec(dialog):
            dialog.list_widget.setCurrentRow(0)
            dialog.insert()
            return QDialog.DialogCode.Accepted

        SnippetsDialog.exec = fake_exec
        try:
            add_dialog.open_snippet_editor("custom_lua")
        finally:
            SnippetsDialog.exec = original_exec
        self.assertIn("-- keep this code", editor.toPlainText())
        self.assertIn("my-machine", editor.toPlainText())
        self.assertIn("data.raw", editor.toPlainText())

    def test_crafting_category_menus_and_project_options(self):
        from .core.project import ModProject
        from .ui.pyside_crafting import CraftingCategoryDialog

        factorio = self.root / "crafting-factorio"
        prototypes = factorio / "data" / "base" / "prototypes"
        prototypes.mkdir(parents=True)
        (prototypes / "recipe-category.lua").write_text(
            "data:extend({\n"
            "  { type = \"recipe-category\", name = \"crafting\" },\n"
            "  { type = \"recipe-category\", name = \"advanced-crafting\" },\n"
            "})\n",
            encoding="utf-8",
        )
        preferences = StudioPreferences(factorio_data_folder=str(factorio))
        recipe_dialog = self.track(AddAssetDialog(self.project, preferences))
        recipe_dialog.type_combo.setCurrentIndex(
            recipe_dialog.type_combo.findData("recipe")
        )
        category = recipe_dialog.fields["category"]
        self.assertGreaterEqual(category.findText("advanced-crafting"), 0)
        self.assertIn("hand_crafting", recipe_dialog.fields)
        options = self.track(CraftingCategoryDialog(self.project, preferences))
        self.assertEqual(
            options.options_list.item(0).data(Qt.ItemDataRole.UserRole + 1),
            "jeu de base",
        )
        options.name_edit.setText("my-machine")
        self.assertEqual(options.add_category(), "my-machine")
        self.assertEqual(
            ModProject.load(self.project.path).crafting_categories,
            ["my-machine"],
        )
        recipe_dialog.refresh_crafting_category_options()
        category.setText("my-machine")
        recipe_dialog.fields["hand_crafting"].setChecked(True)
        recipe_dialog.name_edit.setText("hand-recipe")
        recipe_dialog.save()
        lua = self.project.data_lua_path.read_text(encoding="utf-8")
        self.assertIn('type = "recipe-category", name = "my-machine"', lua)
        self.assertIn('table.insert(controller.crafting_categories, "my-machine")', lua)
        self.assertNotIn("hand_crafting =", lua)
        entity_dialog = self.track(AddAssetDialog(self.project, preferences))
        entity_dialog.type_combo.setCurrentIndex(
            entity_dialog.type_combo.findData("entity")
        )
        craft = entity_dialog.fields["craft_category"]
        self.assertTrue(craft.multiple)
        self.assertEqual(craft.text(), "crafting")
        craft.setText("crafting, advanced-crafting")
        craft.setCurrentIndex(craft.findText("my-machine"))
        entity_dialog.append_crafting_category("craft_category")
        self.assertEqual(craft.text(), "crafting, advanced-crafting, my-machine")
        entity_dialog.name_edit.setText("factory")
        entity_dialog.save()
        self.assertEqual(
            entity_dialog.created_asset.config["craft_category"],
            ["crafting", "advanced-crafting", "my-machine"],
        )

    def test_theme_selector_updates_interface_and_lua(self):
        preferences = StudioPreferences()
        settings = self.track(PreferencesDialog(preferences, self.settings_path))
        self.assertEqual(settings.theme_combo.count(), 4)
        settings.theme_combo.setCurrentIndex(
            settings.theme_combo.findData("light")
        )
        settings.save()
        self.assertEqual(StudioPreferences.load(self.settings_path).theme, "light")
        self.assertEqual(self.app.property("fms_theme"), "light")
        detail = self.track(AssetDetailDialog(self.project, self.project.assets[0]))
        preview = self.track(PixmapLabel())
        highlighter = detail.highlighter
        self.assertEqual(highlighter.theme, "light")
        self.assertEqual(preview.theme, "light")
        self.assertIn("#f5f5f5", preview.styleSheet())
        self.assertEqual(
            highlighter.keyword_format.foreground().color().name(), "#0000ff"
        )
        apply_theme("dark-high-contrast")
        self.assertEqual(highlighter.theme, "dark-high-contrast")
        self.assertEqual(preview.theme, "dark-high-contrast")
        self.assertEqual(
            highlighter.keyword_format.foreground().color().name(), "#ff79c6"
        )
        apply_theme("light-high-contrast")
        self.assertEqual(highlighter.theme, "light-high-contrast")
        self.assertEqual(preview.theme, "light-high-contrast")
        self.assertEqual(
            highlighter.keyword_format.foreground().color().name(), "#0000cc"
        )
        self.assertIn("background-color: #ffffff", self.app.styleSheet())
        apply_theme("dark")

    def test_integrated_guide_dialog_navigation(self):
        dialog = self.track(GuideDialog("fr", title="Guide intégré", close_text="Fermer"))
        self.assertGreaterEqual(dialog.section_list.count(), 5)
        self.assertIn("Clique", dialog.content.toPlainText())
        dialog.section_list.setCurrentRow(1)
        self.assertIn("template", dialog.content.toPlainText().lower())
        dialog.section_list.setCurrentRow(0)
        self.assertIn("Clique", dialog.content.toPlainText())

    def test_import_dialog_preserves_legacy_lua(self):
        source_root = self.root / "source"
        source = create_project(source_root, "legacy-mod")
        source.data_lua_path.write_text("data:extend({ /* legacy */ })\n", encoding="utf-8")
        dialog = self.track(ImportDialog(self.root))
        dialog.source_edit.setText(str(source.path))
        dialog.name_edit.setText("imported-mod")
        dialog.save()
        self.assertIsNotNone(dialog.imported_project)
        self.assertEqual(dialog.imported_project.custom_data_module, "custom-data")
        self.assertTrue((dialog.imported_project.path / "custom-data.lua").is_file())

    def test_deploy_and_backup_dialogs_use_real_files(self):
        deploy = self.track(DeployDialog(self.project))
        mods = self.root / "mods"
        deploy.folder_edit.setText(str(mods))
        deploy.save()
        self.assertTrue((deploy.destination / "info.json").is_file())
        backup = self.track(BackupDialog(self.project))
        backup.create()
        self.assertIn(".zip", backup.status.toPlainText())
        self.assertTrue(list((self.root / "backups").glob("*.zip")))

    def test_tools_dialog_exposes_all_project_tools(self):
        dialog = self.track(ToolsDialog(self.project))
        for name in (
            "tools-validate",
            "tools-presets",
            "tools-edit",
            "tools-export",
            "tools-balance",
            "tools-docs",
            "tools-graph",
            "tools-backups",
        ):
            self.assertIsNotNone(dialog.findChild(QPushButton, name), name)


PYSIDE_TEST_METHODS = tuple(
    name for name in dir(PySideInterfaceTests) if name.startswith("test_")
)


def run_pyside_test(method_name):
    if not PYSIDE_AVAILABLE:
        raise unittest.SkipTest(f"PySide6 is not installed: {PYSIDE_ERROR}")
    PySideInterfaceTests.setUpClass()
    case = PySideInterfaceTests(method_name)
    result = unittest.TestResult()
    case.run(result)
    if result.skipped:
        raise unittest.SkipTest(result.skipped[0][1])
    if not result.wasSuccessful():
        details = "\n".join(
            traceback for _, traceback in result.failures + result.errors
        )
        raise AssertionError(details or "Qt test failed")


if __name__ == "__main__":
    unittest.main()
