"""Validate mod assets the way Factorio will load their graphics.

For each asset we take the FINAL config produced by the generator
(``CodeGenerator.prepare_config``) and check what the game will do with it:

- textures (icons): file exists, valid PNG, icon_size matches the image
- pictures / animations (sprite sheets): file exists and the image geometry
  matches the frame layout Factorio will slice (width/height per frame,
  line_length, direction_count)
- machine interface: an entity needs an icon and a picture to appear in the
  inventory and in the world, and recipe categories should match a machine
  crafting category of the same mod

This is a static simulation of the game's loading rules, not a renderer.
"""

import json
import re

from .generator import ICON_ASSET_TYPES, CodeGenerator
from .issues import Issue
from .project import ModAsset, ModProject


def _check_image(gen: CodeGenerator, issues: list[Issue], full_name: str,
                 kind: str, path: str) -> tuple[int, int] | None:
    size = gen.png_size(path)
    if size is None:
        issues.append(Issue("error", full_name, f"{kind} file missing or invalid PNG: {path}"))
    return size


def validate_asset(project: ModProject, asset: ModAsset,
                   gen: CodeGenerator | None = None,
                   config: dict | None = None) -> list[Issue]:
    """Validate a single asset's graphics the way Factorio will load them."""
    if gen is None:
        gen = CodeGenerator(project)
    if config is None:
        config = gen.prepare_config(asset)
    issues: list[Issue] = []
    full_name = f"{project.name}-{asset.name}"

    # --- textures (icons) ---
    icon = config.get("icon_path")
    if asset.asset_type in ICON_ASSET_TYPES and not icon:
        issues.append(Issue("error", full_name, "missing icon"))
    elif icon:
        size = _check_image(gen, issues, full_name, "icon", icon)
        if size:
            icon_size = config.get("icon_size")
            if icon_size and icon_size != size[0]:
                issues.append(Issue(
                    "error", full_name,
                    f"icon_size {icon_size} does not match image width {size[0]}",
                ))

    # --- entity picture (world sprite) ---
    if asset.asset_type == "entity":
        picture = config.get("picture_path")
        if not picture:
            issues.append(Issue("error", full_name, "missing picture (entity invisible in world)"))
        else:
            size = _check_image(gen, issues, full_name, "picture", picture)
            if size:
                pw = config.get("picture_width", 0)
                ph = config.get("picture_height", 0)
                if config.get("direction_count", 1) == 1 and size != (pw, ph):
                    issues.append(Issue(
                        "error", full_name,
                        f"picture image {size[0]}x{size[1]} != picture frame {pw}x{ph}",
                    ))

        # --- machine working animation (sprite sheet) ---
        animation = config.get("animation_path")
        if animation:
            size = _check_image(gen, issues, full_name, "animation", animation)
            if size:
                frames = config.get("animation_frame_count", 1)
                aw = config.get("animation_width", 0)
                ah = config.get("animation_height", 0)
                if config.get("direction_count", 1) == 1 and size != (aw * frames, ah):
                    issues.append(Issue(
                        "error", full_name,
                        f"animation sheet {size[0]}x{size[1]} != "
                        f"{aw}x{ah} frames x {frames}",
                    ))

    # --- monster run animation ---
    if asset.asset_type == "enemy":
        run_anim = config.get("run_animation_path")
        if not run_anim:
            issues.append(Issue("error", full_name, "missing run_animation"))
        else:
            size = _check_image(gen, issues, full_name, "run_animation", run_anim)
            if size:
                frames = config.get("run_animation_frame_count", 1)
                rw = config.get("run_animation_width", 0)
                rh = config.get("run_animation_height", 0)
                if size != (rw * frames, rh):
                    issues.append(Issue(
                        "error", full_name,
                        f"run_animation sheet {size[0]}x{size[1]} != "
                        f"{rw}x{rh} frames x {frames}",
                    ))
    return issues


def validate_project(project: ModProject, include_ok: bool = True) -> list[Issue]:
    issues: list[Issue] = []
    gen = CodeGenerator(project)
    configs = {}

    for asset in project.assets:
        config = gen.prepare_config(asset)
        configs[asset.name] = config
        issues.extend(validate_asset(project, asset, gen=gen, config=config))

    # --- recipe <-> machine interface consistency ---
    machine_categories = set()
    for asset in project.assets:
        if asset.asset_type == "entity":
            # The template default is a single "crafting" category.
            categories = configs[asset.name].get("craft_category") or ["crafting"]
            if isinstance(categories, str):
                categories = [categories]
            machine_categories.update(categories)
    if machine_categories:
        for asset in project.assets:
            if asset.asset_type == "recipe":
                category = configs[asset.name].get("category")
                if category and category not in machine_categories:
                    issues.append(Issue(
                        "warning", f"{project.name}-{asset.name}",
                        f"recipe category '{category}' has no machine in this mod",
                    ))

    if not issues and include_ok:
        issues.append(Issue("ok", project.name, f"{len(project.assets)} assets validated"))
    return issues


