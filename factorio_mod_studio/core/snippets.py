"""Beginner-friendly Lua snippets for machines, enemies and recipes."""


SNIPPETS = (
    {
        "id": "machine-working-sound",
        "category": "Machines",
        "title": "Son de fonctionnement",
        "description": "Ajoute un son de fonctionnement à une machine existante.",
        "code": (
            "local machine = data.raw[\"assembling-machine\"][\"{{asset}}\"]\n"
            "if machine then\n"
            "  machine.working_sound = {\n"
            "    sound = { filename = \"__base__/sound/assembling-machine-t1-1.ogg\", volume = 0.7 },\n"
            "  }\n"
            "end"
        ),
    },
    {
        "id": "machine-output-inventory",
        "category": "Machines",
        "title": "Inventaire de sortie",
        "description": "Passe l'inventaire de sortie d'une machine à deux emplacements.",
        "code": (
            "local machine = data.raw[\"assembling-machine\"][\"{{asset}}\"]\n"
            "if machine then\n"
            "  machine.result_inventory_size = 2\n"
            "end"
        ),
    },
    {
        "id": "enemy-spawn",
        "category": "Monstres",
        "title": "Spawner de monstre",
        "description": "Exemple de unit-spawner à adapter avec le nom de ton monstre.",
        "code": (
            "data:extend({\n"
            "  {\n"
            "    type = \"unit-spawner\",\n"
            "    name = \"{{project}}-spawner\",\n"
            "    target_type = \"unit\",\n"
            "    target = \"{{asset}}\",\n"
            "    category = \"organic\",\n"
            "  }\n"
            "})"
        ),
    },
    {
        "id": "enemy-loot",
        "category": "Monstres",
        "title": "Butin personnalisé",
        "description": "Ajoute une récompense au butin d'un monstre existant.",
        "code": (
            "local enemy = data.raw[\"unit\"][\"{{asset}}\"]\n"
            "if enemy then\n"
            "  enemy.loot = enemy.loot or {}\n"
            "  table.insert(enemy.loot, {\n"
            "    item = \"{{project}}-reward\", probability = 0.25,\n"
            "  })\n"
            "end"
        ),
    },
    {
        "id": "recipe-unlock",
        "category": "Recettes et technologies",
        "title": "Déblocage de recette",
        "description": "Ajoute un effet unlock-recipe à une technologie existante.",
        "code": (
            "local technology = data.raw[\"technology\"][\"{{asset}}\"]\n"
            "if technology then\n"
            "  technology.effects = technology.effects or {}\n"
            "  table.insert(technology.effects, {\n"
            "    type = \"unlock-recipe\", recipe = \"{{project}}-recipe\",\n"
            "  })\n"
            "end"
        ),
    },
    {
        "id": "recipe-ingredient",
        "category": "Recettes et technologies",
        "title": "Ingrédient personnalisé",
        "description": "Ajoute un ingrédient à une recette existante.",
        "code": (
            "local recipe = data.raw[\"recipe\"][\"{{asset}}\"]\n"
            "if recipe then\n"
            "  recipe.ingredients = recipe.ingredients or {}\n"
            "  table.insert(recipe.ingredients, {\n"
            "    type = \"item\", name = \"{{project}}-item\", amount = 1,\n"
            "  })\n"
            "end"
        ),
    },
    {
        "id": "general-require",
        "category": "Général",
        "title": "Charger un module custom",
        "description": "Charge un fichier Lua supplémentaire depuis data.lua.",
        "code": "require(\"{{project}}-custom\")",
    },
    {
        "id": "general-data-raw",
        "category": "Général",
        "title": "Modifier un prototype existant",
        "description": "Modifie une propriété simple d'un prototype dans data.lua.",
        "code": (
            "local prototype = data.raw[\"item\"][\"{{asset}}\"]\n"
            "if prototype then\n"
            "  prototype.stack_size = 100\n"
            "end"
        ),
    },
)


def snippet_categories() -> list[str]:
    return list(dict.fromkeys(snippet["category"] for snippet in SNIPPETS))


def get_snippets(category: str | None = None) -> list[dict]:
    if category is None:
        return list(SNIPPETS)
    return [snippet for snippet in SNIPPETS if snippet["category"] == category]


def get_snippet(snippet_id: str) -> dict:
    return next(snippet for snippet in SNIPPETS if snippet["id"] == snippet_id)


def render_snippet(snippet: dict, asset_name: str = "", project_name: str = "") -> str:
    return (
        snippet["code"]
        .replace("{{asset}}", asset_name)
        .replace("{{project}}", project_name)
    )


def append_snippet(existing: str, code: str) -> str:
    existing = existing.rstrip()
    code = code.strip()
    if not existing:
        return code + "\n"
    if not code:
        return existing + "\n"
    return existing + "\n\n" + code + "\n"
