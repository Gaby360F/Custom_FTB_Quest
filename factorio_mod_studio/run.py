#!/usr/bin/env python3
"""Launcher for Factorio Mod Studio. Run: python run.py [projects_dir]"""

import sys
from pathlib import Path

# Ensure the package is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from factorio_mod_studio.app import main

if __name__ == "__main__":
    raise SystemExit(main())
