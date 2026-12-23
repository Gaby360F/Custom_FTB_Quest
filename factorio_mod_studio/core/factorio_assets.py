"""Index Factorio base-game prototypes and icons from a local data folder.

The scanner reads Lua prototype declarations and PNG files; it never starts
Factorio or modifies the installation.  Both literal prototypes and the
common ``item("name", ...)``/``recipe("name", ...)`` helper style are supported.
"""

from dataclasses import dataclass, field
from pathlib import Path
import json
import os
import re
import tempfile

from .lua_lite import parse_lua_table
from .prototype_config import config_from_lua


@dataclass(frozen=True)
class FactorioAsset:
    name: str
    asset_type: str
    icon_path: Path | None
    source_path: Path
    config: dict = field(default_factory=dict)
    prototype_type: str = ""


_TYPE_NAMES = {
    "item": "item", "tool": "item", "ammo": "item",
    "recipe": "recipe", "technology": "technology",
    "entity": "entity", "unit": "enemy", "item-group": "item_group",
    "recipe-category": "crafting_category",
}
_ENTITY_PROTOTYPES = {
    "assembling-machine", "furnace", "rocket-silo", "lab", "mining-drill",
    "boiler", "solar-panel", "accumulator", "beacon", "radar", "reactor",
    "heat-interface", "heat-pipe", "transformer", "electric-pole", "container",
    "logistic-container", "transport-belt", "underground-belt", "splitter",
    "loader", "character", "tree", "rock", "simple-entity",
}


def _prototype_asset_type(raw_type: str) -> str | None:
    raw_type = raw_type.lower()
    mapped = _TYPE_NAMES.get(raw_type)
    if mapped:
        return mapped
    return "entity" if raw_type in _ENTITY_PROTOTYPES else None


_TYPE_RE = re.compile(
    r"type\s*=\s*[\"'](?P<type>[a-z][a-z0-9-]*)[\"']",
    re.IGNORECASE,
)
_NAME_RE = re.compile(r"name\s*=\s*[\"'](?P<name>[^\"']+)[\"']")
_ICON_RE = re.compile(
    r"(?:icon|filename)\s*=\s*[\"'](?P<icon>[^\"']+\.png)[\"']",
    re.IGNORECASE,
)
_HELPER_RE = re.compile(
    r"\b(?P<kind>item|recipe|technology|entity|unit)\s*\(\s*[\"'](?P<name>[^\"']+)[\"']"
)

_EXTRA_TEMPLATE_KEYS = {
    "flags", "fuel_value", "fuel_category", "burnt_result", "place_result",
    "weight", "health", "damage_type", "ammo_category", "magazine_size",
    "reload_time", "attack_speed", "pellets", "caliber",
}
_VALUE_RE = r"(\{[^{}]*\}|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|-?\d+(?:\.\d+)?|true|false)"


