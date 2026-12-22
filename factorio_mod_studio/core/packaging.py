"""Version, changelog and shareable ZIP export for mod projects."""

from datetime import date
import json
from pathlib import Path
import re
import zipfile

from .documentation import write_documentation
from .project import ModProject


EXCLUDED_NAMES = {
    ".fms_project.json", ".git", "__pycache__", "dist", ".DS_Store",
}


def bump_version(version: str, part: str = "patch") -> str:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise ValueError(f"Version invalide '{version}' (format x.y.z attendu)")
    major, minor, patch = (int(value) for value in match.groups())
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    elif part == "patch":
        patch += 1
    elif part not in ("none", ""):
        raise ValueError(f"Incrément inconnu : {part}")
    return f"{major}.{minor}.{patch}"


def update_project_version(project: ModProject, part: str = "patch") -> str:
    """Bump semantic version in both info.json and studio metadata."""
    new_version = bump_version(project.version, part)
    if new_version == project.version:
        return new_version
    info = json.loads(project.info_json_path.read_text(encoding="utf-8"))
    info["version"] = new_version
    project.info_json_path.write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    project.version = new_version
    project.save_meta()
    return new_version


def append_changelog(project: ModProject, entry: str, version: str | None = None,
                     release_date: str | None = None) -> Path:
    """Add a release entry at the top of CHANGELOG.md."""
    version = version or project.version
    release_date = release_date or date.today().isoformat()
    entry = entry.strip() or f"Version {version}"
    path = project.path / "CHANGELOG.md"
    block = f"## [{version}] - {release_date}\n\n- {entry}\n\n"
    if path.exists():
        current = path.read_text(encoding="utf-8")
    else:
        current = "# Changelog\n\n"
    heading = "# Changelog"
    if current.startswith(heading):
        remainder = current[len(heading):].lstrip("\n")
        current = f"{heading}\n\n{block}{remainder}"
    else:
        current = f"{heading}\n\n{block}{current}"
    path.write_text(current, encoding="utf-8")
    return path


def export_mod(project: ModProject, destination: Path | None = None,
               bump: str = "none", changelog_entry: str = "") -> Path:
    """Create a Factorio-ready ZIP and return its path.

    The ZIP contains a single top-level ``<mod-name>/`` folder, excludes
    studio metadata and caches, and includes generated documentation.
    """
    if bump and bump != "none":
        update_project_version(project, bump)
    if changelog_entry.strip():
        append_changelog(project, changelog_entry)
    write_documentation(project)
    destination = Path(destination) if destination else project.path.parent / "dist"
    destination = destination.expanduser()
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / f"{project.name}-{project.version}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(project.path.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(project.path)
            if any(part in EXCLUDED_NAMES for part in relative.parts):
                continue
            if path.suffix in (".pyc", ".zip"):
                continue
            bundle.write(path, Path(project.name) / relative)
    return archive
