"""Project backup and restore dialog."""

from pathlib import Path
import zipfile

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, Static
from textual import on

from ..core.backup import create_backup, restore_project
from ..core.project import ModProject


class BackupScreen(ModalScreen):
    CSS = """
    BackupScreen { align: center middle; }
    #backup-dialog {
        width: 72;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #backup-result { height: auto; max-height: 6; margin-top: 1; }
    .button-row { height: auto; margin-top: 2; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="backup-dialog"):
            yield Label(f"[bold]Sauvegardes — {self.project.name}[/]")
            yield Button("Créer une sauvegarde complète", id="backup-create")
            yield Label("Fichier ZIP à restaurer :")
            yield Input(placeholder="/chemin/vers/sauvegarde.zip", id="backup-file")
            yield Checkbox(
                "Remplacer le projet actuel (sauvegarde de sécurité d'abord)",
                value=False,
                id="backup-replace",
            )
            yield Static("", id="backup-result")
            with Horizontal(classes="button-row"):
                yield Button("Restaurer", variant="success", id="backup-restore")
                yield Button("Close", id="backup-close")

    @on(Button.Pressed, "#backup-create")
    def create(self) -> None:
        try:
            archive = create_backup(self.project)
        except (OSError, ValueError) as exc:
            self.app.notify(f"Sauvegarde impossible : {exc}", severity="error")
            return
        self.app.copy_to_clipboard(str(archive))
        self.query_one("#backup-result", Static).update(
            f"[green]Sauvegarde créée : {archive}[/]"
        )
        self.app.notify("Sauvegarde créée et chemin copié", severity="information")

    @on(Button.Pressed, "#backup-restore")
    def restore(self) -> None:
        backup = self.query_one("#backup-file", Input).value.strip()
        if not backup:
            self.app.notify("Chemin de la sauvegarde requis", severity="error")
            return
        replace = self.query_one("#backup-replace", Checkbox).value
        try:
            destination = restore_project(
                self.project, Path(backup).expanduser(), replace=replace
            )
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            self.app.notify(f"Restauration impossible : {exc}", severity="error")
            return
        self.app.notify(f"Projet restauré : {destination}", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#backup-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)
