"""Comprehensive test suite for Factorio Mod Studio.

Covers every feature:
  - core:       project creation, structure, metadata, sanitization, reload
  - generator:  Lua + locale generation for EVERY asset type, idempotency
  - assets:     image/sound detection, Factorio path conversion
  - errors:     unknown asset types, empty names (core + UI validation)
  - demo:       the demo script generates a complete mod
  - ui:         real mouse clicks through Textual's Pilot (open project,
                inspect/delete asset, add asset form, detected files,
                new project, form validation errors)
  - pyside:     Qt windows, mouse navigation, dynamic asset forms, native
                images, preferences, import, deployment and backups
  - i18n:       JSON language loading, fallback and persisted preferences

Prints a report and explains every failure. Exit code 0 = all green,
1 = at least one failure.

Run from the repository root:
    python -m factorio_mod_studio.test_all           # report
    python -m factorio_mod_studio.test_all --verbose # with tracebacks
    python -m factorio_mod_studio.test_all --live    # opens a separate terminal
                                                     # window with the visible app
                                                     # and colored results panel

Textual UI tests and PySide6 tests are skipped independently with an
explanation when their respective dependency is not installed.
"""

import asyncio
import contextlib
import inspect
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unittest
from pathlib import Path

from .core.project import ModProject, create_project, list_projects, sanitize_name
from .core.generator import create_asset
from .core.assets import AssetDetector, get_factorio_path_for_asset

from .core.deploy import default_mods_folder, deploy_project
from .core.fieldspec import FIELD_SPECS, build_config
from .core.placeholders import ICON_PLACEHOLDER_SIZE, placeholder_png_bytes
from .core.templates import (
    ASSET_CATEGORIES,
    DEFAULT_TEMPLATES,
    TEMPLATE_CATEGORIES,
)
from .core.validator import (
    validate_asset,
    validate_mod,
    validate_project,
    validate_references,
)
from .core.lua import lint_lua_files, syntax_errors
from .core.locale import locale_path, save_locale, validate_locale_text
from .core.editing import save_project_files, save_settings
from .core.presets import apply_preset
from .core.balance import balance_project, parse_energy_usage
from .core.documentation import generate_documentation, write_documentation
from .core.packaging import bump_version, export_mod
from .core.dependencies import build_dependency_graph, graph_summary
from .core.importer import import_project
from .core.backup import create_backup, restore_project
from .core.preferences import StudioPreferences
from .core.factorio_assets import FactorioAssetIndex

try:
    from textual.containers import VerticalScroll
    from textual.widgets import Input, OptionList, Select, Static, TabbedContent, TextArea, Tree

    from .legacy.app import FactorioModStudioApp
    from .legacy.screens import (
        AddAssetScreen,
        AssetDetailScreen,
        DashboardScreen,
        DeployScreen,
        NewProjectScreen,
        ProjectScreen,
        lua_highlighting_available,
    )
    from .legacy.widgets import AssetRow, DetectedAssetRow, ProjectCard

    UI_AVAILABLE = True
    LUA_HIGHLIGHT_AVAILABLE = lua_highlighting_available()
except ImportError:
    UI_AVAILABLE = False
    LUA_HIGHLIGHT_AVAILABLE = False

from .legacy.live_report import (
    LiveResultsPanel,
    report_fail,
    report_pass,
    report_run,
    report_skip,
    reset_results,
)


# ---------------------------------------------------------------------------
# Test registry
# ---------------------------------------------------------------------------

TESTS = []


def test(name, ui=False, lua=False, qt=False):
    def decorator(func):
        TESTS.append((name, func, ui, lua, qt))
        return func

    return decorator


@contextlib.contextmanager
def workspace():
    tmp = Path(tempfile.mkdtemp(prefix="fms-test-"))
    try:
        yield tmp
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


LIVE = False


@contextlib.asynccontextmanager
async def run_app(app, size=(100, 40)):
    """Run a UI test app.

    In interactive --live mode the app runs visibly with the colored results
    panel docked on the right; without a TTY it runs headless.
    """
    interactive_terminal = sys.stdin.isatty() and sys.stdout.isatty()
    if LIVE and interactive_terminal:
        app.live_panel = True
        async with app.run_test(size=None, headless=False) as pilot:
            yield pilot
    else:
        async with app.run_test(size=size or (100, 40), headless=True) as pilot:
            yield pilot


def _color(text: str, code: str) -> str:
    if sys.stdout.isatty():
        return f"\033[{code}m{text}\033[0m"
    return text


def data_lua(proj) -> str:
    return proj.data_lua_path.read_text()


# ---------------------------------------------------------------------------
# Core tests
# ---------------------------------------------------------------------------

@test("core: project folder structure is created")
def test_project_structure():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod", title="Test Mod", author="Tester")
        for rel in [
            "info.json",
            "data.lua",
            "data-final-fixes.lua",
            "settings.lua",
            "locale/en/test-mod.cfg",
        ]:
            assert (proj.path / rel).is_file(), f"missing file: {rel}"
        for rel in ["graphics/icons", "graphics/entities", "sounds", "locale/en"]:
            assert (proj.path / rel).is_dir(), f"missing folder: {rel}"


@test("core: info.json contains valid metadata")
def test_info_json():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod", title="Test Mod", author="Tester")
        info = json.loads(proj.info_json_path.read_text())
        assert info["name"] == "test-mod"
        assert info["title"] == "Test Mod"
        assert info["author"] == "Tester"
        assert info["version"] == "0.0.1"
        assert info["factorio_version"] == "2.0"
        assert isinstance(info["dependencies"], list)


@test("core: mod names are sanitized")
def test_sanitize_names():
    assert sanitize_name("Mon Super Mod!") == "mon_super_mod"
    assert sanitize_name("  Already_OK-2  ") == "already_ok-2"
    assert sanitize_name("!!!") == ""


@test("core: project reload preserves its assets")
def test_reload_preserves_assets():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
        create_asset(
            proj, "recipe", "gear-recipe", locale_name="Gear Recipe",
            config={"ingredients": [("iron-plate", 2)],
                    "results": [("test-mod-iron-gear", 1)]},
        )
        loaded = ModProject.load(proj.path)
        assert loaded is not None, "project could not be reloaded"
        assert len(loaded.assets) == 2, f"expected 2 assets, got {len(loaded.assets)}"
        assert {a.name for a in loaded.assets} == {"iron-gear", "gear-recipe"}


@test("core: list_projects finds all projects")
def test_list_projects():
    with workspace() as tmp:
        create_project(tmp, "mod-one")
        create_project(tmp, "mod-two")
        names = {p.name for p in list_projects(tmp)}
        assert names == {"mod-one", "mod-two"}, f"found: {names}"


@test("core: settings.lua contains a data:extend block")
def test_settings_lua():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        settings = (proj.path / "settings.lua").read_text()
        assert "data:extend" in settings
        assert "bool-setting" in settings


# ---------------------------------------------------------------------------
# Generator tests — one per asset type
# ---------------------------------------------------------------------------

def make_project(tmp, asset_type, name, locale, config=None, icon=""):
    proj = create_project(tmp, "test-mod")
    create_asset(proj, asset_type, name, locale_name=locale,
                 config=config or {}, icon_path=icon)
    return proj


@test("generator: item asset generates valid lua")
def test_item_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "item", "iron-gear", "Iron Gear",
                            config={"description": "A gear", "stack_size": 50})
        lua = data_lua(proj)
        assert 'type = "item"' in lua
        assert 'name = "test-mod-iron-gear"' in lua
        assert 'localised_name = { "item-name.test-mod-iron-gear" }' in lua
        assert "stack_size = 50" in lua


@test("generator: tool asset includes durability")
def test_tool_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "tool", "iron-wrench", "Iron Wrench", config={
            "item_type": "tool", "subgroup": "tool", "stack_size": 1,
            "extra_fields": {"durability": "10"},
        })
        lua = data_lua(proj)
        assert 'type = "tool"' in lua
        assert "durability = 10" in lua


@test("generator: recipe asset includes ingredients and results")
def test_recipe_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "recipe", "gear-recipe", "Gear Recipe", config={
            "ingredients": [("iron-plate", 2)],
            "results": [("test-mod-iron-gear", 1)],
            "energy": 0.5,
        })
        lua = data_lua(proj)
        assert 'type = "recipe"' in lua
        assert 'ingredients = { {type="item", name="iron-plate", amount=2} }' in lua
        assert 'results = { {type="item", name="test-mod-iron-gear", amount=1} }' in lua
        assert "energy_required = 0.5" in lua


@test("generator: technology asset includes unit and prerequisites")
def test_technology_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "technology", "gear-tech", "Gear Tech", config={
            "unit_count": 50, "prerequisites": ["engineering"],
        })
        lua = data_lua(proj)
        assert 'type = "technology"' in lua
        assert "count = 50" in lua
        assert 'prerequisites = { "engineering" }' in lua


@test("generator: entity asset generates an assembling-machine")
def test_entity_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "entity", "gear-press", "Gear Press", config={
            "crafting_speed": 2.0, "energy_usage": "120kW",
        })
        lua = data_lua(proj)
        assert 'type = "assembling-machine"' in lua
        assert "crafting_speed = 2.0" in lua
        assert 'energy_usage = "120kW"' in lua


@test("generator: item group asset uses the __mod__ icon path")
def test_item_group_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "item_group", "mes-items", "Mes Items",
                            config={"icon_path": "graphics/icons/group.png"})
        lua = data_lua(proj)
        assert 'type = "item-group"' in lua
        assert 'icon = "__test-mod/graphics/icons/group.png"' in lua


@test("generator: locale file contains every asset")
def test_locale_generation():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear",
                     config={"description": "A gear"})
        create_asset(proj, "technology", "gear-tech", locale_name="Gear Tech")
        locale = (proj.path / "locale" / "en" / "test-mod.cfg").read_text()
        assert "[item-name]" in locale
        assert "[technology-name]" in locale
        assert "test-mod-iron-gear=Iron Gear" in locale
        assert "test-mod-gear-tech=Gear Tech" in locale


@test("generator: data.lua braces and parentheses are balanced")
def test_lua_balance():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
        create_asset(proj, "entity", "gear-press", locale_name="Gear Press")
        create_asset(proj, "technology", "gear-tech", locale_name="Gear Tech",
                     config={"effects": [
                         '{ type = "unlock-recipe", recipe = "test-mod-x" }'
                     ]})
        lua = data_lua(proj)
        assert lua.count("{") == lua.count("}"), "unbalanced braces in data.lua"
        assert lua.count("(") == lua.count(")"), "unbalanced parentheses in data.lua"
        assert lua.count("data:extend({") == 3, "expected 3 data:extend blocks"


@test("generator: regeneration is idempotent")
def test_regeneration_idempotent():
    with workspace() as tmp:
        proj = make_project(tmp, "item", "iron-gear", "Iron Gear")
        first = data_lua(proj)
        proj.regenerate_code()
        assert data_lua(proj) == first, "regenerating changed the output"


# ---------------------------------------------------------------------------
# Asset detector tests
# ---------------------------------------------------------------------------

