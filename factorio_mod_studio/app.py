#!/usr/bin/env python3
"""Factorio Mod Studio — a beginner-friendly Factorio mod creator.

Run with:  python app.py
Or:        python -m factorio_mod_studio
"""

import sys
from pathlib import Path

from textual.app import App

from .ui.screens import DashboardScreen


DEFAULT_PROJECTS_ROOT = Path.home() / "factorio-mods"


class FactorioModStudioApp(App):
    """Main application."""

    CSS = """
    Screen {
        background: $surface;
    }
    .app-title {
        text-style: bold;
        color: $accent;
        width: 1fr;
    }
    .path-label {
        color: $text-muted;
    }
    .section-label {
        margin: 1 0;
        text-style: bold;
    }
    """

    TITLE = "Factorio Mod Studio"
    SUB_TITLE = "Create Factorio mods without the headache"

    BINDINGS = [
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self, projects_root: Path = None, **kwargs):
        super().__init__(**kwargs)
        self.projects_root = projects_root or DEFAULT_PROJECTS_ROOT
        self.projects_root.mkdir(parents=True, exist_ok=True)

    def on_mount(self) -> None:
        self.push_screen(DashboardScreen(self.projects_root))


def main():
    root = None
    if len(sys.argv) > 1:
        root = Path(sys.argv[1])
    app = FactorioModStudioApp(projects_root=root)
    app.run()


if __name__ == "__main__":
    main()
