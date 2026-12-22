"""Safe project backups and restores.

Backups are ZIP files containing the complete project, including Studio
metadata.  Restoring over an existing project always creates a safety backup
first, and archive paths are checked to prevent zip-slip extraction.
"""

from datetime import datetime
import os
from pathlib import Path
import shutil
import tempfile
import uuid
import zipfile

from .project import ModProject


EXCLUDED_PARTS = {".git", "__pycache__", "backups", ".DS_Store"}


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def create_backup(project: ModProject, destination: Path | None = None,
                  reason: str = "manual") -> Path:
    """Create a complete ZIP backup and return its path."""
    destination = Path(destination) if destination else project.path.parent / "backups"
    destination = destination.expanduser()
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / f"{project.name}-{reason}-{_timestamp()}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(project.path.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(project.path)
            if any(part in EXCLUDED_PARTS for part in relative.parts):
                continue
            if path.suffix == ".pyc" or path.resolve() == archive.resolve():
                continue
            bundle.write(path, relative)
    return archive


def _checked_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    members = []
    for info in archive.infolist():
        path = Path(info.filename)
        if (path.is_absolute() or ".." in path.parts or not info.filename
                or "\\" in info.filename or path.drive):
            raise ValueError(f"Chemin dangereux dans la sauvegarde : {info.filename}")
        members.append(info)
    return members


def _extract(archive_path: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    destination_root = destination.resolve()
    with zipfile.ZipFile(archive_path) as bundle:
        for info in _checked_members(bundle):
            target = destination.joinpath(*Path(info.filename).parts)
            if destination_root not in target.resolve().parents and target.resolve() != destination_root:
                raise ValueError(f"Chemin dangereux dans la sauvegarde : {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(info) as source, open(target, "wb") as output:
                shutil.copyfileobj(source, output)


def _restore_new(project: ModProject, backup_path: Path,
                 destination: Path) -> Path:
    if destination.exists() and not destination.is_dir():
        raise ValueError(f"La destination n'est pas un dossier : {destination}")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError(f"La destination n'est pas vide : {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(
        prefix=".fms-restore-", dir=str(destination.parent)
    ))
    try:
        _extract(backup_path, temporary)
        if destination.exists():
            destination.rmdir()
        os.replace(temporary, destination)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return destination


def _restore_replace(project: ModProject, backup_path: Path) -> Path:
    # This safety backup is deliberately made before touching the project.
    create_backup(project, reason="before-restore")
    temporary = Path(tempfile.mkdtemp(
        prefix=".fms-restore-", dir=str(project.path.parent)
    ))
    previous = project.path.with_name(
        f".{project.path.name}-previous-{uuid.uuid4().hex}"
    )
    try:
        _extract(backup_path, temporary)
        os.replace(project.path, previous)
        try:
            os.replace(temporary, project.path)
        except Exception:
            os.replace(previous, project.path)
            raise
        shutil.rmtree(previous, ignore_errors=True)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return project.path


def restore_project(project: ModProject, backup_path: Path,
                    destination: Path | None = None,
                    replace: bool = False) -> Path:
    """Restore a backup to a new folder, or safely replace the project.

    With ``replace=True`` a safety backup of the current project is created
    first.  With ``replace=False`` the current project is never modified.
    """
    backup_path = Path(backup_path).expanduser()
    if not backup_path.is_file():
        raise ValueError(f"Sauvegarde introuvable : {backup_path}")
    if replace:
        if destination is not None:
            raise ValueError("Ne pas fournir de destination avec replace=True")
        return _restore_replace(project, backup_path)
    if destination is None:
        destination = project.path.parent / f"{project.name}-restored"
        if destination.exists():
            destination = project.path.parent / (
                f"{project.name}-restored-{_timestamp()}"
            )
    return _restore_new(project, backup_path, Path(destination).expanduser())