@test("assets: images are detected with a suggested use")
def test_detect_images():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        icons = proj.path / "graphics" / "icons"
        icons.mkdir(parents=True, exist_ok=True)
        (icons / "gear.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 32)
        found = AssetDetector(proj.path).scan_images()
        assert len(found) == 1, f"expected 1 image, got {len(found)}"
        assert found[0]["path"] == "graphics/icons/gear.png"
        assert "icon" in found[0]["suggested_use"].lower()


@test("assets: sounds are detected")
def test_detect_sounds():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        (proj.path / "sounds" / "machine.ogg").write_bytes(b"OggS" + b"\0" * 32)
        found = AssetDetector(proj.path).scan_sounds()
        assert len(found) == 1, f"expected 1 sound, got {len(found)}"
        assert found[0]["type"] == "sound"


@test("assets: factorio paths are converted")
def test_factorio_path_conversion():
    assert get_factorio_path_for_asset("mon-mod", "graphics/icons/a.png") == \
        "__mon-mod/graphics/icons/a.png"


# ---------------------------------------------------------------------------
# Placeholder texture tests
# ---------------------------------------------------------------------------

@test("placeholders: placeholder PNG is a valid checkerboard image")
def test_placeholder_png_valid():
    data = placeholder_png_bytes(ICON_PLACEHOLDER_SIZE)
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    assert (width, height) == (ICON_PLACEHOLDER_SIZE, ICON_PLACEHOLDER_SIZE)


@test("generator: item without icon gets a placeholder icon")
def test_item_placeholder_icon():
    with workspace() as tmp:
        proj = make_project(tmp, "item", "iron-gear", "Iron Gear")
        lua = data_lua(proj)
        assert 'icon = "__test-mod/graphics/icons/placeholder.png"' in lua
        assert (proj.path / "graphics/icons/placeholder.png").is_file()


@test("generator: entity without picture gets per-asset placeholders and animation")
def test_entity_placeholder_picture():
    with workspace() as tmp:
        proj = make_project(tmp, "entity", "gear-press", "Gear Press")
        lua = data_lua(proj)
        assert 'filename = "__test-mod/graphics/entities/gear-press-placeholder.png"' in lua
        assert 'icon = "__test-mod/graphics/icons/gear-press-placeholder.png"' in lua
        assert "width = 64" in lua and "height = 64" in lua
        assert (proj.path / "graphics/entities/gear-press-placeholder.png").is_file()
        assert (proj.path / "graphics/icons/gear-press-placeholder.png").is_file()
        assert (proj.path / "graphics/entities/gear-press-animation.png").is_file()
        assert "animation = {" in lua
        assert "frame_count = 2" in lua


@test("generator: construction size resizes collision box and placeholders")
def test_entity_size():
    with workspace() as tmp:
        proj = make_project(tmp, "entity", "big-press", "Big Press",
                            config={"width_tiles": 3.0, "height_tiles": 2.0})
        lua = data_lua(proj)
        assert "collision_box = { { -1.5, -1.0 }, { 1.5, 1.0 } }" in lua
        assert "width = 96" in lua and "height = 64" in lua
        assert "icon_size = 96" in lua
        assert (proj.path / "graphics/entities/big-press-placeholder.png").is_file()
        assert (proj.path / "graphics/icons/big-press-placeholder.png").is_file()


@test("generator: monster asset generates a unit prototype")
def test_enemy_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "enemy", "crazy-biter", "Crazy Biter")
        lua = data_lua(proj)
        assert 'type = "unit"' in lua
        assert "attack_parameters" in lua
        assert "run_animation" in lua
        assert 'subgroup = "enemies"' in lua
        assert (proj.path / "graphics/entities/crazy-biter-animation.png").is_file()
        assert (proj.path / "graphics/icons/placeholder.png").is_file()


@test("generator: custom entity picture keeps its path and real dimensions")
def test_entity_custom_picture():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        pic = proj.path / "graphics/entities/custom.png"
        pic.parent.mkdir(parents=True, exist_ok=True)
        pic.write_bytes(placeholder_png_bytes(100))
        create_asset(proj, "entity", "gear-press", locale_name="Gear Press",
                     config={"picture_path": "graphics/entities/custom.png"})
        lua = data_lua(proj)
        assert 'filename = "__test-mod/graphics/entities/custom.png"' in lua
        assert "width = 100" in lua and "height = 100" in lua
        assert not (proj.path / "graphics/entities/placeholder.png").exists(), \
            "entity placeholder should not be generated when a picture is provided"


# ---------------------------------------------------------------------------
# Error handling tests (core)
# ---------------------------------------------------------------------------

@test("errors: unknown asset type does not crash the generator")
def test_unknown_asset_type():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "unknown-thing", "mystery")
        lua = data_lua(proj)
        assert "-- Unknown asset type: unknown-thing" in lua, \
            "expected an error comment in data.lua"


@test("errors: empty mod names sanitize to an empty string")
def test_empty_name_sanitizes():
    # The UI rejects empty names (see ui tests); core must return "" so the
    # caller can detect the invalid input.
    assert sanitize_name("!!!") == ""
    assert sanitize_name("   ") == ""


# ---------------------------------------------------------------------------
# Field specification tests (per-type configuration pages)
# ---------------------------------------------------------------------------

@test("fieldspec: every asset type offered in the UI has a configuration spec")
def test_every_type_has_spec():
    # FIELD_SPECS may cover extra types (e.g. ammo, supported by the
    # generator but not offered in the UI); every offered type needs a spec.
    missing = set(DEFAULT_TEMPLATES) - set(FIELD_SPECS)
    assert not missing, f"missing configuration specs for: {sorted(missing)}"


@test("fieldspec: technology config parses prerequisites, fioles and effects")
def test_technology_config_parsing():
    config = build_config("technology", {
        "prerequisites": "engineering, logistics",
        "unit_ingredients": "science-pack-0:1, science-pack-1:2",
        "unit_count": "250",
        "unit_time": "45.5",
        "effects": "unlock-recipe:test-mod-gear-recipe",
        "icon_size": "64",
        "order": "b",
    })
    assert config["prerequisites"] == ["engineering", "logistics"]
    assert config["unit_ingredients"] == [
        {"type": "item", "name": "science-pack-0", "amount": 1},
        {"type": "item", "name": "science-pack-1", "amount": 2},
    ]
    assert config["unit_count"] == 250
    assert config["unit_time"] == 45.5
    assert config["effects"] == [
        '{ type = "unlock-recipe", recipe = "test-mod-gear-recipe" }'
    ]
    assert config["icon_size"] == 64
    assert config["order"] == "b"


@test("fieldspec: recipe config parses ingredients, results and enabled")
def test_recipe_config_parsing():
    config = build_config("recipe", {
        "category": "crafting",
        "energy": "1.5",
        "enabled": True,
        "ingredients": "iron-plate:2, copper-plate:1",
        "results": "test-mod-gear:1",
    })
    assert config["ingredients"] == [("iron-plate", 2), ("copper-plate", 1)]
    assert config["results"] == [("test-mod-gear", 1)]
    assert config["energy"] == 1.5
    assert config["enabled"] is True


@test("fieldspec: tool durability goes into extra_fields")
def test_tool_config_parsing():
    config = build_config("tool", {
        "subgroup": "tool", "order": "a", "stack_size": "1", "durability": "25",
    })
    assert config["extra_fields"]["durability"] == "25"
    assert config["stack_size"] == 1


@test("fieldspec: empty values are skipped so template defaults apply")
def test_empty_values_skipped():
    config = build_config("technology", {
        "prerequisites": "", "unit_ingredients": "", "effects": "",
        "unit_count": "100", "unit_time": "30.0", "icon_size": "128",
        "order": "a",
    })
    assert "prerequisites" not in config
    assert "unit_ingredients" not in config
    assert "effects" not in config
    assert config["unit_count"] == 100


@test("fieldspec: entity craft categories parse as a list")
def test_entity_categories_parsing():
    config = build_config("entity", {
        "craft_category": "crafting, advanced-crafting",
    })
    assert config["craft_category"] == ["crafting", "advanced-crafting"]


@test("generator: entity with several craft categories")
def test_entity_categories_lua():
    with workspace() as tmp:
        proj = make_project(tmp, "entity", "gear-press", "Gear Press",
                            config={"craft_category": ["crafting", "advanced-crafting"]})
        lua = data_lua(proj)
        assert 'crafting_categories = { "crafting", "advanced-crafting" }' in lua


@test("fieldspec: monster config parses stats")
def test_enemy_config_parsing():
    config = build_config("enemy", {
        "max_health": "80", "movement_speed": "0.2", "vision_distance": "40",
        "attack_damage": "12", "attack_range": "1.5", "attack_cooldown": "60",
        "order": "b",
    })
    assert config["max_health"] == 80
    assert config["movement_speed"] == 0.2
    assert config["vision_distance"] == 40
    assert config["attack_damage"] == 12
    assert config["attack_range"] == 1.5
    assert config["attack_cooldown"] == 60


@test("templates: every asset type has its own UI category")
def test_categories():
    for key in DEFAULT_TEMPLATES:
        assert key in TEMPLATE_CATEGORIES, f"missing category for {key}"
        assert TEMPLATE_CATEGORIES[key] in ASSET_CATEGORIES
    categories = [TEMPLATE_CATEGORIES[key] for key in DEFAULT_TEMPLATES]
    assert len(set(categories)) == len(categories), \
        "each asset type must have its own category"
    assert TEMPLATE_CATEGORIES["recipe"] != TEMPLATE_CATEGORIES["technology"]


@test("fieldspec: custom lua code is preserved for machines and monsters")
def test_custom_lua_parsing():
    code = 'data.raw["item"]["iron-plate"].stack_size = 200'
    assert build_config("entity", {"custom_lua": code})["custom_lua"] == code
    assert build_config("enemy", {"custom_lua": code})["custom_lua"] == code
    assert "custom_lua" not in build_config("entity", {"custom_lua": "   "})


@test("generator: custom lua is appended for machines and monsters")
def test_custom_lua_generation():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "entity", "gear-press", locale_name="Gear Press",
                     config={"custom_lua": "-- spawn behaviour\ndata.raw[\"item\"][\"iron-plate\"].stack_size = 200"})
        create_asset(proj, "enemy", "crazy-biter", locale_name="Crazy Biter",
                     config={"custom_lua": "-- mon nid\n-- script de spawn"})
        lua = data_lua(proj)
        assert "-- spawn behaviour" in lua
        assert 'data.raw["item"]["iron-plate"].stack_size = 200' in lua
        assert "-- mon nid" in lua
        assert "-- script de spawn" in lua


@test("fieldspec: invalid integer raises an explanatory error")
def test_invalid_integer():
    try:
        build_config("technology", {"unit_count": "abc"})
    except ValueError as exc:
        assert "unit_count" in str(exc) or "unités" in str(exc), str(exc)
    else:
        raise AssertionError("ValueError expected for unit_count='abc'")


@test("fieldspec: invalid amounts raise an explanatory error")
def test_invalid_amounts():
    for bad in ["iron-plate", "iron-plate:two", ":2"]:
        try:
            build_config("recipe", {"ingredients": bad})
        except ValueError:
            pass
        else:
            raise AssertionError(f"ValueError expected for ingredients={bad!r}")


@test("fieldspec: invalid effect raises an explanatory error")
def test_invalid_effect():
    try:
        build_config("technology", {"effects": "bad-effect:foo"})
    except ValueError as exc:
        assert "unlock-recipe" in str(exc)
    else:
        raise AssertionError("ValueError expected for invalid effect")


# ---------------------------------------------------------------------------
# Deploy tests
# ---------------------------------------------------------------------------

@test("deploy: default mods folder is the Factorio mods directory")
def test_default_mods_folder():
    folder = default_mods_folder()
    assert folder.name == "mods"
    if sys.platform != "win32":
        assert folder == Path.home() / ".factorio" / "mods"


@test("deploy: project is copied and updated in the mods folder")
def test_deploy_project():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod", title="Test Mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
        mods = tmp / "factorio-mods"
        destination = deploy_project(proj, mods)
        assert destination == mods / "test-mod"
        assert (destination / "info.json").is_file()
        assert (destination / "data.lua").is_file()
        assert not (destination / ".fms_project.json").exists(), \
            "studio metadata should not be deployed"
        # update: add an asset and redeploy into the same folder
        create_asset(proj, "recipe", "gear-recipe", locale_name="Gear Recipe")
        deploy_project(proj, mods)
        updated = (destination / "data.lua").read_text()
        assert "test-mod-gear-recipe" in updated


# ---------------------------------------------------------------------------
# Live window launch tests
# ---------------------------------------------------------------------------

@test("live: terminal command construction")
def test_terminal_command():
    from . import test_all as ta

    assert ta.terminal_command("konsole", ["cmd"]) == ["konsole", "-e", "cmd"]
    assert ta.terminal_command("xterm", ["cmd"]) == ["xterm", "-e", "cmd"]
    assert ta.terminal_command("gnome-terminal", ["cmd"]) == [
        "gnome-terminal", "--", "cmd"
    ]


@test("live: launch falls back to current terminal when no emulator is found")
def test_live_launch_fallback():
    from unittest import mock

    from . import test_all as ta

    with mock.patch.object(ta, "_find_terminal", return_value=None):
        assert ta._try_launch_live_window() is None


