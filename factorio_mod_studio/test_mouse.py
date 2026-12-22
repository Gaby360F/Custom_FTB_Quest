"""Mouse interaction tests for the Textual UI.

Simulates real mouse clicks with Textual's Pilot:
  - click a project card to open it
  - click an asset row to inspect it, delete it with the mouse
  - add an asset through the mouse-driven form
  - click a detected file to copy its path
  - create a new project with the "+ New Project" button

Run from the repository root:
    python -m factorio_mod_studio.test_mouse
"""

import asyncio
import tempfile
from pathlib import Path

try:
    from textual.widgets import Input, TabbedContent

    from .legacy_textual_app import FactorioModStudioApp
    from .ui.widgets import ProjectCard, AssetRow, DetectedAssetRow, EmptyState
    from .ui.screens import (
        DashboardScreen,
        ProjectScreen,
        NewProjectScreen,
        AddAssetScreen,
        AssetDetailScreen,
    )
except ImportError:
    TEXTUAL_AVAILABLE = False
else:
    TEXTUAL_AVAILABLE = True

from .core.project import create_project
from .core.generator import create_asset


async def main() -> None:
    if not TEXTUAL_AVAILABLE:
        print("Textual n'est pas installé : tests souris legacy ignorés.")
        return
    tmp = Path(tempfile.mkdtemp())
    proj = create_project(tmp, "test-mod", title="Test Mod")
    create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
    icons = proj.path / "graphics" / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    (icons / "gear.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 32)

    app = FactorioModStudioApp(projects_root=tmp)
    async with app.run_test(size=(100, 40)) as pilot:
        # 1. Dashboard shows one project card; hover and click it
        assert isinstance(app.screen, DashboardScreen), type(app.screen)
        cards = app.screen.query(ProjectCard)
        assert len(cards) == 1, f"expected 1 card, got {len(cards)}"
        await pilot.hover(cards.first())
        assert await pilot.click(cards.first(), offset=(2, 1))
        await pilot.pause()
        assert isinstance(app.screen, ProjectScreen), type(app.screen)
        print("1. Click project card -> ProjectScreen OK")

        # 2. Click the asset row -> asset detail with Lua preview
        rows = app.screen.query(AssetRow)
        assert len(rows) == 1, f"expected 1 row, got {len(rows)}"
        assert await pilot.click(rows.first(), offset=(2, 0))
        await pilot.pause()
        assert isinstance(app.screen, AssetDetailScreen), type(app.screen)
        print("2. Click asset row -> AssetDetailScreen OK")

        # 3. Delete the asset with the mouse -> list rebuilds empty
        assert await pilot.click("#ad-delete", offset=(2, 1))
        await pilot.pause()
        assert isinstance(app.screen, ProjectScreen), type(app.screen)
        assert len(app.screen.project.assets) == 0
        assert len(app.screen.query(AssetRow)) == 0
        assert len(app.screen.query(EmptyState)) >= 1
        print("3. Click Delete -> asset removed, list rebuilt OK")

        # 4. Add an asset through the modal form, all with the mouse
        assert await pilot.click("#add-asset-btn", offset=(2, 1))
        await pilot.pause()
        assert isinstance(app.screen, AddAssetScreen), type(app.screen)
        app.screen.query_one("#aa-name", Input).value = "copper-wire"
        app.screen.query_one("#aa-locale", Input).value = "Copper Wire"
        assert await pilot.click("#aa-add", offset=(2, 1))
        await pilot.pause()
        assert isinstance(app.screen, ProjectScreen), type(app.screen)
        rows = app.screen.query(AssetRow)
        assert len(rows) == 1, f"expected 1 row after add, got {len(rows)}"
        print("4. Mouse-driven Add Asset form -> row appears OK")

        # 5. Detected Files tab: click "Browse Files", then click a file row
        assert await pilot.click("#browse-btn", offset=(2, 1))
        await pilot.pause()
        await pilot.pause()
        assert app.screen.query_one(TabbedContent).active == "detected"
        detected = app.screen.query(DetectedAssetRow)
        gear_rows = [r for r in detected if r.info["path"] == "graphics/icons/gear.png"]
        assert len(gear_rows) == 1, f"gear.png not detected: {[r.info['path'] for r in detected]}"
        assert await pilot.click(gear_rows[0], offset=(2, 0))
        await pilot.pause()
        assert gear_rows[0].factorio_path() == "__test-mod/graphics/icons/gear.png"
        print("5. Click detected file -> Factorio path copied OK")

        # 6. Back to dashboard, create a second project with the mouse
        app.pop_screen()
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen), type(app.screen)
        # dismiss notification toasts (they auto-expire in real usage)
        for toast in app.screen.query("Toast"):
            await toast.remove()
        await pilot.pause()
        assert await pilot.click("#new-project-btn", offset=(2, 1))
        await pilot.pause()
        assert isinstance(app.screen, NewProjectScreen), type(app.screen)
        app.screen.query_one("#np-name", Input).value = "second-mod"
        assert await pilot.click("#np-create", offset=(2, 1))
        await pilot.pause()
        assert isinstance(app.screen, DashboardScreen), type(app.screen)
        assert (tmp / "second-mod" / "info.json").exists()
        assert len(app.screen.query(ProjectCard)) == 2
        print("6. Click '+ New Project' -> project created, grid rebuilt OK")

    print()
    print("ALL MOUSE TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
