"""Lua code templates for Factorio modding.

Based on the official Factorio modding documentation (version 2.0).
Each template produces valid Lua that works in-game without modification.
"""

from dataclasses import dataclass, field
from typing import Optional

from .crafting import hand_crafting_lua


def _loc_key(kind: str, name: str) -> str:
    """Build a Factorio localised string reference."""
    return f'{{ "{kind}.{name}" }}'


@dataclass
class ItemTemplate:
    """Template for a new item (item, tool, ammo, etc.)."""
    name: str
    locale_name: str = ""
    description: str = ""
    icon_path: str = ""
    subgroup: str = "raw-material"
    order: str = "a"
    stack_size: int = 50
    item_type: str = "item"  # item, tool, ammo, capsule, etc.
    extra_fields: dict = field(default_factory=dict)

    def to_lua(self, mod_prefix: str = "") -> str:
        prefix = f"{mod_prefix}-" if mod_prefix else ""
        full_name = f"{prefix}{self.name}"
        lines = [
            "data:extend({",
            "  {",
            f'    type = "{self.item_type}",',
            f'    name = "{full_name}",',
            f"    localised_name = {_loc_key('item-name', full_name)},",
        ]
        if self.icon_path:
            lines.append(f'    icon = "{self.icon_path}",')
        lines.append(f'    subgroup = "{self.subgroup}",')
        lines.append(f'    order = "{self.order}",')
        lines.append(f"    stack_size = {self.stack_size},")
        if self.description:
            lines.append(f"    localised_description = {_loc_key('item-description', full_name)},")
        for k, v in self.extra_fields.items():
            lines.append(f"    {k} = {v},")
        lines.append("  }")
        lines.append("})")
        return "\n".join(lines) + "\n"


@dataclass
class RecipeTemplate:
    """Template for a crafting recipe."""
    name: str
    locale_name: str = ""
    ingredients: list = field(default_factory=list)  # list of (item_name, amount)
    results: list = field(default_factory=list)  # list of (item_name, amount)
    category: str = "crafting"
    energy: float = 0.5
    enabled: bool = False
    hand_crafting: bool = False
    icon_path: str = ""
    extra_fields: dict = field(default_factory=dict)

    def to_lua(self, mod_prefix: str = "") -> str:
        prefix = f"{mod_prefix}-" if mod_prefix else ""
        full_name = f"{prefix}{self.name}"
        ingredients_lua = ", ".join(
            f'{{type="item", name="{i[0]}", amount={i[1]}}}' for i in self.ingredients
        )
        results_lua = ", ".join(
            f'{{type="item", name="{r[0]}", amount={r[1]}}}' for r in self.results
        )
        enabled_str = "true" if self.enabled else "false"
        lines = [
            "data:extend({",
            "  {",
            '    type = "recipe",',
            f'    name = "{full_name}",',
            f"    localised_name = {_loc_key('recipe-name', full_name)},",
        ]
        if self.icon_path:
            lines.append(f'    icon = "{self.icon_path}",')
        lines.extend([
            f'    category = "{self.category}",',
            f"    enabled = {enabled_str},",
            f"    energy_required = {self.energy},",
            f"    ingredients = {{ {ingredients_lua} }},",
            f"    results = {{ {results_lua} }},",
        ])
        for k, v in self.extra_fields.items():
            lines.append(f"    {k} = {v},")
        lines.append("  }")
        lines.append("})")
        result = "\n".join(lines) + "\n"
        if self.hand_crafting:
            result += "\n" + hand_crafting_lua(self.category)
        return result


