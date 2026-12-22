"""Import an existing Factorio mod as a full-custom Studio project.

The original data.lua is preserved verbatim in custom-data.lua.  The new
Studio data.lua only contains generated assets plus require("custom-data"),
so adding a Studio asset never deletes the imported Lua code.
"""

import json
from pathlib import Path
import shutil

from .locale import GENERATED_MARKER
from .project import (
    DATA_FINAL_FIXES_LUA,
    DATA_LUA_HEADER,
    SETTINGS_LUA,
    ModProject,
    sanitize_name,
)


IGNORE_PATTERNS = shutil.ignore_patterns(
    ".fms_project.json", ".git", "__pycache__", "*.pyc", "dist", ".DS_Store"
)


def _read_info(source: Path) -> dict:
    info_path = source / "info.json"
    if not info_path.is_file():
        raise ValueError(f"info.json introuvable dans {source}")
    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"info.json invalide : {exc}") from None
    if not isinstance(info, dict) or not info.get("name"):
        raise ValueError("info.json doit contenir un champ 'name'")
    return info


def _prepare_locale_files(project: ModProject, old_name: str) -> None:
    """Keep imported translations and give them the generated-file marker."""
    for path in project.path.glob("locale/*/*.cfg"):
        if path.stem == old_name and old_name != project.name:
            target = path.with_name(f"{project.name}.cfg")
            if not target.exists():
                path.rename(target)
                path = target
        text = path.read_text(encoding="utf-8")
        if GENERATED_MARKER not in text:
            path.write_text(GENERATED_MARKER + "\n" + text, encoding="utf-8")


def import_project(source: Path, projects_root: Path, name: str = "") -> ModProject:
    """Copy an existing mod into `projects_root` and return its project.

    The source is never modified.  A full-custom marker is stored in the
    project metadata so the generator knows to load the preserved Lua file.
    """
    source = Path(source).expanduser().resolve()
    if not source.is_dir():
        raise ValueError(f"Dossier source introuvable : {source}")
    info = _read_info(source)
    old_name = str(info["name"])
    project_name = sanitize_name(name.strip() or old_name)
    if not project_name:
        raise ValueError("Nom de projet invalide")
    projects_root = Path(projects_root).expanduser().resolve()
    destination = projects_root / project_name
    if destination.exists():
        raise ValueError(f"Le projet '{project_name}' existe déjà")
    if destination.is_relative_to(source):
        raise ValueError("Le dossier de destination ne peut pas être dans le mod source")

    projects_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, ignore=IGNORE_PATTERNS)

    info["name"] = project_name
    (destination / "info.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    original_data = destination / "data.lua"
    custom_code = original_data.is_file()
    custom_module = ""
    if custom_code:
        custom_module = "custom-data"
        custom_path = destination / f"{custom_module}.lua"
        if custom_path.exists():
            custom_module = "imported-custom-data"
            custom_path = destination / f"{custom_module}.lua"
        original_data.rename(custom_path)
        data_text = DATA_LUA_HEADER % {"name": project_name}
        data_text += f'require("{custom_module}")\n'
        original_data.write_text(data_text, encoding="utf-8")
    else:
        original_data.write_text(DATA_LUA_HEADER % {"name": project_name}, encoding="utf-8")

    final_fixes = destination / "data-final-fixes.lua"
    if not final_fixes.exists():
        final_fixes.write_text(
            DATA_FINAL_FIXES_LUA % {"name": project_name}, encoding="utf-8"
        )
    settings = destination / "settings.lua"
    if not settings.exists():
        settings.write_text(SETTINGS_LUA % {"name": project_name}, encoding="utf-8")

    project = ModProject(
        name=project_name,
        path=destination,
        title=info.get("title", project_name),
        author=info.get("author", ""),
        version=info.get("version", "0.0.1"),
        description=info.get("description", ""),
        factorio_version=info.get("factorio_version", "2.0"),
        custom_code=custom_code,
        custom_data_module=custom_module,
    )
    _prepare_locale_files(project, old_name)
    project.save_meta()
    project.regenerate_code()
    return project
