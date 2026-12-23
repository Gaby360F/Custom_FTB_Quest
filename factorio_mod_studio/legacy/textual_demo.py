"""Small Textual mockup used for the dark-interface comparison."""

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Label, Static

from ..core.render import load_png_text
from ..comparison.common import DEMO_PROJECT, DARK_COLORS


class DarkTextualComparisonApp(App):
    CSS = f"""
    Screen {{
        background: {DARK_COLORS['background']};
        color: {DARK_COLORS['text']};
    }}
    #title {{
        height: 3;
        padding: 1 2;
        color: {DARK_COLORS['accent']};
        text-style: bold;
    }}
    #tabs {{
        height: 2;
        padding: 0 2;
        background: {DARK_COLORS['panel']};
        color: {DARK_COLORS['muted']};
    }}
    #content {{
        height: 1fr;
    }}
    #asset-list {{
        width: 42%;
        background: {DARK_COLORS['panel']};
        border: round {DARK_COLORS['panel_alt']};
    }}
    .asset-row {{
        height: 2;
        padding: 0 1;
        color: {DARK_COLORS['text']};
    }}
    .asset-row:hover {{
        background: {DARK_COLORS['panel_alt']};
        color: {DARK_COLORS['accent']};
    }}
    #preview {{
        width: 58%;
        padding: 1 2;
        background: {DARK_COLORS['background']};
    }}
    #icon {{
        height: 18;
        content-align: center middle;
    }}
    #asset-name {{
        height: 2;
        color: {DARK_COLORS['accent']};
        text-style: bold;
    }}
    #asset-meta, #project-meta {{
        color: {DARK_COLORS['muted']};
    }}
    """

    def __init__(self, assets):
        super().__init__()
        self.assets = assets

    def compose(self) -> ComposeResult:
        yield Label(
            f"Factorio Mod Studio  |  {DEMO_PROJECT['title']}  |  Textual", id="title"
        )
        yield Label("  Projets     Assets     Paramètres", id="tabs")
        with Horizontal(id="content"):
            with VerticalScroll(id="asset-list"):
                for asset in self.assets:
                    yield Static(
                        f"▸  {asset['name']}  [{asset['kind']}]", classes="asset-row"
                    )
            with Vertical(id="preview"):
                first = self.assets[0]
                yield Static(load_png_text(first["icon"], max_size=16), id="icon")
                yield Label(first["name"], id="asset-name")
                yield Label(
                    f"Type: {first['kind']}    Icône PNG 32×32", id="asset-meta"
                )
                yield Label(
                    f"Projet: {DEMO_PROJECT['name']}  v{DEMO_PROJECT['version']}",
                    id="project-meta",
                )
