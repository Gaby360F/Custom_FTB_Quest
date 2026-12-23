"""Textual screens for Factorio Mod Studio.

Mouse-first navigation: every card, row and button can be clicked.
Lists rebuild themselves after modal dialogs close so the UI always
reflects the project on disk.
"""

import subprocess
import sys
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen, ModalScreen
from textual.widget import Widget
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    Label,
    Select,
    Static,
    TabbedContent,
    TabPane,
    TextArea,
)
from textual import on

from ..core.project import ModProject, create_project, list_projects, sanitize_name
from ..core.generator import CodeGenerator, create_asset
from ..core import window as window_utils
from ..core.assets import AssetDetector
from ..core.deploy import default_mods_folder, deploy_project
from ..core.fieldspec import (
    DESCRIPTION_TYPES,
    FIELD_SPECS,
    build_config,
)
from ..core.templates import (
    ASSET_CATEGORIES,
    CATEGORY_ORDER,
    DEFAULT_TEMPLATES,
    TEMPLATE_CATEGORIES,
)
from ..core.validator import validate_asset
from .widgets import ProjectCard, AssetRow, DetectedAssetRow, EmptyState
from .tools import ToolsScreen
from .importer import ImportScreen
from .base_assets import BaseAssetBrowserScreen
from .preferences import PreferencesScreen


_LUA_HIGHLIGHTING: bool | None = None


def lua_highlighting_available() -> bool:
    """True if Lua syntax highlighting (tree-sitter + tree-sitter-lua) works."""
    global _LUA_HIGHLIGHTING
    if _LUA_HIGHLIGHTING is None:
        try:
            _LUA_HIGHLIGHTING = TextArea("", language="lua").is_syntax_aware
        except Exception:
            _LUA_HIGHLIGHTING = False
    return _LUA_HIGHLIGHTING


def lua_text_area(*args, **kwargs) -> TextArea:
    """TextArea with Lua syntax highlighting (plain text if grammar missing)."""
    if lua_highlighting_available():
        return TextArea(*args, language="lua", **kwargs)
    return TextArea(*args, **kwargs)


class ToolButton(Button):
    """Toolbar button that does not take focus on mouse click.

    TabbedContent switches tabs when focus enters a pane. If a toolbar
    button took focus, clicking it would fire pane-focus events that
    revert programmatic tab switches (e.g. Browse Files). Keyboard
    users keep the shortcuts (a / b / r), so the buttons skip focus.
    """

    can_focus = False


# ---------------------------------------------------------------------------
# Dashboard Screen — list all projects
# ---------------------------------------------------------------------------

