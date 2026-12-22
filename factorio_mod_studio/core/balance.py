"""Balance helpers for recipes, machines, technologies and enemies."""

from dataclasses import dataclass, field
import re

from .project import ModAsset, ModProject


@dataclass
class BalanceReport:
    asset: str
    kind: str
    metrics: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def parse_energy_usage(value: str) -> float:
    """Return power in kW for Factorio strings such as ``60kW`` or ``500W``."""
    match = re.fullmatch(
        r"\s*([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]+)\s*", str(value)
    )
    if not match:
        raise ValueError(f"consommation d'énergie invalide : {value!r}")
    amount = float(match.group(1))
    unit = match.group(2).lower()
    factors = {"w": 0.001, "kw": 1.0, "mw": 1000.0}
    if unit not in factors:
        raise ValueError(f"unité d'énergie non supportée : {match.group(2)}")
    return amount * factors[unit]


def _entries(value) -> list[tuple[str, float]]:
    result = []
    for entry in value or []:
        if isinstance(entry, dict):
            name = entry.get("name") or entry.get("item") or ""
            amount = entry.get("amount", entry.get("count", 1))
        elif isinstance(entry, (tuple, list)) and len(entry) >= 2:
            name, amount = entry[0], entry[1]
        else:
            continue
        result.append((str(name), float(amount)))
    return result


def _machine_categories(project: ModProject) -> dict[str, ModAsset]:
    machines = {}
    for asset in project.assets:
        if asset.asset_type != "entity":
            continue
        categories = asset.config.get("craft_category", ["crafting"])
        if isinstance(categories, str):
            categories = [categories]
        for category in categories:
            machines.setdefault(category, asset)
    return machines


def _recipe_report(project: ModProject, asset: ModAsset,
                   machines: dict[str, ModAsset]) -> BalanceReport:
    category = asset.config.get("category", "crafting")
    energy = float(asset.config.get("energy", 0.5))
    machine = machines.get(category)
    notes = []
    metrics = {"energy_required_s": energy}
    if machine is None:
        notes.append(f"Aucune machine du mod accepte la catégorie '{category}'")
        craft_time = energy
    else:
        speed = float(machine.config.get("crafting_speed", 1.0))
        if speed <= 0:
            notes.append("La vitesse de craft de la machine doit être positive")
            speed = 1.0
        craft_time = energy / speed
        metrics["machine"] = machine.name
        metrics["crafting_speed"] = speed
        try:
            metrics["energy_usage_kw"] = parse_energy_usage(
                machine.config.get("energy_usage", "60kW")
            )
        except ValueError as exc:
            notes.append(str(exc))
    metrics["effective_craft_time_s"] = round(craft_time, 3)
    results = _entries(asset.config.get("results"))
    if craft_time > 0:
        metrics["output_per_minute"] = round(
            sum(amount for _, amount in results) * 60 / craft_time, 3
        )
    if energy <= 0:
        notes.append("L'énergie requise de la recette doit être positive")
    return BalanceReport(asset.name, "recipe", metrics, notes)


def _entity_report(asset: ModAsset) -> BalanceReport:
    metrics = {
        "crafting_speed": asset.config.get("crafting_speed", 1.0),
        "craft_categories": asset.config.get("craft_category", ["crafting"]),
    }
    notes = []
    try:
        metrics["energy_usage_kw"] = parse_energy_usage(
            asset.config.get("energy_usage", "60kW")
        )
    except ValueError as exc:
        notes.append(str(exc))
    if float(asset.config.get("crafting_speed", 1.0)) <= 0:
        notes.append("La vitesse de craft doit être positive")
    return BalanceReport(asset.name, "entity", metrics, notes)


def _technology_report(asset: ModAsset) -> BalanceReport:
    count = float(asset.config.get("unit_count", 100))
    unit_time = float(asset.config.get("unit_time", 30.0))
    metrics = {
        "unit_count": count,
        "unit_time_s": unit_time,
        "research_time_s": round(count * unit_time, 3),
        "unlocked_recipes": len(asset.config.get("effects", [])),
    }
    notes = []
    if count <= 0 or unit_time <= 0:
        notes.append("Le nombre d'unités et le temps doivent être positifs")
    return BalanceReport(asset.name, "technology", metrics, notes)


def _enemy_report(asset: ModAsset) -> BalanceReport:
    damage = float(asset.config.get("attack_damage", 7))
    cooldown_ticks = float(asset.config.get("attack_cooldown", 35))
    metrics = {
        "max_health": asset.config.get("max_health", 50),
        "attack_damage": damage,
        "attack_cooldown_ticks": cooldown_ticks,
    }
    notes = []
    if cooldown_ticks <= 0:
        notes.append("Le rechargement doit être positif")
    else:
        # Factorio runs at 60 ticks per second.
        metrics["dps"] = round(damage * 60 / cooldown_ticks, 3)
    metrics["loot_chance"] = sum(
        float(entry.get("probability", 1))
        for entry in asset.config.get("loot", [])
        if isinstance(entry, dict)
    )
    return BalanceReport(asset.name, "enemy", metrics, notes)


def balance_project(project: ModProject) -> list[BalanceReport]:
    machines = _machine_categories(project)
    reports = []
    for asset in project.assets:
        if asset.asset_type == "recipe":
            reports.append(_recipe_report(project, asset, machines))
        elif asset.asset_type == "entity":
            reports.append(_entity_report(asset))
        elif asset.asset_type == "technology":
            reports.append(_technology_report(asset))
        elif asset.asset_type == "enemy":
            reports.append(_enemy_report(asset))
    return reports


def format_balance_report(reports: list[BalanceReport]) -> str:
    if not reports:
        return "Aucun asset à analyser. Ajoute une recette, une machine, une technologie ou un monstre."
    lines = []
    for report in reports:
        lines.append(f"[bold]{report.asset}[/] [dim]({report.kind})[/]")
        for key, value in report.metrics.items():
            lines.append(f"  {key}: {value}")
        for note in report.notes:
            lines.append(f"  [yellow]⚠ {note}[/]")
        lines.append("")
    return "\n".join(lines).rstrip()
