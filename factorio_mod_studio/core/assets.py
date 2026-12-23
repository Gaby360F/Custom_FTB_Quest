"""Asset detection for Factorio mod projects.

Scans project folders for images (PNG) and sounds (OGG) that can be
used as icons, entity graphics, etc.
"""

from pathlib import Path
from typing import Optional

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
SOUND_EXTENSIONS = {".ogg", ".wav", ".mp3"}

# Standard Factorio icon sizes
ICON_SIZES = {32, 64, 128}


class AssetDetector:
    """Detects usable assets in a mod project folder."""

    def __init__(self, project_path: Path):
        self.project_path = Path(project_path)

    def scan(self) -> list[dict]:
        """Scan all subfolders for images and sounds.

        Returns a list of detected assets with their relative paths,
        type, and suggested usage.
        """
        assets = []
        for ext_set, asset_type in [
            (IMAGE_EXTENSIONS, "image"),
            (SOUND_EXTENSIONS, "sound"),
        ]:
            for ext in ext_set:
                for filepath in self.project_path.rglob(f"*{ext}"):
                    rel_path = filepath.relative_to(self.project_path)
                    asset = {
                        "path": str(rel_path).replace("\\", "/"),
                        "absolute_path": str(filepath),
                        "type": asset_type,
                        "extension": ext,
                        "folder": str(rel_path.parent).replace("\\", "/"),
                        "filename": filepath.name,
                        "suggested_use": self._suggest_use(rel_path),
                    }
                    assets.append(asset)
        return sorted(assets, key=lambda a: a["path"])

    def scan_images(self) -> list[dict]:
        return [a for a in self.scan() if a["type"] == "image"]

    def scan_sounds(self) -> list[dict]:
        return [a for a in self.scan() if a["type"] == "sound"]

    def get_images_in_folder(self, folder: str) -> list[dict]:
        folder_path = self.project_path / folder
        if not folder_path.exists():
            return []
        results = []
        for ext in IMAGE_EXTENSIONS:
            for filepath in folder_path.glob(f"*{ext}"):
                rel = filepath.relative_to(self.project_path)
                results.append({
                    "path": str(rel).replace("\\", "/"),
                    "filename": filepath.name,
                })
        return results

    def _suggest_use(self, rel_path: Path) -> str:
        """Suggest how an asset should be used based on its location."""
        parts = rel_path.parts
        folder_str = str(rel_path.parent).lower()
        name_lower = rel_path.name.lower()

        if "icon" in folder_str or "icon" in name_lower:
            return "Item/Technology icon (32x32 or 64x64 recommended)"
        if "entit" in folder_str or "machine" in folder_str or "building" in folder_str:
            return "Entity/machine graphics"
        if "sound" in folder_str or rel_path.suffix in SOUND_EXTENSIONS:
            return "Sound effect"
        if "fluid" in folder_str or "tile" in folder_str:
            return "Fluid or tile graphics"
        return "General purpose image"

    def validate_icon_size(self, filepath: Path) -> Optional[tuple[int, int]]:
        """Try to read PNG dimensions. Returns (width, height) or None."""
        try:
            with open(filepath, "rb") as f:
                data = f.read(33)
            if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
                width = int.from_bytes(data[16:20], "big")
                height = int.from_bytes(data[20:24], "big")
                return (width, height)
        except Exception:
            pass
        return None


def get_factorio_path_for_asset(project_name: str, rel_path: str) -> str:
    """Convert a relative asset path to a Factorio __mod-name__/path format."""
    return f"__{project_name}/{_rel_path_safe(rel_path)}"


def _rel_path_safe(rel_path: str) -> str:
    return rel_path.replace("\\", "/")
