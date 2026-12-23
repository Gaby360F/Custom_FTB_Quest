"""Create reusable item templates from Factorio base-game prototypes."""

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import shutil

from .factorio_assets import FactorioAsset
from .project import ModProject


@dataclass
class BaseItemTemplate:
    config: dict
    icon_path: str
    source_name: str


def create_base_item_template(project: ModProject, asset: FactorioAsset,
                              name: str) -> BaseItemTemplate:
    if asset.asset_type != "item":
        raise ValueError("Seuls les items du jeu de base peuvent être utilisés comme template.")
    safe_name = name.strip().lower().replace(" ", "-").replace("_", "-") or asset.name
    config = deepcopy(asset.config)
    icon_path = ""
    if asset.icon_path and asset.icon_path.is_file():
        destination_folder = project.path / "graphics" / "icons"
        destination_folder.mkdir(parents=True, exist_ok=True)
        suffix = asset.icon_path.suffix.lower() or ".png"
        destination = destination_folder / f"{safe_name}{suffix}"
        if destination.exists():
            destination = destination_folder / f"base-{safe_name}{suffix}"
        if destination.exists():
            raise ValueError(f"Le fichier d'icône '{destination.name}' existe déjà.")
        if asset.icon_path.resolve() != destination.resolve():
            shutil.copy2(asset.icon_path, destination)
        icon_path = destination.relative_to(project.path).as_posix()
    return BaseItemTemplate(config, icon_path, asset.name)
