"""Generate Minecraft-style placeholder textures.

Factorio requires an icon for every item and a picture for every entity.
When the user provides no image, we generate a valid PNG placeholder with
a purple/black checkerboard (the classic "missing texture" look) so the
generated mod still loads in the game. Pure standard library: no PIL.
"""

import struct
import zlib
from pathlib import Path

ICON_PLACEHOLDER_SIZE = 32
ENTITY_PLACEHOLDER_SIZE = 64
CHECKER_BLOCK = 8
PURPLE = (192, 0, 192)
BLACK = (0, 0, 0)

ICON_PLACEHOLDER_PATH = "graphics/icons/placeholder.png"
ENTITY_PLACEHOLDER_PATH = "graphics/entities/placeholder.png"


def placeholder_png_bytes(size: int, block: int = CHECKER_BLOCK) -> bytes:
    """Return a square RGB PNG with a purple/black checkerboard."""
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            purple = ((x // block) + (y // block)) % 2 == 0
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
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _ensure(path: Path, size: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(placeholder_png_bytes(size))


def ensure_icon_placeholder(project_path: Path) -> str:
    """Write the icon placeholder if needed; return its project-relative path."""
    _ensure(Path(project_path) / ICON_PLACEHOLDER_PATH, ICON_PLACEHOLDER_SIZE)
    return ICON_PLACEHOLDER_PATH


def ensure_entity_placeholder(project_path: Path) -> str:
    """Write the entity picture placeholder if needed; return its relative path."""
    _ensure(Path(project_path) / ENTITY_PLACEHOLDER_PATH, ENTITY_PLACEHOLDER_SIZE)
    return ENTITY_PLACEHOLDER_PATH
