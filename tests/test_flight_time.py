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


def _flight(entry_id, day, pilot, aircraft, part, hours, stamp="2026-12-09 16:05:00"):
    return {
        "Entry ID": entry_id,
        "Timestamp": stamp,
        "Date": day.isoformat() if hasattr(day, "isoformat") else str(day),
        "Pilot": pilot,
        "Aircraft": aircraft,
        "FAR Part": part,
        "Hours": hours,
        "Clock Out": stamp,
        "Corrects": "",
        "Record Kind": "Original",
    }


class FlightTotalsTests(unittest.TestCase):
    def test_engine_map_matches_the_ships_in_the_repo(self):
        self.assertEqual(ft.FLIGHT_ENGINE["N893PC"], "piston")
        self.assertEqual(ft.FLIGHT_ENGINE["N480ML"], "turbine")
        self.assertEqual(ft.FLIGHT_ENGINE["N480MT"], "turbine")
        self.assertEqual(ft.engine_type("N893PC – Robinson R44 Raven II (SN 14940)"), "piston")
        self.assertEqual(ft.engine_type("N480ML – Enstrom 480 Turbine (SN 5032)"), "turbine")
        self.assertEqual(ft.engine_type("N480MT"), "turbine")
        self.assertEqual(ft.engine_type("N952RB"), "")
        self.assertEqual(ft.window_start(date(2026, 12, 16), "12"), date(2025, 12, 16))
        self.assertEqual(ft.window_start(date(2026, 12, 16), "90"), date(2026, 9, 17))
        self.assertEqual(ft.shift_months(date(2024, 3, 31), 1), date(2024, 2, 29))

    def test_newest_starting_row_wins_and_hours_are_tenths(self):
        when = datetime(2026, 12, 1, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        later = datetime(2026, 12, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        first = ft.build_totals_record("Ron Cline", date(2026, 6, 1), 100, 40, 30, 8, when=when)
        second = ft.build_totals_record("Ron Cline", date(2026, 12, 1), "10.25", "5", 20, 4, when=later)
        other = ft.build_totals_record("Anthony Root", date(2026, 12, 1), 1, 2, 3, 4, when=later)
        self.assertEqual(first["Turbine TT"], "100.0")
        self.assertEqual(second["Turbine TT"], "10.3")
        self.assertEqual(second["Piston TT"], "5.0")
        self.assertEqual(first["Total Flight Time"], "")
        self.assertEqual(second["Total Flight Time"], "")
        self.assertTrue(second["Entry ID"].startswith("FTT-"))
        self.assertNotIn("Rotorcraft", second)
        kept = ft.build_totals_record("Ron Cline", date(2026, 12, 1), 100, 50, 0, 0, total=150)
        self.assertEqual(kept["Total Flight Time"], "150.0")
        rounded = ft.build_totals_record("Ron Cline", date(2026, 12, 1), 100, 50, 0, 0, total="200.25")
        self.assertEqual(rounded["Total Flight Time"], "200.3")
        with self.assertRaisesRegex(ValueError, "TT rotorcraft"):
            ft.build_totals_record("Ron Cline", date(2026, 12, 1), 100, 50, 0, 0, total=149)
        with self.assertRaisesRegex(ValueError, "negative"):
            ft.build_totals_record("Ron Cline", date(2026, 12, 1), 0, 0, 0, 0, total=-1)
        self.assertEqual(ft.latest_pilot_total([first, other, second], "Ron Cline"), second)
        self.assertEqual(ft.latest_pilot_total([second, first], "Ron Cline")["Turbine TT"], "10.3")
        same_time = dict(first, **{"Timestamp": second["Timestamp"]})
        self.assertEqual(ft.latest_pilot_total([same_time, second], "Ron Cline")["Entry ID"], second["Entry ID"])
        with self.assertRaises(ValueError):
            ft.build_totals_record("Ron Cline", date(2026, 12, 1), -1, 0, 0, 0)
        with self.assertRaises(ValueError):
            ft.build_totals_record("Barry Markham", date(2026, 12, 1), 1, 0, 0, 0)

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

        book = Book()
        ft.save_totals_row(first, book)
        ft.save_totals_row(second, book)
        sheet = book.tabs[ft.FLIGHT_TOTALS_SHEET]
        self.assertEqual(sheet.rows[0], list(ft.FLIGHT_TOTALS_COLUMNS))
        self.assertEqual(len(sheet.rows), 3)
        loaded = ft.load_totals_records(book)
        self.assertEqual(ft.latest_pilot_total(loaded, "Ron Cline")["As Of"], "2026-12-01")
        self.assertEqual(ft.latest_pilot_total(loaded, "Ron Cline")["Turbine TT"], "10.3")

    def test_running_totals_add_flights_after_the_as_of_date(self):
        starting = {
            "Pilot": "Ron Cline",
            "As Of": "2026-12-01",
            "Turbine TT": "100.0",
            "Piston TT": "50.0",
            "Last 12 Months": "40.0",
            "Last 90 Days": "8.0",
            "Timestamp": "2026-12-01 09:00:00",
        }
        flights = [
            _flight("a", date(2026, 11, 1), "Ron Cline", "N480MT", "137", "3.0"),
            _flight("b", date(2026, 12, 1), "Ron Cline", "N893PC", "91", "2.0"),
            _flight("c", date(2026, 12, 2), "Ron Cline", "N480ML", "137", "1.5"),
            _flight("d", date(2026, 12, 10), "Ron Cline", "N893PC", "135", "0.4"),
            _flight("e", date(2026, 12, 11), "Ron Cline", "N952RB", "91", "9.0"),
        ]
        summary = ft.pilot_time_summary(flights, starting, date(2026, 12, 16))
        self.assertEqual(summary["turbine"], Decimal("101.5"))
        self.assertEqual(summary["piston"], Decimal("50.4"))
        self.assertEqual(summary["rotorcraft"], Decimal("151.9"))
        self.assertEqual(summary["last_12_months"], Decimal("41.9"))
        self.assertEqual(summary["last_90_days"], Decimal("9.9"))
        self.assertIn("2026-12-01", summary["last_12_note"])
        self.assertIn("starting total", summary["last_12_note"])
        self.assertIn("2026-12-01", summary["last_90_note"])
        # Blank total: rotor starting hours plus every later log, including N952RB.
        # The Nov 1 and Dec 1 flights stay inside the starting numbers.
        self.assertEqual(summary["total_flight"], Decimal("160.9"))
        self.assertTrue(summary["total_flight_from_rotor"])
        self.assertIn("not saved", summary["total_flight_note"])
        self.assertIn("2026-12-01", summary["total_flight_note"])

    def test_rolling_window_uses_only_logs_once_it_starts_after_the_as_of_date(self):
        starting = {
            "Pilot": "Anthony Root",
            "As Of": "2025-01-01",
            "Turbine TT": "500.0",
            "Piston TT": "20.0",
            "Last 12 Months": "80.0",
            "Last 90 Days": "15.0",
            "Timestamp": "2025-01-01 09:00:00",
        }
        flights = [
            _flight("old", date(2025, 6, 1), "Anthony Root", "N480MT", "137", "9.0"),
            _flight("year", date(2026, 1, 15), "Anthony Root", "N480ML", "91", "2.0"),
            _flight("recent", date(2026, 11, 1), "Anthony Root", "N893PC", "135", "1.0"),
        ]
        summary = ft.pilot_time_summary(flights, starting, date(2026, 12, 16))
        self.assertEqual(summary["turbine"], Decimal("511.0"))
        self.assertEqual(summary["piston"], Decimal("21.0"))
        self.assertEqual(summary["rotorcraft"], Decimal("532.0"))
        self.assertEqual(summary["last_12_months"], Decimal("3.0"))
        self.assertEqual(summary["last_90_days"], Decimal("1.0"))
        self.assertEqual(summary["last_12_note"], "")
        self.assertEqual(summary["last_90_note"], "")
        logged_only = ft.pilot_time_summary(flights, None, date(2026, 12, 16))
        self.assertEqual(logged_only["turbine"], Decimal("11.0"))
        self.assertEqual(logged_only["piston"], Decimal("1.0"))
        self.assertEqual(logged_only["rotorcraft"], Decimal("12.0"))
        self.assertEqual(logged_only["total_flight"], Decimal("12.0"))
        self.assertFalse(logged_only["total_flight_from_rotor"])
        self.assertEqual(logged_only["total_flight_note"], "Fixed wing and rotor wing.")
        self.assertEqual(logged_only["as_of"], None)
        self.assertEqual(logged_only["last_12_note"], "")

    def test_total_flight_time_adds_every_later_flight_once(self):
        starting = {
            "Pilot": "Ron Cline",
            "As Of": "2026-12-01",
            "Turbine TT": "100.0",
            "Piston TT": "50.0",
            "Last 12 Months": "40.0",
            "Last 90 Days": "8.0",
            "Total Flight Time": "200.0",
            "Timestamp": "2026-12-01 09:00:00",
        }
        flights = [
            _flight("a", date(2026, 11, 1), "Ron Cline", "N480MT", "137", "3.0"),
            _flight("b", date(2026, 12, 1), "Ron Cline", "N911WF", "91", "4.0"),
            _flight("c", date(2026, 12, 2), "Ron Cline", "N480ML", "137", "1.5"),
            _flight("d", date(2026, 12, 10), "Ron Cline", "N893PC", "135", "0.4"),
            _flight("e", date(2026, 12, 11), "Ron Cline", "N952RB", "91", "9.0"),
            _flight("f", date(2026, 12, 20), "Ron Cline", "N911WF", "91", "6.0"),
        ]
        summary = ft.pilot_time_summary(flights, starting, date(2026, 12, 16))
        self.assertEqual(summary["rotorcraft"], Decimal("151.9"))
        self.assertEqual(summary["total_flight"], Decimal("210.9"))
        self.assertFalse(summary["total_flight_from_rotor"])
        self.assertIn("Includes the starting total as of 2026-12-01.", summary["total_flight_note"])
        self.assertNotEqual(summary["total_flight"], Decimal("200.0") + summary["rotorcraft"])

        blank = dict(starting, **{"Total Flight Time": "  "})
        fallback = ft.pilot_time_summary(flights, blank, date(2026, 12, 16))
        self.assertTrue(fallback["total_flight_from_rotor"])
        self.assertEqual(fallback["total_flight"], Decimal("160.9"))

        zero = dict(starting, **{"Total Flight Time": "0.0", "Turbine TT": "0.0", "Piston TT": "0.0"})
        entered_zero = ft.pilot_time_summary(flights, zero, date(2026, 12, 16))
        self.assertFalse(entered_zero["total_flight_from_rotor"])
        self.assertEqual(entered_zero["total_flight"], Decimal("10.9"))

        mixed = [
            _flight("rotor", date(2026, 12, 2), "Skylar Fingerle", "N480ML", "91", "1.5"),
            _flight("fixed", date(2026, 12, 3), "Skylar Fingerle", "N911WF", "91", "2.0"),
        ]
        logged = ft.pilot_time_summary(mixed, None, date(2026, 12, 16))
        self.assertEqual(logged["rotorcraft"], Decimal("1.5"))
        self.assertEqual(logged["total_flight"], Decimal("3.5"))

    def test_old_totals_sheet_keeps_its_rows_when_total_flight_time_is_added(self):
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

            def update(self, range_name, values, value_input_option=None):
                if range_name == "A1":
                    self.rows[0] = list(values[0])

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

        old_header = [name for name in ft.FLIGHT_TOTALS_COLUMNS if name != "Total Flight Time"]
        old_row = ["FTT-old", "2026-12-01 09:00:00", "Ron Cline", "2026-12-01", "100.0", "50.0", "40.0", "8.0"]
        book = Book()
        sheet = Sheet()
        sheet.rows = [list(old_header), list(old_row)]
        book.tabs[ft.FLIGHT_TOTALS_SHEET] = sheet
        loaded = ft.load_totals_records(book)
        self.assertEqual(loaded[0]["Turbine TT"], "100.0")
        self.assertEqual(loaded[0]["Piston TT"], "50.0")
        self.assertEqual(loaded[0]["Total Flight Time"], "")
        summary = ft.pilot_time_summary([], loaded[0], date(2026, 12, 16))
        self.assertEqual(summary["total_flight"], Decimal("150.0"))
        self.assertEqual(summary["rotorcraft"], Decimal("150.0"))
        self.assertTrue(summary["total_flight_from_rotor"])
        ft.ensure_totals_worksheet(book)
        self.assertEqual(sheet.rows[0][-1], "Total Flight Time")
        self.assertEqual(sheet.rows[1], old_row)
        saved = ft.build_totals_record(
            "Ron Cline", date(2026, 12, 1), 100, 50, 40, 8, total=180,
            when=datetime(2026, 12, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        ft.save_totals_row(saved, book)
        self.assertEqual(sheet.rows[1], old_row)
        total_index = sheet.rows[0].index("Total Flight Time")
        self.assertEqual(sheet.rows[2][total_index], "180.0")
        latest = ft.latest_pilot_total(ft.load_totals_records(book), "Ron Cline")
        self.assertEqual(latest["Total Flight Time"], "180.0")
        self.assertEqual(latest["Turbine TT"], "100.0")

    def test_flight_list_csv_has_the_rows_and_a_total(self):
        rows = ft.flight_list_rows([
            _flight("b", date(2026, 12, 10), "Ron Cline", "N480ML", "137", "1.25"),
            _flight("a", date(2026, 12, 9), "Ron Cline", "N893PC", "91", "1.5"),
        ])
        self.assertEqual([row["Date"] for row in rows], ["2026-12-09", "2026-12-10"])
        self.assertEqual(rows[1]["Hours"], "1.3")
        self.assertEqual(ft.flight_list_total(rows), Decimal("2.8"))
        csv_text = ft.flight_list_csv(rows)
        self.assertIn("Date,Aircraft,FAR Part,Hours", csv_text)
        self.assertIn("2026-12-09,N893PC,91,1.5", csv_text)
        self.assertIn("2026-12-10,N480ML,137,1.3", csv_text)
        self.assertTrue(csv_text.strip().endswith("Total,,,2.8"))


TOTALS_SAVE_SCRIPT = """
import streamlit as st
import flight_time as ft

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
        header = list(ft.FLIGHT_COLUMNS)
        self.tabs = {ft.FLIGHT_SHEET: Sheet()}
        self.tabs[ft.FLIGHT_SHEET].rows = [
            header,
            ["FLT-1", "2026-12-09 16:05:00", "2026-12-09", "Ron Cline", "N893PC", "91", "1.5", "2026-12-09 16:05:00", "", "Original"],
        ]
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
ft.render_flight_totals(lambda: st.session_state["book"])
"""


OLD_TOTALS_SCRIPT = """
import streamlit as st
import flight_time as ft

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
        header = list(ft.FLIGHT_COLUMNS)
        flights = Sheet()
        flights.rows = [
            header,
            ["FLT-1", "2026-12-01 16:05:00", "2026-12-01", "Ron Cline", "N893PC", "91", "2.0", "2026-12-01 16:05:00", "", "Original"],
            ["FLT-2", "2026-12-02 16:05:00", "2026-12-02", "Ron Cline", "N480ML", "137", "1.5", "2026-12-02 16:05:00", "", "Original"],
            ["FLT-3", "2026-12-03 16:05:00", "2026-12-03", "Ron Cline", "N911WF", "91", "2.0", "2026-12-03 16:05:00", "", "Original"],
        ]
        old_header = [name for name in ft.FLIGHT_TOTALS_COLUMNS if name != "Total Flight Time"]
        totals = Sheet()
        totals.rows = [
            old_header,
            ["FTT-old", "2026-12-01 09:00:00", "Ron Cline", "2026-12-01", "100.0", "50.0", "40.0", "8.0"],
        ]
        self.tabs = {ft.FLIGHT_SHEET: flights, ft.FLIGHT_TOTALS_SHEET: totals}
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
ft.render_flight_totals(lambda: st.session_state["book"])
"""


class FlightTotalsScreenTests(unittest.TestCase):
    def test_save_starting_totals_then_show_the_running_numbers(self):
        at = AppTest.from_string(TOTALS_SAVE_SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(item.label == "Starting totals" for item in at.expander))
        self.assertTrue(any(item.label == "Save starting totals" for item in at.button))
        at.session_state["flight_totals_pilot"] = "Ron Cline"
        at.run()
        at.date_input(key="flight_totals_from").set_value(date(2026, 12, 1)).run()
        at.date_input(key="flight_totals_through").set_value(date(2026, 12, 31)).run()
        at.date_input(key="flight_start_Ron_Cline_asof").set_value(date(2026, 12, 1)).run()
        at.number_input(key="flight_start_Ron_Cline_turbine").set_value(10).run()
        at.number_input(key="flight_start_Ron_Cline_piston").set_value(5).run()
        at.number_input(key="flight_start_Ron_Cline_last12").set_value(20).run()
        at.number_input(key="flight_start_Ron_Cline_last90").set_value(8).run()
        at.number_input(key="flight_start_Ron_Cline_total").set_value(0).run()
        at.button(key="flight_start_Ron_Cline_save").click().run()
        self.assertTrue(any("TT rotorcraft" in (item.value or "") for item in at.error))
        self.assertNotIn(ft.FLIGHT_TOTALS_SHEET, at.session_state["book"].tabs)
        at.number_input(key="flight_start_Ron_Cline_total").set_value(20).run()
        at.button(key="flight_start_Ron_Cline_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(item.value == "Starting totals saved." for item in at.success))
        text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("Total flight time — 21.5", text)
        self.assertIn("TT turbine rotorcraft — 10.0", text)
        self.assertIn("TT piston rotorcraft — 6.5", text)
        self.assertIn("TT rotorcraft — 16.5", text)
        captions = " ".join(item.value or "" for item in at.caption)
        self.assertIn("Includes the starting total as of 2026-12-01.", captions)
        self.assertIn("Fixed wing and rotor wing.", captions)
        self.assertIn("2026-12-09 · N893PC · FAR 91 · 1.5", text)
        self.assertIn("Flights total — 1.5 hours", text)
        self.assertIn("N893PC — 1.5 hours", text)
        self.assertIn("FAR 91 — 1.5 hours", text)
        self.assertTrue(any(item.label == "Download CSV" for item in at.download_button))
        sheet = at.session_state["book"].tabs[ft.FLIGHT_TOTALS_SHEET]
        self.assertEqual(len(sheet.rows), 2)
        self.assertEqual(sheet.rows[0], list(ft.FLIGHT_TOTALS_COLUMNS))
        self.assertEqual(sheet.rows[1][sheet.rows[0].index("Total Flight Time")], "20.0")

    def test_old_row_shows_rotor_fallback_until_a_total_is_saved(self):
        at = AppTest.from_string(OLD_TOTALS_SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        at.session_state["flight_totals_pilot"] = "Ron Cline"
        at.run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        text = " ".join(item.value or "" for item in at.markdown)
        captions = " ".join(item.value or "" for item in at.caption)
        self.assertIn("Total flight time — 153.5", text)
        self.assertIn("TT rotorcraft — 151.5", text)
        self.assertIn("Starting total flight time is not saved.", captions)
        self.assertIn("No starting total flight time is saved yet.", captions)
        self.assertEqual(at.number_input(key="flight_start_Ron_Cline_total").value, 150.0)
        self.assertEqual(at.number_input(key="flight_start_Ron_Cline_turbine").value, 100.0)
        sheet = at.session_state["book"].tabs[ft.FLIGHT_TOTALS_SHEET]
        old_row = list(sheet.rows[1])
        at.number_input(key="flight_start_Ron_Cline_total").set_value(190).run()
        at.button(key="flight_start_Ron_Cline_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("Total flight time — 193.5", text)
        self.assertIn("TT rotorcraft — 151.5", text)
        self.assertNotIn("Total flight time — 343.5", text)
        sheet = at.session_state["book"].tabs[ft.FLIGHT_TOTALS_SHEET]
        self.assertEqual(sheet.rows[0][-1], "Total Flight Time")
        self.assertEqual(sheet.rows[1], old_row)
        self.assertEqual(len(old_row), 8)
        self.assertEqual(sheet.rows[2][sheet.rows[0].index("Total Flight Time")], "190.0")


if __name__ == "__main__":
    unittest.main()
