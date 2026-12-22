"""Render PNG pixels as colored terminal blocks for the asset viewer.

Each terminal cell shows two vertical pixels with the upper half block
``▀`` (foreground = top pixel, background = bottom pixel). Transparent
pixels are composited over a purple/black checkerboard, like Factorio's
missing-texture background.
"""

from rich.text import Text

CHECKER_PURPLE = (192, 0, 192)
CHECKER_BLACK = (0, 0, 0)
CHECKER_BLOCK = 8


def checker_color(x: int, y: int, block: int = CHECKER_BLOCK) -> tuple[int, int, int]:
    purple = ((x // block) + (y // block)) % 2 == 0
    return CHECKER_PURPLE if purple else CHECKER_BLACK


def composite(pixel: tuple[int, int, int, int], x: int, y: int) -> tuple[int, int, int]:
    r, g, b, a = pixel
    if a >= 255:
        return r, g, b
    br, bg, bb = checker_color(x, y)
    alpha = a / 255
    return (
        round(r * alpha + br * (1 - alpha)),
        round(g * alpha + bg * (1 - alpha)),
        round(b * alpha + bb * (1 - alpha)),
    )


def pixels_to_text(pixels: list[list[tuple[int, int, int, int]]],
                   max_size: int = 48) -> Text:
    """Render RGBA pixels as a Rich Text of colored half blocks."""
    height = len(pixels)
    width = len(pixels[0]) if height else 0
    if not width or not height:
        return Text("(image vide)")
    step = max(1, -(-max(width, height) // max_size))  # ceil division
    text = Text()
    y = 0
    while y + 1 < height:
        line = Text()
        for x in range(0, width, step):
            top = composite(pixels[y][x], x, y)
            bottom = composite(pixels[y + 1][x], x, y + 1)
            style = (
                f"#{top[0]:02x}{top[1]:02x}{top[2]:02x} "
                f"on #{bottom[0]:02x}{bottom[1]:02x}{bottom[2]:02x}"
            )
            line.append("▀", style=style)
        text.append_text(line)
        text.append("\n")
        y += 2 * step
    return text


def load_png_text(path, max_size: int = 48) -> Text:
    """Load a PNG file and render it as colored terminal blocks."""
    from .png import decode_png

    with open(path, "rb") as f:
        data = f.read()
    _, _, pixels = decode_png(data)
    return pixels_to_text(pixels, max_size=max_size)
