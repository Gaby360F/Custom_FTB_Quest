"""Visual, mouse-friendly dependency graph for a mod project."""

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static, Tree
from textual import on

from ..core.dependencies import DependencyGraph, GraphNode, build_dependency_graph, graph_summary
from ..core.project import ModProject


ICONS = {
    "item": "📦", "tool": "🔧", "ammo": "💥", "recipe": "⚗️",
    "technology": "🔬", "entity": "🏭", "enemy": "👹",
    "item_group": "🗂️", "machine-category": "⚙️",
}


def _category(node: GraphNode) -> str:
    if node.asset_type in ("item", "tool", "ammo"):
        return "Items"
    if node.asset_type == "recipe":
        return "Recipes"
    if node.asset_type in ("entity", "machine-category"):
        return "Machines"
    if node.asset_type == "technology":
        return "Technologies"
    if node.asset_type == "enemy":
        return "Enemies"
    if node.asset_type == "item_group":
        return "Groups"
    return "Other"


class DependencyGraphScreen(ModalScreen):
    CSS = """
    DependencyGraphScreen { align: center middle; }
    #graph-dialog {
        width: 90;
        height: 90%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #graph-body { height: 1fr; }
    #dependency-tree { width: 1fr; }
    #graph-side { width: 34; }
    #graph-selection { height: auto; max-height: 10; }
    #graph-edges { height: 1fr; margin-top: 1; }
    .button-row { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, project: ModProject, **kwargs):
        super().__init__(**kwargs)
        self.project = project
        self.graph = build_dependency_graph(project)
        self.selected_key = ""

    def _populate_tree(self, tree: Tree) -> None:
        tree.root.expand()
        categories = {}
        if not self.graph.nodes:
            tree.root.add_leaf("Aucun asset")
            return
        for node in self.graph.nodes.values():
            category_name = _category(node)
            if category_name not in categories:
                category = tree.root.add(category_name, expand=True)
                category.expand()
                categories[category_name] = category
            label = f"{ICONS.get(node.asset_type, '•')} {node.display_name}"
            if node.external:
                label += " [base]"
            if node.missing:
                label += " [missing]"
            outgoing = self.graph.outgoing(node.key)
            tree_node = categories[category_name].add(
                label, data=node.key, expand=bool(outgoing)
            )
            for edge in outgoing:
                target = self.graph.nodes[edge.target]
                tree_node.add_leaf(
                    f"[{edge.kind}] → {target.display_name}", data=target.key
                )
        tree.root.expand()

    def _selection_text(self, node: GraphNode) -> Text:
        text = Text()
        text.append(f"{node.display_name}\n", style="bold")
        text.append(f"Type : {node.asset_type}\n")
        if node.external:
            text.append("Prototype du jeu de base\n", style="dim")
        if node.missing:
            text.append("Référence manquante dans le mod\n", style="red")
        outgoing = self.graph.outgoing(node.key)
        if outgoing:
            text.append("Relations :\n", style="bold")
            for edge in outgoing:
                target = self.graph.nodes[edge.target]
                text.append(f"  {edge.kind} → {target.display_name}\n")
        return text

    def compose(self) -> ComposeResult:
        tree = Tree(self.project.name, id="dependency-tree")
        self._populate_tree(tree)
        with Vertical(id="graph-dialog"):
            yield Label("[bold]Graphe des dépendances[/]")
            yield Label(
                "Clique sur un nœud pour voir ses relations. "
                "Les flèches indiquent ingredient, result, machine, unlock..."
            )
            with Horizontal(id="graph-body"):
                yield tree
                with Vertical(id="graph-side"):
                    yield Static("Sélectionne un nœud", id="graph-selection")
                    yield Static(graph_summary(self.graph), id="graph-edges")
            with Horizontal(classes="button-row"):
                yield Button("Open asset", id="graph-open")
                yield Button("Close", id="graph-close")

    @on(Tree.NodeSelected, "#dependency-tree")
    def node_selected(self, event: Tree.NodeSelected) -> None:
        key = event.node.data
        node = self.graph.nodes.get(key)
        if node is None:
            return
        self.selected_key = key
        self.query_one("#graph-selection", Static).update(self._selection_text(node))

    @on(Button.Pressed, "#graph-open")
    def open_asset(self) -> None:
        node = self.graph.nodes.get(self.selected_key)
        if node is None or not node.asset_id:
            self.app.notify("Sélectionne un asset du mod pour l'ouvrir", severity="warning")
            return
        asset = next((a for a in self.project.assets if a.id == node.asset_id), None)
        if asset is None:
            return
        from .screens import AssetDetailScreen
        self.app.push_screen(AssetDetailScreen(self.project, asset))

    @on(Button.Pressed, "#graph-close")
    def close(self) -> None:
        self.dismiss(False)

    def action_dismiss(self) -> None:
        self.dismiss(False)
