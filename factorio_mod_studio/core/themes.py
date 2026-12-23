"""Color palettes for the studio interface and Lua editor."""


DEFAULT_THEME = "dark"
THEME_ORDER = (
    "dark",
    "light",
    "dark-high-contrast",
    "light-high-contrast",
)

THEMES = {
    "dark": {
        "colors": {
            "background": "#11151c",
            "surface": "#1b2330",
            "surface_alt": "#24324a",
            "border": "#33415c",
            "text": "#e6edf3",
            "muted": "#9aa7b8",
            "accent": "#f0a35e",
            "accent_text": "#fff4e8",
            "primary": "#9a5b2e",
            "danger": "#6e3038",
            "danger_text": "#fff4e8",
            "danger_border": "#b85c68",
            "error": "#ff7b72",
            "selection_background": "#24324a",
            "selection_text": "#f0a35e",
            "syntax_keyword": "#ff7b72",
            "syntax_string": "#a5d6a7",
            "syntax_comment": "#7d8590",
            "syntax_number": "#79c0ff",
        }
    },
    "light": {
        "colors": {
            "background": "#ffffff",
            "surface": "#f5f5f5",
            "surface_alt": "#e8e8e8",
            "border": "#bdbdbd",
            "text": "#1f1f1f",
            "muted": "#616161",
            "accent": "#9a5b2e",
            "accent_text": "#ffffff",
            "primary": "#9a5b2e",
            "danger": "#a4262c",
            "danger_text": "#ffffff",
            "danger_border": "#d13438",
            "error": "#c00000",
            "selection_background": "#dbe9f6",
            "selection_text": "#1f1f1f",
            "syntax_keyword": "#0000ff",
            "syntax_string": "#a31515",
            "syntax_comment": "#008000",
            "syntax_number": "#098658",
        }
    },
    "dark-high-contrast": {
        "colors": {
            "background": "#000000",
            "surface": "#000000",
            "surface_alt": "#1a1a1a",
            "border": "#ffffff",
            "text": "#ffffff",
            "muted": "#e0e0e0",
            "accent": "#ffbf00",
            "accent_text": "#000000",
            "primary": "#ffbf00",
            "danger": "#ff6b6b",
            "danger_text": "#000000",
            "danger_border": "#ffffff",
            "error": "#ff6b6b",
            "selection_background": "#ffffff",
            "selection_text": "#000000",
            "syntax_keyword": "#ff79c6",
            "syntax_string": "#50fa7b",
            "syntax_comment": "#e0e0e0",
            "syntax_number": "#8be9fd",
        }
    },
    "light-high-contrast": {
        "colors": {
            "background": "#ffffff",
            "surface": "#ffffff",
            "surface_alt": "#ffff00",
            "border": "#000000",
            "text": "#000000",
            "muted": "#000000",
            "accent": "#000000",
            "accent_text": "#ffffff",
            "primary": "#000000",
            "danger": "#8b0000",
            "danger_text": "#ffffff",
            "danger_border": "#000000",
            "error": "#b00000",
            "selection_background": "#ffff00",
            "selection_text": "#000000",
            "syntax_keyword": "#0000cc",
            "syntax_string": "#a00000",
            "syntax_comment": "#006400",
            "syntax_number": "#005a9c",
        }
    },
}


def normalize_theme(theme_id: str) -> str:
    return theme_id if theme_id in THEMES else DEFAULT_THEME


def theme_colors(theme_id: str) -> dict:
    return dict(THEMES[normalize_theme(theme_id)]["colors"])