@dataclass
class TechnologyTemplate:
    """Template for a technology."""
    name: str
    locale_name: str = ""
    description: str = ""
    prerequisites: list = field(default_factory=list)
    unit_count: int = 100
    unit_time: float = 30.0
    unit_ingredients: list = field(default_factory=lambda: [
        {"type": "item", "name": "science-pack-0", "amount": 1}
    ])
    effects: list = field(default_factory=list)  # list of lua effect strings
    icon_path: str = ""
    icon_size: int = 128
    order: str = "a"
    extra_fields: dict = field(default_factory=dict)

    def to_lua(self, mod_prefix: str = "") -> str:
        prefix = f"{mod_prefix}-" if mod_prefix else ""
        full_name = f"{prefix}{self.name}"
        prereq_lua = ", ".join(f'"{p}"' for p in self.prerequisites)
        ingredients_lua = ", ".join(
            f'{{type="{i["type"]}", name="{i["name"]}", amount={i["amount"]}}}'
            for i in self.unit_ingredients
        )
        lines = [
            "data:extend({",
            "  {",
            '    type = "technology",',
            f'    name = "{full_name}",',
            f"    localised_name = {_loc_key('technology-name', full_name)},",
        ]
        if self.icon_path:
            lines.append(f'    icon = "{self.icon_path}",')
            lines.append(f"    icon_size = {self.icon_size},")
        if self.description:
            lines.append(f"    localised_description = {_loc_key('technology-description', full_name)},")
        lines.extend([
            f"    prerequisites = {{ {prereq_lua} }},",
            "    unit = {",
            f"      count = {self.unit_count},",
            f"      ingredients = {{ {ingredients_lua} }},",
            f"      time = {self.unit_time},",
            "    },",
            "    effects = {",
        ])
        for e in self.effects:
            lines.append(f"      {e},")
        lines.extend([
            "    },",
            f'    order = "{self.order}",',
        ])
        for k, v in self.extra_fields.items():
            lines.append(f"    {k} = {v},")
        lines.append("  }")
        lines.append("})")
        return "\n".join(lines) + "\n"


@dataclass
class EntityTemplate:
    """Template for a new entity (machine, building, etc.)."""
    name: str
    locale_name: str = ""
    description: str = ""
    entity_type: str = "assembling-machine"
    icon_path: str = ""
    icon_size: int = 0
    picture_path: str = ""
    picture_width: int = 32
    picture_height: int = 32
    direction_count: int = 1
    width_tiles: float = 2.0
    height_tiles: float = 2.0
    animation_path: str = ""
    animation_frame_count: int = 2
    animation_width: int = 64
    animation_height: int = 64
    minable: bool = True
    minable_time: float = 0.5
    craft_category: str = "crafting"
    crafting_speed: float = 1.0
    energy_usage: str = "60kW"
    ingredient_count: int = 4
    result_inventory_size: int = 1
    subgroup: str = "production-machine"
    order: str = "a"
    custom_lua: str = ""
    extra_fields: dict = field(default_factory=dict)

    def to_lua(self, mod_prefix: str = "") -> str:
        prefix = f"{mod_prefix}-" if mod_prefix else ""
        full_name = f"{prefix}{self.name}"
        minable_lua = (
            f'{{ mining_time = {self.minable_time}, result = "{full_name}" }}'
            if self.minable else "false"
        )
        lines = [
            "data:extend({",
            "  {",
            f'    type = "{self.entity_type}",',
            f'    name = "{full_name}",',
            f"    localised_name = {_loc_key('entity-name', full_name)},",
        ]
        if self.icon_path:
            lines.append(f'    icon = "{self.icon_path}",')
            if self.icon_size:
                lines.append(f"    icon_size = {self.icon_size},")
        if self.picture_path:
            lines.extend([
                "    picture = {",
                f'      filename = "{self.picture_path}",',
                f"      width = {self.picture_width},",
                f"      height = {self.picture_height},",
                f"      direction_count = {self.direction_count},",
                "    },",
            ])
        if self.animation_path:
            lines.extend([
                "    animation = {",
                f'      filename = "{self.animation_path}",',
                f"      width = {self.animation_width},",
                f"      height = {self.animation_height},",
                f"      frame_count = {self.animation_frame_count},",
                f"      line_length = {self.animation_frame_count},",
                "      direction_count = 1,",
                "    },",
            ])
        half_w = self.width_tiles / 2
        half_h = self.height_tiles / 2
        margin = 0.3
        collision_lua = f"{{ {{ {-half_w}, {-half_h} }}, {{ {half_w}, {half_h} }} }}"
        selection_lua = (
            f"{{ {{ {-half_w - margin}, {-half_h - margin} }}, "
            f"{{ {half_w + margin}, {half_h + margin} }} }}"
        )
        categories = (
            self.craft_category
            if isinstance(self.craft_category, list)
            else [self.craft_category]
        )
        categories_lua = ", ".join(f'"{c}"' for c in categories)
        lines.extend([
            f"    minable = {minable_lua},",
            "    max_health = 300,",
            '    corpse = "big-remnants",',
            '    dying_explosion = "medium-explosion",',
            f"    collision_box = {collision_lua},",
            f"    selection_box = {selection_lua},",
            f"    crafting_categories = {{ {categories_lua} }},", 
            f"    crafting_speed = {self.crafting_speed},",
            "    energy_source = {",
            '      type = "electric",',
            '      usage_priority = "secondary",',
            "    },",
            f'    energy_usage = "{self.energy_usage}",',
            f"    ingredient_count = {self.ingredient_count},",
            f"    result_inventory_size = {self.result_inventory_size},",
            f'    subgroup = "{self.subgroup}",',
            f'    order = "{self.order}",',
            "    vehicle_impact_sound = { filename = \"__base__/sound/car-metal-impact.ogg\", volume = 0.65 },",
            "    working_sound = {",
            "      sound = { filename = \"__base__/sound/assembling-machine-t1-1.ogg\", volume = 0.8 },",
            "      idle_sound = { filename = \"__base__/sound/assembling-machine-t1-2.ogg\", volume = 0.45 },",
            "      apparent_volume = 1.5,",
            "    },",
        ])
        if self.description:
            lines.append(f"    localised_description = {_loc_key('entity-description', full_name)},")
        for k, v in self.extra_fields.items():
            lines.append(f"    {k} = {v},")
        lines.append("  }")
        lines.append("})")
        result = "\n".join(lines) + "\n"
        if self.custom_lua:
            result += "\n" + self.custom_lua.strip() + "\n"
        return result


