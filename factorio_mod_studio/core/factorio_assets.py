"""Index Factorio base-game prototypes and icons from a local data folder.

The scanner reads Lua prototype declarations and PNG files; it never starts
Factorio or modifies the installation.  Both literal prototypes and the
common ``item("name", ...)``/``recipe("name", ...)`` helper style are supported.
"""

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class FactorioAsset:
    name: str
    asset_type: str
    icon_path: Path | None
    source_path: Path


_TYPE_NAMES = {
    "item": "item", "tool": "item", "ammo": "item",
    "recipe": "recipe", "technology": "technology",
    "entity": "entity", "unit": "enemy", "item-group": "item_group",
}
_TYPE_RE = re.compile(
    r"type\s*=\s*[\"'](?P<type>item|tool|ammo|recipe|technology|entity|unit|item-group)[\"']"
)
_NAME_RE = re.compile(r"name\s*=\s*[\"'](?P<name>[^\"']+)[\"']")
_ICON_RE = re.compile(
    r"(?:icon|filename)\s*=\s*[\"'](?P<icon>[^\"']+\.png)[\"']",
    re.IGNORECASE,
)
_HELPER_RE = re.compile(
    r"\b(?P<kind>item|recipe|technology|entity|unit)\s*\(\s*[\"'](?P<name>[^\"']+)[\"']"
)


def _lua_structure(text: str) -> tuple[list[int], list[tuple[int, int, int]]]:
    """Return brace depths and blocks, ignoring strings and comments."""
    depths = [0] * (len(text) + 1)
    blocks: list[tuple[int, int, int]] = []
    stack: list[tuple[int, int]] = []
    state = "normal"
    quote = ""
    depth = 0
    i = 0
    while i < len(text):
        depths[i] = depth
        char = text[i]
        next_char = text[i + 1] if i + 1 < len(text) else ""
        if state == "line_comment":
            if char == "\n":
                state = "normal"
            i += 1
            depths[i] = depth
            continue
        if state == "block_comment":
            if char == "]" and next_char == "]":
                state = "normal"
                i += 2
            else:
                i += 1
            depths[min(i, len(text))] = depth
            continue
        if state == "long_string":
            if char == "]" and next_char == "]":
                state = "normal"
                i += 2
            else:
                i += 1
            depths[min(i, len(text))] = depth
            continue
        if state == "string":
            if char == "\\":
                i += 2
            elif char == quote:
                state = "normal"
                i += 1
            else:
                i += 1
            depths[min(i, len(text))] = depth
            continue
        if char == "-" and next_char == "-":
            if i + 3 < len(text) and text[i + 2] == "[" and text[i + 3] == "[":
                state = "block_comment"
                i += 4
            else:
                state = "line_comment"
                i += 2
            depths[min(i, len(text))] = depth
            continue
        if char in ("'", '"'):
            state = "string"
            quote = char
        elif char == "[" and next_char == "[":
            state = "long_string"
            i += 2
            depths[min(i, len(text))] = depth
            continue
        elif char == "{":
            stack.append((i, depth + 1))
            depth += 1
        elif char == "}" and stack:
            start, block_depth = stack.pop()
            depth -= 1
            blocks.append((start, i + 1, block_depth))
        i += 1
        depths[i] = depth
    return depths, blocks


