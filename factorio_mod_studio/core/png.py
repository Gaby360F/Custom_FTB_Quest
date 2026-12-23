"""Minimal PNG decoder (8-bit, non-interlaced) for the asset viewer.

Supports color types 0 (gray), 2 (RGB), 3 (palette), 4 (gray+alpha) and
6 (RGBA), all filter types. Returns RGBA pixels so the renderer can
composite transparency over a checkerboard like Factorio does.
"""

import struct
import zlib


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(data: bytes) -> tuple[int, int, list[list[tuple[int, int, int, int]]]]:
    """Decode a PNG into (width, height, rows of RGBA pixels)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    pos = 8
    width = height = bit_depth = color_type = interlace = None
    palette = []
    transparency = b""
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
        elif ctype == b"PLTE":
            palette = [tuple(chunk[i:i + 3]) for i in range(0, len(chunk), 3)]
        elif ctype == b"tRNS":
            transparency = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if width is None:
        raise ValueError("missing IHDR")
    if bit_depth != 8:
        raise ValueError(f"unsupported bit depth {bit_depth}")
    if interlace != 0:
        raise ValueError("interlaced PNG not supported")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if channels is None:
        raise ValueError(f"unsupported color type {color_type}")

    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    rows = []
    prev = bytearray(stride)
    pos = 0
    for _ in range(height):
        filter_type = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        for x in range(stride):
            left = line[x - channels] if x >= channels else 0
            up = prev[x]
            up_left = prev[x - channels] if x >= channels else 0
            if filter_type == 1:
                line[x] = (line[x] + left) & 0xFF
            elif filter_type == 2:
                line[x] = (line[x] + up) & 0xFF
            elif filter_type == 3:
                line[x] = (line[x] + (left + up) // 2) & 0xFF
            elif filter_type == 4:
                line[x] = (line[x] + _paeth(left, up, up_left)) & 0xFF
            elif filter_type != 0:
                raise ValueError(f"unsupported filter {filter_type}")
        rows.append(line)
        prev = line

    pixels = []
    for line in rows:
        row = []
        for x in range(width):
            base = x * channels
            if color_type == 0:
                g = line[base]
                row.append((g, g, g, 255))
            elif color_type == 2:
                row.append((line[base], line[base + 1], line[base + 2], 255))
            elif color_type == 3:
                index = line[base]
                r, g, b = palette[index]
                alpha = transparency[index] if index < len(transparency) else 255
                row.append((r, g, b, alpha))
            elif color_type == 4:
                g, a = line[base], line[base + 1]
                row.append((g, g, g, a))
            else:  # color type 6
                row.append((line[base], line[base + 1], line[base + 2], line[base + 3]))
        pixels.append(row)
    return width, height, pixels