@dataclass
class EnemyTemplate:
    """Template for a monster (Factorio `unit` prototype, biter-like).

    Based on the base game small-biter structure, with the base-game
    helper functions inlined so no base Lua helpers are required.
    """
    name: str
    locale_name: str = ""
    description: str = ""
    icon_path: str = ""
    max_health: int = 50
    movement_speed: float = 0.15
    vision_distance: int = 30
    attack_damage: int = 7
    attack_range: float = 0.5
    attack_cooldown: int = 35
    run_animation_path: str = ""
    run_animation_width: int = 32
    run_animation_height: int = 32
    run_animation_frame_count: int = 2
    order: str = "a"
    custom_lua: str = ""
    loot: list = field(default_factory=list)
    extra_fields: dict = field(default_factory=dict)

    def to_lua(self, mod_prefix: str = "") -> str:
        prefix = f"{mod_prefix}-" if mod_prefix else ""
        full_name = f"{prefix}{self.name}"
        lines = [
            "data:extend({",
            "  {",
            '    type = "unit",',
            f'    name = "{full_name}",',
            f"    localised_name = {_loc_key('entity-name', full_name)},",
        ]
        if self.icon_path:
            lines.append(f'    icon = "{self.icon_path}",')
        lines.extend([
            '    flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },',
            f"    max_health = {self.max_health},",
            '    subgroup = "enemies",',
            f"    healing_per_tick = 0.01,",
            "    collision_box = {{ -0.3, -0.3 }, { 0.3, 0.3 }},",
            "    selection_box = {{ -0.5, -0.5 }, { 0.5, 0.5 }},",
            "    attack_parameters = {",
            '      type = "projectile",',
            f"      range = {self.attack_range},",
            f"      cooldown = {self.attack_cooldown},",
            '      ammo_category = "melee",',
            "      ammo_type = {",
            '        category = "melee",',
            '        target_type = "entity",',
            "        action = {",
            '          type = "direct",',
            "          action_delivery = {",
            '            type = "instant",',
            "            target_effects = {",
            '              type = "damage",',
            f"              damage = {{ type = \"physical\", amount = {self.attack_damage} }},",
            "            },",
            "          },",
            "        },",
            "      },",
            "    },",
            '    impact_category = "organic",',
            f"    vision_distance = {self.vision_distance},",
            f"    movement_speed = {self.movement_speed},",
        ])
        if self.run_animation_path:
            lines.extend([
                "    run_animation = {",
                f'      filename = "{self.run_animation_path}",',
                f"      width = {self.run_animation_width},",
                f"      height = {self.run_animation_height},",
                f"      frame_count = {self.run_animation_frame_count},",
                f"      line_length = {self.run_animation_frame_count},",
                "      direction_count = 1,",
                "    },",
            ])
        if self.description:
            lines.append(f"    localised_description = {_loc_key('entity-description', full_name)},")
        if self.loot:
            loot_entries = []
            for entry in self.loot:
                item = entry.get("item") or entry.get("name") or ""
                probability = entry.get("probability", 1)
                loot_entries.append(
                    f'{{ item = "{item}", probability = {probability} }}'
                )
            lines.append(f"    loot = {{ {', '.join(loot_entries)} }},")
        for k, v in self.extra_fields.items():
            lines.append(f"    {k} = {v},")
        lines.extend([
            f'    order = "{self.order}",',
            "  }",
            "})",
        ])
        result = "\n".join(lines) + "\n"
        if self.custom_lua:
            result += "\n" + self.custom_lua.strip() + "\n"
        return result