@test("live: results streaming prints lines and handles partial writes")
def test_results_streaming():
    import io
    from contextlib import redirect_stdout

    from . import test_all as ta

    with tempfile.NamedTemporaryFile(
        prefix="fms-test-stream-", suffix=".jsonl", delete=False
    ) as f:
        path = f.name
    try:
        offset = 0
        # a line without newline must not be printed yet
        with open(path, "wb") as f:
            f.write(b'{"status": "PASS", "name": "abc", "detail": ""}')
        offset = ta._print_new_results(path, offset)
        assert offset == 0, "partial line should not be consumed"
        # complete the line -> printed
        with open(path, "ab") as f:
            f.write(b"\n")
        buf = io.StringIO()
        with redirect_stdout(buf):
            offset = ta._print_new_results(path, offset)
        assert "[PASS]" in buf.getvalue() and "abc" in buf.getvalue()
        assert offset > 0
        # a failing entry is printed with its error
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"status": "FAIL", "name": "def", "detail": "boom"}) + "\n")
        buf = io.StringIO()
        with redirect_stdout(buf):
            ta._print_new_results(path, offset)
        assert "[FAIL]" in buf.getvalue() and "boom" in buf.getvalue()
    finally:
        os.unlink(path)


@test("live: results streaming recovers after the shared file is truncated")
def test_results_streaming_after_truncation():
    import io
    from contextlib import redirect_stdout

    from . import test_all as ta

    with tempfile.NamedTemporaryFile(
        prefix="fms-test-truncated-", suffix=".jsonl", delete=False
    ) as f:
        path = f.name
    try:
        old_entry = {"status": "PASS", "name": "old-" + "x" * 200, "detail": ""}
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(old_entry) + "\n")
        offset = ta._print_new_results(path, 0)
        assert offset > 0
        new_entry = {"status": "FAIL", "name": "new", "detail": "boom"}
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(new_entry) + "\n")
        assert os.path.getsize(path) < offset
        buf = io.StringIO()
        with redirect_stdout(buf):
            new_offset = ta._print_new_results(path, offset)
        assert "[FAIL]" in buf.getvalue() and "new" in buf.getvalue()
        assert new_offset == os.path.getsize(path)
    finally:
        os.unlink(path)


@test("live: results file append and reset")
def test_results_file_append():
    from unittest import mock

    from .legacy import live_report

    with tempfile.NamedTemporaryFile(
        prefix="fms-test-report-", suffix=".jsonl", delete=False
    ) as f:
        path = f.name
    try:
        with mock.patch.dict(os.environ, {"FMS_RESULTS_FILE": path}):
            live_report.reset_results()
            live_report.report_pass("test un")
            live_report.report_fail("test deux", "erreur")
            with open(path, encoding="utf-8") as f:
                entries = [json.loads(line) for line in f if line.strip()]
            assert [e["status"] for e in entries] == ["PASS", "FAIL"]
            assert entries[1]["detail"] == "erreur"
            live_report.reset_results(clear_file=False)
            with open(path, encoding="utf-8") as f:
                assert len([line for line in f if line.strip()]) == 2
            live_report.reset_results()
            with open(path, encoding="utf-8") as f:
                assert f.read() == ""
    finally:
        os.unlink(path)


# ---------------------------------------------------------------------------
# PNG decoder and colored renderer tests
# ---------------------------------------------------------------------------

@test("graphics: PNG decode roundtrip")
def test_png_decode():
    from .core.png import decode_png

    data = placeholder_png_bytes(32)
    w, h, pixels = decode_png(data)
    assert (w, h) == (32, 32)
    assert pixels[0][0] == (192, 0, 192, 255)
    assert pixels[0][8] == (0, 0, 0, 255)


@test("graphics: colored render produces block text")
def test_colored_render():
    from .core.png import decode_png
    from .core.render import pixels_to_text

    _, _, pixels = decode_png(placeholder_png_bytes(32))
    text = pixels_to_text(pixels)
    assert "▀" in text.plain
    assert len(text.spans) > 0


# ---------------------------------------------------------------------------
# Graphics validator tests (textures, animations, machine interface)
# ---------------------------------------------------------------------------

@test("validator: valid project with placeholders has no errors")
def test_validate_valid_project():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
        create_asset(proj, "entity", "gear-press", locale_name="Gear Press")
        create_asset(proj, "recipe", "gear-recipe", locale_name="Gear Recipe",
                     config={"category": "crafting",
                             "ingredients": [("iron-plate", 2)],
                             "results": [("test-mod-iron-gear", 1)]})
        issues = validate_project(proj)
        errors = [i for i in issues if i.severity == "error"]
        assert not errors, [i.message for i in errors]


@test("validator: missing icon file is reported")
def test_validate_missing_icon():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear",
                     icon_path="graphics/icons/missing.png")
        issues = validate_project(proj)
        assert any(i.severity == "error" and "icon" in i.message for i in issues)


@test("validator: bad animation sheet geometry is reported")
def test_validate_bad_animation():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        anim = proj.path / "graphics/entities/bad-anim.png"
        anim.parent.mkdir(parents=True, exist_ok=True)
        anim.write_bytes(placeholder_png_bytes(100, 64))  # not divisible by 3 frames
        create_asset(proj, "entity", "gear-press", locale_name="Gear Press",
                     config={"animation_path": "graphics/entities/bad-anim.png",
                             "animation_frame_count": 3})
        issues = validate_project(proj)
        assert any(i.severity == "error" and "animation sheet" in i.message
                   for i in issues)


@test("validator: recipe category without machine is a warning")
def test_validate_recipe_category_warning():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "entity", "gear-press", locale_name="Gear Press",
                     config={"craft_category": ["crafting"]})
        create_asset(proj, "recipe", "advanced-recipe", locale_name="Advanced Recipe",
                     config={"category": "advanced-crafting"})
        issues = validate_project(proj)
        assert any(i.severity == "warning" and "advanced-crafting" in i.message
                   for i in issues)


@test("validator: monster run animation geometry is valid")
def test_validate_enemy_animation():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "enemy", "crazy-biter", locale_name="Crazy Biter")
        issues = validate_project(proj)
        assert not [i for i in issues if i.severity == "error"], \
            [i.message for i in issues]


@test("validator: validate_asset checks a single asset")
def test_validate_asset_single():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        good = create_asset(proj, "item", "good-item", locale_name="Good Item")
        bad = create_asset(proj, "item", "bad-item", locale_name="Bad Item",
                           icon_path="graphics/icons/missing.png")
        good_issues = validate_asset(proj, good)
        assert not [i for i in good_issues if i.severity == "error"]
        bad_issues = validate_asset(proj, bad)
        assert any(i.severity == "error" and "icon" in i.message for i in bad_issues)


@test("validator: CLI reports valid and invalid projects")
def test_validate_cli():
    import io
    from contextlib import redirect_stdout

    from . import validate as validate_cli

    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
        old_argv = sys.argv
        try:
            sys.argv = ["validate", str(proj.path)]
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = validate_cli.main()
            assert code == 0, buf.getvalue()
            assert "[OK]" in buf.getvalue()
            # add an asset with a missing icon file -> CLI must fail
            create_asset(proj, "item", "broken-item", locale_name="Broken",
                         icon_path="graphics/icons/missing.png")
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = validate_cli.main()
            assert code == 1
            assert "[ERROR]" in buf.getvalue()
            # usage error
            sys.argv = ["validate"]
            with redirect_stdout(io.StringIO()):
                assert validate_cli.main() == 2
        finally:
            sys.argv = old_argv


# ---------------------------------------------------------------------------
# Demo script test
# ---------------------------------------------------------------------------

@test("demo: demo script generates a complete mod")
def test_demo_script():
    with workspace() as tmp:
        from . import demo

        old_argv = sys.argv
        sys.argv = ["demo.py", str(tmp)]
        try:
            demo.main()
        finally:
            sys.argv = old_argv
        proj = ModProject.load(tmp / "atelier-cuivre")
        assert proj is not None, "demo mod was not created"
        assert len(proj.assets) == 9, f"expected 9 demo assets, got {len(proj.assets)}"
        assert data_lua(proj).count("data:extend({") == 9


# ---------------------------------------------------------------------------
# UI tests — real mouse clicks via Textual's Pilot
# ---------------------------------------------------------------------------

def make_ui_app(tmp, with_asset=False, with_file=False):
    proj = create_project(tmp, "test-mod", title="Test Mod")
    if with_asset:
        create_asset(proj, "item", "iron-gear", locale_name="Iron Gear")
    if with_file:
        icons = proj.path / "graphics" / "icons"
        icons.mkdir(parents=True, exist_ok=True)
        (icons / "gear.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 32)
    return FactorioModStudioApp(projects_root=tmp), proj


@test("ui: lua_text_area enables Lua syntax highlighting", ui=True, lua=True)
def test_lua_text_area_highlighting():
    from .legacy.screens import lua_text_area

    area = lua_text_area("data:extend({ })")
    assert area.language == "lua"
    assert area.is_syntax_aware, \
        "Lua syntax highlighter should be active (tree-sitter-lua installed)"


@test("ui: clicking a project card or Open button opens the project", ui=True)
async def ui_open_project():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app) as pilot:
            assert isinstance(app.screen, DashboardScreen)
            card = app.screen.query(ProjectCard).first()
            title = card.query_one(".card-title")
            title.scroll_visible(animate=False)
            await pilot.hover(title)
            await pilot.pause()
            assert await pilot.click(title, offset=(0, 0)), "card title click missed"
            for _ in range(10):
                if isinstance(app.screen, ProjectScreen):
                    break
                await pilot.pause()
            assert isinstance(app.screen, ProjectScreen), \
                f"expected ProjectScreen, got {type(app.screen).__name__}"
            app.pop_screen()
            await pilot.pause()
            await pilot.pause()
            open_button = app.screen.query_one("#open-test-mod")
            open_button.scroll_visible(animate=False)
            await pilot.pause()
            assert await pilot.click(open_button, offset=(2, 1)), \
                "Open button click missed"
            for _ in range(10):
                if isinstance(app.screen, ProjectScreen):
                    break
                await pilot.pause()
            assert isinstance(app.screen, ProjectScreen), \
                f"expected ProjectScreen after Open, got {type(app.screen).__name__}"


@test("ui: clicking an asset row opens details and Delete removes it", ui=True)
async def ui_asset_detail_and_delete():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp, with_asset=True)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            assert await pilot.click(app.screen.query(AssetRow).first(), offset=(2, 0))
            await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen), \
                f"expected AssetDetailScreen, got {type(app.screen).__name__}"
            assert await pilot.click("#ad-delete", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen)
            assert len(app.screen.project.assets) == 0, "asset was not deleted"
            assert len(app.screen.query(AssetRow)) == 0, "asset list not refreshed"


@test("viewer: asset viewer shows asset on left and tests on right", ui=True)
async def test_viewer_app():
    from .legacy.asset_viewer import AssetViewerApp

    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "good-item", locale_name="Good Item")
        create_asset(proj, "item", "bad-item", locale_name="Bad Item",
                     icon_path="graphics/icons/missing.png")
        app = AssetViewerApp(proj, proj.assets[0])
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.screen.query_one("#viewer-icon")
            app.screen.query_one("#viewer-results")
            assert "OK" in app._results_text().plain
        app2 = AssetViewerApp(proj, proj.assets[1])
        async with app2.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app2.screen.query_one("#viewer-results")
            assert "ERROR" in app2._results_text().plain


@test("viewer: viewer button handles missing terminal", ui=True)
async def test_viewer_button_no_terminal():
    from unittest import mock

    with workspace() as tmp:
        proj = create_project(tmp, "test-mod")
        create_asset(proj, "item", "good-item", locale_name="Good Item")
        app = FactorioModStudioApp(projects_root=tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click(app.screen.query(AssetRow).first(), offset=(2, 0))
            await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen)
            with mock.patch("factorio_mod_studio.core.window.find_terminal",
                            return_value=None):
                await pilot.click("#ad-viewer", offset=(2, 1))
                await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen)


