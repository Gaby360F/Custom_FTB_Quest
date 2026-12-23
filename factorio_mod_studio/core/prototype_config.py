"""Convert literal Factorio prototype tables into studio asset configuration."""

from .lua_lite import RawLua, parse_lua_table


_TYPE_NAMES = {
    "item": "item",
    "tool": "item",
    "ammo": "item",
    "recipe": "recipe",
    "technology": "technology",
    "entity": "entity",
    "unit": "enemy",
    "item-group": "item_group",
    "recipe-category": "crafting_category",
}


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "oui"}
    return bool(value)


def _list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, dict):
        if "name" in value or "item" in value or "recipe" in value:
            return [value]
        numeric = [key for key in value if isinstance(key, int)]
        if numeric:
            return [value[key] for key in sorted(numeric)]
        return [value]
    return [value]


def _filename(value) -> str:
    if isinstance(value, dict):
        return _text(value.get("filename") or value.get("name") or "")
    if isinstance(value, (list, tuple)) and value:
        return _filename(value[0])
    return _text(value)


def _put(config: dict, key: str, value) -> None:
    if value is None or isinstance(value, RawLua):
        return
    config[key] = value


def _localised_text(data: dict, key: str):
    value = data.get(key)
    if isinstance(value, str) and not isinstance(value, RawLua):
        return value
    return None


def _products(value) -> list:
    result = []
    for entry in _list(value):
        if isinstance(entry, dict):
            name = entry.get("name") or entry.get("item") or entry.get("recipe") or ""
            amount = entry.get("amount", entry.get("quantity", 1))
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            name, amount = entry[0], entry[1]
        else:
            text = _text(entry)
            if ":" in text:
                name, amount = text.rsplit(":", 1)
            else:
                name, amount = text, 1
        if name and not isinstance(amount, RawLua):
            result.append((_text(name), amount))
    return result


def _product_dicts(value) -> list:
    result = []
    for entry in _list(value):
        if isinstance(entry, dict):
            name = entry.get("name") or entry.get("item") or ""
            amount = entry.get("amount", entry.get("quantity", 1))
            product_type = entry.get("type", "item")
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            name, amount = entry[0], entry[1]
            product_type = "item"
        else:
            text = _text(entry)
            if ":" in text:
                name, amount = text.rsplit(":", 1)
            else:
                name, amount = text, 1
            product_type = "item"
        if name and not isinstance(amount, RawLua):
            result.append({
                "type": _text(product_type), "name": _text(name), "amount": amount,
            })
    return result


def _effects(value) -> list:
    result = []
    for entry in _list(value):
        if isinstance(entry, dict):
            result.append(_lua_literal(entry))
        else:
            text = _text(entry)
            if text.startswith("unlock-recipe:"):
                result.append(
                    f'{{ type = "unlock-recipe", recipe = "{text.split(":", 1)[1]}" }}'
                )
            elif text.startswith("{") or "unlock-recipe" in text:
                result.append(text)
    return result


def _loot(value) -> list:
    result = []
    for entry in _list(value):
        if isinstance(entry, dict):
            name = entry.get("item") or entry.get("name") or ""
            probability = entry.get("probability", 1)
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            name, probability = entry[0], entry[1]
        else:
            text = _text(entry)
            if ":" not in text:
                continue
            name, probability = text.rsplit(":", 1)
        if name and not isinstance(probability, RawLua):
            result.append({"item": _text(name), "probability": probability})
    return result


def _damage_amount(value):
    if isinstance(value, dict):
        damage = value.get("damage")
        if isinstance(damage, dict) and "amount" in damage:
            return damage["amount"]
        for child in value.values():
            found = _damage_amount(child)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for child in value:
            found = _damage_amount(child)
            if found is not None:
                return found
    return None


def _collision_size(value):
    corners = _list(value)
    if len(corners) < 2:
        return None
    first, second = _list(corners[0]), _list(corners[1])
    if len(first) < 2 or len(second) < 2:
        return None
    try:
        width = abs(float(second[0]) - float(first[0]))
        height = abs(float(second[1]) - float(first[1]))
    except (TypeError, ValueError):
        return None
    return width, height


def _lua_literal(value) -> str:
    if isinstance(value, RawLua):
        return str(value)
    if value is None:
        return "nil"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "{ " + ", ".join(_lua_literal(entry) for entry in value) + " }"
    if isinstance(value, dict):
        entries = []
        for key, entry in value.items():
            if isinstance(key, int):
                entries.append(_lua_literal(entry))
            else:
                entries.append(f"{key} = {_lua_literal(entry)}")
        return "{ " + ", ".join(entries) + " }"
    escaped = str(value).replace("\\", "\\\\").replace("\"", "\\\"")
    return f"\"{escaped}\""


def _common(config: dict, data: dict, keys: tuple[str, ...]) -> None:
    for key in keys:
        _put(config, key, data.get(key))


def _item_config(data: dict, raw_type: str) -> tuple[dict, set]:
    config = {"item_type": raw_type}
    _common(config, data, ("subgroup", "order", "stack_size", "icon_size"))
    _put(config, "icon_path", _filename(data.get("icon")))
    _put(config, "locale_name", _localised_text(data, "localised_name"))
    _put(config, "description", _localised_text(data, "localised_description"))
    known = {
        "type", "name", "localised_name", "localised_description", "description", "icon",
        "icon_size", "subgroup", "order", "stack_size",
    }
    return config, known


