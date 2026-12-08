"""SMS navigation and one hazard-event save. No live Sheets."""
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

import sms
from streamlit.testing.v1 import AppTest


class HazardRecordTests(unittest.TestCase):
    def test_record_keeps_category_cost_and_pacific_time(self):
        when = datetime(2026, 12, 8, 14, 30, tzinfo=ZoneInfo("America/Los_Angeles"))
        record = sms.build_hazard_record(
            "Air",
            "  Rotor strike on a wire  ",
            damage="Nick in one blade",
            cost="1250.5",
            root_cause="Wire was not on the map",
            mitigation="Mark the span before the next pass",
            employee=" Ron Cline ",
            when=when,
        )
        self.assertTrue(record["Entry ID"].startswith("HAZ-"))
        self.assertEqual(record["Timestamp"], "2026-12-08 14:30:00")
        self.assertEqual(record["Date"], "2026-12-08")
        self.assertEqual(record["Category"], "Air")
        self.assertEqual(record["Employee"], "Ron Cline")
        self.assertEqual(record["Description of Event"], "Rotor strike on a wire")
        self.assertEqual(record["Damage"], "Nick in one blade")
        self.assertEqual(record["Cost to Repair"], "$1,250.50")
        self.assertEqual(record["Root Cause"], "Wire was not on the map")
        self.assertEqual(record["Mitigation"], "Mark the span before the next pass")
        self.assertEqual(sms.format_cost(0), "$0.00")
        self.assertEqual(sms.format_cost(""), "")
        self.assertEqual(sms.reporting_employee("", "Carl Mulvaney", "Someone Else"), "Carl Mulvaney")
        self.assertEqual(sms.reporting_employee("", "", ""), "")
        with self.assertRaises(ValueError):
            sms.build_hazard_record("Ground", "Something happened")

    def test_save_appends_one_row_on_the_hazard_tab(self):
        class WorksheetNotFound(Exception):
            pass

        class Sheet:
            def __init__(self):
                self.rows = []

            def append_row(self, row, value_input_option=None):
                self.rows.append(list(row))

            def row_values(self, number):
                if number < 1 or number > len(self.rows):
                    return []
                return list(self.rows[number - 1])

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

        book = Book()
        when = datetime(2026, 12, 8, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        first = sms.build_hazard_record("Non-Air", "Shop spill", cost=16, employee="Gary Grant", when=when)
        sms.save_hazard_event(first, book)
        second = sms.build_hazard_record("Air", "Second event", when=when)
        sms.save_hazard_event(second, book)
        sheet = book.tabs[sms.SMS_SHEET]
        self.assertEqual(sheet.rows[0], list(sms.SMS_COLUMNS))
        self.assertEqual(len(sheet.rows), 3)
        header = sheet.rows[0]
        self.assertEqual(sheet.rows[1][header.index("Category")], "Non-Air")
        self.assertEqual(sheet.rows[1][header.index("Cost to Repair")], "$16.00")
        self.assertEqual(sheet.rows[1][header.index("Employee")], "Gary Grant")
        self.assertEqual(sheet.rows[2][header.index("Category")], "Air")
        self.assertEqual(list(book.tabs), [sms.SMS_SHEET])


SCRIPT = """
import streamlit as st
import sms

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self):
        self.rows = []
    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))
    def row_values(self, number):
        if number < 1 or number > len(self.rows):
            return []
        return list(self.rows[number - 1])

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

sms.render_sms(lambda: st.session_state["book"], employee_name="Ron Cline")
"""


class SmsScreenTests(unittest.TestCase):
    def _open(self, category_key):
        at = AppTest.from_string(SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(widget.label == "Incident Reporting" for widget in at.button))
        self.assertFalse(any(widget.label == "Hazard Event" for widget in at.button))
        at.button(key="sms_incident").click().run()
        self.assertTrue(any(widget.label == "Air" for widget in at.button))
        self.assertTrue(any(widget.label == "Non - Air" for widget in at.button))
        at.button(key=category_key).click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(widget.label == "Hazard Event" for widget in at.button))
        self.assertFalse(any(widget.label == "Description of Event" for widget in at.text_area))
        at.button(key="sms_hazard_open_btn").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        return at

    def test_air_hazard_event_saves_and_confirms(self):
        at = self._open("sms_air")
        self.assertTrue(any(widget.value == "Air" for widget in at.subheader))
        self.assertTrue(any("Employee: Ron Cline" in (item.value or "") for item in at.caption))
        at.text_area(key="sms_desc").set_value("Wire strike on the south line").run()
        at.text_area(key="sms_damage").set_value("Blade nick").run()
        at.number_input(key="sms_cost").set_value(80).run()
        at.text_area(key="sms_root").set_value("Span was unmarked").run()
        at.text_area(key="sms_mitigation").set_value("Mark it before the next flight").run()
        at.button(key="sms_hazard_submit").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("Hazard event saved" in (item.value or "") for item in list(at.success) + list(getattr(at, "toast", []))))
        rows = at.session_state["book"].tabs[sms.SMS_SHEET].rows
        self.assertEqual(len(rows), 2)
        header = rows[0]
        saved = rows[1]
        self.assertEqual(saved[header.index("Category")], "Air")
        self.assertEqual(saved[header.index("Employee")], "Ron Cline")
        self.assertEqual(saved[header.index("Description of Event")], "Wire strike on the south line")
        self.assertEqual(saved[header.index("Damage")], "Blade nick")
        self.assertEqual(saved[header.index("Cost to Repair")], "$80.00")
        self.assertEqual(saved[header.index("Root Cause")], "Span was unmarked")
        self.assertEqual(saved[header.index("Mitigation")], "Mark it before the next flight")
        self.assertTrue(saved[header.index("Entry ID")].startswith("HAZ-"))

    def test_non_air_uses_the_same_form(self):
        at = self._open("sms_non_air")
        self.assertTrue(any(widget.value == "Non - Air" for widget in at.subheader))
        at.text_area(key="sms_desc").set_value("Fuel spill in the shop").run()
        at.button(key="sms_hazard_submit").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        rows = at.session_state["book"].tabs[sms.SMS_SHEET].rows
        header = rows[0]
        self.assertEqual(rows[1][header.index("Category")], "Non-Air")
        self.assertEqual(rows[1][header.index("Description of Event")], "Fuel spill in the shop")
        self.assertEqual(rows[1][header.index("Cost to Repair")], "$0.00")

    def test_back_returns_one_level(self):
        at = self._open("sms_air")
        at.button(key="sms_back_incident").click().run()
        self.assertEqual(at.session_state.get("sms_screen"), "incident")
        self.assertTrue(any(widget.label == "Air" for widget in at.button))
        at.button(key="sms_back_menu").click().run()
        self.assertEqual(at.session_state.get("sms_screen"), "menu")
        self.assertTrue(any(widget.label == "Incident Reporting" for widget in at.button))
        at.button(key="sms_back_home").click().run()
        self.assertEqual(at.session_state.get("current_mode"), "Pilot")

    def test_submit_without_a_description_does_not_write(self):
        at = self._open("sms_air")
        at.button(key="sms_hazard_submit").click().run()
        self.assertTrue(any("description" in (item.value or "").lower() for item in at.error))
        self.assertNotIn(sms.SMS_SHEET, at.session_state["book"].tabs)


if __name__ == "__main__":
    unittest.main()