@test("ui: test button validates selected asset graphically", ui=True)
async def ui_test_asset_button():
    with workspace() as tmp:
        proj = create_project(tmp, "test-mod", title="Test Mod")
        create_asset(proj, "item", "good-item", locale_name="Good Item")
        create_asset(proj, "item", "bad-item", locale_name="Bad Item",
                     icon_path="graphics/icons/missing.png")
        app = FactorioModStudioApp(projects_root=tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            rows = list(app.screen.query(AssetRow))
            assert len(rows) == 2
            # valid asset -> OK
            await pilot.click(rows[0], offset=(2, 0))
            await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen)
            assert await pilot.click("#ad-test", offset=(2, 1))
            await pilot.pause()
            assert "[OK]" in app.screen.test_result
            assert "ERROR" not in app.screen.test_result
            app.pop_screen()
            await pilot.pause()
            await pilot.pause()
            # invalid asset -> ERROR
            rows = list(app.screen.query(AssetRow))
            await pilot.click(rows[1], offset=(2, 0))
            await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen)
            assert await pilot.click("#ad-test", offset=(2, 1))
            await pilot.pause()
            assert "[ERROR]" in app.screen.test_result


@test("ui: 'c' shortcut opens selectable asset code with copy button", ui=True)
async def ui_asset_code_shortcut():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp, with_asset=True)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            row = app.screen.query(AssetRow).first()
            row.focus()
            await pilot.pause()
            await pilot.press("c")
            await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen), \
                f"expected AssetDetailScreen, got {type(app.screen).__name__}"
            code = app.screen.query_one("#ad-code", TextArea)
            assert "data:extend" in code.text
            assert code.read_only
            if LUA_HIGHLIGHT_AVAILABLE:
                assert code.language == "lua", "code view should use Lua highlighting"
                assert code.is_syntax_aware, "code view highlighter should be active"
            assert await pilot.click("#ad-copy", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, AssetDetailScreen), \
                "copy button should not close the dialog"


@test("ui: the Add Asset form creates an asset and refreshes the list", ui=True)
async def ui_add_asset_form():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            assert await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, AddAssetScreen)
            app.screen.query_one("#aa-name", Input).value = "copper-wire"
            app.screen.query_one("#aa-locale", Input).value = "Copper Wire"
            assert await pilot.click("#aa-add", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen)
            rows = app.screen.query(AssetRow)
            assert len(rows) == 1, f"expected 1 asset row, got {len(rows)}"


@test("ui: technology configuration page saves prerequisites, fioles and effects", ui=True)
async def ui_technology_config_page():
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, AddAssetScreen)
            # switch the type select to technology -> its fields appear
            app.screen.query_one("#aa-type", Select).value = "technology"
            await pilot.pause()
            await pilot.pause()
            for field_id in ["#tf-prerequisites", "#tf-unit_ingredients",
                             "#tf-unit_count", "#tf-unit_time", "#tf-effects"]:
                app.screen.query_one(field_id, Input)  # raises if missing
            app.screen.query_one("#aa-name", Input).value = "gear-tech"
            app.screen.query_one("#aa-locale", Input).value = "Gear Tech"
            app.screen.query_one("#tf-prerequisites", Input).value = \
                "engineering, logistics"
            app.screen.query_one("#tf-unit_ingredients", Input).value = \
                "science-pack-0:1, science-pack-1:2"
            app.screen.query_one("#tf-unit_count", Input).value = "250"
            app.screen.query_one("#tf-effects", Input).value = \
                "unlock-recipe:test-mod-gear-recipe"
            assert await pilot.click("#aa-add", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen), \
                f"form did not close, got {type(app.screen).__name__}"
            # verify the persisted config and generated lua
            loaded = ModProject.load(proj.path)
            asset = loaded.assets[0]
            assert asset.config["prerequisites"] == ["engineering", "logistics"]
            assert asset.config["unit_count"] == 250
            assert asset.config["unit_ingredients"] == [
                {"type": "item", "name": "science-pack-0", "amount": 1},
                {"type": "item", "name": "science-pack-1", "amount": 2},
            ]
            lua = data_lua(loaded)
            assert 'prerequisites = { "engineering", "logistics" }' in lua
            assert "count = 250" in lua
            assert 'name="science-pack-1", amount=2' in lua
            assert 'unlock-recipe' in lua


@test("ui: invalid configuration value is rejected with an error", ui=True)
async def ui_invalid_config_rejected():
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            app.screen.query_one("#aa-type", Select).value = "technology"
            await pilot.pause()
            await pilot.pause()
            app.screen.query_one("#aa-name", Input).value = "bad-tech"
            app.screen.query_one("#tf-unit_count", Input).value = "abc"
            await pilot.click("#aa-add", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, AddAssetScreen), \
                "form closed despite invalid unit_count"
            assert len(proj.assets) == 0, "asset was created anyway"


@test("ui: entity created without image gets generated placeholders", ui=True)
async def ui_entity_placeholders():
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            app.screen.query_one("#aa-type", Select).value = "entity"
            await pilot.pause()
            await pilot.pause()
            # machine configuration fields must exist
            app.screen.query_one("#tf-picture_path", Input)
            app.screen.query_one("#tf-craft_category", Input)
            app.screen.query_one("#aa-name", Input).value = "gear-press"
            app.screen.query_one("#aa-locale", Input).value = "Gear Press"
            assert await pilot.click("#aa-add", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen)
            loaded = ModProject.load(proj.path)
            lua = data_lua(loaded)
            assert 'filename = "__test-mod/graphics/entities/gear-press-placeholder.png"' in lua
            assert (proj.path / "graphics/entities/gear-press-placeholder.png").is_file()
            assert (proj.path / "graphics/icons/gear-press-placeholder.png").is_file()
            assert (proj.path / "graphics/entities/gear-press-animation.png").is_file()


@test("ui: custom lua code field for machines and monsters", ui=True)
async def ui_custom_lua_field():
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            app.screen.query_one("#aa-type", Select).value = "entity"
            await pilot.pause()
            await pilot.pause()
            code_area = app.screen.query_one("#tf-custom_lua", TextArea)
            if LUA_HIGHLIGHT_AVAILABLE:
                assert code_area.language == "lua", \
                    "custom code field should use Lua highlighting"
                assert code_area.is_syntax_aware, \
                    "custom code field highlighter should be active"
            code_area.text = "-- mon comportement"
            app.screen.query_one("#aa-name", Input).value = "my-machine"
            assert await pilot.click("#aa-add", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen)
            assert "-- mon comportement" in data_lua(ModProject.load(proj.path))
            # the monster form has the same field
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            app.screen.query_one("#aa-type", Select).value = "enemy"
            await pilot.pause()
            await pilot.pause()
            app.screen.query_one("#tf-custom_lua", TextArea)


@test("ui: asset form scroll range adapts to all type-specific fields", ui=True)
async def ui_asset_form_scrolls_to_all_fields():
    # Regression test: the type-fields container must contribute its full
    # height to the scroll viewport, otherwise the lower fields are
    # unreachable (scroll gets stuck on the first specific field).
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app, size=(80, 24)) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            for asset_type in ["technology", "entity"]:
                app.screen.query_one("#aa-type", Select).value = asset_type
                await pilot.pause()
                await pilot.pause()
                scroll = app.screen.query_one("#add-asset-scroll", VerticalScroll)
                assert scroll.max_scroll_y > 0, \
                    f"{asset_type}: form should be scrollable"
                scroll.scroll_end(animate=False)
                await pilot.pause()
                last_field_id = {
                    "technology": "#tf-order",
                    "entity": "#tf-custom_lua",
                }[asset_type]
                last = app.screen.query_one(last_field_id)
                viewport_bottom = scroll.region.y + scroll.region.height
                assert last.region.y >= scroll.region.y, \
                    f"{asset_type}: last field scrolled past the viewport"
                assert last.region.y + last.region.height <= viewport_bottom, \
                    f"{asset_type}: last field is not reachable by scrolling"


@test("ui: Browse Files switches tab and clicking a file copies its path", ui=True)
async def ui_detected_files():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp, with_file=True)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            assert await pilot.click("#browse-btn", offset=(2, 1))
            await pilot.pause()
            await pilot.pause()
            assert app.screen.query_one(TabbedContent).active == "detected", \
                "Browse Files did not switch to the Detected Files tab"
            row = app.screen.query(DetectedAssetRow).first()
            assert await pilot.click(row, offset=(2, 0)), "file row click missed"
            await pilot.pause()
            assert row.factorio_path() == "__test-mod/graphics/icons/gear.png"


@test("ui: New Project button creates a project and refreshes the grid", ui=True)
async def ui_new_project():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app) as pilot:
            assert await pilot.click("#new-project-btn", offset=(2, 1)), \
                "New Project button click missed (off-screen or covered?)"
            await pilot.pause()
            assert isinstance(app.screen, NewProjectScreen)
            app.screen.query_one("#np-name", Input).value = "second-mod"
            app.screen.query_one("#np-title", Input).value = "Second Mod"
            assert await pilot.click("#np-create", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, DashboardScreen)
            assert (tmp / "second-mod" / "info.json").exists(), \
                "project folder was not created on disk"
            assert len(app.screen.query(ProjectCard)) == 2, \
                "project grid was not refreshed"


@test("ui: project cards adapt to the available width", ui=True)
async def ui_cards_fill_width():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app) as pilot:
            card = app.screen.query(ProjectCard).first()
            grid = app.screen.query_one("#project-grid")
            if not LIVE:
                # In live mode the results panel reduces the available width,
                # so only the relative "fills the list" check applies there.
                assert card.region.width > 60, \
                    f"card too narrow ({card.region.width}px), empty space on the right"
            assert card.region.width >= grid.region.width - 8, \
                "card does not fill the list width"


@test("ui: mods list scrolls to reach projects below the fold", ui=True)
async def ui_mods_list_scrolls():
    with workspace() as tmp:
        for i in range(1, 13):
            create_project(tmp, f"mod-{i:02d}")
        app = FactorioModStudioApp(projects_root=tmp)
        async with run_app(app) as pilot:
            grid = app.screen.query_one("#project-grid")
            assert len(list(app.screen.query(ProjectCard))) == 12
            grid.scroll_end(animate=False)
            await pilot.pause()
            assert grid.scroll_y > 0, "mods list did not scroll"
            last_card = list(app.screen.query(ProjectCard))[-1]
            last_title = last_card.query_one(".card-title")
            last_title.scroll_visible(animate=False)
            await pilot.pause()
            expected_name = last_card.project.name
            assert await pilot.click(last_title, offset=(0, 0)), \
                "last card not clickable after scrolling"
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen), \
                f"expected ProjectScreen, got {type(app.screen).__name__}"
            assert app.screen.project.name == expected_name


@test("ui: live results panel shows colored results without hiding buttons", ui=True)
async def ui_live_results_panel():
    from unittest import mock

    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        app.live_panel = True
        # This test exercises only the in-memory panel.  It must not erase or
        # append to the real parent/child stream while the full suite is live.
        with mock.patch.dict(os.environ, {"FMS_RESULTS_FILE": ""}):
            reset_results(clear_file=False)
            try:
                async with app.run_test(size=(140, 45)) as pilot:
                    await pilot.pause()
                    await pilot.pause()
                    report_run("exemple de test")
                    report_pass("exemple de test")
                    await pilot.pause()
                    panels = app.screen.query(LiveResultsPanel)
                    assert len(panels) == 1, "live results panel not mounted"
                    text = panels[0].text
                    assert "[PASS]" in text and "[green]" in text
                    assert "exemple de test" in text
                    # the docked panel must not cover the header button
                    assert await pilot.click("#new-project-btn", offset=(2, 1))
                    await pilot.pause()
                    assert isinstance(app.screen, NewProjectScreen)
            finally:
                reset_results(clear_file=False)


@test("ui: deploy button copies the mod to the chosen mods folder", ui=True)
async def ui_deploy_mod():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        mods = tmp / "game-mods"
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            assert await pilot.click("#deploy-btn", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, DeployScreen), \
                f"expected DeployScreen, got {type(app.screen).__name__}"
            app.screen.query_one("#deploy-path", Input).value = str(mods)
            assert await pilot.click("#deploy-go", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen)
            assert (mods / "test-mod" / "info.json").is_file(), \
                "mod was not copied into the chosen mods folder"
            assert (mods / "test-mod" / "data.lua").is_file()


