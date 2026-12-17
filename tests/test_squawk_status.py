"""Shared squawk button colors. No live Sheets."""
import unittest

import squawk_status as ss
import aircraft_squawks as aq


def _row(risk, status="Open", squawk_id="1", aircraft="N893PC"):
    return {
        "Squawk ID": squawk_id,
        "Aircraft": aircraft,
        "Risk": risk,
        "Status": status,
        "Timestamp": "2026-12-16 09:00:00",
    }


class SquawkStatusTests(unittest.TestCase):
    def test_four_button_states_and_saved_green(self):
        self.assertEqual(ss.canonical_level("Green"), "Blue")
        self.assertEqual(ss.canonical_level("green"), "Blue")
        self.assertEqual(ss.canonical_level("Blue"), "Blue")
        self.assertEqual(ss.canonical_level("Low"), "Blue")
        self.assertEqual(ss.canonical_level("Medium"), "Yellow")
        self.assertEqual(ss.canonical_level("Grounded-Do not use"), "Red")
        self.assertEqual(ss.button_fill(""), ss.COLOR_CLEAR)
        self.assertEqual(ss.button_fill("Green"), ss.COLOR_BLUE)
        self.assertEqual(ss.button_fill("Blue"), ss.COLOR_BLUE)
        self.assertEqual(ss.button_fill("Yellow"), ss.COLOR_YELLOW)
        self.assertEqual(ss.button_fill("Red"), ss.COLOR_RED)

        none = aq.home_button_css([])
        lowest = aq.home_button_css([_row("Green", squawk_id="g")])
        second = aq.home_button_css([_row("Blue", squawk_id="b"), _row("Yellow", squawk_id="y")])
        highest = aq.home_button_css([_row("green", squawk_id="g2"), _row("Red", squawk_id="r")])
        self.assertIn(ss.COLOR_CLEAR, none)
        self.assertIn("st-key-nav_dom", none)
        self.assertIn(ss.COLOR_BLUE, lowest)
        self.assertNotIn(ss.COLOR_CLEAR, lowest)
        self.assertIn(ss.COLOR_YELLOW, second)
        self.assertIn(ss.TEXT_DARK, second)
        self.assertIn(ss.COLOR_RED, highest)
        self.assertEqual(aq.squawk_level([_row("Green")]), "Blue")

    def test_saved_green_is_blue_on_the_equipment_button(self):
        from test_equipment_squawks import _exec_equipment_helpers
        s = _exec_equipment_helpers()
        legacy = {
            "Unit ID": "Heli1",
            "Status": "Open",
            "Timestamp": "2026-12-01 08:00:00",
            "Risk": "Green",
            "Severity": "Low",
        }
        low = {
            "Unit ID": "Heli2",
            "Status": "Open",
            "Timestamp": "2026-12-01 08:01:00",
            "Severity": "Low",
        }
        self.assertEqual(s["equipment_squawk_risk"](legacy), "Blue")
        self.assertEqual(s["equipment_squawk_risk"](low), "Blue")
        css = s["equipment_home_button_css"]([legacy])
        self.assertIn("st-key-nav_equipment", css)
        self.assertIn(ss.COLOR_BLUE, css)
        self.assertIn(ss.COLOR_CLEAR, s["equipment_home_button_css"]([]))
        self.assertIn(ss.COLOR_YELLOW, s["equipment_home_button_css"]([
            legacy,
            {"Unit ID": "Heli3", "Status": "Open", "Timestamp": "2026-12-02 08:00:00", "Severity": "Medium"},
        ]))
        self.assertIn(ss.COLOR_RED, s["equipment_home_button_css"]([
            legacy,
            {"Unit ID": "Heli4", "Status": "Open", "Timestamp": "2026-12-03 08:00:00", "Severity": "Grounded-Do not use"},
        ]))
        saved = s["build_squawk_record"](
            {"Unit ID": "Heli1", "Name": "Heli1"},
            "Ron Cline",
            __import__("datetime").datetime(2026, 12, 16, 9, 0),
            "",
            "",
            "Leak",
            "",
            risk="Green",
        )
        self.assertEqual(saved["Risk"], "Blue")
        self.assertEqual(saved["Severity"], "Low")

    def test_button_css_beats_the_global_primary_rule(self):
        css = ss.button_css("nav_dom", ss.COLOR_CLEAR)
        required = [
            ".st-key-nav_dom button[data-baseweb='button'][kind='primary']",
            ".st-key-nav_dom button[data-baseweb='button'][kind='secondary']",
            ".st-key-nav_dom .stButton button[data-baseweb='button'][kind='primary']",
            ".st-key-nav_dom .stButton button[data-baseweb='button'][kind='secondary']",
            ".st-key-nav_dom .stButton button[data-testid='stBaseButton-primary']",
            ".st-key-nav_dom .stButton button[data-testid='stBaseButton-secondary']",
            ".st-key-nav_dom .stButton button",
            ".st-key-nav_dom button[kind='primary']",
        ]
        for selector in required:
            self.assertIn(selector, css)
        self.assertIn(ss.COLOR_CLEAR, css)
        # The nested .stButton selector is stronger than .stButton button[data-baseweb][kind].
        self.assertLess(
            css.find(".stButton button[data-baseweb='button'][kind='primary']"),
            css.find("{"),
        )
        # div.st-key-nav_dom > div.stButton > button[data-baseweb][kind=primary]
        nested = ".st-key-nav_dom .stButton button[data-baseweb='button'][kind='primary']"
        header = (
            "[data-testid='stMainBlockContainer'] [data-testid='stHorizontalBlock']:has(img) "
            + nested
        )
        self.assertIn(header, css)
        self.assertGreater(_specificity(header), _specificity(
            ".stButton button[data-baseweb='button'][kind='primary']"
        ))
        self.assertGreater(_specificity(header), _specificity(
            "[data-testid='stMainBlockContainer'] [data-testid='stHorizontalBlock']:has(img) .stButton button"
        ))

    def test_home_nav_is_green_and_squawk_buttons_still_win(self):
        css = ss.home_nav_button_css()
        for key in ss.HOME_NAV_KEYS:
            self.assertIn(".st-key-" + key + " .stButton button[data-baseweb='button'][kind='primary']", css)
            self.assertIn(".st-key-" + key + " .stLinkButton a[data-baseweb='button'][kind='primary']", css)
        self.assertIn(ss.COLOR_CLEAR, css)
        self.assertIn(ss.TEXT_LIGHT, css)
        for left_out in ("nav_dom", "nav_equipment", "nav_monthly_safety"):
            self.assertNotIn(".st-key-" + left_out, css)
        self.assertIn(
            ".st-key-" + ss.HOME_NAV_EMERGENCY_KEY + " .stButton button[data-baseweb='button'][kind='tertiary']",
            css,
        )
        self.assertIn("border:3px solid " + ss.HOME_NAV_EMERGENCY_BORDER, css)
        self.assertNotIn("border:3px solid " + ss.HOME_NAV_EMERGENCY_BORDER, css.split(".st-key-" + ss.HOME_NAV_EMERGENCY_KEY)[0])
        home_sel = ".st-key-nav_pilot .stButton button[data-baseweb='button'][kind='primary']"
        squawk_sel = (
            "[data-testid='stMainBlockContainer'] [data-testid='stHorizontalBlock']:has(img) "
            ".st-key-nav_dom .stButton button[data-baseweb='button'][kind='primary']"
        )
        self.assertGreater(_specificity(home_sel), _specificity(
            ".stButton button[data-baseweb='button'][kind='primary']"
        ))
        self.assertGreater(_specificity(home_sel), _specificity(
            ".stButton button[data-baseweb='button'][kind='secondary']"
        ))
        self.assertGreater(_specificity(squawk_sel), _specificity(home_sel))
        self.assertIn(squawk_sel, ss.button_css("nav_dom", ss.COLOR_RED))


def _specificity(selector):
    """(inline, classes/attributes/pseudos, elements) for one selector."""
    import re
    classes = len(re.findall(r"\.[A-Za-z_][\w-]*", selector))
    attributes = len(re.findall(r"\[[^\]]+\]", selector))
    pseudos = len(re.findall(r":(?!:)[A-Za-z-]+", selector))
    stripped = re.sub(r"\[[^\]]+\]", "", selector)
    stripped = re.sub(r"\.[A-Za-z_][\w-]*", "", stripped)
    stripped = re.sub(r":(?!:)[A-Za-z-]+\([^)]*\)", "", stripped)
    elements = len(re.findall(r"[A-Za-z][\w-]*", stripped))
    return (0, classes + attributes + pseudos, elements)