class FactorioAssetIndex:
    def __init__(self, folder: Path):
        self.folder = Path(folder).expanduser()
        self.assets: list[FactorioAsset] = []
        self._icons: dict[str, list[Path]] = {}

    def _index_icons(self) -> None:
        self._icons = {}
        if not self.folder.is_dir():
            return
        for path in self.folder.rglob("*.png"):
            if any(part.startswith(".") for part in path.relative_to(self.folder).parts):
                continue
            self._icons.setdefault(path.stem, []).append(path)
        for paths in self._icons.values():
            paths.sort()

    def _lua_files(self) -> list[Path]:
        if not self.folder.is_dir():
            return []
        files = [
            path for path in self.folder.rglob("*.lua")
            if not any(part.startswith(".") for part in path.relative_to(self.folder).parts)
        ]
        return sorted(files)[:5000]

    def _resolve_icon(self, reference: str) -> Path | None:
        clean = reference.replace("__base__/", "").replace("__core__/", "")
        candidates = [
            self.folder / clean,
            self.folder / "data" / clean,
            self.folder / "data" / "base" / clean,
            self.folder / "base" / clean,
            self.folder / "data" / "core" / clean,
            self.folder / "core" / clean,
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        matches = self._icons.get(Path(clean).stem, [])
        return matches[0] if matches else None

    def _icon_in_text(self, text: str) -> Path | None:
        match = _ICON_RE.search(text)
        if match:
            icon = self._resolve_icon(match.group("icon"))
            if icon:
                return icon
        return None

    def _asset_from_match(self, asset_type: str, name: str, text: str,
                          source: Path) -> FactorioAsset:
        icon = self._icon_in_text(text)
        if icon is None:
            matches = self._icons.get(name, [])
            icon = matches[0] if matches else None
        return FactorioAsset(name, asset_type, icon, source)

    def _parse_lua(self, path: Path) -> list[FactorioAsset]:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return []
        if len(text) > 3_000_000:
            text = text[:3_000_000]
        found: dict[tuple[str, str], FactorioAsset] = {}
        depths, blocks = _lua_structure(text)
        blocks.sort()
        type_matches = list(_TYPE_RE.finditer(text))
        for match in type_matches:
            depth = depths[match.start()]
            candidates = [
                block for block in blocks
                if block[0] < match.start() < block[1] and block[2] == depth
            ]
            if not candidates:
                continue
            block = min(candidates, key=lambda item: item[1] - item[0])
            ancestors = [
                parent for parent in blocks
                if parent[0] < block[0] and parent[1] >= block[1]
                and parent[2] < depth
            ]
            nested_in_prototype = any(
                any(
                    parent[0] < other.start() < parent[1]
                    and depths[other.start()] == parent[2]
                    for other in type_matches
                )
                for parent in ancestors
            )
            if nested_in_prototype:
                # This is an ingredient/result nested in a prototype,
                # not a new prototype declaration.
                continue
            block_text = text[block[0]:block[1]]
            name_matches = [
                name_match for name_match in _NAME_RE.finditer(block_text)
                if depths[block[0] + name_match.start()] == depth
            ]
            name_match = name_matches[0] if name_matches else _NAME_RE.search(block_text)
            if not name_match:
                continue
            asset_type = _TYPE_NAMES[match.group("type")]
            name = name_match.group("name")
            asset = self._asset_from_match(asset_type, name, block_text, path)
            found[(asset_type, name)] = asset
        helper_matches = list(_HELPER_RE.finditer(text))
        for index, match in enumerate(helper_matches):
            asset_type = _TYPE_NAMES[match.group("kind")]
            name = match.group("name")
            next_start = helper_matches[index + 1].start() if index + 1 < len(helper_matches) else len(text)
            closing = text.find(")", match.end(), next_start)
            end = closing + 1 if closing != -1 else min(next_start, match.start() + 1800)
            window = text[match.start():end]
            asset = self._asset_from_match(asset_type, name, window, path)
            key = (asset_type, name)
            if key not in found or (found[key].icon_path is None and asset.icon_path):
                found[key] = asset
        return list(found.values())

    def scan(self) -> list[FactorioAsset]:
        if not self.folder.is_dir():
            raise ValueError(f"Dossier Factorio introuvable : {self.folder}")
        self._index_icons()
        found: dict[tuple[str, str], FactorioAsset] = {}
        for path in self._lua_files():
            for asset in self._parse_lua(path):
                key = (asset.asset_type, asset.name)
                if key not in found or (found[key].icon_path is None and asset.icon_path):
                    found[key] = asset
        self.assets = sorted(
            found.values(), key=lambda asset: (asset.asset_type, asset.name)
        )
        return self.assets


def discover_factorio_assets(folder: Path) -> list[FactorioAsset]:
    return FactorioAssetIndex(folder).scan()
