"""Custom Textual widgets for Factorio Mod Studio."""

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widget import Widget
from textual.widgets import (
    Button,
    DataTable,
    Label,
    Static,
    TextArea,
)
from textual import on


class ProjectCard(Widget):
    """A card representing a mod project in the dashboard."""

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


class AssetRow(Static):
    """A single asset row in the asset list."""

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
        }.get(self.asset.asset_type, "📄")
        return f"{icon} [bold]{self.asset.locale_name}[/] [dim]({self.asset.asset_type})[/]"


class DetectedAssetRow(Static):
    """A detected file row in the asset browser."""

    def __init__(self, asset_info, **kwargs):
        super().__init__(**kwargs)
        self.info = asset_info

    def render(self):
        icon = "🖼️" if self.info["type"] == "image" else "🔊"
        return (
            f"{icon} {self.info['path']}\n"
            f"  [dim]{self.info['suggested_use']}[/]"
        )


class EmptyState(Static):
    """Shown when a list is empty."""

    def __init__(self, message: str, **kwargs):
        super().__init__(message, **kwargs)
        self.add_class("empty-state")
