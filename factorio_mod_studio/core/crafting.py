"""Crafting-category catalog and Factorio Lua helpers."""

import re

from .factorio_assets import FactorioAssetIndex


DEFAULT_CRAFTING_CATEGORIES = (
    "crafting",
    "advanced-crafting",
    "crafting-with-fluid",
    "mining",
    "advanced-material-processing",
    "chemistry",
)
_PREFERRED_CATEGORY_ORDER = (
    "crafting",
    "advanced-crafting",
    "crafting-with-fluid",
    "mining",
    "advanced-material-processing",
    "chemistry",
    "radiation",
)


def normalize_crafting_category(value) -> str:
    clean = str(value or "").strip().lower()
    clean = re.sub(r"[^a-z0-9_-]+", "-", clean)
    return clean.strip("-")


def _category_values(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        values = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        values = []
        for entry in value:
            values.extend(_category_values(entry))
        return values
    else:
        values = [str(value)]
    return [normalize_crafting_category(entry) for entry in values if normalize_crafting_category(entry)]


def _ordered_categories(values) -> list[str]:
    unique = set(values)
    ordered = [name for name in _PREFERRED_CATEGORY_ORDER if name in unique]
    ordered.extend(sorted(unique - set(ordered)))
    return ordered


def scan_base_crafting_categories(folder) -> list[str]:
    if not folder:
        return list(DEFAULT_CRAFTING_CATEGORIES)
    try:
        assets = FactorioAssetIndex(folder).scan()
    except (OSError, ValueError):
        return list(DEFAULT_CRAFTING_CATEGORIES)
    categories = []
    for asset in assets:
        if asset.asset_type == "crafting_category" or asset.prototype_type == "recipe-category":
            categories.extend(_category_values(asset.name))
        elif asset.asset_type == "recipe":
            categories.extend(_category_values(asset.config.get("category")))
        elif asset.asset_type == "entity":
            categories.extend(_category_values(asset.config.get("craft_category")))
    return _ordered_categories(categories) or list(DEFAULT_CRAFTING_CATEGORIES)


def project_crafting_categories(project) -> list[str]:
    return _ordered_categories(_category_values(getattr(project, "crafting_categories", [])))


def crafting_category_options(project, preferences) -> list[str]:
    base = scan_base_crafting_categories(preferences.factorio_data_folder)
    custom = project_crafting_categories(project)
    return base + [name for name in custom if name not in base]


def add_project_crafting_category(project, name: str) -> str:
    clean = normalize_crafting_category(name)
    if not clean:
        raise ValueError("Renseigne un nom de catégorie de craft.")
    categories = project_crafting_categories(project)
    if clean not in categories:
        project.crafting_categories = categories + [clean]
        project.save_meta()
        project.regenerate_code()
    return clean


def custom_crafting_category_lua(project) -> str:
    categories = project_crafting_categories(project)
    if not categories:
        return ""
    entries = ",\n".join(
        f'  {{ type = "recipe-category", name = "{name}" }}' for name in categories
    )
    return f"data:extend({{\n{entries}\n}})\n"


def hand_crafting_lua(category: str) -> str:
    escaped = str(category).replace("\\", "\\\\").replace('"', '\\"')
    return f'''do
  for _, controller_type in ipairs({{ "character", "god-controller" }}) do
    for _, controller in pairs(data.raw[controller_type] or {{}}) do
      controller.crafting_categories = controller.crafting_categories or {{}}
      local found = false
      for _, existing in ipairs(controller.crafting_categories) do
        if existing == "{escaped}" then
          found = true
          break
        end
      end
      if not found then
        table.insert(controller.crafting_categories, "{escaped}")
      end
    end
  end
end
'''