@test("ui: empty mod name is rejected with an error", ui=True)
async def ui_empty_mod_name_rejected():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click("#new-project-btn", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, NewProjectScreen)
            await pilot.click("#np-create", offset=(2, 1))  # name left empty
            await pilot.pause()
            assert isinstance(app.screen, NewProjectScreen), \
                "modal closed despite empty name"
            assert len(list_projects(tmp)) == 1, "a project was created anyway"


@test("ui: duplicate mod name is rejected with an error", ui=True)
async def ui_duplicate_mod_name_rejected():
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)  # test-mod already exists
        async with run_app(app) as pilot:
            await pilot.click("#new-project-btn", offset=(2, 1))
            await pilot.pause()
            app.screen.query_one("#np-name", Input).value = "test-mod"
            await pilot.click("#np-create", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, NewProjectScreen), \
                "modal closed despite duplicate name"
            assert len(list_projects(tmp)) == 1


@test("ui: empty asset name is rejected with an error", ui=True)
async def ui_empty_asset_name_rejected():
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        async with run_app(app) as pilot:
            await pilot.click(app.screen.query(ProjectCard).first(), offset=(2, 1))
            await pilot.pause()
            await pilot.click("#add-asset-btn", offset=(2, 1))
            await pilot.pause()
            assert isinstance(app.screen, AddAssetScreen)
            await pilot.click("#aa-add", offset=(2, 1))  # name left empty
            await pilot.pause()
            assert isinstance(app.screen, AddAssetScreen), \
                "modal closed despite empty asset name"
            assert len(proj.assets) == 0, "an asset was created anyway"


# ---------------------------------------------------------------------------
# Complete validation, presets, editing, packaging, balance and documentation
# ---------------------------------------------------------------------------

@test("validation: production preset passes complete project validation")
def test_complete_validation_preset():
    with workspace() as tmp:
        proj = create_project(tmp, "chain-mod")
        apply_preset(proj, "production_chain")
        errors = [i.message for i in validate_mod(proj) if i.severity == "error"]
        assert not errors, errors


@test("validation: metadata, locale and missing references are reported")
def test_complete_validation_reports_problems():
    with workspace() as tmp:
        proj = create_project(tmp, "broken-mod")
        create_asset(proj, "item", "gear", locale_name="Gear")
        create_asset(proj, "recipe", "bad-recipe", locale_name="Bad Recipe",
                     config={"results": [("broken-mod-missing", 1)]})
        info = json.loads(proj.info_json_path.read_text())
        info["version"] = "not-a-version"
        proj.info_json_path.write_text(json.dumps(info))
        locale = locale_path(proj, "en")
        locale.write_text("[item-name]\n")
        messages = [i.message for i in validate_mod(proj) if i.severity == "error"]
        assert any("version" in message for message in messages), messages
        assert any("missing translation" in message for message in messages), messages
        assert any("unknown item reference" in message for message in messages), messages


@test("validation: Lua fallback ignores strings and catches unclosed blocks")
def test_lua_fallback_syntax_check():
    assert syntax_errors('data:extend({ name = "}" })') == []
    assert any("unclosed" in error for error in syntax_errors("data:extend({"))
    with workspace() as tmp:
        proj = create_project(tmp, "lua-mod")
        proj.data_lua_path.write_text("data:extend({")
        issues = lint_lua_files(proj)
        assert any(i.severity == "error" and i.asset == "data.lua" for i in issues)


@test("presets: production chain creates connected working assets")
def test_production_chain_preset():
    with workspace() as tmp:
        proj = create_project(tmp, "chain-mod")
        created = apply_preset(proj, "production_chain")
        assert len(created) == 8
        lua = data_lua(proj)
        assert 'crafting_categories = { "mining" }' in lua
        assert 'name = "chain-mod-copper-ingot"' in lua
        assert 'unlock-recipe' in lua
        assert not [i for i in validate_mod(proj) if i.severity == "error"]


@test("presets: defensive base creates enemies with loot and a reward")
def test_defensive_base_preset():
    with workspace() as tmp:
        proj = create_project(tmp, "defense-mod")
        created = apply_preset(proj, "defensive_base")
        assert len(created) == 6
        lua = data_lua(proj)
        assert "loot =" in lua
        assert "probability = 0.25" in lua
        assert 'name = "defense-mod-defense-core"' in lua
        assert not [i for i in validate_mod(proj) if i.severity == "error"]


@test("presets: duplicate preset is rejected without adding assets")
def test_preset_duplicate_is_atomic():
    with workspace() as tmp:
        proj = create_project(tmp, "chain-mod")
        apply_preset(proj, "production_chain")
        count = len(proj.assets)
        try:
            apply_preset(proj, "production_chain")
        except ValueError:
            pass
        else:
            raise AssertionError("duplicate preset should be rejected")
        assert len(proj.assets) == count


@test("fieldspec: enemy loot parses probabilities and rejects invalid values")
def test_enemy_loot_parsing():
    config = build_config("enemy", {"loot": "test-mod-reward:0.25"})
    assert config["loot"] == [{"item": "test-mod-reward", "probability": 0.25}]
    for bad in ["reward", "reward:two", "reward:1.5"]:
        try:
            build_config("enemy", {"loot": bad})
        except ValueError:
            pass
        else:
            raise AssertionError(f"invalid loot accepted: {bad}")


@test("editing: settings are saved only when Lua syntax is valid")
def test_settings_editing_validation():
    with workspace() as tmp:
        proj = create_project(tmp, "edit-mod")
        original = (proj.path / "settings.lua").read_text()
        valid = original.replace("true", "false")
        assert not [i for i in save_settings(proj, valid) if i.severity == "error"]
        assert (proj.path / "settings.lua").read_text() == valid
        issues = save_settings(proj, valid + "\ndata:extend({")
        assert any(i.severity == "error" for i in issues)
        assert (proj.path / "settings.lua").read_text() == valid


@test("editing: English and French locales are validated and saved")
def test_locale_editing_validation():
    with workspace() as tmp:
        proj = create_project(tmp, "locale-mod")
        create_asset(proj, "item", "gear", locale_name="Gear")
        english = locale_path(proj, "en").read_text().replace("Gear", "Engrenage")
        assert not [i for i in save_locale(proj, "en", english) if i.severity == "error"]
        french = english.replace("Engrenage", "Engrenage FR")
        assert not [i for i in save_locale(proj, "fr", french) if i.severity == "error"]
        assert "Engrenage FR" in locale_path(proj, "fr").read_text()
        before = locale_path(proj, "en").read_text()
        issues = save_locale(proj, "en", "[item-name]\n")
        assert any(i.severity == "error" for i in issues)
        assert locale_path(proj, "en").read_text() == before


@test("generator: locale regeneration preserves translations and adds new keys")
def test_locale_merge_preserves_custom_values():
    with workspace() as tmp:
        proj = create_project(tmp, "merge-mod")
        path = locale_path(proj, "en")
        path.write_text(path.read_text().replace(
            "merge-mod=merge-mod", "merge-mod=Titre custom"
        ))
        create_asset(proj, "item", "first", locale_name="First")
        assert "merge-mod=Titre custom" in path.read_text()
        path.write_text(path.read_text().replace("First", "Premier"))
        create_asset(proj, "item", "second", locale_name="Second")
        merged = path.read_text()
        assert "merge-mod-first=Premier" in merged
        assert "merge-mod-second=Second" in merged


@test("packaging: semantic version increments are correct")
def test_version_bumps():
    assert bump_version("0.0.1", "patch") == "0.0.2"
    assert bump_version("0.0.1", "minor") == "0.1.0"
    assert bump_version("0.0.1", "major") == "1.0.0"
    try:
        bump_version("bad", "patch")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid version accepted")


@test("packaging: ZIP export includes docs changelog and excludes studio metadata")
def test_zip_export():
    import zipfile
    with workspace() as tmp:
        proj = create_project(tmp, "export-mod")
        create_asset(proj, "item", "gear", locale_name="Gear")
        archive = export_mod(proj, tmp / "dist", bump="patch",
                             changelog_entry="Test release")
        assert archive.name == "export-mod-0.0.2.zip"
        with zipfile.ZipFile(archive) as bundle:
            names = set(bundle.namelist())
        assert "export-mod/info.json" in names
        assert "export-mod/README.md" in names
        assert "export-mod/CHANGELOG.md" in names
        assert not any(".fms_project.json" in name for name in names)
        assert json.loads(proj.info_json_path.read_text())["version"] == "0.0.2"
        assert "Test release" in (proj.path / "CHANGELOG.md").read_text()


@test("balance: recipe machine technology and enemy metrics are calculated")
def test_balance_metrics():
    with workspace() as tmp:
        proj = create_project(tmp, "balance-mod")
        create_asset(proj, "entity", "press", locale_name="Press", config={
            "craft_category": ["crafting"], "crafting_speed": 2.0,
            "energy_usage": "120kW",
        })
        create_asset(proj, "recipe", "gear", locale_name="Gear", config={
            "category": "crafting", "energy": 1.0,
            "results": [("iron-plate", 2)],
        })
        create_asset(proj, "technology", "tech", locale_name="Tech", config={
            "unit_count": 100, "unit_time": 30.0,
        })
        create_asset(proj, "enemy", "biter", locale_name="Biter", config={
            "attack_damage": 12, "attack_cooldown": 30,
        })
        reports = {report.asset: report for report in balance_project(proj)}
        assert reports["gear"].metrics["effective_craft_time_s"] == 0.5
        assert reports["gear"].metrics["output_per_minute"] == 240
        assert reports["press"].metrics["energy_usage_kw"] == 120
        assert reports["tech"].metrics["research_time_s"] == 3000
        assert reports["biter"].metrics["dps"] == 24
        assert parse_energy_usage("500W") == 0.5


@test("balance: missing machine and invalid energy produce useful notes")
def test_balance_warnings():
    with workspace() as tmp:
        proj = create_project(tmp, "balance-mod")
        create_asset(proj, "recipe", "gear", locale_name="Gear", config={
            "category": "unknown-category", "energy": 1.0,
            "results": [("iron-plate", 1)],
        })
        reports = balance_project(proj)
        assert reports[0].notes
        try:
            parse_energy_usage("60elephants")
        except ValueError:
            pass
        else:
            raise AssertionError("invalid energy unit accepted")


@test("documentation: generated docs list assets and preserve custom README")
def test_documentation_generation_and_preservation():
    with workspace() as tmp:
        proj = create_project(tmp, "docs-mod", title="Docs Mod")
        (proj.path / "README.md").write_text("My custom README")
        create_asset(proj, "item", "gear", locale_name="Gear")
        assert (proj.path / "README.md").read_text() == "My custom README"
        generated = (proj.path / "MOD_DOCUMENTATION.md").read_text()
        assert "# Docs Mod" in generated
        assert "docs-mod-gear" in generated
        assert "Gear" in generate_documentation(proj)
        assert write_documentation(proj).name == "MOD_DOCUMENTATION.md"


# ---------------------------------------------------------------------------
# UI tests for the project tools menu
# ---------------------------------------------------------------------------

async def click_tool(pilot, selector):
    """Scroll a tool button into view before clicking it on small terminals."""
    widget = pilot.app.screen.query_one(selector)
    widget.scroll_visible(animate=False)
    await pilot.pause()
    assert await pilot.click(selector, offset=(2, 1)), \
        f"Unable to click {selector} on {type(pilot.app.screen).__name__}"


async def open_project_tools(pilot):
    from .legacy.tools import ToolsScreen
    await pilot.click(pilot.app.screen.query(ProjectCard).first(), offset=(2, 1))
    await pilot.pause()
    await click_tool(pilot, "#tools-btn")
    await pilot.pause()
    assert isinstance(pilot.app.screen, ToolsScreen), type(pilot.app.screen)


@test("ui: Tools menu opens the complete validation report", ui=True)
async def ui_tools_validation():
    from .legacy.tools import ValidationScreen
    with workspace() as tmp:
        app, _ = make_ui_app(tmp, with_asset=True)
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-validate")
            await pilot.pause()
            assert isinstance(app.screen, ValidationScreen)
            assert "OK" in app.screen.report_text().plain


