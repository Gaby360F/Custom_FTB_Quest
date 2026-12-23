"""Application preferences screen (Factorio installation folder...)."""

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static
from textual import on

from ..core.factorio_assets import FactorioAssetIndex


class PreferencesScreen(ModalScreen):
    CSS = """
    PreferencesScreen { align: center middle; }
    #preferences-dialog {
        width: 72;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #preferences-status { height: auto; margin-top: 1; }
    .button-row { height: auto; margin-top: 2; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def _folder(self) -> str:
        return self.app.preferences.factorio_data_folder

    def _status(self) -> str:
        folder = self._folder()
        if not folder:
            return "[yellow]Aucun dossier Factorio configuré.[/]"
        path = Path(folder).expanduser()
        if not path.is_dir():
            return f"[red]Dossier introuvable : {path}[/]"
        return f"[green]Dossier disponible : {path}[/]"

    def compose(self) -> ComposeResult:
        with Vertical(id="preferences-dialog"):
            yield Label("[bold]Application settings[/]")
            yield Label("Dossier de données Factorio (Linux) :")
            yield Input(value=self._folder(), id="preferences-folder",
                        placeholder="/opt/factorio/data ou /usr/share/factorio/data")
            yield Label(
                "[dim]Exemples : /opt/factorio/data, /usr/share/factorio/data, "
                "ou le dossier data/base de ton installation.[/]"
            )
            yield Static(self._status(), id="preferences-status")
            with Horizontal(classes="button-row"):
                yield Button("Vérifier", id="preferences-test")
                yield Button("Save", variant="success", id="preferences-save")
                yield Button("Cancel", id="preferences-cancel")

    @on(Button.Pressed, "#preferences-test")
    def test_folder(self) -> None:
        folder = self.query_one("#preferences-folder", Input).value.strip()
        if not folder:
            self.app.notify("Renseigne le dossier Factorio", severity="error")
            return
        try:
            assets = FactorioAssetIndex(Path(folder).expanduser()).scan()
        except (ValueError, OSError) as exc:
            self.query_one("#preferences-status", Static).update(f"[red]{exc}[/]")
            return
        self.query_one("#preferences-status", Static).update(
            f"[green]{len(assets)} assets indexés dans {folder}[/]"
        )

    @on(Button.Pressed, "#preferences-save")
    def save(self) -> None:
        folder = self.query_one("#preferences-folder", Input).value.strip()
        self.app.update_preferences(factorio_data_folder=folder)
        self.app.notify("Préférences enregistrées", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#preferences-cancel")
    def cancel(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)
