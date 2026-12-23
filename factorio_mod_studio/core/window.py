"""Helpers to open commands in a separate terminal window."""

import os
import shutil


def find_terminal():
    """Return the name of an available terminal emulator, or None."""
    for term in [os.environ.get("TERMINAL"), "konsole", "xterm"]:
        if term and shutil.which(term):
            return term
    return None


def terminal_command(terminal: str, args: list[str]) -> list[str]:
    """Build the command to run `args` in a new window of `terminal`."""
    if "gnome-terminal" in terminal:
        return [terminal, "--"] + args
    return [terminal, "-e"] + args
