"""Open the graphical asset viewer.

Usage (from the repository root):
    python -m factorio_mod_studio.viewer <project_folder> <asset_name>

Left side shows the asset textures (icon, picture, animation frames) rendered
as colored blocks with a Factorio-style checkerboard for transparency; right
side shows the graphics tests for this asset, refreshed in real time.
"""

import sys
from pathlib import Path

from .core.project import ModProject
from .ui.asset_viewer import AssetViewerApp


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python -m factorio_mod_studio.viewer <project_folder> <asset_name>")
        return 2
    project = ModProject.load(Path(sys.argv[1]))
    if project is None:
        print(f"Not a Factorio Mod Studio project: {sys.argv[1]}")
        return 2
    asset = next((a for a in project.assets if a.name == sys.argv[2]), None)
    if asset is None:
        print(f"Asset '{sys.argv[2]}' not found in project")
        return 2
    AssetViewerApp(project, asset).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
