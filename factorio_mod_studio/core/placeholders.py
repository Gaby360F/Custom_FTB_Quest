"""Generate Minecraft-style placeholder textures.

Factorio requires an icon for every item and a picture for every entity.
When the user provides no image, we generate a valid PNG placeholder with
a purple/black checkerboard (the classic "missing texture" look) so the
generated mod still loads in the game. Entity pictures and icons are
generated per asset, sized from the construction size in tiles
(1 tile = 32 px). Animation placeholders contain several horizontal
frames with alternating checker phase so machines visibly "work".
Pure standard library: no PIL.
"""

import struct
import zlib
from pathlib import Path

ICON_PLACEHOLDER_SIZE = 32
ENTITY_PLACEHOLDER_SIZE = 64
PIXELS_PER_TILE = 32
CHECKER_BLOCK = 8
PURPLE = (192, 0, 192)
BLACK = (0, 0, 0)

ICON_PLACEHOLDER_PATH = "graphics/icons/placeholder.png"


def placeholder_png_bytes(
    width: int,
    height: int | None = None,
    block: int = CHECKER_BLOCK,
    frames: int = 1,
) -> bytes:
    """Return a PNG checkerboard of `frames` horizontal frames.

    Each frame alternates the checker phase so a multi-frame image
    looks animated when played by Factorio.
    """
    height = height or width
    total_width = width * frames
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(total_width):
            frame_index = x // width
            purple = ((x // block) + (y // block) + frame_index) % 2 == 0
            row.extend(PURPLE if purple else BLACK)
        rows.append(b"\x00" + bytes(row))
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", total_width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _ensure(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)


def ensure_icon_placeholder(project_path: Path) -> str:
    """Shared 32x32 icon placeholder for items and other small assets."""
    _ensure(
        Path(project_path) / ICON_PLACEHOLDER_PATH,
        placeholder_png_bytes(ICON_PLACEHOLDER_SIZE),
    )
    return ICON_PLACEHOLDER_PATH


def ensure_entity_picture_placeholder(
    project_path: Path, asset_name: str, width_px: int, height_px: int
) -> str:
    """Per-asset entity picture placeholder sized to the construction."""
    rel = f"graphics/entities/{asset_name}-placeholder.png"
    _ensure(Path(project_path) / rel, placeholder_png_bytes(width_px, height_px))
    return rel


def ensure_entity_icon_placeholder(
    project_path: Path, asset_name: str, size_px: int
) -> str:
    """Per-asset entity icon placeholder, resized to the construction."""
    rel = f"graphics/icons/{asset_name}-placeholder.png"
    _ensure(Path(project_path) / rel, placeholder_png_bytes(size_px))
    return rel


def ensure_entity_animation_placeholder(
    project_path: Path,
    asset_name: str,
    frame_width: int,
    frame_height: int,
    frames: int = 2,
) -> str:
    """Per-asset animation placeholder: `frames` frames side by side."""
    rel = f"graphics/entities/{asset_name}-animation.png"
    _ensure(
        Path(project_path) / rel,
        placeholder_png_bytes(frame_width, frame_height, frames=frames),
    )
    return rel
