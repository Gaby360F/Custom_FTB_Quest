"""Compatibility wrapper for the legacy Textual asset viewer."""

from .legacy.viewer import main


if __name__ == "__main__":
    raise SystemExit(main())
