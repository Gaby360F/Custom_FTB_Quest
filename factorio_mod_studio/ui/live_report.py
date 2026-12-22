"""Live test results panel shown next to the app during ``--live`` test runs.

A global registry collects test results; the docked panel (mounted on each
screen when the app runs with ``live_panel=True``) displays them with
colors: green [PASS], red [FAIL], yellow [RUN].
"""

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


def report_run(name: str) -> None:
    RESULTS.append({"status": "RUN", "name": name, "detail": ""})
    _refresh()


def report_pass(name: str) -> None:
    RESULTS.append({"status": "PASS", "name": name, "detail": ""})
    _refresh()


def report_fail(name: str, error: str) -> None:
    RESULTS.append({"status": "FAIL", "name": name, "detail": error})
    _refresh()


def reset_results() -> None:
    RESULTS.clear()
    _refresh()


class LiveResultsPanel(VerticalScroll):
    """Docked panel listing test results with colors."""

    CSS = """
    LiveResultsPanel {
        dock: right;
        width: 44;
        height: 100%;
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
