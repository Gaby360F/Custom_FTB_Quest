"""UI-independent helpers for visual recipe and technology list editors."""

import re

from .fieldspec import _effect_entries, parse_amounts, parse_names


AMOUNT_FIELDS = {"ingredients", "results", "unit_ingredients"}
VISUAL_FIELDS = AMOUNT_FIELDS | {"prerequisites", "effects"}


def visual_field_kind(field_key: str) -> str:
    if field_key in AMOUNT_FIELDS:
        return "amounts"
    if field_key == "prerequisites":
        return "names"
    if field_key == "effects":
        return "effects"
    raise ValueError(f"Champ non supporté par l'éditeur visuel : {field_key}")


def parse_visual_entries(field_key: str, text: str) -> list[dict]:
    kind = visual_field_kind(field_key)
    if kind == "amounts":
        return [
            {"name": name, "amount": amount, "raw": ""}
            for name, amount in parse_amounts(text)
        ]
    if kind == "names":
        return [
            {"name": name, "amount": 1, "raw": ""}
            for name in parse_names(text)
        ]
    entries = []
    for entry in _effect_entries(text):
        match = re.fullmatch(r"unlock-recipe:\s*([^,]+)", entry)
        if match:
            entries.append({"name": match.group(1).strip(), "amount": 1, "raw": ""})
        else:
            entries.append({"name": entry, "amount": 1, "raw": entry})
    return entries


def format_visual_entries(field_key: str, entries: list[dict]) -> str:
    kind = visual_field_kind(field_key)
    if kind == "amounts":
        return ", ".join(
            f"{entry['name']}:{int(entry.get('amount', 1))}" for entry in entries
        )
    if kind == "names":
        return ", ".join(entry["name"] for entry in entries)
    return ", ".join(
        entry.get("raw") or f"unlock-recipe:{entry['name']}" for entry in entries
    )


def add_visual_entry(entries: list[dict], field_kind: str, name: str,
                     amount: int = 1) -> bool:
    name = name.strip()
    if field_kind == "effects" and name.startswith("unlock-recipe:"):
        name = name.split(":", 1)[1].strip()
    if not name:
        raise ValueError("Renseigne un nom d'asset.")
    if field_kind == "amounts":
        amount = int(amount)
        if amount < 1:
            raise ValueError("La quantité doit être supérieure ou égale à 1.")
    for entry in entries:
        if not entry.get("raw") and entry["name"] == name:
            if field_kind == "amounts":
                entry["amount"] = amount
            return False
    entries.append({"name": name, "amount": amount, "raw": ""})
    return True


def move_visual_entry(entries: list[dict], index: int, offset: int) -> None:
    destination = index + offset
    if index < 0 or index >= len(entries) or destination < 0 or destination >= len(entries):
        return
    entries[index], entries[destination] = entries[destination], entries[index]


def visual_entry_label(entry: dict, field_kind: str) -> str:
    if entry.get("raw"):
        return entry["raw"]
    if field_kind == "amounts":
        return f"{entry['name']}  ×{int(entry.get('amount', 1))}"
    if field_kind == "effects":
        return f"unlock-recipe:{entry['name']}"
    return entry["name"]
