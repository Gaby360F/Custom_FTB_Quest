#!/usr/bin/env python3
"""Demo: create a complete example mod programmatically.

Run: python demo.py [output_dir]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from factorio_mod_studio.core.project import create_project
from factorio_mod_studio.core.generator import create_asset


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "factorio-mods"
    output.mkdir(parents=True, exist_ok=True)

    print(f"Creating demo mod in: {output}")
    proj = create_project(
        output,
        "atelier-cuivre",
        title="Atelier Cuivre",
        author="Factorio Mod Studio",
        description="Un mod de démo :/items, recettes, tech et machine en un.",
    )
    print(f"  Project created: {proj.path}")

    # Item group
    create_asset(proj, "item_group", "cuivre", locale_name="Cuivre",
                 config={"icon_path": "graphics/icons/group.png", "order": "z"})

    # Items
    create_asset(proj, "item", "minerai-de-cuivre", locale_name="Minerai de Cuivre",
                 config={"description": "Minerai brut à fondre", "subgroup": "raw-material"})
    create_asset(proj, "item", "lingot-de-cuivre", locale_name="Lingot de Cuivre",
                 config={"description": "Lingot fondu", "subgroup": "raw-material"})
    create_asset(proj, "item", "fil-de-cuivre", locale_name="Fil de Cuivre",
                 config={"description": "Fil conducteur", "subgroup": "intermediate-product"})

    # Recipes
    create_asset(proj, "recipe", "fondre-cuivre", locale_name="Fondre le Cuivre",
                 config={
                     "ingredients": [("mon-mod-minerai-de-cuivre", 2)],
                     "results": [("mon-mod-lingot-de-cuivre", 1)],
                     "energy": 1.0,
                 })
    create_asset(proj, "recipe", "filer-cuivre", locale_name="Fil de Cuivre",
                 config={
                     "ingredients": [("mon-mod-lingot-de-cuivre", 1)],
                     "results": [("mon-mod-fil-de-cuivre", 2)],
                     "energy": 0.5,
                 })

    # Technology
    create_asset(proj, "technology", "metallurgie-cuivre", locale_name="Métallurgie du Cuivre",
                 config={
                     "description": "Permet de travailler le cuivre",
                     "unit_count": 100,
                     "prerequisites": ["engineering"],
                     "effects": [
                         '{ type = "unlock-recipe", recipe = "atelier-cuivre-fondre-cuivre" }',
                         '{ type = "unlock-recipe", recipe = "atelier-cuivre-filer-cuivre" }',
                     ],
                 })

    # Entity (machine)
    create_asset(proj, "entity", "fileuse-a-cuivre", locale_name="Fileuse à Cuivre",
                 config={
                     "description": "File les lingots en fil de cuivre",
                     "craft_category": "crafting",
                     "crafting_speed": 2.0,
                     "energy_usage": "90kW",
                 })

    # Monster (unit prototype)
    create_asset(proj, "enemy", "crazy-biter", locale_name="Biter Folle",
                 config={"max_health": 80, "attack_damage": 10})

    print(f"  Assets created: {len(proj.assets)}")
    print()
    print("Done! Open Factorio and enable the mod from the mods menu.")
    print(f"  Mod folder: {proj.path}")


if __name__ == "__main__":
    main()