@test("ui: preset tool creates assets and refreshes the project list", ui=True)
async def ui_tools_preset():
    from .legacy.tools import PresetScreen, ToolsScreen
    with workspace() as tmp:
        app, _ = make_ui_app(tmp)
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-presets")
            await pilot.pause()
            assert isinstance(app.screen, PresetScreen)
            await click_tool(pilot, "#preset-apply")
            await pilot.pause()
            assert isinstance(app.screen, ToolsScreen)
            assert len(app.screen.project.assets) == 8
            await click_tool(pilot, "#tools-close")
            await pilot.pause()
            assert isinstance(app.screen, ProjectScreen)
            assert len(app.screen.query(AssetRow)) == 8


@test("ui: settings and locale editor saves validated translations", ui=True)
async def ui_tools_edit_files():
    from .legacy.tools import EditFilesScreen, ToolsScreen
    with workspace() as tmp:
        app, proj = make_ui_app(tmp, with_asset=True)
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-edit")
            await pilot.pause()
            assert isinstance(app.screen, EditFilesScreen)
            english = app.screen.query_one("#edit-locale-en", TextArea)
            english.text = english.text.replace("Iron Gear", "Engrenage")
            french = app.screen.query_one("#edit-locale-fr", TextArea)
            french.text = english.text.replace("Engrenage", "Engrenage FR")
            await click_tool(pilot, "#edit-save")
            await pilot.pause()
            assert isinstance(app.screen, ToolsScreen)
            assert "Engrenage" in locale_path(proj, "en").read_text()
            assert "Engrenage FR" in locale_path(proj, "fr").read_text()


@test("ui: export tool creates a versioned ZIP with changelog", ui=True)
async def ui_tools_export():
    from .legacy.tools import ExportScreen, ToolsScreen
    with workspace() as tmp:
        app, proj = make_ui_app(tmp, with_asset=True)
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-export")
            await pilot.pause()
            assert isinstance(app.screen, ExportScreen)
            app.screen.query_one("#export-destination", Input).value = str(tmp / "dist")
            app.screen.query_one("#export-bump", Select).value = "patch"
            app.screen.query_one("#export-changelog", Input).value = "UI release"
            await click_tool(pilot, "#export-go")
            await pilot.pause()
            assert isinstance(app.screen, ToolsScreen)
            assert (tmp / "dist" / "test-mod-0.0.2.zip").is_file()
            assert "UI release" in (proj.path / "CHANGELOG.md").read_text()


@test("ui: balance and documentation tools show and write their reports", ui=True)
async def ui_tools_balance_and_docs():
    from .legacy.tools import BalanceScreen, DocumentationScreen, ToolsScreen
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        create_asset(proj, "recipe", "gear-recipe", locale_name="Gear Recipe",
                     config={"results": [("iron-plate", 1)]})
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-balance")
            await pilot.pause()
            assert isinstance(app.screen, BalanceScreen)
            rendered = app.screen.query_one("#balance-report", Static).render()
            assert "gear-recipe" in getattr(rendered, "plain", str(rendered))
            app.pop_screen()
            await pilot.pause()
            await pilot.pause()
            await click_tool(pilot, "#tools-docs")
            await pilot.pause()
            assert isinstance(app.screen, DocumentationScreen)
            await click_tool(pilot, "#documentation-write")
            await pilot.pause()
            assert isinstance(app.screen, ToolsScreen)
            assert (proj.path / "README.md").is_file()


# ---------------------------------------------------------------------------
# Dependency graph, legacy import and safe backups
# ---------------------------------------------------------------------------

def make_legacy_mod(root: Path, name: str = "legacy-mod") -> Path:
    source = root / name
    (source / "locale" / "en").mkdir(parents=True)
    (source / "info.json").write_text(json.dumps({
        "name": name,
        "title": "Legacy Mod",
        "author": "Legacy Author",
        "version": "1.2.3",
        "factorio_version": "2.0",
        "description": "Existing full-custom mod",
    }))
    (source / "data.lua").write_text(
        "-- original custom lua\ndata:extend({ })\n", encoding="utf-8"
    )
    (source / "settings.lua").write_text("-- custom settings\n", encoding="utf-8")
    (source / "locale" / "en" / f"{name}.cfg").write_text(
        f"[item-name]\n{name}-old=Old Item\n", encoding="utf-8"
    )
    return source


@test("dependencies: graph links items recipes machines technologies and loot")
def test_dependency_graph_connections():
    with workspace() as tmp:
        proj = create_project(tmp, "graph-mod")
        create_asset(proj, "item", "gear", locale_name="Gear")
        create_asset(proj, "recipe", "gear-recipe", locale_name="Gear Recipe", config={
            "category": "crafting", "ingredients": [("iron-plate", 2)],
            "results": [("graph-mod-gear", 1)],
        })
        create_asset(proj, "entity", "press", locale_name="Press", config={
            "craft_category": ["crafting"],
        })
        create_asset(proj, "technology", "tech", locale_name="Tech", config={
            "prerequisites": ["automation"],
            "effects": [
                '{ type = "unlock-recipe", recipe = "graph-mod-gear-recipe" }'
            ],
        })
        create_asset(proj, "enemy", "biter", locale_name="Biter", config={
            "loot": [{"item": "graph-mod-gear", "probability": 0.5}],
        })
        graph = build_dependency_graph(proj)
        assert {"ingredient", "result", "machine", "prerequisite", "unlock", "loot"} \
            <= {edge.kind for edge in graph.edges}
        assert any(node.external and node.name == "iron-plate"
                   for node in graph.nodes.values())
        assert "Gear Recipe" in graph_summary(graph)
        assert "unlock" in graph_summary(graph)


@test("dependencies: missing mod references are visible in the graph")
def test_dependency_graph_missing_reference():
    with workspace() as tmp:
        proj = create_project(tmp, "graph-mod")
        create_asset(proj, "recipe", "bad-recipe", locale_name="Bad Recipe", config={
            "results": [("graph-mod-missing", 1)],
        })
        graph = build_dependency_graph(proj)
        assert any(node.missing and node.name == "graph-mod-missing"
                   for node in graph.nodes.values())


@test("import: legacy mod keeps its original Lua and locale")
def test_legacy_import_preserves_custom_code():
    with workspace() as tmp:
        source = make_legacy_mod(tmp)
        original_lua = (source / "data.lua").read_text()
        imported = import_project(source, tmp / "projects")
        assert imported.custom_code
        assert imported.custom_data_module == "custom-data"
        assert (imported.path / "custom-data.lua").read_text() == original_lua
        assert 'require("custom-data")' in imported.data_lua_path.read_text()
        assert "legacy-mod-old=Old Item" in locale_path(imported, "en").read_text()
        loaded = ModProject.load(imported.path)
        assert loaded.custom_code and loaded.custom_data_module == "custom-data"
        assert loaded.version == "1.2.3"


@test("import: Studio assets can be added without deleting imported Lua")
def test_legacy_import_allows_studio_assets():
    with workspace() as tmp:
        source = make_legacy_mod(tmp)
        imported = import_project(source, tmp / "projects")
        create_asset(imported, "item", "new-item", locale_name="New Item")
        assert "new-item" in imported.data_lua_path.read_text()
        assert 'require("custom-data")' in imported.data_lua_path.read_text()
        assert "-- original custom lua" in (imported.path / "custom-data.lua").read_text()
        try:
            import_project(source, tmp / "projects")
        except ValueError:
            pass
        else:
            raise AssertionError("duplicate import destination accepted")


@test("backup: complete ZIP restores metadata and assets to a new folder")
def test_backup_restore_new_folder():
    import zipfile
    with workspace() as tmp:
        proj = create_project(tmp, "backup-mod")
        create_asset(proj, "item", "original", locale_name="Original")
        archive = create_backup(proj)
        with zipfile.ZipFile(archive) as bundle:
            names = set(bundle.namelist())
        assert ".fms_project.json" in names
        assert "data.lua" in names
        create_asset(proj, "item", "temporary", locale_name="Temporary")
        restored = restore_project(proj, archive)
        restored_project = ModProject.load(restored)
        assert restored_project is not None
        assert {asset.name for asset in restored_project.assets} == {"original"}
        assert (restored / ".fms_project.json").is_file()


@test("backup: replacing a project creates a safety backup first")
def test_backup_replace_with_safety_copy():
    with workspace() as tmp:
        proj = create_project(tmp, "backup-mod")
        create_asset(proj, "item", "original", locale_name="Original")
        archive = create_backup(proj)
        create_asset(proj, "item", "temporary", locale_name="Temporary")
        restore_project(proj, archive, replace=True)
        restored = ModProject.load(proj.path)
        assert {asset.name for asset in restored.assets} == {"original"}
        assert list((tmp / "backups").glob("*before-restore*.zip"))


@test("backup: unsafe archive paths are rejected")
def test_backup_rejects_zip_slip():
    import zipfile
    with workspace() as tmp:
        proj = create_project(tmp, "backup-mod")
        archive = tmp / "evil.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("../escape.txt", "bad")
        try:
            restore_project(proj, archive)
        except ValueError:
            pass
        else:
            raise AssertionError("zip-slip archive accepted")
        assert not (tmp / "escape.txt").exists()


@test("ui: dependency graph opens a visual tree with selectable nodes", ui=True)
async def ui_dependency_graph():
    from .legacy.dependency_graph import DependencyGraphScreen
    with workspace() as tmp:
        app, proj = make_ui_app(tmp)
        create_asset(proj, "item", "gear", locale_name="Gear")
        create_asset(proj, "recipe", "gear-recipe", locale_name="Gear Recipe", config={
            "category": "crafting", "ingredients": [("iron-plate", 1)],
            "results": [("test-mod-gear", 1)],
        })
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-graph")
            await pilot.pause()
            assert isinstance(app.screen, DependencyGraphScreen)
            tree = app.screen.query_one("#dependency-tree", Tree)
            assert app.screen.graph.edges
            asset_node = next(
                node for category in tree.root.children for node in category.children
                if node.data in app.screen.graph.nodes
                and app.screen.graph.nodes[node.data].asset_id
            )
            tree.select_node(asset_node)
            await pilot.pause()
            assert app.screen.selected_key


@test("ui: dashboard Import button imports a full-custom mod", ui=True)
async def ui_import_legacy_mod():
    from .legacy.importer import ImportScreen
    with workspace() as tmp:
        source = make_legacy_mod(tmp)
        projects = tmp / "projects"
        projects.mkdir()
        app = FactorioModStudioApp(projects_root=projects)
        async with run_app(app, size=(120, 45)) as pilot:
            await click_tool(pilot, "#import-project-btn")
            await pilot.pause()
            assert isinstance(app.screen, ImportScreen)
            app.screen.query_one("#import-source", Input).value = str(source)
            await click_tool(pilot, "#import-go")
            await pilot.pause()
            assert isinstance(app.screen, DashboardScreen)
            assert [project.name for project in list_projects(projects)] == ["legacy-mod"]
            assert (projects / "legacy-mod" / "custom-data.lua").is_file()


@test("ui: backup tool creates and restores a complete project", ui=True)
async def ui_backup_tool():
    from .legacy.backup import BackupScreen
    from .legacy.tools import ToolsScreen
    with workspace() as tmp:
        app, _ = make_ui_app(tmp, with_asset=True)
        async with run_app(app, size=(120, 45)) as pilot:
            await open_project_tools(pilot)
            await click_tool(pilot, "#tools-backups")
            await pilot.pause()
            assert isinstance(app.screen, BackupScreen)
            await click_tool(pilot, "#backup-create")
            await pilot.pause()
            archives = list((tmp / "backups").glob("*.zip"))
            assert archives, "backup ZIP was not created"
            app.screen.query_one("#backup-file", Input).value = str(archives[0])
            await click_tool(pilot, "#backup-restore")
            await pilot.pause()
            assert isinstance(app.screen, ToolsScreen)
            assert (tmp / "test-mod-restored" / ".fms_project.json").is_file()


# ---------------------------------------------------------------------------
# Application preferences and Factorio base-game asset index
# ---------------------------------------------------------------------------

