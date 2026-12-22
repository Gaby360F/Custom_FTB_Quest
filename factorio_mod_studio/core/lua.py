"""Small Lua syntax checks used before Factorio loads a mod.

If ``luac`` is installed it is used for a real syntax check.  The fallback
scanner deliberately handles strings and comments so generated Lua does not
produce false positives when braces appear inside quoted text.
"""

import shutil
import subprocess
from pathlib import Path

from .issues import Issue
from .project import ModProject


LUA_FILES = ("data.lua", "data-final-fixes.lua", "settings.lua")


def syntax_errors(text: str) -> list[str]:
    """Return human-readable delimiter/string errors for a Lua snippet."""
    errors: list[str] = []
    stack: list[tuple[str, int]] = []
    pairs = {"}": "{", ")": "(", "]": "["}
    state = "normal"
    quote = ""
    line = 1
    i = 0
    length = len(text)
    while i < length:
        char = text[i]
        next_char = text[i + 1] if i + 1 < length else ""
        if char == "\n":
            line += 1
        if state == "line_comment":
            if char == "\n":
                state = "normal"
            i += 1
            continue
        if state == "block_comment":
            if char == "]" and next_char == "]":
                state = "normal"
                i += 2
            else:
                i += 1
            continue
        if state == "long_string":
            if char == "]" and next_char == "]":
                state = "normal"
                i += 2
            else:
                i += 1
            continue
        if state == "string":
            if char == "\\":
                i += 2
                continue
            if char == quote:
                state = "normal"
            elif char == "\n":
                errors.append(f"line {line}: unterminated string")
                state = "normal"
            i += 1
            continue

        if char == "-" and next_char == "-":
            if (i + 3 < length and text[i + 2] == "["
                    and text[i + 3] == "["):
                state = "block_comment"
                i += 4
            else:
                state = "line_comment"
                i += 2
            continue
        if char in ("'", '"'):
            state = "string"
            quote = char
            i += 1
            continue
        if char == "[" and next_char == "[":
            state = "long_string"
            i += 2
            continue
        if char in "{([":
            stack.append((char, line))
        elif char in "})]":
            if not stack or stack[-1][0] != pairs[char]:
                errors.append(f"line {line}: unexpected '{char}'")
            else:
                stack.pop()
        i += 1

    if state == "string":
        errors.append(f"line {line}: unterminated string")
    elif state in ("long_string", "block_comment"):
        errors.append(f"line {line}: unterminated {state.replace('_', ' ')}")
    for opening, opening_line in stack:
        errors.append(f"line {opening_line}: unclosed '{opening}'")
    return errors


def check_lua_text(filename: str, text: str) -> list[Issue]:
    return [
        Issue("error", filename, message)
        for message in syntax_errors(text)
    ]


def lint_lua_files(project: ModProject, luac_path: str | None = None) -> list[Issue]:
    """Lint the standard Lua files, using luac when it is available."""
    issues: list[Issue] = []
    luac = luac_path or shutil.which("luac")
    filenames = list(LUA_FILES)
    if project.custom_code and project.custom_data_module:
        custom_filename = project.custom_data_module + ".lua"
        if custom_filename not in filenames:
            filenames.append(custom_filename)
    for filename in filenames:
        path = project.path / filename
        if not path.is_file():
            severity = "error" if filename == "data.lua" else "warning"
            issues.append(Issue(severity, filename, "file is missing"))
            continue
        if luac:
            try:
                result = subprocess.run(
                    [luac, "-p", str(path)],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                issues.append(Issue("warning", filename, f"luac could not run: {exc}"))
                continue
            if result.returncode:
                detail = (result.stderr or result.stdout).strip()
                issues.append(Issue("error", filename, detail or "luac syntax error"))
        else:
            issues.extend(check_lua_text(filename, path.read_text(encoding="utf-8")))
    if not luac:
        issues.append(Issue(
            "warning", "lua",
            "luac is not installed; basic delimiter/string syntax check used",
        ))
    return issues
