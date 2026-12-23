"""Ready-to-use multi-asset mod presets.

A preset creates a small, connected set of assets instead of asking a
beginner to wire every reference manually.  All names are prefixed with the
project name by the normal asset generator.
"""

from .generator import create_asset
from .project import ModAsset, ModProject


PRESETS = {
    "production_chain": {
        "name": "Chaîne de production guidée",
        "description": "Minerai → machine → lingot → fil → technologie",
    },
    "defensive_base": {
        "name": "Base défensive",
        "description": "Machine, récompense craftable, technologie et ennemis avec butin",
    },
}


def preset_options() -> list[tuple[str, str]]:
    return [(preset["name"], key) for key, preset in PRESETS.items()]


def _production_chain(project: ModProject) -> list[tuple]:
    name = project.name
    return [
        ("item", "copper-ingot", "Lingot de cuivre", {
            "subgroup": "raw-material", "description": "Lingot produit par la chaîne",
        }),
        ("item", "copper-wire", "Fil de cuivre", {
            "subgroup": "intermediate-product",
        }),
        ("entity", "copper-miner", "Extracteur de cuivre", {
            "entity_type": "assembling-machine",
            "craft_category": ["mining"],
            "crafting_speed": 1.0,
            "energy_usage": "90kW",
            "subgroup": "production-machine",
        }),
        ("entity", "copper-assembler", "Assembleur de cuivre", {
            "entity_type": "assembling-machine",
            "craft_category": ["crafting"],
            "crafting_speed": 2.0,
            "energy_usage": "120kW",
            "subgroup": "production-machine",
        }),
        ("recipe", "mine-copper", "Extraire le cuivre", {
            "category": "mining",
            "energy": 1.0,
            "ingredients": [("stone", 1)],
            "results": [("copper-ore", 1)],
        }),
        ("recipe", "smelt-copper", "Fondre le cuivre", {
            "category": "crafting",
            "energy": 1.0,
            "ingredients": [("copper-ore", 1)],
            "results": [(f"{name}-copper-ingot", 1)],
        }),
        ("recipe", "make-copper-wire", "Fabriquer du fil de cuivre", {
            "category": "crafting",
            "energy": 0.5,
            "ingredients": [(f"{name}-copper-ingot", 1)],
            "results": [(f"{name}-copper-wire", 2)],
        }),
        ("technology", "copper-processing", "Traitement du cuivre", {
            "description": "Déblocage de la chaîne de production du cuivre",
            "prerequisites": ["automation"],
            "unit_count": 100,
            "unit_time": 30.0,
            "unit_ingredients": [
                {"type": "item", "name": "science-pack-0", "amount": 1},
            ],
            "effects": [
                f'{{ type = "unlock-recipe", recipe = "{name}-mine-copper" }}',
                f'{{ type = "unlock-recipe", recipe = "{name}-smelt-copper" }}',
                f'{{ type = "unlock-recipe", recipe = "{name}-make-copper-wire" }}',
            ],
        }),
    ]


def _defensive_base(project: ModProject) -> list[tuple]:
    name = project.name
    reward = f"{name}-defense-core"
    return [
        ("item", "defense-core", "Noyau de défense", {
            "subgroup": "raw-material",
            "description": "Récompense craftable et butin des sentinelles",
        }),
        ("entity", "defense-fabricator", "Fabricant de défense", {
            "entity_type": "assembling-machine",
            "craft_category": ["crafting"],
            "crafting_speed": 1.5,
            "energy_usage": "120kW",
            "subgroup": "production-machine",
        }),
        ("recipe", "craft-defense-core", "Fabriquer un noyau de défense", {
            "category": "crafting",
            "energy": 2.0,
            "ingredients": [("iron-plate", 10), ("electronic-circuit", 5)],
            "results": [(reward, 1)],
        }),
        ("technology", "defense-tech", "Technologie de défense", {
            "prerequisites": ["automation"],
            "unit_count": 150,
            "unit_time": 30.0,
            "unit_ingredients": [
                {"type": "item", "name": "science-pack-0", "amount": 1},
            ],
            "effects": [
                f'{{ type = "unlock-recipe", recipe = "{name}-craft-defense-core" }}',
            ],
        }),
        ("enemy", "sentinel", "Sentinelle", {
            "max_health": 120,
            "movement_speed": 0.15,
            "vision_distance": 35,
            "attack_damage": 12,
            "attack_range": 0.5,
            "attack_cooldown": 30,
            "loot": [{"item": reward, "probability": 0.25}],
            "custom_lua": "-- Comportement de spawn à personnaliser ici si nécessaire.",
        }),
        ("enemy", "sentinel-elite", "Sentinelleélite", {
            "max_health": 250,
            "movement_speed": 0.18,
            "vision_distance": 45,
            "attack_damage": 20,
            "attack_range": 0.7,
            "attack_cooldown": 25,
            "loot": [{"item": reward, "probability": 0.5}],
        }),
    ]


PRESET_BUILDERS = {
    "production_chain": _production_chain,
    "defensive_base": _defensive_base,
}


def apply_preset(project: ModProject, preset_id: str) -> list[ModAsset]:
    """Create all assets of a preset, or raise before changing anything."""
    if preset_id not in PRESET_BUILDERS:
        raise ValueError(f"Preset inconnu : {preset_id}")
    specs = PRESET_BUILDERS[preset_id](project)
    existing = {asset.name for asset in project.assets}
    duplicates = [name for _, name, _, _ in specs if name in existing]
    if duplicates:
        raise ValueError(
            "Les assets du preset existent déjà : " + ", ".join(sorted(duplicates))
        )
    created = []
    for asset_type, name, locale_name, config in specs:
        created.append(create_asset(
            project, asset_type, name, locale_name=locale_name, config=config
        ))
    return created