class DashboardScreen(Screen):
    CSS = """
    DashboardScreen > Vertical {
        padding: 1 2;
        height: 1fr;
    }
    .header-bar {
        height: 3;
        background: $boost;
        padding: 0 2;
    }
    .header-bar .app-title {
        width: auto;
    }
    .header-bar .path-label {
        width: 1fr;
        text-overflow: ellipsis;
    }
    .dashboard-actions {
        height: auto;
        padding: 0 2 1 2;
        background: $panel;
    }
    .dashboard-actions Button {
        margin-right: 1;
    }
    .project-grid {
        height: 1fr;
    }
    ProjectCard {
        width: 1fr;
        height: auto;
        border: solid $primary;
        padding: 1 2;
        margin: 1;
    }
    ProjectCard:hover {
        border: solid $accent;
        background: $panel;
    }
    ProjectCard:focus {
        border: solid $accent;
    }
    .card-title {
        text-style: bold;
        color: $accent;
    }
    .card-subtitle, .card-meta {
        color: $text-muted;
    }
    .card-buttons {
        height: auto;
        margin-top: 1;
    }
    .card-buttons Button {
        margin-right: 1;
    }
    .empty-state {
        color: $text-muted;
        text-align: center;
        padding: 4;
    }
    """

    BINDINGS = [
        ("n", "new_project", "New Project"),
        ("i", "import_project", "Import Mod"),
        ("s", "open_preferences", "Settings"),
        ("r", "refresh", "Refresh"),
        ("q", "app.quit", "Quit"),
    ]

    def __init__(self, projects_root: Path, **kwargs):
        super().__init__(**kwargs)
        self.projects_root = projects_root

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            with Horizontal(classes="header-bar"):
                yield Static("[bold cyan]Factorio Mod Studio[/]", classes="app-title")
                yield Static(f"Projects: {self.projects_root}", classes="path-label")
            with Horizontal(classes="dashboard-actions"):
                yield Button("+ New Project", variant="primary", id="new-project-btn")
                yield Button("+ Import", id="import-project-btn")
                yield Button("Settings", id="app-settings-btn")
            yield Label("Your mods (click a card to open):", classes="section-label")
            with VerticalScroll(classes="project-grid", id="project-grid"):
                projects = list_projects(self.projects_root)
                if projects:
                    for proj in projects:
                        yield ProjectCard(proj)
                else:
                    yield EmptyState(
                        "No projects yet.\n"
                        "Click '+ New Project' or press [bold]n[/] to create your first mod!"
                    )
        yield Footer()

    @on(ProjectCard.Opened)
    def card_opened(self, event: ProjectCard.Opened) -> None:
        self.app.push_screen(ProjectScreen(event.project))

    @on(Button.Pressed)
    def dashboard_button(self, event: Button.Pressed) -> None:
        btn_id = event.button.id or ""
        if btn_id == "new-project-btn":
            self.action_new_project()
        elif btn_id == "import-project-btn":
            self.action_import_project()
        elif btn_id == "app-settings-btn":
            self.action_open_preferences()
        elif btn_id.startswith("open-"):
            name = btn_id[5:]
            proj = ModProject.load(self.projects_root / name)
            if proj:
                self.app.push_screen(ProjectScreen(proj))
        elif btn_id.startswith("delete-"):
            name = btn_id[7:]
            self.app.notify(f"Delete '{name}' — not implemented yet", severity="warning")

    def action_new_project(self) -> None:
        self.app.push_screen(
            NewProjectScreen(self.projects_root),
            callback=self._on_project_created,
        )

    def action_import_project(self) -> None:
        self.app.push_screen(
            ImportScreen(self.projects_root), callback=self._on_project_created
        )

    def action_open_preferences(self) -> None:
        self.app.push_screen(PreferencesScreen())

    async def action_refresh(self) -> None:
        await self._rebuild_project_grid()

    async def _on_project_created(self, result) -> None:
        await self._rebuild_project_grid()

    async def _rebuild_project_grid(self) -> None:
        grid = self.query_one("#project-grid", VerticalScroll)
        await grid.remove_children()
        projects = list_projects(self.projects_root)
        if projects:
            for proj in projects:
                await grid.mount(ProjectCard(proj))
        else:
            await grid.mount(EmptyState(
                "No projects yet.\n"
                "Click '+ New Project' or press [bold]n[/] to create your first mod!"
            ))


# ---------------------------------------------------------------------------
# New Project Screen (modal)
# ---------------------------------------------------------------------------

