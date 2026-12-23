"""Generate matching dark-theme screenshots without changing the studio app."""

import argparse
import asyncio
from pathlib import Path
import tempfile

from .common import make_demo_icons


async def capture_textual(output_path: Path, assets) -> str:
    from ..legacy.textual_demo import DarkTextualComparisonApp

    app = DarkTextualComparisonApp(assets)
    async with app.run_test(size=(100, 32)) as pilot:
        await pilot.pause()
        screenshot = Path(
            app.save_screenshot(filename="textual-dark.svg", path=str(output_path))
        )
        svg = screenshot.read_text(encoding="utf-8")
        screenshot.write_text(
            "\n".join(line.rstrip() for line in svg.splitlines()) + "\n",
            encoding="utf-8",
        )
        return str(screenshot)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path(__file__).parent.parent / "docs" / "dark-comparison",
        help="directory for textual-dark.svg and pyside-dark.png",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fms-comparison-") as temporary:
        assets = make_demo_icons(temporary)
        try:
            textual_path = asyncio.run(capture_textual(args.output, assets))
        except ImportError as error:
            print(f"Textual: non installé, capture ignorée ({error})")
        else:
            print(f"Textual: {textual_path}")
        try:
            from .pyside_demo import capture_pyside

            pyside_path = capture_pyside(args.output / "pyside-dark.png", assets)
        except ImportError as error:
            print(f"PySide6: non installé, capture ignorée ({error})")
        else:
            print(f"PySide6: {pyside_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
