"""Flight time at clock-out, and totals by aircraft and FAR part. No live Sheets."""
import unittest
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import flight_time as ft
from streamlit.testing.v1 import AppTest


class FlightTimeRecordTests(unittest.TestCase):
    def test_pilots_are_anthony_ron_skylar_and_carl(self):
        self.assertEqual(ft.FLIGHT_PILOTS, ("Anthony Root", "Ron Cline", "Skylar Fingerle", "Carl Mulvaney"))
        self.assertTrue(ft.is_flight_pilot("Skylar Fingerle"))
        self.assertTrue(ft.is_flight_pilot("Carl Mulvaney"))
        self.assertFalse(ft.is_flight_pilot("Barry Markham"))
        self.assertEqual(ft.FLIGHT_AIRCRAFT, ("N893PC", "N480ML", "N480MT"))
        self.assertNotIn("N911WF", ft.FLIGHT_AIRCRAFT)
        self.assertNotIn("N952RB", ft.FLIGHT_AIRCRAFT)
        self.assertEqual(ft.aircraft_choices(), list(ft.FLIGHT_AIRCRAFT))
        self.assertEqual(ft.aircraft_choices("N952RB")[-1], "N952RB")
        self.assertEqual(ft.aircraft_choices("N911WF")[-1], "N911WF")
        self.assertEqual(ft.FAR_PARTS, ("91", "133", "135", "137"))

    def test_hours_round_to_tenths_and_rows_share_one_clock_out(self):
        when = datetime(2026, 12, 9, 16, 5, tzinfo=ZoneInfo("America/Los_Angeles"))
        self.assertEqual(ft.format_hours("1.25"), "1.3")
        self.assertEqual(ft.format_hours("1.3"), "1.3")
        rows = ft.flight_rows_from_entries(
            "Anthony Root",
            date(2026, 12, 9),
            "2026-12-09 16:05:00",
            [
                {"aircraft": "N480ML", "hours": 1.3, "part": "137"},
                {"aircraft": "", "hours": 0, "part": ""},
                {"aircraft": "N893PC", "hours": 0.5, "part": "91"},
            ],
            when=when,
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Hours"], "1.3")
        self.assertEqual(rows[0]["FAR Part"], "137")
        self.assertEqual(rows[0]["Aircraft"], "N480ML")
        self.assertEqual(rows[0]["Pilot"], "Anthony Root")
        self.assertEqual(rows[0]["Date"], "2026-12-09")
        self.assertEqual(rows[0]["Clock Out"], "2026-12-09 16:05:00")
        with self.assertRaisesRegex(ValueError, "aircraft"):
            ft.build_flight_record("Ron Cline", "N952RB", "91", 1.0, date(2026, 12, 9), "2026-12-09 16:05:00")
        saved = {
            "Entry ID": "FLT-old",
            "Pilot": "Ron Cline",
            "Aircraft": "N952RB",
            "FAR Part": "91",
            "Hours": "1.0",
            "Date": "2026-12-09",
            "Clock Out": "2026-12-09 16:05:00",
        }
        self.assertIsNone(ft.flight_edit_if_changed(saved, "N952RB", 1.0, "91"))
        moved = ft.flight_edit_if_changed(saved, "N952RB", 1.0, "91", entry_date=date(2026, 12, 7))
        self.assertEqual(moved["Date"], "2026-12-07")
        self.assertEqual(moved["Record Kind"], "Edit")
        self.assertEqual(moved["Corrects"], "FLT-old")
        self.assertEqual(moved["Hours"], "1.0")
        utc_morning = datetime(2026, 12, 10, 7, 30, tzinfo=ZoneInfo("UTC"))
        pacific_day = ft.build_flight_record(
            "Ron Cline", "N893PC", "137", 1.1, utc_morning, "2026-12-09 23:30:00",
            when=datetime(2026, 12, 9, 23, 30, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(pacific_day["Date"], "2026-12-09")
        edited = ft.flight_edit_if_changed(saved, "N952RB", 1.3, "91")
        self.assertEqual(edited["Aircraft"], "N952RB")
        self.assertEqual(edited["Hours"], "1.3")
        self.assertEqual(edited["Record Kind"], "Edit")
        totals = ft.summarize_flights(ft.filter_flights([saved, edited], "Ron Cline"))
        self.assertEqual(totals["by_aircraft"]["N952RB"], Decimal("1.3"))
        self.assertEqual(rows[1]["Clock Out"], rows[0]["Clock Out"])
        self.assertTrue(rows[0]["Entry ID"].startswith("FLT-"))
        with self.assertRaises(ValueError):
            ft.flight_rows_from_entries(
                "Ron Cline", date(2026, 12, 9), "2026-12-09 16:05:00",
                [{"aircraft": "N480ML", "hours": 1, "part": ""}],
            )

    def test_one_save_writes_every_row_together(self):
        class WorksheetNotFound(Exception):
            pass

        class Sheet:
            def __init__(self):
                self.rows = []
                self.batch_writes = 0

            def append_row(self, row, value_input_option=None):
                self.rows.append(list(row))

            def append_rows(self, rows, value_input_option=None):
                self.batch_writes += 1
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

        when = datetime(2026, 12, 9, 16, 5, tzinfo=ZoneInfo("America/Los_Angeles"))
        records = ft.flight_rows_from_entries(
            "Ron Cline", date(2026, 12, 9), "2026-12-09 16:05:00",
            [
                {"aircraft": "N893PC", "hours": 2, "part": "133"},
                {"aircraft": "N480ML", "hours": 1.3, "part": "137"},
            ],
            when=when,
        )
        book = Book()
        ft.save_flight_rows(records, book)
        sheet = book.tabs[ft.FLIGHT_SHEET]
        self.assertEqual(sheet.batch_writes, 1)
        self.assertEqual(len(sheet.rows), 3)
        loaded = ft.load_flight_records(book)
        totals = ft.summarize_flights(ft.filter_flights(loaded, "Ron Cline", date(2026, 12, 1), date(2026, 12, 31)))
        self.assertEqual(totals["by_aircraft"]["N893PC"], Decimal("2.0"))
        self.assertEqual(totals["by_aircraft"]["N480ML"], Decimal("1.3"))
        self.assertEqual(totals["by_part"]["133"], Decimal("2.0"))
        self.assertEqual(totals["by_part"]["137"], Decimal("1.3"))
        self.assertEqual(ft.filter_flights(loaded, "Carl Mulvaney"), [])
        self.assertEqual(ft.filter_flights(loaded, "", date(2026, 12, 10), date(2026, 12, 10)), [])


STEP_SCRIPT = """
import streamlit as st
import flight_time as ft

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self):
        self.rows = []
        self.batch_writes = 0
    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))
    def append_rows(self, rows, value_input_option=None):
        self.batch_writes += 1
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

outcome = ft.render_clock_out_step("Carl Mulvaney", "2026-12-09", "t_")
if outcome == "skipped":
    st.session_state["clocked_out"] = True
elif outcome:
    ft.save_flight_rows(outcome, st.session_state["book"])
    st.session_state["clocked_out"] = True
"""

TOTALS_SCRIPT = """
import streamlit as st
import flight_time as ft

class Sheet:
    def __init__(self, rows):
        self.rows = rows
    def row_values(self, number):
        return list(self.rows[number - 1])
    def get_all_values(self):
        return [list(row) for row in self.rows]

class WorksheetNotFound(Exception):
    pass

class Book:
    def __init__(self):
        header = list(ft.FLIGHT_COLUMNS)
        self.tabs = {ft.FLIGHT_SHEET: Sheet([
            header,
            ["FLT-1", "2026-12-09 16:05:00", "2026-12-09", "Ron Cline", "N893PC", "91", "1.5", "2026-12-09 16:05:00"],
            ["FLT-2", "2026-12-09 16:05:00", "2026-12-09", "Carl Mulvaney", "N480ML", "137", "2.0", "2026-12-09 16:05:00"],
        ])}
    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]

ft.render_flight_totals(lambda: Book())
"""


class AddedFlightTests(unittest.TestCase):
    def test_a_hidden_day_keeps_the_typed_flight(self):
        store = {}
        day = date(2026, 12, 9)
        drafts = ft.flight_drafts(store, "Ron Cline", day)
        draft = ft.new_flight_draft()
        drafts.append(draft)
        ft.remember_flight_draft(draft, "N893PC", 1.25, "135", True)
        self.assertEqual(draft["hours"], 1.25)
        ft.remember_flight_draft(draft, "", 0, "", False)
        self.assertEqual(draft["aircraft"], "N893PC")
        self.assertEqual(draft["part"], "135")
        self.assertNotIn("gen", ft.flight_draft_key("Ron Cline"))
        ready, remain = ft.take_complete_drafts(
            "Ron Cline", day, drafts, "2026-12-09 17:00:00",
            when=datetime(2026, 12, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(remain, [])
        self.assertEqual(ready[0]["Date"], "2026-12-09")
        self.assertEqual(ready[0]["Pilot"], "Ron Cline")
        self.assertEqual(ready[0]["Aircraft"], "N893PC")
        self.assertEqual(ready[0]["FAR Part"], "135")
        self.assertEqual(ready[0]["Hours"], "1.3")
        self.assertTrue(ready[0]["Entry ID"].startswith("FLT-"))
        self.assertEqual(ready[0]["Clock Out"], "2026-12-09 17:00:00")
        self.assertEqual(ready[0]["Record Kind"], "Original")
        blank = ft.new_flight_draft()
        ready_blank, still = ft.take_complete_drafts("Skylar Fingerle", day, [blank], "2026-12-09 12:00:00")
        self.assertEqual(ready_blank, [])
        self.assertEqual(still, [blank])
        self.assertFalse(ft.is_flight_pilot("Barry Markham"))
        self.assertTrue(ft.is_flight_pilot("Skylar Fingerle"))


ADD_SCRIPT = '''
import streamlit as st
import flight_time as ft
from datetime import date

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

day = date(2026, 12, 9)
drafts = ft.flight_drafts(st.session_state, "Ron Cline", day)
outcome = ft.render_added_flights("Ron Cline", day, drafts, "t_", "2026-12-09 17:00:00")
if outcome and outcome[0] == "add":
    drafts.append(ft.new_flight_draft())
    st.rerun()
elif outcome and outcome[0] == "save":
    ft.save_flight_rows([outcome[1]], st.session_state["book"])
    if outcome[2] in drafts:
        drafts.remove(outcome[2])
    st.session_state["saved_flight"] = outcome[1]
    st.rerun()
'''


class FlightTimeScreenTests(unittest.TestCase):
    def test_no_flight_time_does_not_write_a_row(self):
        at = AppTest.from_string(STEP_SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(widget.label == "No flight time today" for widget in at.button))
        self.assertTrue(any(widget.label == "Save flight time" for widget in at.button))
        at.button(key="t_flight_none").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(at.session_state.get("clocked_out"))
        self.assertNotIn(ft.FLIGHT_SHEET, at.session_state["book"].tabs)

    def test_two_flights_save_in_one_batch_then_clock_out(self):
        at = AppTest.from_string(STEP_SCRIPT, default_timeout=30).run()
        at.segmented_control(key="t_flight_ac_0").set_value("N480ML").run()
        at.number_input(key="t_flight_hrs_0").set_value(1.3).run()
        at.segmented_control(key="t_flight_part_0").set_value("137").run()
        at.button(key="t_flight_add").click().run()
        at.segmented_control(key="t_flight_ac_1").set_value("N893PC").run()
        at.number_input(key="t_flight_hrs_1").set_value(0.4).run()
        at.segmented_control(key="t_flight_part_1").set_value("91").run()
        at.button(key="t_flight_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(at.session_state.get("clocked_out"))
        sheet = at.session_state["book"].tabs[ft.FLIGHT_SHEET]
        self.assertEqual(sheet.batch_writes, 1)
        self.assertEqual(len(sheet.rows), 3)
        header = sheet.rows[0]
        self.assertEqual(sheet.rows[1][header.index("Pilot")], "Carl Mulvaney")
        self.assertEqual(sheet.rows[1][header.index("Aircraft")], "N480ML")
        self.assertEqual(sheet.rows[1][header.index("FAR Part")], "137")
        self.assertEqual(sheet.rows[1][header.index("Hours")], "1.3")
        self.assertEqual(sheet.rows[2][header.index("Aircraft")], "N893PC")
        self.assertEqual(sheet.rows[2][header.index("Hours")], "0.4")
        self.assertEqual(sheet.rows[1][header.index("Clock Out")], sheet.rows[2][header.index("Clock Out")])

    def test_totals_view_splits_aircraft_and_far_part(self):
        at = AppTest.from_string(TOTALS_SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        pilot = at.segmented_control(key="flight_totals_pilot")
        self.assertEqual(
            list(pilot.options),
            ["Anthony Root", "Ron Cline", "Skylar Fingerle", "Carl Mulvaney"],
        )
        at.date_input(key="flight_totals_from").set_value(date(2026, 12, 1)).run()
        at.date_input(key="flight_totals_through").set_value(date(2026, 12, 31)).run()
        at.segmented_control(key="flight_totals_pilot").set_value("Ron Cline").run()
        text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("N893PC — 1.5 hours", text)
        self.assertIn("FAR 91 — 1.5 hours", text)
        self.assertNotIn("N480ML — 2.0 hours", text)
        printed = " ".join(item.value or "" for item in at.markdown)
        self.assertNotIn("/media/", printed)
        self.assertIn("Opens in a new tab. Tap Done or close to return.", " ".join(item.value or "" for item in at.caption))
        self.assertTrue(any(item.label == "Save PDF" for item in at.download_button))
        self.assertNotIn("Inspection reports", text)

        carl = AppTest.from_string(TOTALS_SCRIPT, default_timeout=30)
        carl.session_state["flight_totals_pilot"] = "Carl Mulvaney"
        carl.run()
        self.assertFalse(list(carl.exception), [str(item) for item in carl.exception])
        carl.date_input(key="flight_totals_from").set_value(date(2026, 12, 1)).run()
        carl.date_input(key="flight_totals_through").set_value(date(2026, 12, 31)).run()
        text = " ".join(item.value or "" for item in carl.markdown)
        self.assertIn("N480ML — 2.0 hours", text)
        self.assertIn("FAR 137 — 2.0 hours", text)
        self.assertNotIn("N893PC — 1.5 hours", text)
        self.assertNotIn("Print Flight and Duty Report", " ".join(item.value or "" for item in carl.markdown))
        self.assertNotIn("Inspection reports", text)
        carl.segmented_control(key="flight_totals_pilot").set_value("Skylar Fingerle").run()
        self.assertIn("No flight time in that range.", " ".join(item.value or "" for item in carl.info))
        self.assertNotIn("Print Flight and Duty Report", " ".join(item.value or "" for item in carl.markdown))

    def test_add_flight_on_a_past_day_saves_and_counts(self):
        import inspection_reports as ir
        at = AppTest.from_string(ADD_SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(item.label == "Add flight" for item in at.button))
        at.button(key="t_add").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("New flight" in (item.value or "") for item in at.markdown))
        local_id = at.session_state["flight_drafts_Ron Cline"]["2026-12-09"][0]["local_id"]
        at.segmented_control(key="t_" + local_id + "_ac").set_value("N893PC").run()
        at.number_input(key="t_" + local_id + "_hrs").set_value(1.3).run()
        at.segmented_control(key="t_" + local_id + "_part").set_value("135").run()
        stored = at.session_state["flight_drafts_Ron Cline"]["2026-12-09"][0]
        self.assertEqual(stored["aircraft"], "N893PC")
        self.assertEqual(stored["hours"], 1.3)
        self.assertEqual(stored["part"], "135")
        at.button(key="t_" + local_id + "_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        saved = at.session_state["saved_flight"]
        self.assertEqual(saved["Date"], "2026-12-09")
        self.assertEqual(saved["Pilot"], "Ron Cline")
        self.assertEqual(saved["Hours"], "1.3")
        loaded = ft.load_flight_records(at.session_state["book"])
        totals = ft.summarize_flights(ft.filter_flights(loaded, "Ron Cline", date(2026, 12, 1), date(2026, 12, 31)))
        self.assertEqual(totals["by_aircraft"]["N893PC"], Decimal("1.3"))
        self.assertEqual(totals["by_part"]["135"], Decimal("1.3"))
        report = ir.pilot_duty_report(None, loaded, 2026, 12, pilots=["Ron Cline"])
        self.assertEqual(report["people"][0]["rows"][8]["flight_total"], Decimal("1.3"))
        self.assertEqual(report["people"][0]["rows"][8]["parts"]["135"], Decimal("1.3"))
        self.assertEqual(at.session_state["flight_drafts_Ron Cline"]["2026-12-09"], [])


if __name__ == "__main__":
    unittest.main()
