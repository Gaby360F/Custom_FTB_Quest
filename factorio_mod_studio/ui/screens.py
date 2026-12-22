"""Textual screens for Factorio Mod Studio."""

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll, Container
from textual.screen import Screen, ModalScreen
from textual.widget import Widget
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    ListView,
    ListItem,
    Select,
    Static,
    TextArea,
    TabbedContent,
    TabPane,
    DataTable,
    Checkbox,
)
from textual import on
from textual.message import Message

from ..core.project import ModProject, ModAsset, create_project, list_projects, sanitize_name
from ..core.generator import create_asset
from ..core.assets import AssetDetector, get_factorio_path_for_asset
from ..core.templates import DEFAULT_TEMPLATES
from .widgets import ProjectCard, AssetRow, DetectedAssetRow, EmptyState


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

class ProjectSelected(Message):
    def __init__(self, project: ModProject):
        super().__init__()
        self.project = project


class AssetCreated(Message):
    def __init__(self, project: ModProject):
        super().__init__()
        self.project = project


# ---------------------------------------------------------------------------
# Dashboard Screen — list all projects
# ---------------------------------------------------------------------------

class DashboardScreen(Screen):
    CSS = """
    DashboardScreen > Vertical {
        padding: 1 2;
    }
    .header-bar {
        height: 3;
        background: $boost;
        padding: 0 2;
    }
    .project-grid {
        height: auto;
    }
    ProjectCard {
        width: 40;
        height: auto;
        border: solid $primary;
        padding: 1 2;
        margin: 1;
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
                yield Static(f"  Projects: {self.projects_root}", classes="path-label")
            yield Label("Your mods:", classes="section-label")
            with VerticalScroll(classes="project-grid"):
                projects = list_projects(self.projects_root)
                if projects:
                    for proj in projects:
                        yield ProjectCard(proj)
                else:
                    yield EmptyState(
                        "No projects yet.\nPress [bold]n[/] to create your first mod!"
                    )
        yield Footer()

    @on(Button.Pressed, "#new-project-btn")
    def new_project(self) -> None:
        self.app.push_screen(NewProjectScreen(self.projects_root))

    def action_new_project(self) -> None:
        self.app.push_screen(NewProjectScreen(self.projects_root))

    def action_refresh(self) -> None:
        self.refresh()

    @on(Button.Pressed)
    def card_button(self, event: Button.Pressed) -> None:
        btn_id = event.button.id or ""
        if btn_id.startswith("open-"):
            name = btn_id[5:]
            proj = ModProject.load(self.projects_root / name)
            if proj:
                self.app.push_screen(ProjectScreen(proj))
        elif btn_id.startswith("delete-"):
            name = btn_id[7:]
            self.app.notify(f"Delete '{name}' — not implemented yet", severity="warning")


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
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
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
        height: auto;
        padding: 0 1;
        margin-bottom: 1;
    }
    .toolbar {
        height: auto;
        padding: 1;
        background: $panel;
    }
    .toolbar Button {
        margin-right: 1;
    }
    """

    BINDINGS = [
        ("a", "add_asset", "Add Asset"),
        ("b", "browse_assets", "Browse Files"),
        ("r", "regenerate", "Regenerate Code"),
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
                            yield Button("+ Add Asset", variant="primary", id="add-asset-btn")
                            yield Button("Browse Files", id="browse-btn")
                            yield Button("Regenerate", id="regen-btn")
                        with VerticalScroll(classes="asset-list"):
                            if self.project.assets:
                                for asset in self.project.assets:
                                    yield AssetRow(asset)
                            else:
                                yield EmptyState(
                                    "No assets yet. Click '+ Add Asset' to get started!"
                                )
                with TabPane("Project Info", id="info"):
                    yield Static(self._info_text())
                with TabPane("Detected Files", id="detected"):
                    with VerticalScroll():
                        detector = AssetDetector(self.project.path)
                        detected = detector.scan()
                        if detected:
                            for a in detected:
                                yield DetectedAssetRow(a)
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
            f"  [dim]Files in the project folder are auto-detected in the 'Detected Files' tab.[/]"
        )

    def action_add_asset(self) -> None:
        self.app.push_screen(AddAssetScreen(self.project))

    def action_browse_assets(self) -> None:
        self.query_one(TabbedContent).active = "detected"

    def action_regenerate(self) -> None:
        self.project.regenerate_code()
        self.app.notify("Code regenerated!", severity="information")
        self.refresh()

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
# Add Asset Screen (modal)
# ---------------------------------------------------------------------------

class AddAssetScreen(ModalScreen):
    CSS = """
    AddAssetScreen {
        align: center middle;
    }
    #add-asset-dialog {
        width: 70;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    .form-row {
        height: auto;
        margin-bottom: 1;
    }
    .form-row Label {
        width: 20;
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
        # Build asset type options from DEFAULT_TEMPLATES
        type_options = [
            (info["name"], key) for key, info in DEFAULT_TEMPLATES.items()
        ]
        with Vertical(id="add-asset-dialog"):
            yield Label("[bold]Add New Asset[/]")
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
            with Horizontal(classes="form-row"):
                yield Label("Description:")
                yield Input(placeholder="A cool item", id="aa-desc")
            with Horizontal(classes="button-row"):
                yield Button("Add", variant="success", id="aa-add")
                yield Button("Cancel", id="aa-cancel")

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

        config = {}
        if desc:
            config["description"] = desc

        # Apply template defaults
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