def validate_info(project: ModProject) -> list[Issue]:
    """Validate info.json metadata before Factorio reads it."""
    issues: list[Issue] = []
    try:
        info = json.loads(project.info_json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [Issue("error", "info.json", f"invalid JSON: {exc}")]
    for key in ("name", "version", "factorio_version"):
        if not info.get(key):
            issues.append(Issue("error", "info.json", f"missing required field '{key}'"))
    for key in ("title", "author"):
        if not info.get(key):
            issues.append(Issue("warning", "info.json", f"field '{key}' is empty"))
    if info.get("name") != project.name:
        issues.append(Issue(
            "error", "info.json",
            f"name '{info.get('name')}' does not match project '{project.name}'",
        ))
    version = str(info.get("version", ""))
    if version and not re.fullmatch(r"\d+\.\d+\.\d+", version):
        issues.append(Issue(
            "error", "info.json", f"version '{version}' must use x.y.z format"
        ))
    if not isinstance(info.get("dependencies", []), list):
        issues.append(Issue("error", "info.json", "dependencies must be a list"))
    return issues


def _asset_reference_name(entry) -> str:
    if isinstance(entry, dict):
        return str(entry.get("name") or entry.get("item") or "")
    if isinstance(entry, (tuple, list)) and entry:
        return str(entry[0])
    return str(entry)


def validate_references(project: ModProject) -> list[Issue]:
    """Check references to prototypes owned by this mod.

    Base-game names (iron-plate, automation, ...) are deliberately allowed;
    only names carrying this mod's prefix are required to exist locally.
    """
    issues: list[Issue] = []
    prefix = f"{project.name}-"
    items = {
        f"{project.name}-{a.name}" for a in project.assets
        if a.asset_type in ("item", "tool", "ammo")
    }
    recipes = {
        f"{project.name}-{a.name}" for a in project.assets
        if a.asset_type == "recipe"
    }
    technologies = {
        f"{project.name}-{a.name}" for a in project.assets
        if a.asset_type == "technology"
    }
    seen: set[str] = set()
    for asset in project.assets:
        full_name = f"{project.name}-{asset.name}"
        if full_name in seen:
            issues.append(Issue("error", full_name, "duplicate asset name"))
        seen.add(full_name)
        if asset.asset_type not in {
            "item", "tool", "ammo", "recipe", "technology", "entity",
            "enemy", "item_group",
        }:
            issues.append(Issue("error", full_name, f"unknown asset type '{asset.asset_type}'"))

        def check_reference(reference: str, allowed: set[str], kind: str) -> None:
            if reference.startswith(prefix) and reference not in allowed:
                issues.append(Issue(
                    "error", full_name, f"unknown {kind} reference '{reference}'"
                ))

        if asset.asset_type == "recipe":
            if not asset.config.get("results"):
                issues.append(Issue("error", full_name, "recipe has no results"))
            for entry in asset.config.get("ingredients", []):
                check_reference(_asset_reference_name(entry), items, "item")
            for entry in asset.config.get("results", []):
                check_reference(_asset_reference_name(entry), items, "item")
        elif asset.asset_type == "technology":
            for prerequisite in asset.config.get("prerequisites", []):
                check_reference(str(prerequisite), technologies, "technology")
            for entry in asset.config.get("unit_ingredients", []):
                check_reference(_asset_reference_name(entry), items, "item")
            for effect in asset.config.get("effects", []):
                match = re.search(r"recipe\s*=\s*[\"']([^\"']+)[\"']", str(effect))
                if match:
                    check_reference(match.group(1), recipes, "recipe")
        elif asset.asset_type == "enemy":
            for entry in asset.config.get("loot", []):
                check_reference(_asset_reference_name(entry), items, "item")
    return issues


def validate_locale_files(project: ModProject) -> list[Issue]:
    from .locale import validate_locale_text

    issues: list[Issue] = []
    english = project.path / "locale" / "en" / f"{project.name}.cfg"
    if not english.is_file():
        issues.append(Issue("error", "locale/en", "English locale file is missing"))
    else:
        issues.extend(validate_locale_text(
            project, english.read_text(encoding="utf-8"), "en"
        ))
    locale_root = project.path / "locale"
    if locale_root.is_dir():
        for path in sorted(locale_root.glob("*/*.cfg")):
            if path == english:
                continue
            language = path.parent.name
            issues.extend(validate_locale_text(
                project, path.read_text(encoding="utf-8"), language
            ))
    return issues


def validate_mod(project: ModProject) -> list[Issue]:
    """Run graphics, metadata, locale, reference and Lua checks together."""
    from .lua import lint_lua_files

    issues = validate_project(project, include_ok=False)
    issues.extend(validate_info(project))
    issues.extend(validate_locale_files(project))
    issues.extend(validate_references(project))
    issues.extend(lint_lua_files(project))
    if not any(issue.severity == "error" for issue in issues):
        issues.append(Issue(
            "ok", project.name,
            f"{len(project.assets)} assets and project files validated",
        ))
    return issues
