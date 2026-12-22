"""Focused checks for the optional dark-interface comparison."""

import asyncio
import os
from pathlib import Path
import tempfile
import unittest

from ..core.png import decode_png
from .common import DEMO_ASSETS, DARK_COLORS, make_demo_icons
from .run import capture_textual


class ComparisonTests(unittest.TestCase):
    def test_shared_demo_icons_are_valid_pngs(self):
        with tempfile.TemporaryDirectory() as temporary:
            assets = make_demo_icons(temporary)
            self.assertEqual(len(assets), len(DEMO_ASSETS))
            for asset in assets:
                width, height, pixels = decode_png(asset["icon"].read_bytes())
                self.assertEqual((width, height), (32, 32))
                self.assertEqual(len(pixels), 32)
                self.assertEqual(len(pixels[0]), 32)

    def test_textual_dark_capture_contains_shared_content(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            assets = make_demo_icons(output / "icons")
            try:
                screenshot = Path(asyncio.run(capture_textual(output, assets)))
            except ImportError as error:
                self.skipTest(f"Textual is optional for the legacy comparison: {error}")
            self.assertTrue(screenshot.is_file())
            svg = screenshot.read_text(encoding="utf-8")
            self.assertIn(DARK_COLORS["background"], svg)
            self.assertIn(DARK_COLORS["accent"], svg)
            self.assertIn("Plaque", svg)
            self.assertIn("Textual", svg)

    def test_pyside_dark_capture_is_a_nonempty_png(self):
        try:
            from PySide6 import QtCore
        except ImportError as error:
            self.skipTest(f"PySide6 is optional: {error}")
        self.assertIsNotNone(QtCore)
        from .pyside_demo import capture_pyside

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            assets = make_demo_icons(output / "icons")
            screenshot = Path(capture_pyside(output / "pyside-dark.png", assets))
            data = screenshot.read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(data), 1000)
            width, height, _ = decode_png(data)
            self.assertGreaterEqual(width, 800)
            self.assertGreaterEqual(height, 500)


if __name__ == "__main__":
    unittest.main()