def make_factorio_data(root: Path) -> Path:
    folder = root / "factorio-data"
    icons = folder / "data" / "base" / "graphics" / "icons"
    icons.mkdir(parents=True)
    for name in ("iron-plate", "custom-ore"):
        (icons / f"{name}.png").write_bytes(placeholder_png_bytes(32))
    prototypes = folder / "data" / "base" / "prototypes"
    prototypes.mkdir(parents=True)
    (prototypes / "items.lua").write_text(
        "data:extend({\n"
        "  { type = \"item\", name = \"iron-plate\", icon = \"__base__/graphics/icons/iron-plate.png\", subgroup = \"raw-material\", order = \"a\", stack_size = 50, flags = { \"player-creation\" } },\n"
        "  { type = \"item\", name = \"custom-ore\" },\n"
        "  item(\"helper-item\", { icon = \"__base__/graphics/icons/iron-plate.png\" }),\n"
        "})\n", encoding="utf-8"
    )
    (prototypes / "recipes.lua").write_text(
        "data:extend({\n"
        "  { type = \"recipe\", name = \"iron-gear-recipe\", icon = \"__base__/graphics/icons/iron-plate.png\",\n"
        "    ingredients = { { type = \"item\", name = \"iron-plate\", amount = 1 } },\n"
        "    results = { { type = \"item\", name = \"iron-gear\", amount = 1 } } },\n"
        "})\n", encoding="utf-8"
    )
    return folder


@test("i18n: JSON language files provide French and English")
def test_i18n_json_languages():
    from .core.i18n import TranslationManager, default_translation_folder

    folder = default_translation_folder()
    english_keys = set(json.loads((folder / "en.json").read_text(encoding="utf-8")))
    french_keys = set(json.loads((folder / "fr.json").read_text(encoding="utf-8")))
    assert english_keys == french_keys
    english = TranslationManager("en")
    french = TranslationManager("fr")
    assert set(english.available_languages) == {"en", "fr"}
    assert english.tr("dashboard.settings") == "Settings"
    assert french.tr("dashboard.settings") == "Paramètres"
    assert french.tr("dashboard.projects_path", path="/tmp/mods") == "Projets : /tmp/mods"
    assert french.tr("missing.key") == "missing.key"
    with workspace() as tmp:
        (tmp / "en.json").write_text(
            json.dumps({"hello": "Hello", "only_english": "Fallback"}), encoding="utf-8"
        )
        (tmp / "fr.json").write_text(
            json.dumps({"hello": "Bonjour"}), encoding="utf-8"
        )
        custom = TranslationManager("fr", tmp)
        assert custom.tr("hello") == "Bonjour"
        assert custom.tr("only_english") == "Fallback"


@test("preferences: Factorio data folder is persisted")
def test_preferences_persistence():
    with workspace() as tmp:
        path = tmp / "config" / "settings.json"
        preferences = StudioPreferences(factorio_data_folder="/opt/factorio/data", language="fr")
        preferences.save(path)
        loaded = StudioPreferences.load(path)
        assert loaded.factorio_data_folder == "/opt/factorio/data"
        assert loaded.language == "fr"


@test("visual lists: recipe and technology entries round-trip")
def test_visual_list_entries():
    from .core.visual import (
        add_visual_entry,
        format_visual_entries,
        move_visual_entry,
        parse_visual_entries,
    )

    entries = parse_visual_entries("ingredients", "iron-plate:2")
    assert entries == [{"name": "iron-plate", "amount": 2, "raw": ""}]
    assert add_visual_entry(entries, "amounts", "copper-plate", 3)
    assert not add_visual_entry(entries, "amounts", "iron-plate", 4)
    assert format_visual_entries("ingredients", entries) == "iron-plate:4, copper-plate:3"
    move_visual_entry(entries, 0, 1)
    assert format_visual_entries("ingredients", entries) == "copper-plate:3, iron-plate:4"
    assert parse_visual_entries("prerequisites", "engineering, logistics")[1]["name"] == "logistics"
    effects = parse_visual_entries(
        "effects",
        'unlock-recipe:gear, { type = "unlock-quality", quality = "rare", amount = 1 }',
    )
    assert effects[0]["name"] == "gear"
    assert "unlock-quality" in format_visual_entries("effects", effects)


@test("snippets: Lua library renders and appends without data loss")
def test_lua_snippet_library():
    from .core.snippets import (
        append_snippet,
        get_snippet,
        get_snippets,
        render_snippet,
        snippet_categories,
    )

    assert len(snippet_categories()) >= 4
    assert get_snippets("Monstres")
    snippet = get_snippet("enemy-loot")
    rendered = render_snippet(snippet, "small-biter", "my-mod")
    assert 'data.raw["unit"]["small-biter"]' in rendered
    assert 'item = "my-mod-reward"' in rendered
    combined = append_snippet("-- existing code", rendered)
    assert combined.startswith("-- existing code\n\n")
    assert "small-biter" in combined


@test("themes: four palettes and theme preference persist")
def test_theme_palettes_and_preferences():
    from .core.themes import THEME_ORDER, THEMES, normalize_theme, theme_colors

    assert set(THEME_ORDER) == {
        "dark", "light", "dark-high-contrast", "light-high-contrast",
    }
    assert set(THEMES) == set(THEME_ORDER)
    for theme_id in THEME_ORDER:
        colors = theme_colors(theme_id)
        assert colors["background"].startswith("#")
        assert colors["syntax_keyword"].startswith("#")
    assert normalize_theme("missing") == "dark"
    with workspace() as tmp:
        path = tmp / "settings.json"
        preferences = StudioPreferences(theme="light-high-contrast")
        preferences.save(path)
        loaded = StudioPreferences.load(path)
        assert loaded.theme == "light-high-contrast"
        assert json.loads(path.read_text(encoding="utf-8"))["theme"] == "light-high-contrast"
        loaded.theme = "not-a-theme"
        loaded.save(path)
        assert loaded.theme == "dark"


@test("factorio assets: index finds prototypes and icons without nested products")
def test_factorio_asset_index():
    with workspace() as tmp:
        folder = make_factorio_data(tmp)
        assets = FactorioAssetIndex(folder).scan()
        by_name = {asset.name: asset for asset in assets}
        assert {"iron-plate", "custom-ore", "helper-item", "iron-gear-recipe"} <= set(by_name)
        assert "iron-gear" not in by_name, "nested recipe result became a prototype"
        assert by_name["iron-plate"].icon_path.name == "iron-plate.png"
        assert by_name["custom-ore"].icon_path.name == "custom-ore.png"
        assert by_name["helper-item"].asset_type == "item"
        try:
            FactorioAssetIndex(tmp / "missing").scan()
        except ValueError:
            pass
        else:
            raise AssertionError("missing Factorio folder accepted")


@test("crafting: base categories, project options and hand crafting")
def test_crafting_categories_and_hand_crafting():
    from .core.crafting import (
        add_project_crafting_category,
        crafting_category_options,
        scan_base_crafting_categories,
    )
    from .core.project import ModProject

    with workspace() as tmp:
        factorio = tmp / "factorio"
        prototypes = factorio / "data" / "base" / "prototypes"
        prototypes.mkdir(parents=True)
        (prototypes / "recipe-category.lua").write_text(
            "data:extend({\n"
            "  { type = \"recipe-category\", name = \"crafting\" },\n"
            "  { type = \"recipe-category\", name = \"advanced-crafting\" },\n"
            "})\n",
            encoding="utf-8",
        )
        (prototypes / "recipes.lua").write_text(
            "data:extend({ { type = \"recipe\", name = \"r\", category = \"advanced-crafting\" } })\n",
            encoding="utf-8",
        )
        (prototypes / "entities.lua").write_text(
            "data:extend({ { type = \"assembling-machine\", name = \"m\", "
            "crafting_categories = { \"mining\" } } })\n",
            encoding="utf-8",
        )
        base = scan_base_crafting_categories(factorio)
        assert base[:2] == ["crafting", "advanced-crafting"]
        assert "mining" in base
        project = create_project(tmp / "projects", "demo")
        preferences = StudioPreferences(factorio_data_folder=str(factorio))
        options = crafting_category_options(project, preferences)
        assert options[:len(base)] == base
        add_project_crafting_category(project, "my-machine")
        loaded = ModProject.load(project.path)
        assert loaded.crafting_categories == ["my-machine"]
        options = crafting_category_options(loaded, preferences)
        assert options[:len(base)] == base
        assert options[-1] == "my-machine"
        create_asset(
            project, "recipe", "hand-recipe",
            config={"category": "my-machine", "hand_crafting": True},
        )
        create_asset(
            project, "entity", "factory",
            config={"craft_category": ["my-machine"]},
        )
        lua = project.data_lua_path.read_text(encoding="utf-8")
        assert 'type = "recipe-category", name = "my-machine"' in lua
        assert 'data.raw[controller_type]' in lua
        assert 'table.insert(controller.crafting_categories, "my-machine")' in lua
        assert 'crafting_categories = { "my-machine" }' in lua
        assert "hand_crafting =" not in lua


@test("factorio assets: base item templates and persistent cache")
def test_base_item_template_and_cache():
    from .core.base_templates import create_base_item_template

    with workspace() as tmp:
        folder = make_factorio_data(tmp)
        cache = tmp / "factorio-cache.json"
        first = FactorioAssetIndex(folder, cache_path=cache)
        assets = first.scan()
        iron = next(asset for asset in assets if asset.name == "iron-plate")
        assert iron.config["subgroup"] == "raw-material"
        assert iron.config["stack_size"] == 50
        assert cache.is_file()
        project = create_project(tmp / "projects", "template-mod")
        template = create_base_item_template(project, iron, "copper-plate")
        assert template.config["order"] == "a"
        assert (project.path / template.icon_path).is_file()
        create_asset(
            project, "item", "copper-plate", icon_path=template.icon_path,
            config=template.config,
        )
        assert "flags = { \"player-creation\" }" in data_lua(project)

        FactorioAssetIndex.clear_memory_cache()
        second = FactorioAssetIndex(folder, cache_path=cache)
        def unexpected_parse(path):
            raise AssertionError(f"cache miss while parsing {path}")
        second._parse_lua = unexpected_parse
        cached = second.scan()
        assert {asset.name for asset in cached} >= {"iron-plate", "custom-ore"}

        (folder / "data" / "base" / "prototypes" / "extra.lua").write_text(
            "data:extend({\n"
            "  { type = \"item\", name = \"new-ore\" },\n"
            "})\n",
            encoding="utf-8",
        )
        refreshed = FactorioAssetIndex(folder, cache_path=cache).scan()
        assert "new-ore" in {asset.name for asset in refreshed}
        cache.write_text("[]", encoding="utf-8")
        FactorioAssetIndex.clear_memory_cache()
        recovered = FactorioAssetIndex(folder, cache_path=cache).scan()
        assert "new-ore" in {asset.name for asset in recovered}


