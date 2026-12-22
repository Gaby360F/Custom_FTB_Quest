"""Persistent application preferences (not the mod's settings.lua)."""

from dataclasses import dataclass
import json
import os
from pathlib import Path


@dataclass
class StudioPreferences:
    factorio_data_folder: str = ""
    language: str = "en"

    @classmethod
    def load(cls, path: Path) -> "StudioPreferences":
        path = Path(path)
        if not path.is_file():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        return cls(
            factorio_data_folder=str(data.get("factorio_data_folder", "")),
            language=str(data.get("language") or "en"),
        )

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({
                "factorio_data_folder": self.factorio_data_folder,
                "language": self.language,
            }, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def default_preferences_path() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home).expanduser() if config_home else Path.home() / ".config"
    return base / "factorio-mod-studio" / "settings.json"
