"""Deploy a mod project into the Factorio mods folder.

Copying the project folder into the mods folder deploys a new mod or
updates an existing one (files are overwritten, new files added).
Studio metadata (.fms_project.json) and Python caches are excluded.
"""

import os
import shutil
import sys
from pathlib import Path

from .project import ModProject


def default_mods_folder() -> Path:
    """Return the usual Factorio mods folder for the current OS."""
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "Factorio" / "mods"
    return Path.home() / ".factorio" / "mods"


def deploy_project(project: ModProject, mods_folder: Path) -> Path:
    """Copy the project into `mods_folder/project.name` and return the destination.

    The destination folder is created if needed; an existing mod with the
    same name is updated in place.
    """
    if not project.path.is_dir():
        raise FileNotFoundError(f"Projet introuvable : {project.path}")
    mods_folder = Path(mods_folder).expanduser()
    mods_folder.mkdir(parents=True, exist_ok=True)
    destination = mods_folder / project.name
    shutil.copytree(
        project.path,
        destination,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(
            ".fms_project.json", "__pycache__", "*.pyc"
        ),
    )
    return destination
