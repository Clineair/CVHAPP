"""One color rule for every squawk-status button.

No open squawk is green. The three open levels are blue, yellow, and red,
lowest to highest. A saved "Green" risk is the old lowest level and colors
as blue. The sheet row is not rewritten.
"""

from __future__ import annotations

LEVELS = ("Blue", "Yellow", "Red")
RANK = {"Blue": 1, "Yellow": 2, "Red": 3}

COLOR_CLEAR = "#15803d"
COLOR_BLUE = "#1d4ed8"
COLOR_YELLOW = "#FFC107"
COLOR_RED = "#dc2626"
TEXT_DARK = "#111111"
TEXT_LIGHT = "#ffffff"

LEVEL_COLORS = {
    "Blue": COLOR_BLUE,
    "Yellow": COLOR_YELLOW,
    "Red": COLOR_RED,
}

# Older names that mean the same three levels.
_ALIASES = {
    "green": "Blue",
    "blue": "Blue",
    "low": "Blue",
    "yellow": "Yellow",
    "medium": "Yellow",
    "red": "Red",
    "grounded-do not use": "Red",
    "grounded": "Red",
}


def _cell(value):
    return " ".join(str(value or "").split())


def canonical_level(value):
    """Blue, Yellow, or Red. Blank when the text is not a known level."""
    return _ALIASES.get(_cell(value).casefold(), "")


def worst_level(levels):
    """Highest open level, or '' when nothing is open."""
    best = ""
    best_rank = 0
    for value in levels or []:
        level = canonical_level(value)
        rank = RANK.get(level, 0)
        if rank > best_rank:
            best = level
            best_rank = rank
    return best


def button_fill(level):
    """Fill for a status button. No open squawk is green."""
    level = canonical_level(level)
    if not level:
        return COLOR_CLEAR
    return LEVEL_COLORS[level]


def text_color(background):
    if _cell(background).lower() == COLOR_YELLOW.lower():
        return TEXT_DARK
    return TEXT_LIGHT


def level_color(level):
    """Fill for a risk box or badge. Empty when this is not an open level."""
    level = canonical_level(level)
    if not level:
        return ""
    return LEVEL_COLORS[level]


def button_css(key, background):
    """Color one keyed Streamlit button. Empty when there is no fill.

    Selectors are stronger than the app-wide ``.stButton button[data-baseweb="button"][kind="primary"]``
    rule, so a keyed squawk button keeps green, blue, yellow, or red.
    """
    if not background:
        return ""
    text = text_color(background)
    sanitized = "".join(ch if (ch.isalnum() or ch in "_-") else "-" for ch in str(key or ""))
    key_class = ".st-key-" + sanitized
    button = key_class + " button"
    # Streamlit wraps a keyed button as div.st-key-<key> > div.stButton > button.
    nested = key_class + " .stButton button"
    # Header row rules use the logo block and a phone media query. They set size
    # only, but this selector is stronger if one of them also sets a fill.
    header = (
        "[data-testid='stMainBlockContainer'] [data-testid='stHorizontalBlock']:has(img) "
        + nested
    )
    selectors = [
        button,
        button + "[kind='primary']",
        button + "[kind='secondary']",
        button + "[data-testid='stBaseButton-primary']",
        button + "[data-testid='stBaseButton-secondary']",
        button + "[data-baseweb='button']",
        button + "[data-baseweb='button'][kind='primary']",
        button + "[data-baseweb='button'][kind='secondary']",
        nested + "[data-baseweb='button'][kind='primary']",
        nested + "[data-baseweb='button'][kind='secondary']",
        nested + "[data-testid='stBaseButton-primary']",
        nested + "[data-testid='stBaseButton-secondary']",
        nested,
        header,
        header + "[kind='primary']",
        header + "[kind='secondary']",
        header + "[data-baseweb='button'][kind='primary']",
        header + "[data-baseweb='button'][kind='secondary']",
        header + "[data-testid='stBaseButton-primary']",
        header + "[data-testid='stBaseButton-secondary']",
    ]
    return (
        "<style>"
        + ",".join(selectors) + "{"
        + "background-color:" + background + " !important;"
        + "color:" + text + " !important;"
        + "border-color:" + background + " !important;}"
        + button + " *, " + nested + " *{color:" + text + " !important;}"
        + "</style>"
    )


def status_button_css(key, level):
    """Color a squawk-status button from the worst open level, or green if none."""
    return button_css(key, button_fill(level))


# Usual home buttons. Not Aircraft, Equipment, or Monthly Safety Meeting.
HOME_NAV_KEYS = (
    "nav_pilot",
    "nav_driver",
    "nav_blt",
    "nav_yearly_items",
    "nav_employees",
    "nav_crew_map",
    "nav_inventory",
    "nav_sms",
    "nav_checklists",
)
HOME_NAV_EMERGENCY_KEY = "nav_emergency"
HOME_NAV_EMERGENCY_BORDER = "#dc2626"


def _home_nav_selectors(key):
    """Keyed button and link selectors. Stronger than the global primary rule, weaker than squawk status."""
    key_class = ".st-key-" + key
    prefixes = (
        key_class + " button",
        key_class + " .stButton button",
        key_class + " a",
        key_class + " .stLinkButton a",
    )
    suffixes = (
        "",
        "[kind='primary']",
        "[kind='secondary']",
        "[kind='tertiary']",
        "[data-testid='stBaseButton-primary']",
        "[data-testid='stBaseButton-secondary']",
        "[data-testid='stBaseButton-tertiary']",
        "[data-testid='stBaseLinkButton-primary']",
        "[data-baseweb='button']",
        "[data-baseweb='button'][kind='primary']",
        "[data-baseweb='button'][kind='secondary']",
        "[data-baseweb='button'][kind='tertiary']",
    )
    return [prefix + suffix for prefix in prefixes for suffix in suffixes]


def home_nav_button_css():
    """Green home buttons. Emergency is the same green with a red border.

    Aircraft and Equipment are left to the squawk rule. Monthly Safety Meeting
    keeps its own month color. These selectors beat the global blue, yellow,
    and red button rules, and the squawk header selectors are stronger still.
    """
    green = _home_nav_selectors_for(HOME_NAV_KEYS)
    emergency = _home_nav_selectors(HOME_NAV_EMERGENCY_KEY)
    text = TEXT_LIGHT
    return (
        "<style>"
        + ",".join(green) + "{"
        + "background-color:" + COLOR_CLEAR + " !important;"
        + "color:" + text + " !important;"
        + "border-color:" + COLOR_CLEAR + " !important;}"
        + ",".join(prefix + " *" for prefix in (
            ".st-key-" + key + " button" for key in HOME_NAV_KEYS
        )) + ","
        + ",".join(prefix + " *" for prefix in (
            ".st-key-" + key + " a" for key in HOME_NAV_KEYS
        ))
        + "{color:" + text + " !important;}"
        + ",".join(emergency) + "{"
        + "background-color:" + COLOR_CLEAR + " !important;"
        + "color:" + text + " !important;"
        + "border:3px solid " + HOME_NAV_EMERGENCY_BORDER + " !important;}"
        + ".st-key-" + HOME_NAV_EMERGENCY_KEY + " button *,"
        + ".st-key-" + HOME_NAV_EMERGENCY_KEY + " a *"
        + "{color:" + text + " !important;}"
        + "</style>"
    )


def _home_nav_selectors_for(keys):
    chosen = []
    for key in keys:
        chosen.extend(_home_nav_selectors(key))
    return chosen
