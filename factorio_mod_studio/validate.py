"""Validate a mod project's assets the way Factorio will load them.

Usage (from the repository root):
    python -m factorio_mod_studio.validate <project_folder>

Checks textures (icons), pictures and animation sprite sheets, and the
machine interface (icon + picture + crafting categories). Prints a report
and exits with code 1 if any error is found.
"""

import sys
from pathlib import Path

from .core.project import ModProject
from .core.validator import validate_project


def _color(text: str, code: str) -> str:
    if sys.stdout.isatty():
        return f"\033[{code}m{text}\033[0m"
    return text


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python -m factorio_mod_studio.validate <project_folder>")
        return 2
    project = ModProject.load(Path(sys.argv[1]))
    if project is None:
        print(f"Not a Factorio Mod Studio project: {sys.argv[1]}")
        return 2

    issues = validate_project(project)
    errors = 0
    for issue in issues:
        if issue.severity == "error":
            errors += 1
            print(f"  {_color('[ERROR]', '31')} {issue.asset}: {issue.message}")
        elif issue.severity == "warning":
            print(f"  {_color('[WARN]', '33')} {issue.asset}: {issue.message}")
        else:
            print(f"  {_color('[OK]', '32')} {issue.asset}: {issue.message}")
    print(f"{len(issues)} checks, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
