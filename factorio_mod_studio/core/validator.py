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

from dataclasses import dataclass

from .generator import ICON_ASSET_TYPES, CodeGenerator
from .project import ModAsset, ModProject


@dataclass
class Issue:
    severity: str  # "error" | "warning" | "ok"
    asset: str
    message: str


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


def validate_project(project: ModProject) -> list[Issue]:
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

    if not issues:
        issues.append(Issue("ok", project.name, f"{len(project.assets)} assets validated"))
    return issues
