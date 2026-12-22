"""Live test results panel shown next to the app during ``--live`` test runs.

A global registry collects test results; the docked panel (mounted on each
screen when the app runs with ``live_panel=True``) displays them with
colors: green [PASS], red [FAIL], yellow [RUN].
"""

import json
import os

from textual.containers import VerticalScroll
from textual.widgets import Static

RESULTS: list[dict] = []
_PANEL = None


def _refresh() -> None:
    panel = _PANEL
    if panel is not None:
        try:
            panel.show_results()
        except Exception:
            pass


def _append_result(status: str, name: str, detail: str = "") -> None:
    entry = {"status": status, "name": name, "detail": detail}
    RESULTS.append(entry)
    _refresh()
    # Stream the result to a shared file so the parent process can display
    # it in real time in the original terminal window.
    path = os.environ.get("FMS_RESULTS_FILE")
    if path:
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            pass


def report_run(name: str) -> None:
    _append_result("RUN", name)


def report_pass(name: str) -> None:
    _append_result("PASS", name)


def report_fail(name: str, error: str) -> None:
    _append_result("FAIL", name, error)


def reset_results(clear_file: bool = True) -> None:
    """Clear the panel; optionally truncate the shared streaming file.

    The parent process owns that file during a live run, so the child must be
    able to clear only its in-memory panel without erasing results already
    consumed by the parent.
    """
    RESULTS.clear()
    path = os.environ.get("FMS_RESULTS_FILE")
    if clear_file and path:
        try:
            open(path, "w").close()
        except OSError:
            pass
    _refresh()


class LiveResultsPanel(VerticalScroll):
    """Docked panel listing test results with colors."""

    DEFAULT_CSS = """
    LiveResultsPanel {
        dock: right;
        width: 30%;
        min-width: 18;
        max-width: 44;
        height: 1fr;
        border-left: solid $primary;
        padding: 0 1;
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        global _PANEL
        _PANEL = self
        self._text = ""
        self._lines = Static("", id="live-lines")

    def on_mount(self) -> None:
        self.mount(self._lines)
        self.show_results()

    @property
    def text(self) -> str:
        return self._text

    def show_results(self) -> None:
        lines = []
        for entry in RESULTS:
            status, name = entry["status"], entry["name"]
            if status == "PASS":
                lines.append(f"[green][PASS][/] {name}")
            elif status == "FAIL":
                lines.append(f"[red][FAIL][/] {name}\n[red]  {entry['detail']}[/]")
            else:
                lines.append(f"[yellow][RUN][/] {name}")
        self._text = "\n".join(lines) or "[dim]En attente des tests...[/]"
        self._lines.update(self._text)
