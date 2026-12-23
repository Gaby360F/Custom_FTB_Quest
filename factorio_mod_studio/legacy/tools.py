"""Project-level tools: validation, presets, editing, export and reports."""

from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static, TextArea
from textual import on

from ..core.balance import balance_project, format_balance_report
from ..core.documentation import generate_documentation, write_documentation
from ..core.editing import read_settings, save_project_files
from ..core.lua import check_lua_text
from ..core.locale import locale_path, validate_locale_text
from ..core.packaging import export_mod
from ..core.presets import apply_preset, preset_options
from ..core.project import ModProject
from ..core.validator import validate_mod
from .backup import BackupScreen
from .dependency_graph import DependencyGraphScreen


def _issue_text(issues) -> Text:
    text = Text()
    if not issues:
        text.append("[OK] No issues", style="green")
        return text
    for issue in issues:
        if issue.severity == "error":
            tag, style = "[ERROR]", "red"
        elif issue.severity == "warning":
            tag, style = "[WARN]", "yellow"
        else:
            tag, style = "[OK]", "green"
        text.append(f"{tag} {issue.asset}: {issue.message}\n", style=style)
    return text


class ToolsScreen(ModalScreen):
    """Menu giving access to all project-level helpers."""

    CSS = """
    ToolsScreen { align: center middle; }
    #tools-dialog {
        width: 64;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #tools-scroll { height: 1fr; }
    #tools-dialog Button { margin: 1 1 0 0; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="tools-dialog"):
            yield Label(f"[bold]Project tools — {self.project.name}[/]")
            with VerticalScroll(id="tools-scroll"):
                yield Label("Validate, template, edit, export and analyze your mod:")
                yield Button("Validate complete mod", id="tools-validate")
                yield Button("Apply a ready-made preset", id="tools-presets")
                yield Button("Edit settings & locales", id="tools-edit")
                yield Button("Export ZIP / version / changelog", id="tools-export")
                yield Button("Balance report", id="tools-balance")
                yield Button("Generate documentation", id="tools-docs")
                yield Button("Dependency graph", id="tools-graph")
                yield Button("Backups & restore", id="tools-backups")
            with Horizontal(classes="button-row"):
                yield Button("Close", id="tools-close")

    def _open(self, screen) -> None:
        self.app.push_screen(screen, callback=self._tool_closed)

    def _tool_closed(self, result) -> None:
        loaded = ModProject.load(self.project.path)
        if loaded:
            self.project = loaded

    @on(Button.Pressed, "#tools-validate")
    def validate(self) -> None:
        self._open(ValidationScreen(self.project))

    @on(Button.Pressed, "#tools-presets")
    def presets(self) -> None:
        self._open(PresetScreen(self.project))

    @on(Button.Pressed, "#tools-edit")
    def edit(self) -> None:
        self._open(EditFilesScreen(self.project))

    @on(Button.Pressed, "#tools-export")
    def export(self) -> None:
        self._open(ExportScreen(self.project))

    @on(Button.Pressed, "#tools-balance")
    def balance(self) -> None:
        self._open(BalanceScreen(self.project))

    @on(Button.Pressed, "#tools-docs")
    def docs(self) -> None:
        self._open(DocumentationScreen(self.project))

    @on(Button.Pressed, "#tools-graph")
    def graph(self) -> None:
        self._open(DependencyGraphScreen(self.project))

    @on(Button.Pressed, "#tools-backups")
    def backups(self) -> None:
        self._open(BackupScreen(self.project))

    @on(Button.Pressed, "#tools-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


class ValidationScreen(ModalScreen):
    CSS = """
    ValidationScreen { align: center middle; }
    #validation-dialog {
        width: 76;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #validation-scroll { height: 1fr; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def report_text(self) -> Text:
        return _issue_text(validate_mod(self.project))

    def compose(self) -> ComposeResult:
        with Vertical(id="validation-dialog"):
            yield Label("[bold]Complete mod validation[/]")
            with VerticalScroll(id="validation-scroll"):
                yield Static(self.report_text(), id="validation-report")
            with Horizontal(classes="button-row"):
                yield Button("Run again", id="validation-run")
                yield Button("Close", id="validation-close")

    @on(Button.Pressed, "#validation-run")
    def run(self) -> None:
        self.query_one("#validation-report", Static).update(self.report_text())

    @on(Button.Pressed, "#validation-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


class PresetScreen(ModalScreen):
    CSS = """
    PresetScreen { align: center middle; }
    #preset-dialog {
        width: 64;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    .button-row { height: auto; margin-top: 2; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="preset-dialog"):
            yield Label("[bold]Apply a ready-made preset[/]")
            yield Label("Creates a connected set of assets with valid references:")
            yield Select(preset_options(), value="production_chain", id="preset-select")
            yield Label(
                "Production chain: miner → assembler → recipes → technology.\n"
                "Defensive base: machine, reward recipe, technology and enemy loot."
            )
            with Horizontal(classes="button-row"):
                yield Button("Apply", variant="success", id="preset-apply")
                yield Button("Cancel", id="preset-cancel")

    @on(Button.Pressed, "#preset-apply")
    def apply(self) -> None:
        preset_id = self.query_one("#preset-select", Select).value
        try:
            created = apply_preset(self.project, str(preset_id))
        except (ValueError, OSError) as exc:
            self.app.notify(str(exc), severity="error")
            return
        self.app.notify(f"{len(created)} assets created from preset", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#preset-cancel")
    def cancel(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


class EditFilesScreen(ModalScreen):
    CSS = """
    EditFilesScreen { align: center middle; }
    #edit-dialog {
        width: 82;
        height: 92%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #edit-scroll { height: 1fr; }
    .edit-code { height: 12; }
    .edit-locale { height: 10; }
    #edit-result { height: auto; max-height: 8; margin-top: 1; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def _locale_text(self, language: str) -> str:
        path = locale_path(self.project, language)
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def compose(self) -> ComposeResult:
        with Vertical(id="edit-dialog"):
            yield Label("[bold]Edit settings and locales[/]")
            with VerticalScroll(id="edit-scroll"):
                yield Label("settings.lua — Lua syntax is checked before saving")
                yield TextArea(read_settings(self.project), id="edit-settings",
                               classes="edit-code")
                yield Label("Locale English — required keys are checked")
                yield TextArea(self._locale_text("en"), id="edit-locale-en",
                               classes="edit-locale")
                yield Label("Locale French (optional)")
                yield TextArea(self._locale_text("fr"), id="edit-locale-fr",
                               classes="edit-locale")
                yield Static("", id="edit-result")
            with Horizontal(classes="button-row"):
                yield Button("Validate", id="edit-validate")
                yield Button("Save", variant="success", id="edit-save")
                yield Button("Close", id="edit-close")

    def _texts(self) -> tuple[str, str, str]:
        return (
            self.query_one("#edit-settings", TextArea).text,
            self.query_one("#edit-locale-en", TextArea).text,
            self.query_one("#edit-locale-fr", TextArea).text,
        )

    def _validation_issues(self):
        settings, english, french = self._texts()
        issues = check_lua_text("settings.lua", settings)
        issues.extend(validate_locale_text(self.project, english, "en"))
        french_path = locale_path(self.project, "fr")
        if french.strip() or french_path.exists():
            issues.extend(validate_locale_text(self.project, french, "fr"))
        return issues

    @on(Button.Pressed, "#edit-validate")
    def validate(self) -> None:
        self.query_one("#edit-result", Static).update(_issue_text(self._validation_issues()))

    @on(Button.Pressed, "#edit-save")
    def save(self) -> None:
        settings, english, french = self._texts()
        locales = {"en": english}
        if french.strip() or locale_path(self.project, "fr").exists():
            locales["fr"] = french
        issues = save_project_files(self.project, settings, locales)
        self.query_one("#edit-result", Static).update(_issue_text(issues))
        if any(issue.severity == "error" for issue in issues):
            self.app.notify("Validation failed; files were not saved", severity="error")
            return
        self.app.notify("Settings and locales saved", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#edit-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


class ExportScreen(ModalScreen):
    CSS = """
    ExportScreen { align: center middle; }
    #export-dialog {
        width: 68;
        height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    .button-row { height: auto; margin-top: 2; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Cancel")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="export-dialog"):
            yield Label(f"[bold]Export {self.project.name}[/]")
            yield Label("Destination folder:")
            yield Input(value=str(self.project.path.parent / "dist"), id="export-destination")
            yield Label("Version increment:")
            yield Select([
                ("No increment", "none"),
                ("Patch (0.0.1 → 0.0.2)", "patch"),
                ("Minor (0.0.1 → 0.1.0)", "minor"),
                ("Major (0.0.1 → 1.0.0)", "major"),
            ], value="none", id="export-bump")
            yield Label("Changelog entry (optional):")
            yield Input(placeholder="Added copper production chain", id="export-changelog")
            with Horizontal(classes="button-row"):
                yield Button("Export ZIP", variant="success", id="export-go")
                yield Button("Cancel", id="export-cancel")

    @on(Button.Pressed, "#export-go")
    def export(self) -> None:
        destination = self.query_one("#export-destination", Input).value.strip()
        if not destination:
            self.app.notify("Destination folder is required", severity="error")
            return
        bump = str(self.query_one("#export-bump", Select).value)
        entry = self.query_one("#export-changelog", Input).value
        try:
            archive = export_mod(
                self.project, Path(destination).expanduser(), bump=bump,
                changelog_entry=entry,
            )
        except Exception as exc:
            self.app.notify(f"Export failed: {exc}", severity="error")
            return
        self.app.notify(f"ZIP created: {archive}", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#export-cancel")
    def cancel(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


class BalanceScreen(ModalScreen):
    CSS = """
    BalanceScreen { align: center middle; }
    #balance-dialog {
        width: 76;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #balance-scroll { height: 1fr; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="balance-dialog"):
            yield Label("[bold]Balance assistant[/]")
            with VerticalScroll(id="balance-scroll"):
                yield Static(format_balance_report(balance_project(self.project)),
                             id="balance-report")
            with Horizontal(classes="button-row"):
                yield Button("Refresh", id="balance-refresh")
                yield Button("Close", id="balance-close")

    @on(Button.Pressed, "#balance-refresh")
    def refresh_report(self) -> None:
        self.query_one("#balance-report", Static).update(
            format_balance_report(balance_project(self.project))
        )

    @on(Button.Pressed, "#balance-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)


class DocumentationScreen(ModalScreen):
    CSS = """
    DocumentationScreen { align: center middle; }
    #documentation-dialog {
        width: 76;
        height: 85%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #documentation-scroll { height: 1fr; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        with Vertical(id="documentation-dialog"):
            yield Label("[bold]Automatic mod documentation[/]")
            with VerticalScroll(id="documentation-scroll"):
                yield Static(generate_documentation(self.project), id="documentation-preview")
            with Horizontal(classes="button-row"):
                yield Button("Write documentation", variant="success", id="documentation-write")
                yield Button("Close", id="documentation-close")

    @on(Button.Pressed, "#documentation-write")
    def write(self) -> None:
        path = write_documentation(self.project)
        self.app.notify(f"Documentation written: {path}", severity="information")
        self.dismiss(True)

    @on(Button.Pressed, "#documentation-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)
