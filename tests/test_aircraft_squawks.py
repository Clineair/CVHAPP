"""Aircraft squawk sheets. No live Sheets."""
import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

import aircraft_squawks as aq
from streamlit.testing.v1 import AppTest


class WorksheetNotFound(Exception):
    pass


class Sheet:
    def __init__(self):
        self.rows = []
        self.appended = 0

    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))

    def append_rows(self, rows, value_input_option=None):
        self.appended += 1
        for row in rows:
            self.rows.append(list(row))

    def row_values(self, number):
        if number < 1 or number > len(self.rows):
            return []
        return list(self.rows[number - 1])

    def get_all_values(self):
        return [list(row) for row in self.rows]

    def update_cell(self, *args, **kwargs):
        raise AssertionError("aircraft squawks are append-only")


class Book:
    def __init__(self):
        self.tabs = {}

    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]

    def add_worksheet(self, title, rows, cols):
        sheet = Sheet()
        self.tabs[title] = sheet
        return sheet


def _open(aircraft="N893PC", risk="Green", description="Chip in the windshield", when=None):
    return aq.build_squawk(
        aircraft, "Ron Cline", date(2026, 12, 16), description, risk,
        when=when or datetime(2026, 12, 16, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
    )


class AircraftSquawkTests(unittest.TestCase):
    def test_tails_and_required_fields(self):
        self.assertEqual(aq.AIRCRAFT, ("N480MT", "N480ML", "N893PC"))
        self.assertEqual(aq.RISKS, ("Blue", "Yellow", "Red"))
        with self.assertRaisesRegex(ValueError, "description"):
            aq.build_squawk("N893PC", "Ron Cline", date(2026, 12, 16), "  ", "Red")
        with self.assertRaisesRegex(ValueError, "Reported by"):
            aq.build_squawk("N480ML", "", date(2026, 12, 16), "Leak", "Yellow")
        with self.assertRaisesRegex(ValueError, "risk"):
            aq.build_squawk("N480MT", "Anthony Root", date(2026, 12, 16), "Scratch", "")
        with self.assertRaisesRegex(ValueError, "aircraft"):
            aq.build_squawk("N911WF", "Ron Cline", date(2026, 12, 16), "Scratch", "Blue")

    def test_newest_row_wins_for_risk_and_close(self):
        when = datetime(2026, 12, 16, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        opened = _open(risk="Green", when=when)
        changed = aq.build_risk_change(
            opened, "Red",
            when=datetime(2026, 12, 16, 10, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        closed = aq.build_resolve(
            changed, "Carl Mulvaney", date(2026, 12, 16), "Replaced the chip",
            when=datetime(2026, 12, 16, 11, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(changed["Squawk ID"], opened["Squawk ID"])
        self.assertEqual(changed["Risk"], "Red")
        self.assertEqual(changed["Action"], "Risk")
        self.assertEqual(closed["Status"], "Resolved")
        self.assertEqual(closed["Resolve Note"], "Replaced the chip")
        book = Book()
        aq.save_row(opened, book)
        aq.save_row(changed, book)
        aq.save_row(closed, book)
        sheet = book.tabs[aq.SHEET_TITLE]
        self.assertEqual(sheet.rows[0], list(aq.COLUMNS))
        self.assertEqual(len(sheet.rows), 4)
        self.assertEqual(sheet.appended, 3)
        self.assertEqual(sheet.rows[1][aq.COLUMNS.index("Risk")], "Blue")
        loaded = aq.load_rows(book)
        current = aq.current_squawks(loaded)
        self.assertEqual(len(current), 1)
        self.assertEqual(current[0]["Risk"], "Red")
        self.assertFalse(aq.is_open(current[0]))
        self.assertEqual(aq.open_squawks(loaded), [])
        self.assertEqual(aq.squawk_level(loaded), "")
        with self.assertRaisesRegex(ValueError, "already closed"):
            aq.build_risk_change(current[0], "Yellow")

    def test_home_and_ship_colors_follow_open_squawks(self):
        green = _open("N480MT", "Green", "Small nick")
        yellow = _open("N480ML", "Yellow", "Radio scratchy")
        red = _open("N893PC", "Red", "Chip in the windshield")
        self.assertEqual(green["Risk"], "Blue")
        self.assertEqual(aq.squawk_level([green]), "Blue")
        self.assertEqual(aq.squawk_level([green, yellow]), "Yellow")
        self.assertEqual(aq.squawk_level([yellow, red, green]), "Red")
        self.assertEqual(aq.squawk_level([green], "N480ML"), "")
        self.assertEqual(aq.squawk_level([yellow, green], "N480ML"), "Yellow")
        clear = aq.home_button_css([])
        self.assertIn("st-key-nav_dom", clear)
        self.assertIn("#15803d", clear)
        self.assertEqual(aq.ship_badge("N893PC", []), "")
        css = aq.home_button_css([red, yellow])
        self.assertIn("st-key-nav_dom", css)
        self.assertIn(aq.RISK_COLORS["Red"], css)
        self.assertNotIn(aq.RISK_COLORS["Yellow"], css)
        badge = aq.ship_badge("N480ML", [yellow, red])
        self.assertIn("N480ML · Yellow", badge)
        self.assertIn(aq.RISK_COLORS["Yellow"], badge)
        self.assertIn("#111111", badge)
        closed = aq.build_resolve(red, "Ron Cline", date(2026, 12, 16), "Done")
        self.assertEqual(aq.squawk_level([red, closed]), "")
        cleared = aq.home_button_css([red, closed])
        self.assertIn("#15803d", cleared)
        self.assertNotIn(aq.RISK_COLORS["Red"], cleared)


SCREEN = """
import streamlit as st
import aircraft_squawks as aq

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self):
        self.rows = []
    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))
    def append_rows(self, rows, value_input_option=None):
        for row in rows:
            self.rows.append(list(row))
    def row_values(self, number):
        if number < 1 or number > len(self.rows):
            return []
        return list(self.rows[number - 1])
    def get_all_values(self):
        return [list(row) for row in self.rows]

class Book:
    def __init__(self):
        self.tabs = {}
    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]
    def add_worksheet(self, title, rows, cols):
        sheet = Sheet()
        self.tabs[title] = sheet
        return sheet

if "book" not in st.session_state:
    st.session_state["book"] = Book()
book = st.session_state["book"]
records = aq.load_rows(book)
notice = st.session_state.pop("aircraft_squawk_saved", None)
if notice:
    st.success(notice)
aq.render_ship("N893PC", records, book, reporters=["Ron Cline", "Anthony Root"])
"""


class AircraftSquawkScreenTests(unittest.TestCase):
    def test_new_squawk_uses_colored_risk_boxes_and_appends(self):
        at = AppTest.from_string(SCREEN, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        markup = " ".join(item.value or "" for item in at.markdown)
        for color in (aq.RISK_COLORS["Blue"], aq.RISK_COLORS["Yellow"], aq.RISK_COLORS["Red"]):
            self.assertIn(color, markup)
        self.assertTrue(any(item.label == "Blue" for item in at.button))
        self.assertTrue(any(item.label == "Yellow" for item in at.button))
        self.assertTrue(any(item.label == "Red" for item in at.button))
        at.button(key="asq_new_N893PC_save").click().run()
        self.assertTrue(any("Reported by" in (item.value or "") for item in at.error))
        at.selectbox(key="asq_new_N893PC_who").select("Ron Cline").run()
        at.text_area(key="asq_new_N893PC_desc").set_value("Chip in the windshield").run()
        at.button(key="asq_new_N893PC_risk_Red").click().run()
        at.button(key="asq_new_N893PC_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("Saved squawk" in (item.value or "") for item in at.success))
        text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("N893PC · Red", text)
        sheet = at.session_state["book"].tabs[aq.SHEET_TITLE]
        self.assertEqual(len(sheet.rows), 2)
        self.assertEqual(sheet.rows[1][aq.COLUMNS.index("Risk")], "Red")
        self.assertEqual(sheet.rows[1][aq.COLUMNS.index("Status")], "Open")
        self.assertEqual(sheet.rows[1][aq.COLUMNS.index("Aircraft")], "N893PC")


if __name__ == "__main__":
    unittest.main()