def _lua_value(raw: str):
    raw = raw.strip()
    if raw.startswith("{"):
        return [
            _lua_value(part)
            for part in re.findall(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|-?\d+(?:\.\d+)?|true|false", raw)
        ]
    if raw[:1] in {"\"", "'"}:
        return raw[1:-1].replace("\\" + raw[0], raw[0]).replace("\\\\", "\\")
    if raw == "true":
        return True
    if raw == "false":
        return False
    try:
        return int(raw)
    except ValueError:
        try:
            return float(raw)
        except ValueError:
            return raw


def _prototype_value(text: str, key: str):
    match = re.search(rf"\b{re.escape(key)}\s*=\s*{_VALUE_RE}", text)
    return _lua_value(match.group(1)) if match else None


def _lua_literal(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "{ " + ", ".join(_lua_literal(entry) for entry in value) + " }"
    escaped = str(value).replace("\\", "\\\\").replace("\"", "\\\"")
    return f"\"{escaped}\""


def _prototype_config(text: str) -> dict:
    parsed = config_from_lua(text)
    if parsed is not None:
        return parsed
    config = {}
    for key in ("subgroup", "order", "stack_size"):
        value = _prototype_value(text, key)
        if value is not None:
            config[key] = value
    extra = {}
    for key in _EXTRA_TEMPLATE_KEYS:
        value = _prototype_value(text, key)
        if value is not None:
            extra[key] = _lua_literal(value)
    if extra:
        config["extra_fields"] = extra
    return config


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


def default_cache_path() -> Path:
    cache_home = os.environ.get("XDG_CACHE_HOME")
    base = Path(cache_home).expanduser() if cache_home else Path.home() / ".cache"
    return base / "factorio-mod-studio" / "factorio-assets.json"


class FactorioAssetIndex:
    CACHE_VERSION = 3
    _memory_cache: dict[tuple[str, str], list[FactorioAsset]] = {}

    def __init__(self, folder: Path, cache_path: str | Path | None = None,
                 use_cache: bool = True):
        self.folder = Path(folder).expanduser()
        self.cache_path = (
            Path(cache_path).expanduser() if cache_path is not None else default_cache_path()
        )
        self.use_cache = use_cache
        self.assets: list[FactorioAsset] = []
        self._icons: dict[str, list[Path]] = {}

    @classmethod
    def clear_memory_cache(cls) -> None:
        cls._memory_cache.clear()

    def _signature(self) -> dict[str, list[int]]:
        signature = {}
        files = self._lua_files() + list(self.folder.rglob("*.png"))
        for path in files:
            if any(part.startswith(".") for part in path.relative_to(self.folder).parts):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            signature[path.relative_to(self.folder).as_posix()] = [stat.st_mtime_ns, stat.st_size]
        return signature

    def _cache_key(self, signature: dict) -> tuple[str, str]:
        return str(self.folder.resolve()), json.dumps(signature, sort_keys=True)

    def _read_cache(self, signature: dict) -> list[FactorioAsset] | None:
        if not self.use_cache:
            return None
        key = self._cache_key(signature)
        if key in self._memory_cache:
            return list(self._memory_cache[key])
        if not self.cache_path.is_file():
            return None
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict):
            return None
        if (
            data.get("version") != self.CACHE_VERSION
            or data.get("folder") != str(self.folder.resolve())
            or data.get("signature") != signature
        ):
            return None
        entries = data.get("assets", [])
        if not isinstance(entries, list):
            return None
        assets = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            try:
                config = entry.get("config", {})
                if not isinstance(config, dict):
                    continue
                assets.append(FactorioAsset(
                    str(entry["name"]),
                    str(entry["asset_type"]),
                    Path(entry["icon_path"]) if entry.get("icon_path") else None,
                    Path(entry["source_path"]),
                    config,
                    str(entry.get("prototype_type", "")),
                ))
            except (KeyError, TypeError, ValueError):
                continue
        self._memory_cache[key] = list(assets)
        return assets

    def _write_cache(self, signature: dict) -> None:
        if not self.use_cache:
            return
        payload = {
            "version": self.CACHE_VERSION,
            "folder": str(self.folder.resolve()),
            "signature": signature,
            "assets": [
                {
                    "name": asset.name,
                    "asset_type": asset.asset_type,
                    "icon_path": str(asset.icon_path) if asset.icon_path else None,
                    "source_path": str(asset.source_path),
                    "config": asset.config,
                    "prototype_type": asset.prototype_type,
                }
                for asset in self.assets
            ],
        }
        temporary = None
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.cache_path.parent,
                prefix="factorio-assets-", suffix=".tmp", delete=False,
            ) as output:
                json.dump(payload, output, ensure_ascii=False)
                temporary = Path(output.name)
            os.replace(temporary, self.cache_path)
        except (OSError, TypeError, ValueError):
            if temporary is not None:
                try:
                    temporary.unlink()
                except OSError:
                    pass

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
        data = parse_lua_table(text)
        if isinstance(data, dict):
            reference = data.get("icon")
            if isinstance(reference, dict):
                reference = reference.get("filename")
            if isinstance(reference, str) and reference.lower().endswith(".png"):
                icon = self._resolve_icon(reference)
                if icon:
                    return icon
            return None
        match = _ICON_RE.search(text)
        if match:
            icon = self._resolve_icon(match.group("icon"))
            if icon:
                return icon
        return None

    def _asset_from_match(self, asset_type: str, name: str, text: str,
                          source: Path, prototype_type: str = "") -> FactorioAsset:
        icon = self._icon_in_text(text)
        if icon is None:
            matches = self._icons.get(name, [])
            icon = matches[0] if matches else None
        return FactorioAsset(
            name, asset_type, icon, source, _prototype_config(text), prototype_type
        )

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
            raw_type = match.group("type").lower()
            asset_type = _prototype_asset_type(raw_type)
            if asset_type is None:
                continue
            name = name_match.group("name")
            asset = self._asset_from_match(
                asset_type, name, block_text, path, prototype_type=raw_type
            )
            found[(asset_type, name)] = asset
        helper_matches = list(_HELPER_RE.finditer(text))
        for index, match in enumerate(helper_matches):
            asset_type = _TYPE_NAMES[match.group("kind")]
            name = match.group("name")
            next_start = helper_matches[index + 1].start() if index + 1 < len(helper_matches) else len(text)
            closing = text.find(")", match.end(), next_start)
            end = closing + 1 if closing != -1 else min(next_start, match.start() + 1800)
            window = text[match.start():end]
            asset = self._asset_from_match(
                asset_type, name, window, path, prototype_type=match.group("kind")
            )
            key = (asset_type, name)
            if key not in found or (found[key].icon_path is None and asset.icon_path):
                found[key] = asset
        return list(found.values())

    def scan(self) -> list[FactorioAsset]:
        if not self.folder.is_dir():
            raise ValueError(f"Dossier Factorio introuvable : {self.folder}")
        signature = self._signature()
        cached = self._read_cache(signature)
        if cached is not None:
            self.assets = cached
            self._index_icons()
            return self.assets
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
        key = self._cache_key(signature)
        self._memory_cache[key] = list(self.assets)
        if len(self._memory_cache) > 32:
            self._memory_cache.pop(next(iter(self._memory_cache)))
        self._write_cache(signature)
        return self.assets


def discover_factorio_assets(folder: Path) -> list[FactorioAsset]:
    return FactorioAssetIndex(folder).scan()
