"""Create reusable templates from Factorio base-game prototypes."""

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import shutil

from .factorio_assets import FactorioAsset
from .project import ModProject


SUPPORTED_ASSET_TYPES = {
    "item", "tool", "ammo", "recipe", "technology", "entity", "item_group", "enemy",
}


@dataclass
class BaseItemTemplate:
    config: dict
    icon_path: str
    source_name: str
    asset_type: str = "item"


BaseAssetTemplate = BaseItemTemplate


def base_asset_matches(asset: FactorioAsset, asset_type: str) -> bool:
    source_type = (asset.prototype_type or asset.asset_type).lower()
    if asset_type in {"item", "tool", "ammo"}:
        return source_type == asset_type
    if asset_type == "enemy":
        return asset.asset_type == "enemy" or source_type == "unit"
    if asset_type == "entity":
        return asset.asset_type == "entity"
    return asset.asset_type == asset_type


def _copy_icon(project: ModProject, asset: FactorioAsset, safe_name: str,
               overwrite: bool) -> str:
    if not asset.icon_path or not asset.icon_path.is_file():
        return ""
    destination_folder = project.path / "graphics" / "icons"
    destination_folder.mkdir(parents=True, exist_ok=True)
    suffix = asset.icon_path.suffix.lower() or ".png"
    destination = destination_folder / f"{safe_name}{suffix}"
    if destination.exists() and not overwrite:
        destination = destination_folder / f"base-{safe_name}{suffix}"
    if destination.exists() and not overwrite:
        raise ValueError(f"Le fichier d'icône '{destination.name}' existe déjà.")
    if asset.icon_path.resolve() != destination.resolve():
        shutil.copy2(asset.icon_path, destination)
    return destination.relative_to(project.path).as_posix()


def _copy_graphic(project: ModProject, reference: str, asset: FactorioAsset,
                  folder: str, safe_name: str, overwrite: bool) -> str:
    if not reference:
        return ""
    clean = str(reference).replace("\\", "/")
    if clean.startswith("__"):
        return clean
    path = Path(clean).expanduser()
    candidates = []
    if path.is_absolute():
        candidates.append(path)
    else:
        candidates.extend([
            project.path / path,
            asset.source_path.parent / path,
            asset.source_path.parent.parent / path,
        ])
    source = next((candidate for candidate in candidates if candidate.is_file()), None)
    if source is None:
        return clean
    destination_folder = project.path / folder
    destination_folder.mkdir(parents=True, exist_ok=True)
    destination = destination_folder / f"{safe_name}{source.suffix.lower()}"
    if destination.exists() and not overwrite:
        destination = destination_folder / f"base-{safe_name}{source.suffix.lower()}"
    if destination.exists() and not overwrite:
        raise ValueError(f"Le fichier graphique '{destination.name}' existe déjà.")
    if source.resolve() != destination.resolve():
        shutil.copy2(source, destination)
    return destination.relative_to(project.path).as_posix()


def create_base_asset_template(project: ModProject, asset: FactorioAsset,
                               name: str, asset_type: str | None = None,
                               overwrite: bool = False) -> BaseItemTemplate:
    target_type = asset_type or asset.asset_type
    if target_type not in SUPPORTED_ASSET_TYPES:
        raise ValueError(f"Type d'asset non supporté : {target_type}")
    if not base_asset_matches(asset, target_type):
        raise ValueError(
            f"L'asset '{asset.name}' ne peut pas être utilisé comme template {target_type}."
        )
    safe_name = name.strip().lower().replace(" ", "-").replace("_", "-") or asset.name
    config = deepcopy(asset.config)
    for key in ("name", "type", "localised_name", "localised_description"):
        config.pop(key, None)
    if target_type in {"item", "tool", "ammo"}:
        config["item_type"] = target_type
    if target_type == "entity" and config.get("entity_type") in {None, "", "entity"}:
        config["entity_type"] = (
            asset.prototype_type if asset.prototype_type not in {"", "entity"}
            else "assembling-machine"
        )
    icon_path = _copy_icon(project, asset, safe_name, overwrite)
    if icon_path:
        config["icon_path"] = icon_path
    else:
        config.pop("icon_path", None)
    for key, folder in (
        ("picture_path", "graphics/entities"),
        ("animation_path", "graphics/entities"),
        ("run_animation_path", "graphics/entities"),
    ):
        if config.get(key):
            config[key] = _copy_graphic(
                project, config[key], asset, folder, safe_name, overwrite
            )
    return BaseItemTemplate(config, icon_path, asset.name, target_type)


def create_base_item_template(project: ModProject, asset: FactorioAsset,
                              name: str) -> BaseItemTemplate:
    if asset.asset_type != "item" or asset.prototype_type not in {"", "item"}:
        raise ValueError("Seuls les items du jeu de base peuvent être utilisés comme template.")
    return create_base_asset_template(project, asset, name, asset_type="item")
