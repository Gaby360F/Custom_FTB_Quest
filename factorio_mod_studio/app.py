"""Factorio Mod Studio — PySide6 application entry point."""

def main():
    from .ui.pyside_app import main as pyside_main

    return pyside_main()


if __name__ == "__main__":
    raise SystemExit(main())
