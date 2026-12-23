"""Validated editing helpers for settings.lua and locale files."""

from .issues import Issue
from .lua import check_lua_text
from .locale import save_locale, validate_locale_text
from .project import ModProject


def read_settings(project: ModProject) -> str:
    path = project.path / "settings.lua"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def save_settings(project: ModProject, text: str) -> list[Issue]:
    """Validate settings.lua before writing it."""
    issues = check_lua_text("settings.lua", text)
    if any(issue.severity == "error" for issue in issues):
        return issues
    (project.path / "settings.lua").write_text(text, encoding="utf-8")
    return [Issue("ok", "settings.lua", "settings saved")]


def save_project_files(project: ModProject, settings_text: str | None = None,
                       locales: dict[str, str] | None = None) -> list[Issue]:
    """Validate every provided file before writing any of them."""
    locales = locales or {}
    issues: list[Issue] = []
    if settings_text is not None:
        issues.extend(check_lua_text("settings.lua", settings_text))
    for language, text in locales.items():
        issues.extend(validate_locale_text(project, text, language))
    if any(issue.severity == "error" for issue in issues):
        return issues
    if settings_text is not None:
        (project.path / "settings.lua").write_text(settings_text, encoding="utf-8")
        issues.append(Issue("ok", "settings.lua", "settings saved"))
    for language, text in locales.items():
        issues.extend(save_locale(project, language, text))
    return issues
