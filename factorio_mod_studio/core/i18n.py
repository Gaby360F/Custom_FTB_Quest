"""JSON-based translations for the Factorio Mod Studio interface."""

import json
from pathlib import Path


LANGUAGE_NAMES = {"en": "English", "fr": "Français"}


def default_translation_folder() -> Path:
    return Path(__file__).parent.parent / "i18n"


class TranslationManager:
    def __init__(self, language: str = "en", folder: str | Path | None = None):
        self.folder = Path(folder) if folder is not None else default_translation_folder()
        self._cache: dict[str, dict[str, str]] = {}
        self.language = "en"
        self._messages: dict[str, str] = {}
        self._fallback: dict[str, str] = {}
        self.set_language(language)

    @property
    def available_languages(self) -> list[str]:
        if not self.folder.is_dir():
            return []
        return sorted(path.stem for path in self.folder.glob("*.json") if path.is_file())

    def _load(self, language: str) -> dict[str, str]:
        if language in self._cache:
            return self._cache[language]
        path = self.folder / f"{language}.json"
        if not path.is_file():
            raise ValueError(f"Fichier de traduction introuvable : {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"Traduction JSON invalide : {path}: {error}") from error
        if not isinstance(data, dict) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in data.items()
        ):
            raise ValueError(f"La traduction doit être un objet JSON de chaînes : {path}")
        self._cache[language] = data
        return data

    def set_language(self, language: str) -> None:
        available = self.available_languages
        if language not in available:
            if "en" in available:
                language = "en"
            elif available:
                language = available[0]
            else:
                raise ValueError(f"Aucune traduction JSON dans {self.folder}")
        self.language = language
        self._messages = self._load(language)
        self._fallback = self._load("en") if language != "en" and "en" in available else {}

    def tr(self, key: str, **values) -> str:
        text = self._messages.get(key, self._fallback.get(key, key))
        return text.format(**values) if values else text

    def translate(self, key: str, **values) -> str:
        return self.tr(key, **values)
