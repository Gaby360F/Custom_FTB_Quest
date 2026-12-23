"""Dashboard dialog for importing an existing Factorio mod."""

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label
from textual import on

from ..core.importer import import_project


class ImportScreen(ModalScreen):
    CSS = """
    ImportScreen { align: center middle; }
    #import-dialog {
        width: 68;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #import-scroll { height: 1fr; max-height: 18; }
    .button-row { height: auto; margin-top: 2; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def __init__(self, projects_root: Path, **kwargs):
        super().__init__(**kwargs)
        self.projects_root = Path(projects_root)

    def compose(self) -> ComposeResult:
        with Vertical(id="import-dialog"):
            yield Label("[bold]Importer un mod Factorio existant[/]")
            with VerticalScroll(id="import-scroll"):
                yield Label("Dossier du mod (contient info.json) :")
                yield Input(value=str(Path.home()), id="import-source")
                yield Label("Nom du projet (optionnel) :")
                yield Input(placeholder="mon-mod", id="import-name")
                yield Label(
                    "[dim]Le Lua d'origine est conservé dans custom-data.lua. "
                    "Tu pourras ensuite ajouter des assets Studio sans le supprimer.[/]"
                )
            with Horizontal(classes="button-row"):
                yield Button("Importer", variant="success", id="import-go")
                yield Button("Cancel", id="import-cancel")

    @on(Button.Pressed, "#import-go")
    def import_mod(self) -> None:
        source = self.query_one("#import-source", Input).value.strip()
        name = self.query_one("#import-name", Input).value.strip()
        if not source:
            self.app.notify("Dossier source requis", severity="error")
            return
        try:
            project = import_project(Path(source).expanduser(), self.projects_root, name)
        except (ValueError, OSError) as exc:
            self.app.notify(str(exc), severity="error")
            return
        self.app.notify(
            f"Mod '{project.name}' importé (code full custom préservé)",
            severity="information",
        )
        self.dismiss(project)

    @on(Button.Pressed, "#import-cancel")
    def cancel(self) -> None:
        self.dismiss(None)

    def action_dismiss(self) -> None:
        self.dismiss(None)
