"""Optional PySide6 mockup; importing this module does not require Qt."""

import os

from .common import DEMO_PROJECT, DARK_COLORS


DARK_STYLESHEET = f"""
QMainWindow, QDialog, QWidget {{
    background: {DARK_COLORS['background']};
    color: {DARK_COLORS['text']};
    font-family: Sans Serif;
    font-size: 14px;
}}
QTabWidget::pane {{
    border: 1px solid {DARK_COLORS['panel_alt']};
    background: {DARK_COLORS['background']};
}}
QTabBar::tab {{
    background: {DARK_COLORS['panel']};
    color: {DARK_COLORS['muted']};
    padding: 10px 18px;
    border: 1px solid {DARK_COLORS['panel_alt']};
}}
QTabBar::tab:selected {{
    color: {DARK_COLORS['accent']};
    background: {DARK_COLORS['panel_alt']};
}}
QListWidget {{
    background: {DARK_COLORS['panel']};
    alternate-background-color: {DARK_COLORS['background']};
    border: 1px solid {DARK_COLORS['panel_alt']};
    padding: 6px;
}}
QListWidget::item {{
    color: {DARK_COLORS['text']};
    padding: 8px;
    border-bottom: 1px solid {DARK_COLORS['panel_alt']};
}}
QListWidget::item:selected {{
    color: {DARK_COLORS['accent']};
    background: {DARK_COLORS['panel_alt']};
}}
QLabel {{
    color: {DARK_COLORS['text']};
    background: transparent;
}}
QSplitter::handle {{
    background: {DARK_COLORS['panel_alt']};
    width: 2px;
}}
"""


def _application():
    from PySide6.QtWidgets import QApplication

    application = QApplication.instance() or QApplication([])
    application.setStyleSheet(DARK_STYLESHEET)
    return application


def create_pyside_window(assets):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon, QPixmap
    from PySide6.QtWidgets import (
        QFrame,
        QLabel,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QSplitter,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )

    application = _application()
    window = QMainWindow()
    window.setWindowTitle(f"Factorio Mod Studio — PySide6 — {DEMO_PROJECT['title']}")
    window.resize(1000, 650)
    tabs = QTabWidget()
    window.setCentralWidget(tabs)

    projects = QWidget()
    projects_layout = QVBoxLayout(projects)
    projects_layout.addWidget(QLabel(f"Projets  |  {DEMO_PROJECT['title']}"))
    projects_layout.addWidget(QLabel(f"{DEMO_PROJECT['name']}  v{DEMO_PROJECT['version']}"))
    projects_layout.addWidget(QLabel("Maquette comparative — données partagées"))
    projects_layout.addStretch()
    tabs.addTab(projects, "Projets")

    assets_tab = QWidget()
    assets_layout = QVBoxLayout(assets_tab)
    assets_layout.addWidget(QLabel("Assets du projet"))
    splitter = QSplitter()
    asset_list = QListWidget()
    asset_list.setAlternatingRowColors(True)
    preview_panel = QFrame()
    preview_panel.setFrameShape(QFrame.Shape.StyledPanel)
    preview_layout = QVBoxLayout(preview_panel)
    preview_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
    preview = QLabel()
    preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
    preview.setMinimumSize(220, 220)
    preview_name = QLabel()
    preview_name.setStyleSheet(f"color: {DARK_COLORS['accent']}; font-size: 20px; font-weight: bold;")
    preview_meta = QLabel()
    preview_meta.setStyleSheet(f"color: {DARK_COLORS['muted']};")
    preview_layout.addWidget(preview)
    preview_layout.addWidget(preview_name)
    preview_layout.addWidget(preview_meta)
    preview_layout.addStretch()
    splitter.addWidget(asset_list)
    splitter.addWidget(preview_panel)
    splitter.setSizes([360, 560])
    assets_layout.addWidget(splitter)
    tabs.addTab(assets_tab, "Assets")

    settings = QWidget()
    settings_layout = QVBoxLayout(settings)
    settings_layout.addWidget(QLabel("Paramètres"))
    settings_layout.addWidget(QLabel("Dossier Factorio : /opt/factorio/data"))
    settings_layout.addWidget(QLabel("Thème de la maquette : sombre"))
    settings_layout.addStretch()
    tabs.addTab(settings, "Paramètres")

    def show_asset(item):
        if item is None:
            return
        asset = item.data(Qt.ItemDataRole.UserRole)
        pixmap = QPixmap(str(asset["icon"]))
        preview.setPixmap(
            pixmap.scaled(
                192,
                192,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        preview_name.setText(asset["name"])
        preview_meta.setText(f"Type: {asset['kind']}    Icône PNG 32×32")

    for asset in assets:
        item = QListWidgetItem(QIcon(str(asset["icon"])), asset["name"])
        item.setData(Qt.ItemDataRole.UserRole, asset)
        asset_list.addItem(item)
    asset_list.currentItemChanged.connect(show_asset)
    asset_list.setCurrentRow(0)
    tabs.setCurrentWidget(assets_tab)
    window._comparison_application = application
    window._comparison_assets = assets
    return window


def capture_pyside(output_path, assets):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    window = create_pyside_window(assets)
    window.show()
    window._comparison_application.processEvents()
    output_path = str(output_path)
    saved = window.grab().save(output_path)
    window.close()
    window._comparison_application.processEvents()
    if not saved:
        raise RuntimeError(f"PySide6 capture failed: {output_path}")
    return output_path
