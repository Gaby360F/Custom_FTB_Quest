"""Searchable Factorio base-game asset browser with icon previews."""

from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, OptionList, Select, Static
from textual.widgets._option_list import Option
from textual import on

from ..core.factorio_assets import FactorioAsset, FactorioAssetIndex
from ..core.preferences import StudioPreferences
from ..core.render import load_png_text
from .preferences import PreferencesScreen


TYPE_OPTIONS = [
    ("Items", "item"), ("Recipes", "recipe"), ("Technologies", "technology"),
    ("Entities / enemies", "entity"), ("All types", "all"),
]


class BaseAssetBrowserScreen(ModalScreen):
    CSS = """
    BaseAssetBrowserScreen { align: center middle; }
    #base-dialog {
        width: 88;
        height: 92%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #base-controls { height: auto; }
    #base-list { height: 1fr; }
    #base-preview { width: 32; height: 1fr; border-left: solid $primary; padding: 0 1; }
    #base-folder-label { color: $text-muted; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, preferences: StudioPreferences, target_fields: bool = False,
                 **kwargs):
        super().__init__(**kwargs)
        self.preferences = preferences
        self.target_fields = target_fields
        self.assets: list[FactorioAsset] = []
        self._visible: dict[str, FactorioAsset] = {}
        self.selected_asset: FactorioAsset | None = None
        self.error = ""
        self._load_assets()

    def _load_assets(self) -> None:
        folder = self.preferences.factorio_data_folder
        self.error = ""
        self.assets = []
        if not folder:
            self.error = "Aucun dossier Factorio configuré. Ouvre Settings puis indique son chemin."
            return
        try:
            self.assets = FactorioAssetIndex(Path(folder).expanduser()).scan()
        except (ValueError, OSError) as exc:
            self.error = str(exc)

    def _options_for(self, query: str = "", asset_type: str = "item"):
        query = query.strip().lower()
        visible = {}
        options = []
        for asset in self.assets:
            if asset_type != "all":
                wanted = "entity" if asset_type == "entity" else asset_type
                if asset.asset_type != wanted and not (
                    asset_type == "entity" and asset.asset_type == "enemy"
                ):
                    continue
            if query and query not in asset.name.lower():
                continue
            key = f"{asset.asset_type}:{asset.name}"
            visible[key] = asset
            options.append(Option(f"{asset.name}  [{asset.asset_type}]", id=key))
        return options, visible

    def _refresh_list(self) -> None:
        query = self.query_one("#base-search", Input).value
        asset_type = str(self.query_one("#base-type", Select).value)
        options, self._visible = self._options_for(query, asset_type)
        self.query_one("#base-list", OptionList).set_options(options)

    def _update_preview(self) -> None:
        asset = self.selected_asset
        if asset is None:
            self.query_one("#base-preview", Static).update(
                "Sélectionne un asset pour voir son icône."
            )
            return
        if asset.icon_path and asset.icon_path.is_file():
            try:
                preview = load_png_text(asset.icon_path, max_size=24)
            except Exception:
                preview = Text("Icône illisible", style="red")
        else:
            preview = Text("Icône non trouvée", style="yellow")
        preview.append(f"\n{asset.name}\n{asset.asset_type}", style="bold")
        self.query_one("#base-preview", Static).update(preview)

    def compose(self) -> ComposeResult:
        options, self._visible = self._options_for()
        with Vertical(id="base-dialog"):
            yield Label("[bold]Factorio base-game assets[/]")
            yield Label(self.preferences.factorio_data_folder or "Dossier non configuré",
                        id="base-folder-label", classes="path-label")
            if self.error:
                yield Label(f"[yellow]{self.error}[/]", id="base-error")
            with Horizontal(classes="form-row", id="base-controls"):
                yield Input(placeholder="Rechercher un nom...", id="base-search")
                yield Select(TYPE_OPTIONS, value="item", id="base-type")
                if self.target_fields:
                    yield Select([
                        ("Ingrédients", "ingredients"), ("Résultats", "results"),
                    ], value="ingredients", id="base-target")
                yield Button("Reload", id="base-reload")
                yield Button("Settings", id="base-settings")
            yield OptionList(*options, id="base-list")
            yield Static("Sélectionne un asset pour voir son icône.", id="base-preview")
            with Horizontal(classes="button-row"):
                yield Button("Use selected", variant="success", id="base-use")
                yield Button("Close", id="base-close")

    @on(Input.Changed, "#base-search")
    def search_changed(self) -> None:
        self._refresh_list()

    @on(Select.Changed, "#base-type")
    def type_changed(self) -> None:
        self._refresh_list()

    @on(OptionList.OptionSelected, "#base-list")
    def asset_selected(self, event: OptionList.OptionSelected) -> None:
        asset = self._visible.get(event.option.id or "")
        if asset is None:
            return
        self.selected_asset = asset
        self._update_preview()

    @on(Button.Pressed, "#base-reload")
    def reload(self) -> None:
        self._load_assets()
        self.query_one("#base-folder-label", Label).update(
            self.preferences.factorio_data_folder or "Dossier non configuré"
        )
        self._refresh_list()

    @on(Button.Pressed, "#base-settings")
    def settings(self) -> None:
        self.app.push_screen(PreferencesScreen(), callback=self._preferences_closed)

    def _preferences_closed(self, result) -> None:
        self.preferences = self.app.preferences
        self._load_assets()
        self.query_one("#base-folder-label", Label).update(
            self.preferences.factorio_data_folder or "Dossier non configuré"
        )
        self._refresh_list()

    @on(Button.Pressed, "#base-use")
    def use_asset(self) -> None:
        if self.selected_asset is None:
            self.app.notify("Sélectionne d'abord un asset", severity="warning")
            return
        target = "ingredients"
        if self.target_fields:
            target = str(self.query_one("#base-target", Select).value)
        self.dismiss({"name": self.selected_asset.name, "target": target})

    @on(Button.Pressed, "#base-close")
    def close(self) -> None:
        self.dismiss(None)

    def action_dismiss(self) -> None:
        self.dismiss(None)