class NewProjectScreen(ModalScreen):
    CSS = """
    NewProjectScreen {
        align: center middle;
    }
    #new-project-dialog {
        width: 60;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #np-scroll {
        height: 1fr;
    }
    #new-project-dialog Label {
        margin-top: 1;
    }
    .button-row {
        height: auto;
        margin-top: 2;
        align-horizontal: right;
    }
    .button-row Button {
        margin-left: 2;
    }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def __init__(self, projects_root: Path, **kwargs):
        super().__init__(**kwargs)
        self.projects_root = projects_root

    def compose(self) -> ComposeResult:
        with Vertical(id="new-project-dialog"):
            yield Label("[bold]Create New Mod Project[/]")
            with VerticalScroll(id="np-scroll"):
                yield Label("Mod name (internal, lowercase):")
                yield Input(placeholder="my-awesome-mod", id="np-name")
                yield Label("Display title:")
                yield Input(placeholder="My Awesome Mod", id="np-title")
                yield Label("Author:")
                yield Input(placeholder="YourName", id="np-author")
                yield Label("Description:")
                yield Input(placeholder="A cool Factorio mod", id="np-desc")
            with Horizontal(classes="button-row"):
                yield Button("Create", variant="success", id="np-create")
                yield Button("Cancel", variant="default", id="np-cancel")

    @on(Button.Pressed, "#np-create")
    def create(self) -> None:
        name = self.query_one("#np-name", Input).value.strip()
        title = self.query_one("#np-title", Input).value.strip()
        author = self.query_one("#np-author", Input).value.strip()
        desc = self.query_one("#np-desc", Input).value.strip()

        if not name:
            self.app.notify("Mod name is required", severity="error")
            return

        safe = sanitize_name(name)
        proj_path = self.projects_root / safe
        if proj_path.exists():
            self.app.notify(f"Project '{safe}' already exists", severity="error")
            return

        project = create_project(
            self.projects_root, name, title=title, author=author, description=desc
        )
        self.app.notify(f"Project '{project.name}' created!", severity="information")
        self.dismiss(project)

    @on(Button.Pressed, "#np-cancel")
    def cancel(self) -> None:
        self.dismiss(None)

    def action_dismiss(self) -> None:
        self.dismiss(None)


# ---------------------------------------------------------------------------
# Project Editor Screen
# ---------------------------------------------------------------------------

class ProjectScreen(Screen):
    CSS = """
    ProjectScreen > Vertical {
        padding: 0 1;
        height: 1fr;
    }
    TabbedContent {
        height: 1fr;
    }
    .project-header {
        height: 3;
        background: $boost;
        padding: 0 2;
        margin-bottom: 1;
    }
    .asset-list {
        height: 1fr;
    }
    AssetRow {
        width: 1fr;
        height: auto;
        padding: 0 1;
        margin-bottom: 1;
    }
    DetectedAssetRow {
        width: 1fr;
    }
    AssetRow:hover, DetectedAssetRow:hover {
        background: $boost;
    }
    AssetRow:focus, DetectedAssetRow:focus {
        background: $panel;
    }
    .toolbar {
        height: auto;
        padding: 1;
        background: $panel;
    }
    .toolbar Button {
        min-width: 8;
        margin-right: 1;
    }
    .empty-state {
        color: $text-muted;
        text-align: center;
        padding: 4;
    }
    """

    BINDINGS = [
        ("a", "add_asset", "Add Asset"),
        ("b", "browse_assets", "Browse Files"),
        ("r", "regenerate", "Regenerate Code"),
        ("d", "deploy_mod", "Deploy"),
        ("t", "project_tools", "Tools"),
        ("escape", "app.pop_screen", "Back"),
    ]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            with Horizontal(classes="project-header"):
                yield Static(
                    f"[bold]{self.project.title}[/]  [dim]{self.project.name} v{self.project.version}[/]"
                )
            with TabbedContent(initial="assets"):
                with TabPane("Assets", id="assets"):
                    with Vertical():
                        with Horizontal(classes="toolbar"):
                            yield ToolButton("+ Asset", variant="primary", id="add-asset-btn")
                            yield ToolButton("Browse", id="browse-btn")
                            yield ToolButton("Regen", id="regen-btn")
                            yield ToolButton("Deploy", id="deploy-btn")
                            yield ToolButton("Tools", id="tools-btn")
                        with VerticalScroll(classes="asset-list", id="asset-list"):
                            if self.project.assets:
                                for asset in self.project.assets:
                                    yield AssetRow(asset)
                            else:
                                yield EmptyState(
                                    "No assets yet. Click '+ Asset' to get started!"
                                )
                with TabPane("Project Info", id="info"):
                    yield Static(self._info_text())
                with TabPane("Detected Files", id="detected"):
                    with VerticalScroll():
                        detector = AssetDetector(self.project.path)
                        detected = detector.scan()
                        if detected:
                            for a in detected:
                                yield DetectedAssetRow(a, project_name=self.project.name)
                        else:
                            yield EmptyState(
                                "No image or sound files found.\n"
                                "Add PNG/OGG files to the project folder."
                            )
        yield Footer()

    def _info_text(self) -> str:
        p = self.project
        return (
            f"[bold]Project Information[/]\n\n"
            f"  Name:        {p.name}\n"
            f"  Title:       {p.title}\n"
            f"  Author:      {p.author}\n"
            f"  Version:     {p.version}\n"
            f"  Description: {p.description}\n"
            f"  Path:        {p.path}\n\n"
            f"  [dim]Click an asset to inspect it. Click a detected file to copy\n"
            f"  its Factorio path (__mod/path) to the clipboard.[/]"
        )

    @on(AssetRow.Selected)
    def asset_selected(self, event: AssetRow.Selected) -> None:
        self.app.push_screen(
            AssetDetailScreen(self.project, event.asset),
            callback=self._on_modal_closed,
        )

    def action_add_asset(self) -> None:
        self.app.push_screen(
            AddAssetScreen(self.project),
            callback=self._on_modal_closed,
        )

    def action_browse_assets(self) -> None:
        self.query_one(TabbedContent).active = "detected"

    def action_regenerate(self) -> None:
        self.project.regenerate_code()
        self.app.notify("Code regenerated!", severity="information")

    def action_deploy_mod(self) -> None:
        self.app.push_screen(DeployScreen(self.project))

    def action_project_tools(self) -> None:
        self.app.push_screen(
            ToolsScreen(self.project), callback=self._on_modal_closed
        )

    @on(Button.Pressed, "#tools-btn")
    def tools_btn(self) -> None:
        self.action_project_tools()

    @on(Button.Pressed, "#deploy-btn")
    def deploy_btn(self) -> None:
        self.action_deploy_mod()

    async def _on_modal_closed(self, result) -> None:
        loaded = ModProject.load(self.project.path)
        if loaded:
            self.project = loaded
        await self._rebuild_asset_list()

    async def _rebuild_asset_list(self) -> None:
        container = self.query_one("#asset-list", VerticalScroll)
        await container.remove_children()
        if self.project.assets:
            for asset in self.project.assets:
                await container.mount(AssetRow(asset))
        else:
            await container.mount(EmptyState(
                "No assets yet. Click '+ Asset' to get started!"
            ))

    @on(Button.Pressed, "#add-asset-btn")
    def add_asset_btn(self) -> None:
        self.action_add_asset()

    @on(Button.Pressed, "#browse-btn")
    def browse_btn(self) -> None:
        self.action_browse_assets()

    @on(Button.Pressed, "#regen-btn")
    def regen_btn(self) -> None:
        self.action_regenerate()


# ---------------------------------------------------------------------------
# Asset Detail Screen (modal) — click an asset row to open this
# ---------------------------------------------------------------------------

class AssetDetailScreen(ModalScreen):
    CSS = """
    AssetDetailScreen {
        align: center middle;
    }
    #asset-detail-dialog {
        width: 70;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #ad-test-result {
        height: auto;
        max-height: 6;
        margin-top: 1;
    }
    .lua-preview {
        height: 1fr;
        min-height: 6;
        border: solid $primary-darken-2;
        margin: 1 0;
        padding: 0 1;
    }
    .button-row {
        height: auto;
        margin-top: 1;
        align-horizontal: right;
    }
    .button-row Button {
        margin-left: 2;
    }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, asset, **kwargs):
        super().__init__(**kwargs)
        self.project = project
        self.asset = asset
        self._lua = ""
        self.test_result = ""

    def compose(self) -> ComposeResult:
        self._lua = CodeGenerator(self.project).preview_asset_lua(self.asset)
        with Vertical(id="asset-detail-dialog"):
            yield Label(
                f"[bold]{self.asset.locale_name}[/] [dim]({self.asset.asset_type})[/]"
            )
            yield Label(f"Internal name: [bold]{self.project.name}-{self.asset.name}[/]")
            if self.asset.icon_path:
                yield Label(f"Icon: {self.asset.icon_path}")
            if lua_highlighting_available():
                yield Label(
                    "[bold]Generated Lua[/] [dim](clic pour sélectionner le texte, ou bouton Copier)[/]"
                )
            else:
                yield Label(
                    "[bold]Generated Lua[/] [yellow]Coloration Lua indisponible : "
                    "pip install tree-sitter tree-sitter-lua[/]"
                )
            yield lua_text_area(
                self._lua, read_only=True, classes="lua-preview", id="ad-code"
            )
            yield Static("", id="ad-test-result")
            with Horizontal(classes="button-row"):
                yield Button("Tester", id="ad-test")
                yield Button("Viewer", id="ad-viewer")
                yield Button("Copy code", id="ad-copy")
                yield Button("Delete", variant="error", id="ad-delete")
                yield Button("Close", id="ad-close")

    @on(Button.Pressed, "#ad-viewer")
    def open_viewer(self) -> None:
        """Open the graphical asset viewer in a separate window."""
        term = window_utils.find_terminal()
        if not term:
            self.app.notify(
                "Aucun terminal (konsole/xterm) pour ouvrir le viewer", severity="error"
            )
            return
        cmd = window_utils.terminal_command(term, [
            sys.executable, "-m", "factorio_mod_studio.viewer",
            str(self.project.path), self.asset.name,
        ])
        try:
            subprocess.Popen(cmd)
            self.app.notify("Viewer ouvert dans une fenêtre séparée", severity="information")
        except OSError as exc:
            self.app.notify(f"Impossible d'ouvrir le viewer : {exc}", severity="error")

    @on(Button.Pressed, "#ad-test")
    def test_asset(self) -> None:
        """Run the graphics validation for this single asset."""
        issues = validate_asset(self.project, self.asset)
        if not issues:
            self.test_result = "[green][OK][/] Asset valid"
        else:
            lines = []
            for issue in issues:
                if issue.severity == "error":
                    lines.append(f"[red][ERROR][/] {issue.message}")
                elif issue.severity == "warning":
                    lines.append(f"[yellow][WARN][/] {issue.message}")
                else:
                    lines.append(f"[green][OK][/] {issue.message}")
            self.test_result = "\n".join(lines)
        self.query_one("#ad-test-result", Static).update(self.test_result)

    @on(Button.Pressed, "#ad-copy")
    def copy_code(self) -> None:
        self.app.copy_to_clipboard(self._lua)
        self.app.notify("Code copied to clipboard", severity="information")

    @on(Button.Pressed, "#ad-delete")
    def delete_asset(self) -> None:
        self.project.remove_asset(self.asset.id)
        self.app.notify(f"Asset '{self.asset.name}' deleted", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#ad-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


# ---------------------------------------------------------------------------
# Deploy Screen (modal) — copy the mod into the Factorio mods folder
# ---------------------------------------------------------------------------

class DeployScreen(ModalScreen):
    CSS = """
    DeployScreen {
        align: center middle;
    }
    #deploy-dialog {
        width: 70;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #deploy-scroll {
        height: 1fr;
    }
    #deploy-dialog Label {
        margin-top: 1;
    }
    .button-row {
        height: auto;
        margin-top: 2;
        align-horizontal: right;
    }
    .button-row Button {
        margin-left: 2;
    }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="deploy-dialog"):
            yield Label(f"[bold]Déployer le mod : {self.project.name}[/]")
            with VerticalScroll(id="deploy-scroll"):
                yield Label("Dossier mods de Factorio :")
                yield Input(value=str(default_mods_folder()), id="deploy-path")
                yield Label(
                    "[dim]Le dossier du mod y est copié, ou mis à jour s'il existe déjà.[/]"
                )
            with Horizontal(classes="button-row"):
                yield Button("Déployer / Mettre à jour", variant="success", id="deploy-go")
                yield Button("Annuler", id="deploy-cancel")

    @on(Button.Pressed, "#deploy-go")
    def deploy(self) -> None:
        target = self.query_one("#deploy-path", Input).value.strip()
        if not target:
            self.app.notify("Dossier de destination requis", severity="error")
            return
        try:
            destination = deploy_project(self.project, Path(target))
        except Exception as exc:
            self.app.notify(f"Échec du déploiement : {exc}", severity="error")
            return
        self.app.notify(f"Mod déployé dans [bold]{destination}[/]", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#deploy-cancel")
    def cancel(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


# ---------------------------------------------------------------------------
# Add Asset Screen (modal)
# ---------------------------------------------------------------------------

class AddAssetScreen(ModalScreen):
    """Add an asset through a configuration page tailored to its type.

    Common fields (name, icon, description) are always shown; the type
    select swaps the type-specific fields (prerequisites and fioles for
    a technology, ingredients for a recipe, crafting speed for an entity...).
    """

    CSS = """
    AddAssetScreen {
        align: center middle;
    }
    #add-asset-dialog {
        width: 70;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #add-asset-scroll {
        height: 1fr;
    }
    #type-fields {
        /* Vertical containers default to height: 1fr with overflow hidden,
           which collapses this container inside the scroll viewport and
           hides the type-specific fields from the scroll range. */
        height: auto;
    }
    .form-row {
        height: auto;
        margin-bottom: 1;
    }
    .form-row Label {
        width: 22;
    }
    .type-fields-label {
        text-style: bold;
        color: $accent;
        margin-top: 1;
    }
    .code-field {
        height: auto;
        margin-bottom: 1;
    }
    .code-input {
        height: 6;
    }
    .button-row {
        height: auto;
        margin-top: 1;
        align-horizontal: right;
    }
    .button-row Button {
        margin-left: 2;
    }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    @staticmethod
    def make_field(spec: dict) -> Widget:
        """Build one form row (or checkbox) from a field spec."""
        key, label, kind = spec["key"], spec["label"], spec["kind"]
        default = spec.get("default", "")
        if kind == "bool":
            return Checkbox(label, value=bool(default), id=f"tf-{key}")
        if kind == "code":
            if not lua_highlighting_available():
                label = f"{label} (coloration Lua indisponible)"
            return Vertical(
                Label(label),
                lua_text_area(
                    str(default),
                    placeholder=spec.get("placeholder", ""),
                    id=f"tf-{key}",
                    classes="code-input",
                ),
                classes="code-field",
            )
        return Horizontal(
            Label(label),
            Input(
                value=str(default),
                placeholder=spec.get("placeholder", ""),
                id=f"tf-{key}",
            ),
            classes="form-row",
        )

    def compose(self) -> ComposeResult:
        type_options = []
        for category in CATEGORY_ORDER:
            for key in DEFAULT_TEMPLATES:
                if TEMPLATE_CATEGORIES.get(key) == category:
                    type_options.append((ASSET_CATEGORIES[category], key))
        with Vertical(id="add-asset-dialog"):
            yield Label("[bold]Add New Asset[/]")
            with VerticalScroll(id="add-asset-scroll"):
                with Horizontal(classes="form-row"):
                    yield Label("Type:")
                    yield Select(
                        type_options,
                        value="item",
                        id="aa-type",
                        allow_blank=False,
                    )
                with Horizontal(classes="form-row"):
                    yield Label("Internal name:")
                    yield Input(placeholder="my-item", id="aa-name")
                with Horizontal(classes="form-row"):
                    yield Label("Display name:")
                    yield Input(placeholder="My Item", id="aa-locale")
                with Horizontal(classes="form-row"):
                    yield Label("Icon (optional):")
                    yield Input(placeholder="graphics/icons/my-item.png", id="aa-icon")
                with Horizontal(classes="form-row", id="aa-desc-row"):
                    yield Label("Description:")
                    yield Input(placeholder="A cool item", id="aa-desc")
                yield Label("Configuration du type :", classes="type-fields-label")
                with Vertical(id="type-fields"):
                    for spec in FIELD_SPECS["item"]:
                        yield self.make_field(spec)
            with Horizontal(classes="button-row"):
                yield Button("Add", variant="success", id="aa-add")
                yield Button("Cancel", id="aa-cancel")

    @on(Select.Changed, "#aa-type")
    async def type_changed(self, event: Select.Changed) -> None:
        await self.rebuild_type_fields(event.value)

    async def rebuild_type_fields(self, asset_type: str) -> None:
        """Swap the type-specific configuration fields."""
        container = self.query_one("#type-fields", Vertical)
        await container.remove_children()
        for spec in FIELD_SPECS.get(asset_type, []):
            await container.mount(self.make_field(spec))
        if asset_type == "recipe":
            await container.mount(Button("Base game assets", id="aa-base-assets"))
        self.query_one("#aa-desc-row").display = \
            asset_type in DESCRIPTION_TYPES

    @on(Button.Pressed, "#aa-base-assets")
    def browse_base_assets(self) -> None:
        self.app.push_screen(
            BaseAssetBrowserScreen(self.app.preferences, target_fields=True),
            callback=self._on_base_asset_selected,
        )

    def _on_base_asset_selected(self, result) -> None:
        if not result:
            return
        target = result.get("target", "ingredients")
        field = self.query_one(f"#tf-{target}", Input)
        entry = f"{result['name']}:1"
        field.value = f"{field.value.strip()}, {entry}" if field.value.strip() else entry
        self.app.notify(f"{result['name']} ajouté à {target}", severity="information")

    @on(Button.Pressed, "#aa-add")
    def add(self) -> None:
        asset_type = self.query_one("#aa-type", Select).value
        name = self.query_one("#aa-name", Input).value.strip()
        locale = self.query_one("#aa-locale", Input).value.strip()
        icon = self.query_one("#aa-icon", Input).value.strip()
        desc = self.query_one("#aa-desc", Input).value.strip()

        if not name:
            self.app.notify("Internal name is required", severity="error")
            return
        if not locale:
            locale = name

        values = {}
        for spec in FIELD_SPECS.get(asset_type, []):
            key = spec["key"]
            if spec["kind"] == "bool":
                values[key] = self.query_one(f"#tf-{key}", Checkbox).value
            elif spec["kind"] == "code":
                values[key] = self.query_one(f"#tf-{key}", TextArea).text
            else:
                values[key] = self.query_one(f"#tf-{key}", Input).value

        try:
            config = build_config(asset_type, values)
        except ValueError as exc:
            self.app.notify(str(exc), severity="error")
            return

        if desc and asset_type in DESCRIPTION_TYPES:
            config["description"] = desc

        if asset_type in DEFAULT_TEMPLATES:
            defaults = DEFAULT_TEMPLATES[asset_type].get("defaults", {})
            config = {**defaults, **config}

        create_asset(
            self.project,
            asset_type=asset_type,
            name=name,
            locale_name=locale,
            icon_path=icon,
            config=config,
        )
        self.app.notify(f"Asset '{name}' added!", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#aa-cancel")
    def cancel(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)
