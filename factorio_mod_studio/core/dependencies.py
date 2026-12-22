"""Dependency graph model for items, recipes, machines and technologies."""

from dataclasses import dataclass, field
import re

from .project import ModAsset, ModProject


@dataclass(frozen=True)
class GraphNode:
    key: str
    name: str
    display_name: str
    asset_type: str
    asset_id: str = ""
    external: bool = False
    missing: bool = False


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    kind: str


@dataclass
class DependencyGraph:
    nodes: dict[str, GraphNode] = field(default_factory=dict)
    edges: list[GraphEdge] = field(default_factory=list)

    def outgoing(self, key: str) -> list[GraphEdge]:
        return [edge for edge in self.edges if edge.source == key]

    def node_label(self, key: str) -> str:
        node = self.nodes[key]
        return f"{node.display_name} ({node.asset_type})"


def _entry_name(entry) -> str:
    if isinstance(entry, dict):
        return str(entry.get("name") or entry.get("item") or "")
    if isinstance(entry, (tuple, list)) and entry:
        return str(entry[0])
    return str(entry)


def build_dependency_graph(project: ModProject) -> DependencyGraph:
    """Build a directed graph while retaining base-game/external nodes.

    Edges describe the actual mod relationships: ingredients and results,
    crafting machines, technology prerequisites/unlocks and enemy loot.
    """
    graph = DependencyGraph()
    prefix = f"{project.name}-"
    assets_by_full_name = {
        f"{project.name}-{asset.name}": asset for asset in project.assets
    }

    for asset in project.assets:
        full_name = f"{project.name}-{asset.name}"
        key = f"asset:{full_name}"
        graph.nodes[key] = GraphNode(
            key=key,
            name=full_name,
            display_name=asset.locale_name or asset.name,
            asset_type=asset.asset_type,
            asset_id=asset.id,
        )

    def asset_key(full_name: str) -> str:
        return f"asset:{full_name}"

    def ensure_reference(name: str, asset_type: str) -> str:
        if not name:
            return ""
        if name in assets_by_full_name:
            return asset_key(name)
        if name.startswith(prefix):
            key = f"missing:{name}"
            if key not in graph.nodes:
                graph.nodes[key] = GraphNode(
                    key=key, name=name, display_name=name,
                    asset_type=asset_type, missing=True,
                )
            return key
        key = f"base:{asset_type}:{name}"
        if key not in graph.nodes:
            graph.nodes[key] = GraphNode(
                key=key, name=name, display_name=name,
                asset_type=asset_type, external=True,
            )
        return key

    def add_edge(source: str, target: str, kind: str) -> None:
        if not source or not target:
            return
        edge = GraphEdge(source, target, kind)
        if edge not in graph.edges:
            graph.edges.append(edge)

    machines_by_category: dict[str, list[str]] = {}
    for asset in project.assets:
        if asset.asset_type != "entity":
            continue
        categories = asset.config.get("craft_category", ["crafting"])
        if isinstance(categories, str):
            categories = [categories]
        for category in categories:
            machines_by_category.setdefault(category, []).append(
                asset_key(f"{project.name}-{asset.name}")
            )

    for asset in project.assets:
        full_name = f"{project.name}-{asset.name}"
        key = asset_key(full_name)
        if asset.asset_type == "recipe":
            for entry in asset.config.get("ingredients", []):
                item_key = ensure_reference(_entry_name(entry), "item")
                add_edge(item_key, key, "ingredient")
            for entry in asset.config.get("results", []):
                item_key = ensure_reference(_entry_name(entry), "item")
                add_edge(key, item_key, "result")
            category = str(asset.config.get("category", "crafting"))
            machine_keys = machines_by_category.get(category, [])
            if machine_keys:
                for machine_key in machine_keys:
                    add_edge(key, machine_key, "machine")
            else:
                category_key = ensure_reference(category, "machine-category")
                add_edge(key, category_key, "machine")
        elif asset.asset_type == "technology":
            for prerequisite in asset.config.get("prerequisites", []):
                prerequisite_key = ensure_reference(str(prerequisite), "technology")
                add_edge(prerequisite_key, key, "prerequisite")
            for entry in asset.config.get("unit_ingredients", []):
                item_key = ensure_reference(_entry_name(entry), "item")
                add_edge(item_key, key, "science")
            for effect in asset.config.get("effects", []):
                match = re.search(r"recipe\s*=\s*[\"']([^\"']+)[\"']", str(effect))
                if match:
                    recipe_key = ensure_reference(match.group(1), "recipe")
                    add_edge(key, recipe_key, "unlock")
        elif asset.asset_type == "enemy":
            for entry in asset.config.get("loot", []):
                item_key = ensure_reference(_entry_name(entry), "item")
                add_edge(item_key, key, "loot")
    return graph


def graph_summary(graph: DependencyGraph) -> str:
    if not graph.edges:
        return "Aucune dépendance entre les assets."
    return "\n".join(
        f"{graph.nodes[edge.source].display_name} "
        f"-- {edge.kind} --> {graph.nodes[edge.target].display_name}"
        for edge in graph.edges
    )