def _recipe_config(data: dict) -> tuple[dict, set]:
    config = {}
    _common(config, data, ("category", "enabled"))
    _put(config, "energy", data.get("energy_required", data.get("energy")))
    _put(config, "ingredients", _products(data.get("ingredients")))
    _put(config, "results", _products(data.get("results")))
    _put(config, "icon_path", _filename(data.get("icon")))
    _put(config, "locale_name", _localised_text(data, "localised_name"))
    known = {
        "type", "name", "localised_name", "icon", "category", "enabled",
        "energy_required", "energy", "ingredients", "results",
    }
    return config, known


def _technology_config(data: dict) -> tuple[dict, set]:
    config = {}
    _common(config, data, ("prerequisites", "icon_size", "order"))
    unit = data.get("unit") if isinstance(data.get("unit"), dict) else {}
    _put(config, "unit_count", unit.get("count", data.get("unit_count")))
    _put(config, "unit_time", unit.get("time", data.get("unit_time")))
    _put(config, "unit_ingredients", _product_dicts(unit.get("ingredients", data.get("unit_ingredients"))))
    _put(config, "effects", _effects(data.get("effects")))
    _put(config, "icon_path", _filename(data.get("icon")))
    _put(config, "locale_name", _localised_text(data, "localised_name"))
    _put(config, "description", _localised_text(data, "localised_description"))
    known = {
        "type", "name", "localised_name", "localised_description", "description", "icon",
        "icon_size", "prerequisites", "unit", "unit_count", "unit_time",
        "unit_ingredients", "effects", "order",
    }
    return config, known


def _entity_config(data: dict, raw_type: str) -> tuple[dict, set]:
    config = {"entity_type": raw_type if raw_type != "entity" else data.get("entity_type", "entity")}
    _common(config, data, (
        "width_tiles", "height_tiles", "animation_frame_count", "crafting_speed",
        "energy_usage", "ingredient_count", "result_inventory_size", "subgroup", "order",
    ))
    _put(config, "picture_path", _filename(data.get("picture")))
    _put(config, "animation_path", _filename(data.get("animation")))
    animation = data.get("animation") if isinstance(data.get("animation"), dict) else {}
    _put(config, "animation_frame_count", animation.get("frame_count"))
    _put(config, "craft_category", data.get("crafting_categories"))
    minable = data.get("minable")
    if isinstance(minable, dict):
        config["minable"] = True
        _put(config, "minable_time", minable.get("mining_time"))
    elif minable is not None:
        config["minable"] = _bool(minable, True)
    size = _collision_size(data.get("collision_box"))
    if size:
        config["width_tiles"], config["height_tiles"] = size
    _put(config, "icon_path", _filename(data.get("icon")))
    _put(config, "locale_name", _localised_text(data, "localised_name"))
    _put(config, "description", _localised_text(data, "localised_description"))
    known = {
        "type", "name", "localised_name", "localised_description", "description", "icon", "icon_size",
        "picture", "animation", "width_tiles", "height_tiles", "animation_frame_count",
        "crafting_categories", "crafting_speed", "energy_usage", "ingredient_count",
        "result_inventory_size", "minable", "subgroup", "order", "collision_box",
        "selection_box", "entity_type",
    }
    return config, known


def _enemy_config(data: dict) -> tuple[dict, set]:
    config = {}
    _common(config, data, ("max_health", "movement_speed", "vision_distance", "order"))
    attack = data.get("attack_parameters") if isinstance(data.get("attack_parameters"), dict) else {}
    _put(config, "attack_range", attack.get("range"))
    _put(config, "attack_cooldown", attack.get("cooldown"))
    _put(config, "attack_damage", _damage_amount(attack))
    animation = data.get("run_animation") if isinstance(data.get("run_animation"), dict) else {}
    _put(config, "run_animation_path", _filename(data.get("run_animation")))
    _put(config, "run_animation_frame_count", animation.get("frame_count"))
    _put(config, "loot", _loot(data.get("loot")))
    _put(config, "icon_path", _filename(data.get("icon")))
    _put(config, "locale_name", _localised_text(data, "localised_name"))
    _put(config, "description", _localised_text(data, "localised_description"))
    known = {
        "type", "name", "localised_name", "localised_description", "description", "icon", "icon_size",
        "max_health", "movement_speed", "vision_distance", "attack_parameters",
        "run_animation", "loot", "order",
    }
    return config, known


def config_from_lua(text: str) -> dict | None:
    """Return a studio config, or None when no literal prototype table exists."""
    data = parse_lua_table(text)
    if not isinstance(data, dict):
        return None
    raw_type = _text(data.get("type"))
    asset_type = _TYPE_NAMES.get(raw_type, "entity")
    if asset_type == "item":
        config, known = _item_config(data, raw_type)
    elif asset_type == "recipe":
        config, known = _recipe_config(data)
    elif asset_type == "technology":
        config, known = _technology_config(data)
    elif asset_type == "enemy":
        config, known = _enemy_config(data)
    elif asset_type == "item_group":
        config, known = {}, {"type", "name", "localised_name", "icon", "order"}
        _common(config, data, ("order",))
        _put(config, "icon_path", _filename(data.get("icon")))
        _put(config, "locale_name", _localised_text(data, "localised_name"))
    elif asset_type == "crafting_category":
        config, known = {}, {"type", "name"}
    else:
        config, known = _entity_config(data, raw_type)
    extra = {}
    for key, value in data.items():
        if isinstance(key, int) or key in known:
            continue
        extra[key] = _lua_literal(value)
    if extra:
        config["extra_fields"] = extra
    return config