@dataclass
class ItemGroupTemplate:
    """Template for a custom item group (tab in inventory)."""
    name: str
    locale_name: str = ""
    icon_path: str = ""
    order: str = "a"

    def to_lua(self, mod_prefix: str = "") -> str:
        prefix = f"{mod_prefix}-" if mod_prefix else ""
        full_name = f"{prefix}{self.name}"
        lines = [
            "data:extend({",
            "  {",
            '    type = "item-group",',
            f'    name = "{full_name}",',
            f"    localised_name = {_loc_key('item-group', full_name)},",
        ]
        if self.icon_path:
            lines.append(f'    icon = "{self.icon_path}",')
        lines.extend([
            f'    order = "{self.order}",',
            "  }",
            "})",
        ])
        return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Default templates library — ready-to-use presets for beginners
# ---------------------------------------------------------------------------

DEFAULT_TEMPLATES = {
    "item": {
        "name": "Item",
        "description": "Un objet simple (ressource, outil, munition...)",
        "defaults": {
            "item_type": "item",
            "subgroup": "raw-material",
            "stack_size": 50,
        },
    },
    "tool": {
        "name": "Outil",
        "description": "Un outil avec durabilité",
        "defaults": {
            "item_type": "tool",
            "subgroup": "tool",
            "stack_size": 1,
            "extra_fields": {
                "durability": "10",
                "durability_description_key": '"description.durability"',
            },
        },
    },
    "recipe": {
        "name": "Recette",
        "description": "Une recette de craft",
        "defaults": {
            "category": "crafting",
            "energy": 0.5,
            "enabled": False,
        },
    },
    "technology": {
        "name": "Technologie",
        "description": "Une technologie de recherche",
        "defaults": {
            "unit_count": 100,
            "unit_time": 30.0,
        },
    },
    "entity": {
        "name": "Entité / Machine",
        "description": "Un bâtiment ou machine",
        "defaults": {
            "entity_type": "assembling-machine",
            "crafting_speed": 1.0,
            "energy_usage": "60kW",
        },
    },
    "item_group": {
        "name": "Groupe d'items",
        "description": "Un onglet personnalisé dans l'inventaire",
        "defaults": {},
    },
    "enemy": {
        "name": "Monstre",
        "description": "Un ennemi qui attaque (prototype unit, comme un biter)",
        "defaults": {
            "max_health": 50,
            "movement_speed": 0.15,
        },
    },
}

# Each asset type gets its own category/label in the UI type selector,
# so every type is listed separately (recipe and technology included).
TEMPLATE_CATEGORIES = {
    "item": "item",
    "tool": "tool",
    "item_group": "item_group",
    "recipe": "recipe",
    "technology": "technology",
    "entity": "entity",
    "enemy": "enemy",
}

ASSET_CATEGORIES = {
    "item": "📦 Item",
    "tool": "🔧 Outil",
    "item_group": "🗂️ Groupe d'items",
    "recipe": "⚗️ Recette",
    "technology": "🔬 Technologie",
    "entity": "🏭 Entité / Machine",
    "enemy": "👹 Monstre",
}

CATEGORY_ORDER = ["item", "tool", "item_group", "recipe", "technology", "entity", "enemy"]
