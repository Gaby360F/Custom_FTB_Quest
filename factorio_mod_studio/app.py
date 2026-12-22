#!/usr/bin/env python3
"""Factorio Mod Studio — a beginner-friendly Factorio mod creator.

Run with:  python app.py
Or:        python -m factorio_mod_studio
"""

import sys
from pathlib import Path

from textual.app import App
from textual.screen import ModalScreen

from .ui.live_report import LiveResultsPanel
from .ui.screens import DashboardScreen
from .core.preferences import StudioPreferences, default_preferences_path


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

    def __init__(self, projects_root: Path = None, live_panel: bool = False,
                 settings_path: Path = None, **kwargs):
        super().__init__(**kwargs)
        self.projects_root = projects_root or DEFAULT_PROJECTS_ROOT
        self.projects_root.mkdir(parents=True, exist_ok=True)
        self.live_panel = live_panel
        self.settings_path = Path(settings_path) if settings_path else default_preferences_path()
        self.preferences = StudioPreferences.load(self.settings_path)

    def update_preferences(self, **values) -> None:
        for key, value in values.items():
            if not hasattr(self.preferences, key):
                raise AttributeError(f"Unknown preference: {key}")
            setattr(self.preferences, key, value)
        self.preferences.save(self.settings_path)

    def on_mount(self) -> None:
        self.push_screen(DashboardScreen(self.projects_root))

    def push_screen(self, screen, *args, **kwargs):
        result = super().push_screen(screen, *args, **kwargs)
        if self.live_panel:
            self.call_later(self._mount_live_panel)
        return result

    def _mount_live_panel(self) -> None:
        if not self.live_panel:
            return
        try:
            screen = self.screen
        except Exception:
            return
        if isinstance(screen, ModalScreen):
            # Keep modal dialogs full-width so their buttons stay visible
            # on small terminals; the panel stays on the underlying screen.
            return
        if not screen.query(LiveResultsPanel):
            screen.mount(LiveResultsPanel())


def main():
    root = None
    if len(sys.argv) > 1:
        root = Path(sys.argv[1])
    app = FactorioModStudioApp(projects_root=root)
    app.run()


if __name__ == "__main__":
    main()
