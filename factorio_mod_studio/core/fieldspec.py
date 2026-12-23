"""Per-asset-type configuration field specifications.

Each asset type has its own configuration page in the UI, built from
FIELD_SPECS. This module is UI-independent: it declares the fields and
converts between raw form values and the config dicts expected by the templates.

Field kinds:
  text     free text (subgroup, order, entity type...)
  int      integer (stack size, unit count...)
  float    decimal (crafting speed, energy required...)
  names    comma-separated list of names (prerequisites)
  amounts  comma-separated name:quantity entries (ingredients, fioles...)
  loot     comma-separated item:probability entries (enemy drops)
  effects  comma-separated unlock-recipe:name entries (technology effects)
  bool     checkbox (enabled, minable...)

Empty text inputs are skipped so the template defaults apply.
"""

import re

# Types whose assets accept a description (others ignore it).
DESCRIPTION_TYPES = {"item", "tool", "ammo", "technology", "entity", "enemy"}

FIELD_SPECS = {
    "item": [
        {"key": "subgroup", "label": "Subgroup", "kind": "text",
         "default": "raw-material"},
        {"key": "order", "label": "Order", "kind": "text", "default": "a"},
        {"key": "stack_size", "label": "Taille de stack", "kind": "int",
         "default": 50},
    ],
    "tool": [
        {"key": "subgroup", "label": "Subgroup", "kind": "text",
         "default": "tool"},
        {"key": "order", "label": "Order", "kind": "text", "default": "a"},
        {"key": "stack_size", "label": "Taille de stack", "kind": "int",
         "default": 1},
        {"key": "durability", "label": "Durabilité", "kind": "int",
         "default": 10, "extra_field": True},
    ],
    "ammo": [
        {"key": "subgroup", "label": "Subgroup", "kind": "text",
         "default": "ammo"},
        {"key": "order", "label": "Order", "kind": "text", "default": "a"},
        {"key": "stack_size", "label": "Taille de stack", "kind": "int",
         "default": 50},
    ],
    "recipe": [
        {"key": "category", "label": "Machine / catégorie de craft",
         "kind": "text", "default": "crafting",
         "placeholder": "crafting, advanced-crafting..."},
        {"key": "energy", "label": "Énergie requise (s)", "kind": "float",
         "default": 0.5},
        {"key": "enabled", "label": "Activée dès le début", "kind": "bool",
         "default": False},
        {"key": "hand_crafting", "label": "Fabricable à la main", "kind": "bool",
         "default": False},
        {"key": "ingredients", "label": "Ingrédients (nom:qté, ...)",
         "kind": "amounts", "default": "",
         "placeholder": "iron-plate:2, copper-plate:1"},
        {"key": "results", "label": "Résultats (nom:qté, ...)",
         "kind": "amounts", "default": "",
         "placeholder": "mon-mod-mon-item:1"},
    ],
    "technology": [
        {"key": "prerequisites", "label": "Prérequis / liens",
         "kind": "names", "default": "",
         "placeholder": "engineering, logistics"},
        {"key": "unit_ingredients", "label": "Fioles (pack:qté, ...)",
         "kind": "amounts", "default": "science-pack-0:1",
         "placeholder": "science-pack-0:1, science-pack-1:1"},
        {"key": "unit_count", "label": "Nombre d'unités", "kind": "int",
         "default": 100},
        {"key": "unit_time", "label": "Temps par unité (s)", "kind": "float",
         "default": 30.0},
        {"key": "effects", "label": "Déblocages (unlock-recipe:recette, ...)",
         "kind": "effects", "default": "",
         "placeholder": "unlock-recipe:mon-mod-ma-recette"},
        {"key": "icon_size", "label": "Taille de l'icône", "kind": "int",
         "default": 128},
        {"key": "order", "label": "Position (order)", "kind": "text",
         "default": "a"},
    ],
    "entity": [
        {"key": "entity_type", "label": "Type d'entité", "kind": "text",
         "default": "assembling-machine"},
        {"key": "picture_path", "label": "Image dans le monde (optionnel)",
         "kind": "text", "default": "",
         "placeholder": "graphics/entities/ma-machine.png"},
        {"key": "width_tiles", "label": "Largeur (tuiles)", "kind": "float",
         "default": 2.0},
        {"key": "height_tiles", "label": "Hauteur (tuiles)", "kind": "float",
         "default": 2.0},
        {"key": "animation_path", "label": "Animation (optionnel)",
         "kind": "text", "default": "",
         "placeholder": "graphics/entities/ma-machine-anim.png"},
        {"key": "animation_frame_count", "label": "Nb de frames animation",
         "kind": "int", "default": 2},
        {"key": "craft_category", "label": "Catégories de craft acceptées",
         "kind": "names", "default": "crafting",
         "placeholder": "crafting, advanced-crafting"},
        {"key": "crafting_speed", "label": "Vitesse de craft", "kind": "float",
         "default": 1.0},
        {"key": "energy_usage", "label": "Consommation d'énergie",
         "kind": "text", "default": "60kW"},
        {"key": "ingredient_count", "label": "Nb d'ingrédients max",
         "kind": "int", "default": 4},
        {"key": "result_inventory_size", "label": "Inventaire de sortie",
         "kind": "int", "default": 1},
        {"key": "minable", "label": "Minable", "kind": "bool",
         "default": True},
        {"key": "subgroup", "label": "Subgroup", "kind": "text",
         "default": "production-machine"},
        {"key": "order", "label": "Order", "kind": "text", "default": "a"},
        {"key": "custom_lua", "label": "Code Lua personnalisé (optionnel)",
         "kind": "code", "default": "",
         "placeholder": "data:extend({ ... }) ou data.raw[...] = ..."},
    ],
    "item_group": [
        {"key": "order", "label": "Order", "kind": "text", "default": "a"},
    ],
    "enemy": [
        {"key": "max_health", "label": "Points de vie", "kind": "int",
         "default": 50},
        {"key": "movement_speed", "label": "Vitesse de déplacement",
         "kind": "float", "default": 0.15},
        {"key": "vision_distance", "label": "Distance de vision",
         "kind": "int", "default": 30},
        {"key": "attack_damage", "label": "Dégâts d'attaque", "kind": "int",
         "default": 7},
        {"key": "attack_range", "label": "Portée d'attaque (tuiles)",
         "kind": "float", "default": 0.5},
        {"key": "attack_cooldown", "label": "Rechargement (ticks)",
         "kind": "int", "default": 35},
        {"key": "run_animation_path", "label": "Animation de course (optionnel)",
         "kind": "text", "default": "",
         "placeholder": "graphics/entities/monstre-anim.png"},
        {"key": "loot", "label": "Butin (item:probabilité, ...)", "kind": "loot",
         "default": "", "placeholder": "mon-mod-recompense:0.25"},
        {"key": "order", "label": "Order", "kind": "text", "default": "a"},
        {"key": "custom_lua", "label": "Code Lua personnalisé (optionnel)",
         "kind": "code", "default": "",
         "placeholder": "spawner, script de spawn, data.raw..."},
    ],
}


