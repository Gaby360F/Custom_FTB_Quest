"""Shared demo data and tiny PNG icons for both interface mockups."""

from pathlib import Path
import struct
import zlib


DEMO_PROJECT = {
    "name": "chaine-de-cuivre",
    "title": "Chaîne de cuivre",
    "version": "1.0.0",
}

DEMO_ASSETS = (
    ("Plaque de fer", "item", (224, 132, 74)),
    ("Engrenage", "item", (190, 194, 204)),
    ("Fonderie", "entity", (238, 166, 76)),
    ("Biter", "enemy", (166, 100, 190)),
)

DARK_COLORS = {
    "background": "#11151c",
    "panel": "#1b2330",
    "panel_alt": "#24324a",
    "text": "#e6edf3",
    "muted": "#9aa7b8",
    "accent": "#f0a35e",
}


def _chunk(kind: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def _icon_png(color: tuple[int, int, int]) -> bytes:
    size = 32
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            dx = x - 15.5
            dy = y - 15.5
            distance = dx * dx + dy * dy
            if distance < 90:
                shade = 1.0 - (distance / 180)
                pixel = tuple(min(255, round(channel * shade + 35)) for channel in color)
                row.extend((*pixel, 255))
            elif distance < 220:
                row.extend((35, 43, 56, 255))
            elif 5 <= x <= 26 and 5 <= y <= 26:
                row.extend((17, 21, 28, 255))
            else:
                row.extend((27, 35, 48, 255))
        rows.append(b"\x00" + bytes(row))
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) + _chunk(
        b"IDAT", zlib.compress(b"".join(rows), 9)
    ) + _chunk(b"IEND", b"")


def make_demo_icons(folder: str | Path) -> list[dict]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    assets = []
    for index, (name, kind, color) in enumerate(DEMO_ASSETS):
        path = folder / f"demo-{index}.png"
        path.write_bytes(_icon_png(color))
        assets.append({"name": name, "kind": kind, "icon": path})
    return assets
