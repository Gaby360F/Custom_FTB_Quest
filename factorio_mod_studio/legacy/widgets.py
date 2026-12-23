"""Custom Textual widgets for Factorio Mod Studio.

All interactive widgets are mouse-enabled:
- ProjectCard: click to open the project
- AssetRow: click to inspect the asset (preview + delete)
- DetectedAssetRow: click to copy the Factorio path to the clipboard

Keyboard users can focus a widget and press Enter for the same actions.
"""

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Button, Static


class ProjectCard(Widget):
    """A clickable card representing a mod project in the dashboard."""

    can_focus = True
    BINDINGS = [("enter", "open", "Open")]

    class Opened(Message):
        """Posted when the user clicks the card (or presses Enter)."""

        def __init__(self, project) -> None:
            super().__init__()
            self.project = project

    def __init__(self, project, **kwargs):
        super().__init__(**kwargs)
        self.project = project

    def compose(self) -> ComposeResult:
        yield Static(f"[bold]{self.project.title}[/]", classes="card-title")
        yield Static(f"Name: {self.project.name}", classes="card-subtitle")
        yield Static(f"Version: {self.project.version}", classes="card-meta")
        yield Static(f"Assets: {len(self.project.assets)}", classes="card-meta")
        with Horizontal(classes="card-buttons"):
            yield Button("Open", variant="primary", id=f"open-{self.project.name}")
            yield Button("Delete", variant="error", id=f"delete-{self.project.name}")

    def _on_click(self, event: events.Click) -> None:
        if isinstance(event.widget, Button):
            return  # buttons handle their own clicks
        event.stop()
        self.action_open()

    def action_open(self) -> None:
        self.post_message(self.Opened(self.project))


class AssetRow(Static):
    """A clickable asset row: click to inspect the asset."""

    can_focus = True
    BINDINGS = [
        ("enter", "select", "Inspect"),
        ("c", "code", "View code"),
    ]

    class Selected(Message):
        """Posted when the user clicks the row, presses Enter or 'c'."""

        def __init__(self, asset) -> None:
            super().__init__()
            self.asset = asset

    def __init__(self, asset, **kwargs):
        super().__init__(**kwargs)
        self.asset = asset

    def render(self):
        icon = {
            "item": "📦",
            "tool": "🔧",
            "recipe": "⚗️",
            "technology": "🔬",
            "entity": "🏭",
            "item_group": "🗂️",
            "enemy": "👹",
        }.get(self.asset.asset_type, "📄")
        return f"{icon} [bold]{self.asset.locale_name}[/] [dim]({self.asset.asset_type})[/]"

    def _on_click(self, event: events.Click) -> None:
        event.stop()
        self.action_select()

    def action_select(self) -> None:
        self.post_message(self.Selected(self.asset))

    def action_code(self) -> None:
        self.post_message(self.Selected(self.asset))


class DetectedAssetRow(Static):
    """A detected file row: click to copy its Factorio path to the clipboard."""

    can_focus = True
    BINDINGS = [("enter", "copy_path", "Copy path")]

    def __init__(self, asset_info, project_name: str = "", **kwargs):
        super().__init__(**kwargs)
        self.info = asset_info
        self.project_name = project_name

    def render(self):
        icon = "🖼️" if self.info["type"] == "image" else "🔊"
        return (
            f"{icon} {self.info['path']}\n"
            f"  [dim]{self.info['suggested_use']} — click to copy path[/]"
        )

    def factorio_path(self) -> str:
        path = self.info["path"]
        if self.project_name:
            return f"__{self.project_name}/{path}"
        return path

    def _on_click(self, event: events.Click) -> None:
        event.stop()
        self.action_copy_path()

    def action_copy_path(self) -> None:
        path = self.factorio_path()
        self.app.copy_to_clipboard(path)
        self.app.notify(
            f"Copied [bold]{path}[/] — paste it into the Icon field",
            severity="information",
        )


class EmptyState(Static):
    """Shown when a list is empty."""

    def __init__(self, message: str, **kwargs):
        super().__init__(message, **kwargs)
        self.add_class("empty-state")