def _entries(text: str) -> list[str]:
    return [entry.strip() for entry in text.split(",") if entry.strip()]


def _effect_entries(text: str) -> list[str]:
    entries = []
    start = 0
    depth = 0
    quote = ""
    escaped = False
    for index, char in enumerate(text):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            continue
        if char in {"\"", "'"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}" and depth:
            depth -= 1
        elif char == "," and depth == 0:
            entry = text[start:index].strip()
            if entry:
                entries.append(entry)
            start = index + 1
    entry = text[start:].strip()
    if entry:
        entries.append(entry)
    return entries


def parse_names(text: str) -> list[str]:
    """Parse 'engineering, logistics' into a list of names."""
    return _entries(text)


def parse_amounts(text: str) -> list[tuple[str, int]]:
    """Parse 'iron-plate:2, copper-plate:1' into [(name, qty), ...]."""
    result = []
    for entry in _entries(text):
        parts = entry.rsplit(":", 1)
        if len(parts) != 2 or not parts[0].strip():
            raise ValueError(
                f"entrée invalide '{entry}' (format attendu : nom:quantité)"
            )
        name, qty = parts[0].strip(), parts[1].strip()
        try:
            amount = int(qty)
        except ValueError:
            raise ValueError(
                f"quantité invalide dans '{entry}' (doit être un entier)"
            ) from None
        result.append((name, amount))
    return result


def parse_loot(text: str) -> list[dict]:
    """Parse 'item:probability' entries for enemy drops."""
    result = []
    for entry in _entries(text):
        parts = entry.rsplit(":", 1)
        if len(parts) != 2 or not parts[0].strip():
            raise ValueError(
                f"entrée invalide '{entry}' (format attendu : item:probabilité)"
            )
        item, raw_probability = parts[0].strip(), parts[1].strip()
        try:
            probability = float(raw_probability)
        except ValueError:
            raise ValueError(
                f"probabilité invalide dans '{entry}' (nombre entre 0 et 1)"
            ) from None
        if not 0 <= probability <= 1:
            raise ValueError(
                f"probabilité hors limites dans '{entry}' (entre 0 et 1)"
            )
        result.append({"item": item, "probability": probability})
    return result


def parse_effects(text: str) -> list[str]:
    """Parse 'unlock-recipe:ma-recette' into Lua effect strings."""
    effects = []
    for entry in _effect_entries(text):
        if entry.startswith("{") and entry.endswith("}"):
            if "type" not in entry or "=" not in entry:
                raise ValueError(f"effet Lua invalide '{entry}'")
            effects.append(entry)
            continue
        parts = entry.split(":", 1)
        if len(parts) != 2 or parts[0].strip() != "unlock-recipe" \
                or not parts[1].strip():
            raise ValueError(
                f"effet invalide '{entry}' "
                "(format attendu : unlock-recipe:nom_de_la_recette)"
            )
        recipe = parts[1].strip()
        effects.append(f'{{ type = "unlock-recipe", recipe = "{recipe}" }}')
    return effects


