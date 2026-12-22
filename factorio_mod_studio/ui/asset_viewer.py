"""Graphical asset viewer.

Left side: the asset textures rendered as colored terminal blocks (icon,
picture, animation frames) with transparency composited over a Factorio-style
checkerboard. Right side: the graphics tests for this asset, refreshed in
real time (every second).
"""

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Label, Static

from ..core.generator import CodeGenerator
from ..core.project import ModAsset, ModProject
from ..core.render import load_png_text
from ..core.validator import validate_asset


class AssetViewerApp(App):
    """Asset textures on the left, live tests on the right."""

    CSS = """
    #viewer-left {
        width: 1fr;
        padding: 1;
    }
    #viewer-right {
        width: 44;
        border-left: solid $primary;
        padding: 0 1;
    }
    .viewer-image {
        margin-bottom: 1;
    }
    """

    TITLE = "Asset Viewer"

    def __init__(self, project: ModProject, asset: ModAsset, **kwargs):
        super().__init__(**kwargs)
        self.project = project
        self.asset = asset
        self.gen = CodeGenerator(project)

    def _load_image(self, factorio_path: str) -> Text:
        prefix = f"__{self.project.name}/"
        rel = factorio_path[len(prefix):] if factorio_path.startswith(prefix) else factorio_path
        path = self.project.path / rel
        if not path.is_file():
            return Text(f"(fichier introuvable : {rel})", style="red")
        try:
            return load_png_text(path)
        except Exception as exc:
            return Text(f"(PNG illisible : {exc})", style="red")

    def _results_text(self) -> Text:
        issues = validate_asset(self.project, self.asset)
        if not issues:
            return Text("[OK] Asset valid", style="green")
        text = Text()
        for issue in issues:
            if issue.severity == "error":
                text.append(f"[ERROR] {issue.message}\n", style="red")
            elif issue.severity == "warning":
                text.append(f"[WARN] {issue.message}\n", style="yellow")
            else:
                text.append(f"[OK] {issue.message}\n", style="green")
        return text

    def compose(self) -> ComposeResult:
        config = self.gen.prepare_config(self.asset)
        with Horizontal():
            with VerticalScroll(id="viewer-left"):
                yield Label(f"[bold]{self.asset.locale_name}[/] [dim]({self.asset.asset_type})[/]")
                icon = config.get("icon_path")
                if icon:
                    yield Label("Icône :")
                    yield Static(self._load_image(icon), classes="viewer-image", id="viewer-icon")
                picture = config.get("picture_path")
                if picture:
                    yield Label("Picture :")
                    yield Static(self._load_image(picture), classes="viewer-image", id="viewer-picture")
                animation = config.get("animation_path") or config.get("run_animation_path")
                if animation:
                    yield Label("Animation (frames) :")
                    yield Static(self._load_image(animation), classes="viewer-image", id="viewer-animation")
            with Vertical(id="viewer-right"):
                yield Label("[bold]Tests[/]")
                yield Static(self._results_text(), id="viewer-results")

    def on_mount(self) -> None:
        self.set_interval(1.0, self._refresh_results)

    def _refresh_results(self) -> None:
        self.query_one("#viewer-results", Static).update(self._results_text())