@test("factorio assets: base templates convert every form field kind")
def test_base_asset_template_form_conversion():
    from .core.base_templates import create_base_asset_template
    from .core.fieldspec import build_config, config_to_values
    from .core.prototype_config import config_from_lua

    recipe = config_from_lua(
        '{ type = "recipe", name = "gear", category = "advanced-crafting", '
        'energy_required = 2.5, enabled = true, '
        'ingredients = { { type = "item", name = "iron-plate", amount = 2 } }, '
        'results = { { type = "item", name = "gear", amount = 1 } } }'
    )
    assert recipe["ingredients"] == [("iron-plate", 2)]
    recipe_values = config_to_values("recipe", recipe)
    assert recipe_values["ingredients"] == "iron-plate:2"
    assert recipe_values["results"] == "gear:1"
    assert build_config("recipe", recipe_values)["energy"] == 2.5

    technology = config_from_lua(
        '{ type = "technology", name = "tech", prerequisites = { "engineering" }, '
        'unit = { count = 120, time = 45, ingredients = { '
        '{ type = "item", name = "science-pack-0", amount = 2 } } }, '
        'effects = { { type = "unlock-recipe", recipe = "gear" } } }'
    )
    technology_values = config_to_values("technology", technology)
    assert technology_values["prerequisites"] == "engineering"
    assert technology_values["unit_ingredients"] == "science-pack-0:2"
    assert technology_values["effects"] == "unlock-recipe:gear"
    assert build_config("technology", technology_values)["unit_count"] == 120

    localized = config_from_lua(
        '{ type = "item", name = "localized", localised_name = "Localized item", '
        'localised_description = "A useful description" }'
    )
    assert localized["locale_name"] == "Localized item"
    assert localized["description"] == "A useful description"
    raw_effects = config_from_lua(
        '{ type = "technology", name = "raw-effects", effects = { '
        '{ type = "unlock-quality", quality = "rare", amount = 1 } } }'
    )
    raw_values = config_to_values("technology", raw_effects)
    assert "unlock-quality" in raw_values["effects"]
    assert len(build_config("technology", raw_values)["effects"]) == 1

    entity = config_from_lua(
        '{ type = "assembling-machine", name = "assembler", '
        'crafting_categories = { "crafting", "advanced-crafting" }, '
        'crafting_speed = 1.5, energy_usage = "90kW", '
        'collision_box = { { -1, -2 }, { 1, 2 } } }'
    )
    assert entity["entity_type"] == "assembling-machine"
    assert entity["width_tiles"] == 2.0
    assert entity["height_tiles"] == 4.0
    entity_values = config_to_values("entity", entity)
    assert entity_values["craft_category"] == "crafting, advanced-crafting"

    enemy = config_from_lua(
        '{ type = "unit", name = "biter", max_health = 80, '
        'attack_parameters = { range = 0.7, cooldown = 40, ammo_type = { action = { '
        'action_delivery = { target_effects = { { type = "damage", '
        'damage = { type = "physical", amount = 9 } } } } } } } }'
    )
    assert enemy["attack_damage"] == 9
    assert enemy["attack_range"] == 0.7

    with workspace() as tmp:
        folder = make_factorio_data(tmp)
        recipe_asset = next(
            asset for asset in FactorioAssetIndex(folder, use_cache=False).scan()
            if asset.asset_type == "recipe"
        )
        project = create_project(tmp / "projects", "template-project")
        template = create_base_asset_template(
            project, recipe_asset, "custom-recipe", asset_type="recipe"
        )
        assert template.config["ingredients"] == [("iron-plate", 1)]
        assert (project.path / template.icon_path).is_file()


@test("guide: integrated guide is bilingual")
def test_integrated_guide_content():
    from .core.guide import guide_sections

    french = guide_sections("fr")
    english = guide_sections("en")
    assert [section["id"] for section in french] == [section["id"] for section in english]
    assert len(french) >= 5
    assert french[0]["title"] == "Commencer"
    assert "template" in french[1]["content"].lower()
    assert "Getting started" == english[0]["title"]


@test("ui: application Settings saves the Factorio data folder", ui=True)
async def ui_application_preferences():
    from .legacy.preferences import PreferencesScreen
    with workspace() as tmp:
        projects = tmp / "projects"
        create_project(projects, "test-mod")
        settings_path = tmp / "settings.json"
        app = FactorioModStudioApp(projects_root=projects, settings_path=settings_path)
        async with run_app(app, size=(120, 45)) as pilot:
            await click_tool(pilot, "#app-settings-btn")
            await pilot.pause()
            assert isinstance(app.screen, PreferencesScreen)
            app.screen.query_one("#preferences-folder", Input).value = "/opt/factorio/data"
            await click_tool(pilot, "#preferences-save")
            await pilot.pause()
            assert isinstance(app.screen, DashboardScreen)
            assert app.preferences.factorio_data_folder == "/opt/factorio/data"
            assert json.loads(settings_path.read_text())["factorio_data_folder"] == "/opt/factorio/data"


@test("ui: base asset browser shows an icon and fills recipe ingredients", ui=True)
async def ui_base_asset_browser():
    from .legacy.base_assets import BaseAssetBrowserScreen
    with workspace() as tmp:
        folder = make_factorio_data(tmp)
        projects = tmp / "projects"
        create_project(projects, "test-mod")
        app = FactorioModStudioApp(
            projects_root=projects, settings_path=tmp / "settings.json"
        )
        app.update_preferences(factorio_data_folder=str(folder))
        async with run_app(app, size=(120, 45)) as pilot:
            card = app.screen.query(ProjectCard).first()
            title = card.query_one(".card-title")
            title.scroll_visible(animate=False)
            await pilot.click(title, offset=(0, 0))
            await pilot.pause()
            await click_tool(pilot, "#add-asset-btn")
            await pilot.pause()
            app.screen.query_one("#aa-type", Select).value = "recipe"
            await pilot.pause()
            await pilot.pause()
            await click_tool(pilot, "#aa-base-assets")
            await pilot.pause()
            assert isinstance(app.screen, BaseAssetBrowserScreen)
            app.screen.query_one("#base-search", Input).value = "iron"
            await pilot.pause()
            await pilot.pause()
            options = app.screen.query_one("#base-list", OptionList)
            assert options.option_count == 1
            options.highlighted = 0
            options.action_select()
            await pilot.pause()
            assert app.screen.selected_asset.name == "iron-plate"
            rendered = app.screen.query_one("#base-preview", Static).render()
            assert "iron-plate" in getattr(rendered, "plain", str(rendered))
            await click_tool(pilot, "#base-use")
            await pilot.pause()
            assert isinstance(app.screen, AddAssetScreen)
            assert "iron-plate:1" in app.screen.query_one("#tf-ingredients", Input).value


# ---------------------------------------------------------------------------
# PySide6 interface tests
# ---------------------------------------------------------------------------

from . import test_pyside as _pyside_tests

QT_AVAILABLE = _pyside_tests.PYSIDE_AVAILABLE

for _method_name in _pyside_tests.PYSIDE_TEST_METHODS:
    def _run_pyside_test(method_name=_method_name):
        _pyside_tests.run_pyside_test(method_name)

    _label = _method_name[5:].replace("_", " ")
    test(f"pyside: {_label}", qt=True)(_run_pyside_test)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def terminal_command(terminal: str, args: list[str]) -> list[str]:
    """Build the command to run `args` in a new window of `terminal`."""
    if "gnome-terminal" in terminal:
        return [terminal, "--"] + args
    return [terminal, "-e"] + args


def _find_terminal():
    """Return (name, prefix) of an available terminal emulator, or None."""
    for term in [os.environ.get("TERMINAL"), "konsole", "xterm"]:
        if term and shutil.which(term):
            return term, ([term, "--"] if "gnome-terminal" in term else [term, "-e"])
    return None


def _print_new_results(path: str, offset: int) -> int:
    """Print complete new JSONL result lines with colors; return new offset.

    Incomplete last lines (still being written by the child) are skipped
    and will be picked up on the next call.
    """
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            if offset > size:
                # The child (or a test) truncated the shared file.  An offset
                # beyond EOF would otherwise skip every subsequent result.
                offset = 0
            f.seek(offset)
            data = f.read()
            new_offset = f.tell()
    except OSError:
        return offset
    if not data:
        return offset
    if not data.endswith(b"\n"):
        last_nl = data.rfind(b"\n")
        if last_nl == -1:
            return offset
        data = data[: last_nl + 1]
        new_offset = offset + len(data)
    for raw in data.splitlines():
        try:
            entry = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        status = entry.get("status", "")
        name = entry.get("name", "")
        if status == "PASS":
            print(f"  {_color('[PASS]', '32')} {name}", flush=True)
        elif status == "FAIL":
            print(f"  {_color('[FAIL]', '31')} {name}: {entry.get('detail', '')}", flush=True)
        elif status == "SKIP":
            print(f"  {_color('[SKIP]', '33')} {name}: {entry.get('detail', '')}", flush=True)
        else:
            print(f"  {_color('[RUN]', '33')} {name}", flush=True)
    return new_offset


def _try_launch_live_window():
    """Open the live suite in a separate terminal window and wait for it.

    Returns the child exit code, or None to fall back to running live in
    the current terminal (no terminal emulator available / spawn failed).
    """
    found = _find_terminal()
    if not found:
        print("Aucun terminal (konsole/xterm) trouvé : mode live dans ce terminal.")
        return None
    term, _ = found
    args = ["--live"]
    if "--verbose" in sys.argv or "-v" in sys.argv:
        args.append("--verbose")
    cmd = terminal_command(term, [sys.executable, "-m", "factorio_mod_studio.test_all"] + args)
    env = os.environ.copy()
    env["FMS_LIVE_CHILD"] = "1"  # prevent the child from spawning another window
    results_file = tempfile.NamedTemporaryFile(
        prefix="fms-live-", suffix=".jsonl", delete=False
    )
    results_path = results_file.name
    results_file.close()
    env["FMS_RESULTS_FILE"] = results_path
    print(f"Ouverture d'une fenêtre séparée pour le mode live ({term})…")
    print("Résultats en temps réel dans cette fenêtre :")
    try:
        process = subprocess.Popen(cmd, env=env)
    except OSError as exc:
        print(f"Impossible d'ouvrir la fenêtre ({exc}) : mode live dans ce terminal.")
        try:
            os.unlink(results_path)
        except OSError:
            pass
        return None
    offset = 0
    try:
        while process.poll() is None:
            offset = _print_new_results(results_path, offset)
            time.sleep(0.2)
        _print_new_results(results_path, offset)  # drain remaining lines
    except KeyboardInterrupt:
        process.terminate()
        process.wait()
        return 130
    finally:
        try:
            os.unlink(results_path)
        except OSError:
            pass
    return process.returncode


def main() -> int:
    global LIVE
    LIVE = "--live" in sys.argv
    if LIVE and not os.environ.get("FMS_LIVE_CHILD"):
        code = _try_launch_live_window()
        if code is not None:
            return code
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    if LIVE:
        # The parent created and owns the shared file; do not truncate it
        # after the parent has started consuming results.
        reset_results(clear_file=False)
    passed = failed = skipped = 0
    failures = []
    current_category = None

    print("Factorio Mod Studio — full test suite")
    if LIVE:
        print("(mode live : interfaces visibles si possible + résultats colorés)")
    if not UI_AVAILABLE:
        print("(textual not installed: legacy UI tests will be skipped)")
    if not QT_AVAILABLE:
        print("(PySide6 not installed: Qt tests will be skipped)")
    if UI_AVAILABLE and not LUA_HIGHLIGHT_AVAILABLE:
        print("(tree-sitter/tree-sitter-lua not installed: "
              "Lua highlighting tests will be skipped)")
    print("=" * 60)

    for name, func, ui, lua, qt in TESTS:
        category, label = name.split(": ", 1)
        if category != current_category:
            current_category = category
            print(f"\n[{category.upper()}]")
        if ui and not UI_AVAILABLE:
            skipped += 1
            print(f"  {_color('[SKIP]', '33')} {label} (textual is not installed)")
            continue
        if lua and not LUA_HIGHLIGHT_AVAILABLE:
            skipped += 1
            print(f"  {_color('[SKIP]', '33')} {label} "
                  "(install tree-sitter and tree-sitter-lua to enable it)")
            continue
        if qt and not QT_AVAILABLE:
            skipped += 1
            print(f"  {_color('[SKIP]', '33')} {label} (PySide6 is not installed)")
            continue
        if LIVE:
            report_run(name)
        try:
            if inspect.iscoroutinefunction(func):
                asyncio.run(func())
            else:
                func()
        except unittest.SkipTest as exc:
            skipped += 1
            if LIVE:
                report_skip(name, str(exc))
            print(f"  {_color('[SKIP]', '33')} {label}: {exc}")
        except Exception as exc:
            failed += 1
            failures.append((name, exc, traceback.format_exc()))
            if LIVE:
                report_fail(name, f"{type(exc).__name__}: {exc}")
            print(f"  {_color('[FAIL]', '31')} {label}: {type(exc).__name__}: {exc}")
        else:
            passed += 1
            if LIVE:
                report_pass(name)
            print(f"  {_color('[PASS]', '32')} {label}")

    print("\n" + "=" * 60)
    print(f"RESULT: {passed} passed, {failed} failed, {skipped} skipped "
          f"out of {len(TESTS)} tests")
    print("=" * 60)

    if failures:
        print("\nFailed tests:")
        for name, exc, tb in failures:
            print(f"\n  {_color('✗', '31')} {name}")
            print(f"    {type(exc).__name__}: {exc}")
            if verbose:
                print(tb)
        if not verbose:
            print("\nRe-run with --verbose for full tracebacks.")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