def build_config(asset_type: str, values: dict) -> dict:
    """Parse raw form values into a template config dict.

    Raises ValueError with an explanatory message on invalid input.
    Empty text values are skipped so template defaults apply.
    """
    config = {}
    for spec in FIELD_SPECS.get(asset_type, []):
        key, kind = spec["key"], spec["kind"]
        if kind == "bool":
            config[key] = bool(values.get(key, spec.get("default", False)))
            continue
        raw = str(values.get(key, "")).strip()
        if not raw:
            continue
        try:
            if kind in ("text", "code"):
                value = raw
            elif kind == "int":
                value = int(raw)
            elif kind == "float":
                value = float(raw)
            elif kind == "names":
                value = parse_names(raw)
            elif kind == "amounts":
                amounts = parse_amounts(raw)
                if key == "unit_ingredients":
                    value = [
                        {"type": "item", "name": name, "amount": amount}
                        for name, amount in amounts
                    ]
                else:
                    value = amounts
            elif kind == "loot":
                value = parse_loot(raw)
            elif kind == "effects":
                value = parse_effects(raw)
            else:
                raise ValueError(f"type de champ inconnu: {kind}")
        except ValueError as exc:
            raise ValueError(f"[{spec['label']}] {exc}") from None
        if spec.get("extra_field"):
            config.setdefault("extra_fields", {})[key] = str(value)
        else:
            config[key] = value
    return config


def _form_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    if len(text) >= 2 and text[0] in {"\"", "'"} and text[-1] == text[0]:
        quote = text[0]
        text = text[1:-1].replace("\\" + quote, quote).replace("\\\\", "\\")
    return text


def _names_text(value) -> str:
    if isinstance(value, (list, tuple, set)):
        return ", ".join(_form_text(entry) for entry in value)
    return _form_text(value)


def _amounts_text(value) -> str:
    if not value:
        return ""
    entries = value if isinstance(value, (list, tuple)) else [value]
    formatted = []
    for entry in entries:
        if isinstance(entry, dict):
            name = entry.get("name", "")
            amount = entry.get("amount", entry.get("quantity", 1))
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            name, amount = entry[0], entry[1]
        else:
            text = _form_text(entry)
            if text:
                formatted.append(text)
            continue
        if name:
            formatted.append(f"{_form_text(name)}:{_form_text(amount)}")
    return ", ".join(formatted)


def _loot_text(value) -> str:
    if not value:
        return ""
    entries = value if isinstance(value, (list, tuple)) else [value]
    formatted = []
    for entry in entries:
        if isinstance(entry, dict):
            name = entry.get("item") or entry.get("name") or ""
            probability = entry.get("probability", 1)
            if name:
                formatted.append(f"{_form_text(name)}:{_form_text(probability)}")
        else:
            text = _form_text(entry)
            if text:
                formatted.append(text)
    return ", ".join(formatted)


def _effects_text(value) -> str:
    if not value:
        return ""
    entries = value if isinstance(value, (list, tuple)) else [value]
    formatted = []
    for entry in entries:
        if isinstance(entry, dict):
            if entry.get("type") == "unlock-recipe" and entry.get("recipe"):
                formatted.append(f"unlock-recipe:{entry['recipe']}")
            continue
        text = _form_text(entry)
        match = re.search(r"recipe\s*=\s*[\"']([^\"']+)[\"']", text)
        if match and "unlock-recipe" in text:
            formatted.append(f"unlock-recipe:{match.group(1)}")
        elif text.startswith("unlock-recipe:"):
            formatted.append(text)
        elif text.startswith("{") and text.endswith("}"):
            formatted.append(text)
    return ", ".join(formatted)


def config_to_values(asset_type: str, config: dict) -> dict:
    """Convert a stored asset config into values suitable for form editors."""
    values = {}
    extra = config.get("extra_fields", {}) if isinstance(config, dict) else {}
    if not isinstance(extra, dict):
        extra = {}
    for spec in FIELD_SPECS.get(asset_type, []):
        key, kind = spec["key"], spec["kind"]
        if key in config:
            value = config[key]
        elif key in extra:
            value = extra[key]
        else:
            continue
        if kind == "bool":
            if isinstance(value, str):
                value = value.strip().lower() in {"true", "1", "yes", "oui"}
            values[key] = bool(value)
        elif kind == "names":
            values[key] = _names_text(value)
        elif kind == "amounts":
            values[key] = _amounts_text(value)
        elif kind == "loot":
            values[key] = _loot_text(value)
        elif kind == "effects":
            values[key] = _effects_text(value)
        else:
            values[key] = _form_text(value)
    return values
