"""Duty-log hour math, rest gaps, rolling windows, and air miles. No live Sheets."""
import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import duty_log as duty
from streamlit.testing.v1 import AppTest


def _row(entry_id, employee, day, on_duty, off_duty, hours, created="2026-12-01 08:00:00", corrects="", kind="Original"):
    return {
        "Entry ID": entry_id,
        "Created At": created,
        "Employee": employee,
        "Date": day.isoformat() if hasattr(day, "isoformat") else day,
        "On Duty": on_duty,
        "Off Duty": off_duty,
        "Total On Duty Hours": duty.format_hours(hours),
        "Drove CMV": "Y",
        "Truck": "Heli2",
        "Corrects": corrects,
        "Record Kind": kind,
    }


class DutyMathTests(unittest.TestCase):
    def test_clock_stamps_fill_the_duty_period(self):
        filled = duty.period_from_stamps(
            {"time": "2026-12-09 07:15:22", "lat": "46.996000", "lon": "-120.548000"},
            {"time": "2026-12-09 16:05:01", "lat": "47.010000", "lon": "-120.550000"},
        )
        self.assertFalse(filled["missing_clock_in"])
        self.assertEqual(filled["on_text"], "07:15")
        self.assertEqual(filled["off_text"], "16:05")
        self.assertFalse(filled["out_before_in"])
        reversed_clocks = duty.period_from_stamps(
            {"time": "2026-12-09 07:00:00"},
            {"time": "2026-12-09 05:30:00"},
        )
        self.assertTrue(reversed_clocks["out_before_in"])
        self.assertIsNone(duty.same_day_hours(reversed_clocks["on"], reversed_clocks["off"]))
        self.assertEqual(duty.period_hours("22:00", "06:00"), Decimal("8"))
        missing = duty.period_from_stamps(
            None,
            {"time": "2026-12-09 16:05:01"},
            now=datetime(2026, 12, 9, 16, 5, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertTrue(missing["missing_clock_in"])
        self.assertEqual(missing["on_text"], "")
        self.assertEqual(missing["off_text"], "16:05")
        self.assertIn("No clock-in", duty.MISSING_CLOCK_IN_NOTE)
    def test_period_hours_and_fourteen_hour_window(self):
        self.assertEqual(duty.period_hours("06:00", "14:30"), Decimal("8.5"))
        self.assertEqual(duty.period_hours("22:00", "06:00"), Decimal("8"))
        self.assertEqual(duty.duty_window_hours([{"on": "06:00", "off": "20:00"}]), Decimal("14"))
        self.assertGreater(duty.duty_window_hours([{"on": "05:00", "off": "12:00"}, {"on": "13:00", "off": "20:00"}]), Decimal("14"))
        messages, _miles = duty.fmcsa_warnings(
            "Gary Grant", date(2026, 12, 9),
            [{"on": "05:00", "off": "21:00"}],
            [],
            "Y",
        )
        self.assertTrue(any("14 hours" in text for level, text in messages if level == "warn"))

    def test_ten_hour_rest_gap(self):
        day = date(2026, 12, 9)
        history = [_row("DUTY-y", "Gary Grant", day - timedelta(days=1), "08:00", "21:00", 13)]
        rest = duty.rest_before_hours(history, day, "06:00")
        self.assertEqual(rest, Decimal("9"))
        messages, _miles = duty.fmcsa_warnings(
            "Gary Grant", day, [{"on": "06:00", "off": "14:00"}], history, "Y",
        )
        self.assertTrue(any("10 consecutive" in text for level, text in messages if level == "warn"))
        enough = duty.rest_before_hours(
            [_row("DUTY-y", "Gary Grant", day - timedelta(days=1), "08:00", "18:00", 10)],
            day, "06:00",
        )
        self.assertGreaterEqual(enough, Decimal("10"))

    def test_rolling_windows_use_the_70_in_8_default(self):
        day = date(2026, 12, 9)
        rows = []
        for offset in range(8):
            rows.append(_row("DUTY-" + str(offset), "Gary Grant", day - timedelta(days=offset), "08:00", "18:00", 10, created="2026-12-09 0" + str(offset) + ":00:00"))
        seven = duty.on_duty_hours_between(rows, day - timedelta(days=6), day)
        eight = duty.on_duty_hours_between(rows, day - timedelta(days=7), day)
        self.assertEqual(seven, Decimal("70"))
        self.assertEqual(eight, Decimal("80"))
        self.assertEqual(duty.cycle_choice(), (Decimal("70"), 8))
        messages, _miles = duty.fmcsa_warnings("Gary Grant", day, [{"on": "08:00", "off": "18:00"}], rows, "Y")
        self.assertTrue(any("70-hour / 8-day" in text for level, text in messages if level == "warn"))
        self.assertTrue(any("7 days" in text and "8 days" in text for _level, text in messages))
        under, _miles = duty.fmcsa_warnings(
            "Gary Grant", day, [{"on": "08:00", "off": "18:00"}], rows[:-1], "Y", cycle="60/7",
        )
        self.assertTrue(any("60-hour / 7-day" in text for level, text in under if level == "warn"))

    def test_air_miles_from_the_ellensburg_base(self):
        self.assertEqual(duty.BASE_LAT, 46.996)
        self.assertEqual(duty.BASE_LON, -120.548)
        self.assertAlmostEqual(duty.air_miles(duty.BASE_LAT, duty.BASE_LON, duty.BASE_LAT, duty.BASE_LON), 0, places=4)
        near = {"lat": "47.010000", "lon": "-120.548000"}
        far = {"lat": "49.200000", "lon": "-120.548000"}
        self.assertLess(duty.miles_from_base(47.01, -120.548), 150)
        self.assertGreater(duty.miles_from_base(49.2, -120.548), 150)
        messages, farthest = duty.fmcsa_warnings(
            "Gary Grant", date(2026, 12, 9),
            [{"on": "08:00", "off": "12:00"}],
            [],
            "Y",
            clock_in=near,
            clock_out=far,
        )
        self.assertGreater(farthest, 150)
        self.assertTrue(any("150 air-mile" in text for level, text in messages if level == "warn"))
        clear, _miles = duty.fmcsa_warnings(
            "Gary Grant", date(2026, 12, 9),
            [{"on": "08:00", "off": "12:00"}],
            [],
            "Y",
            clock_in=near,
            clock_out=near,
        )
        self.assertFalse(any("150 air-mile" in text for level, text in clear if level == "warn"))

    def test_edit_replaces_the_original_without_removing_it(self):
        day = date(2026, 12, 9)
        original = _row("DUTY-1", "Gary Grant", day, "08:00", "16:00", 8, created="2026-12-09 16:00:00")
        edited = _row("DUTY-2", "Gary Grant", day, "08:00", "12:00", 4, created="2026-12-09 17:00:00", corrects="DUTY-1", kind="Edit")
        self.assertEqual(duty.on_duty_hours_between([original, edited], day, day), Decimal("4"))
        self.assertEqual(len(duty.current_records([original, edited])), 1)

    def test_part135_is_only_ron_and_anthony_and_counts_135_and_137(self):
        self.assertEqual(duty.PART135_PILOTS, ["Ron Cline", "Anthony Root"])
        self.assertFalse(duty.is_part135_pilot("Carl Mulvaney"))
        when = datetime(2026, 12, 9, 18, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        flights = [
            {"Pilot": "Ron Cline", "FAR Part": "137", "Hours": "8.1", "Clock Out": "2026-12-09 17:00:00", "Date": "2026-12-09"},
            {"Pilot": "Ron Cline", "FAR Part": "91", "Hours": "5.0", "Clock Out": "2026-12-09 12:00:00", "Date": "2026-12-09"},
            {"Pilot": "Carl Mulvaney", "FAR Part": "137", "Hours": "9.0", "Clock Out": "2026-12-09 17:00:00", "Date": "2026-12-09"},
        ]
        ron = duty.part135_warnings("Ron Cline", when, [], flights)
        self.assertTrue(any("Over 8 commercial" in text for level, text in ron if level == "warn"))
        self.assertTrue(any("Part 135 and Part 137" in text for _level, text in ron))
        self.assertEqual(duty.part135_warnings("Carl Mulvaney", when, [], flights), [])
        only_91 = duty.part135_warnings("Anthony Root", when, [], [
            {"Pilot": "Anthony Root", "FAR Part": "91", "Hours": "9.0", "Clock Out": "2026-12-09 17:00:00", "Date": "2026-12-09"},
        ])
        self.assertFalse(any("Over 8 commercial" in text for level, text in only_91 if level == "warn"))

    def test_quarter_year_and_24_hour_rest_count(self):
        when = datetime(2026, 6, 15, 18, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        flights = [{
            "Pilot": "Anthony Root", "FAR Part": "135", "Hours": "500.1",
            "Clock Out": "2026-05-02 12:00:00", "Date": "2026-05-02",
        }]
        duties = []
        day = date(2026, 4, 1)
        for index in range(2):
            duties.append(_row(
                "DUTY-q" + str(index), "Anthony Root", day + timedelta(days=index * 3),
                "08:00", "16:00", 8, created="2026-04-0" + str(index + 1) + " 16:00:00",
            ))
        messages = duty.part135_warnings("Anthony Root", when, duties, flights)
        self.assertTrue(any("500 commercial" in text for level, text in messages if level == "warn"))
        self.assertTrue(any("1400" in text for _level, text in messages))
        self.assertEqual(duty.rest_periods_24h(duties, date(2026, 4, 1), date(2026, 6, 30)), 1)
        self.assertTrue(any("Fewer than 13" in text for level, text in messages if level == "warn"))


class TimesheetEditTests(unittest.TestCase):
    def test_edited_clock_time_keeps_gps_and_can_fill_a_blank(self):
        existing = {"lat": "47.600000", "lon": "-120.500000", "accuracy": "8", "time": "2026-12-09 07:15:00"}
        updated = duty.updated_clock_stamp(existing, date(2026, 12, 9), time(8, 5))
        self.assertEqual(updated["lat"], "47.600000")
        self.assertEqual(updated["lon"], "-120.500000")
        self.assertEqual(updated["time"], "2026-12-09 08:05:00")
        created = duty.updated_clock_stamp(None, date(2026, 12, 9), time(9, 0))
        self.assertEqual(created["lat"], "not available")
        self.assertEqual(created["time"], "2026-12-09 09:00:00")
        self.assertEqual(duty.updated_clock_stamp(existing, date(2026, 12, 9), None), existing)
        stamp = {"time": "2026-12-09 07:15:00"}
        self.assertFalse(duty.clocks_differ_from_stamps(time(7, 15), time(16, 5), stamp, {"time": "2026-12-09 16:05:00"}))
        self.assertTrue(duty.clocks_differ_from_stamps(time(8, 0), None, stamp, None))
        self.assertTrue(duty.clocks_differ_from_stamps(time(9, 0), None, None, None))
        self.assertFalse(duty.clocks_differ_from_stamps(None, None, None, None))

    def test_clock_change_writes_a_duty_correction(self):
        import flight_time as ft
        original = duty.build_duty_record(
            "Ron Cline", date(2026, 12, 9), "07:15", "16:05", "N", "", "",
            {"lat": "47.6", "lon": "-120.5"}, {"lat": "47.6", "lon": "-120.5"},
            "Ron Cline", when=datetime(2026, 12, 9, 16, 5, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        rows = duty.corrections_for_day(
            [original],
            [{"entry_id": original["Entry ID"], "on": time(7, 15), "off": time(16, 5), "drove": "N", "truck": "", "notes": ""}],
            True, time(8, 0), time(17, 0),
            when=datetime(2026, 12, 9, 18, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Corrects"], original["Entry ID"])
        self.assertEqual(rows[0]["Record Kind"], "Edit")
        self.assertEqual(rows[0]["On Duty"], "08:00")
        self.assertEqual(rows[0]["Off Duty"], "17:00")
        self.assertEqual(duty.on_duty_hours_between([original, rows[0]], date(2026, 12, 9), date(2026, 12, 9)), Decimal("9"))
        flight = ft.build_flight_record("Anthony Root", "N480ML", "137", 1.0, date(2026, 12, 9), "2026-12-09 16:05:00")
        edited = ft.flight_edit_if_changed(flight, "N893PC", 1.3, "135")
        self.assertEqual(edited["Corrects"], flight["Entry ID"])
        self.assertEqual(edited["Record Kind"], "Edit")
        self.assertIsNone(ft.flight_edit_if_changed(flight, "N480ML", 1.0, "137"))
        totals = ft.summarize_flights(ft.filter_flights([flight, edited], "Anthony Root"))
        self.assertEqual(totals["by_aircraft"]["N893PC"], Decimal("1.3"))
        self.assertEqual(totals["by_aircraft"]["N480ML"], Decimal("0.0"))
        self.assertEqual(totals["by_part"]["135"], Decimal("1.3"))
        unchanged = duty.corrections_for_day(
            [original],
            [{"entry_id": original["Entry ID"], "on": time(7, 15), "off": time(16, 5), "drove": "N", "truck": "", "notes": ""}],
            False, time(8, 0), time(17, 0),
        )
        self.assertEqual(unchanged, [])
        joined = duty.build_duty_record(
            "Ron Cline", date(2026, 12, 9), "08:00", "17:00", "Y",
            ["PW + Helitrailer", "F350 + trailer"], "",
            certified_name="Ron Cline",
            when=datetime(2026, 12, 9, 18, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(joined["Drove CMV"], "Y")
        self.assertEqual(joined["Truck"], "PW + Helitrailer, F350 + trailer")
        self.assertEqual(duty.truck_selection("Heli2"), ["Heli2"])
        self.assertIsNone(duty.duty_edit_if_changed(
            joined, "08:00", "17:00", "Y", ["PW + Helitrailer", "F350 + trailer"], "",
            when=datetime(2026, 12, 9, 19, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        ))
        with self.assertRaisesRegex(ValueError, "CDL vehicle"):
            duty.build_duty_record(
                "Ron Cline", date(2026, 12, 9), "08:00", "17:00", "Y", "", "",
                certified_name="Ron Cline",
            )


class DutySheetTests(unittest.TestCase):
    def test_saves_append_and_a_correction_is_a_new_row(self):
        class WorksheetNotFound(Exception):
            pass

        class Sheet:
            def __init__(self):
                self.rows = []
                self.batches = 0

            def append_row(self, row, value_input_option=None):
                self.rows.append(list(row))

            def append_rows(self, rows, value_input_option=None):
                self.batches += 1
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

        when = datetime(2026, 12, 9, 17, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        book = Book()
        first = duty.duty_rows_from_periods(
            "Ron Cline", date(2026, 12, 9),
            [{"on": "07:00", "off": "15:00"}, {"on": "16:00", "off": "18:00"}],
            "Y", "Heli3", "shop run",
            {"lat": "46.996000", "lon": "-120.548000"},
            {"lat": "47.010000", "lon": "-120.548000"},
            "Ron Cline", when=when,
        )
        duty.save_duty_rows(first, book)
        second = duty.build_duty_record(
            "Ron Cline", date(2026, 12, 9), "07:00", "12:00", "N", "", "fixed the hours",
            certified_name="Ron Cline", corrects=first[0]["Entry ID"], when=when + timedelta(hours=1),
        )
        duty.save_duty_rows([second], book)
        sheet = book.tabs[duty.DUTY_SHEET]
        self.assertEqual(sheet.batches, 2)
        self.assertEqual(len(sheet.rows), 4)
        loaded = duty.load_duty_records(book)
        self.assertEqual(loaded[0]["Entry ID"], first[0]["Entry ID"])
        self.assertEqual(loaded[2]["Record Kind"], "Edit")
        self.assertEqual(loaded[2]["Corrects"], first[0]["Entry ID"])
        self.assertEqual(loaded[2]["Certification"], duty.CERTIFICATION_TEXT)
        self.assertEqual(duty.on_duty_hours_between(loaded, date(2026, 12, 9), date(2026, 12, 9)), Decimal("7"))


AUTOFILL_SCRIPT = """
import streamlit as st
from datetime import date
import duty_log as duty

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

clock_in = st.session_state.get("clock_in")
clock_out = st.session_state.get("clock_out")
rows = duty.render_clock_out_step(
    "Ron Cline", date(2026, 12, 9), clock_in, clock_out, lambda: st.session_state["book"], "t_",
)
if rows:
    duty.save_duty_rows(rows, st.session_state["book"])
    st.session_state["finished"] = True
"""


class DutyAutofillScreenTests(unittest.TestCase):
    def test_clock_out_uses_the_stamps_and_one_button(self):
        at = AppTest.from_string(AUTOFILL_SCRIPT, default_timeout=30)
        at.session_state["clock_in"] = {"time": "2026-12-09 07:15:00", "lat": "46.996000", "lon": "-120.548000"}
        at.session_state["clock_out"] = {"time": "2026-12-09 16:05:00", "lat": "47.100000", "lon": "-120.548000"}
        at.run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("On duty 07:15", text)
        self.assertIn("Off duty 16:05", text)
        self.assertFalse(any(widget.label == "On duty" for widget in at.time_input))
        self.assertFalse(any(widget.label == "Save duty log" for widget in at.button))
        at.segmented_control(key="t_duty_cmv").set_value("Yes").run()
        self.assertIn(duty.CDL_CAPTION, " ".join(item.value or "" for item in at.caption))
        at.segmented_control(key="t_duty_truck").set_value(["Heli4", "RAM + trailer"]).run()
        at.checkbox(key="t_duty_confirm").set_value(True).run()
        at.button(key="t_duty_finish").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(at.session_state.get("finished"))
        sheet = at.session_state["book"].tabs[duty.DUTY_SHEET]
        header = sheet.rows[0]
        saved = sheet.rows[1]
        self.assertEqual(saved[header.index("On Duty")], "07:15")
        self.assertEqual(saved[header.index("Off Duty")], "16:05")
        self.assertEqual(saved[header.index("Drove CMV")], "Y")
        self.assertEqual(saved[header.index("Truck")], "Heli4, RAM + trailer")
        self.assertEqual(saved[header.index("Clock In Lat")], "46.996000")
        self.assertEqual(saved[header.index("Certified Name")], "Ron Cline")
        self.assertEqual(saved[header.index("Record Kind")], "Original")

    def test_missing_clock_in_asks_for_the_times(self):
        at = AppTest.from_string(AUTOFILL_SCRIPT, default_timeout=30)
        at.session_state["clock_in"] = None
        at.session_state["clock_out"] = {"time": "2026-12-09 16:05:00", "lat": "47.1", "lon": "-120.5"}
        at.run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("No clock-in" in (item.value or "") for item in list(at.warning) + list(at.markdown)))
        self.assertTrue(any(widget.label == "On duty" for widget in at.time_input))

    def test_earlier_clock_out_is_not_saved_as_an_overnight_shift(self):
        at = AppTest.from_string(AUTOFILL_SCRIPT, default_timeout=30)
        at.session_state["clock_in"] = {"time": "2026-12-09 07:00:00", "lat": "46.996", "lon": "-120.548"}
        at.session_state["clock_out"] = {"time": "2026-12-09 05:30:00", "lat": "46.996", "lon": "-120.548"}
        at.run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("Clock out is earlier than clock in" in (item.value or "") for item in at.warning))
        self.assertTrue(any("24-hour time" in (item.value or "") for item in at.caption))
        off = next(widget for widget in at.time_input if widget.label == "Off duty")
        self.assertNotEqual(off.value, time(5, 30))
        at.time_input(key="t_duty_on_0").set_value(time(8, 0)).run()
        at.time_input(key="t_duty_off_0").set_value(time(12, 30)).run()
        at.segmented_control(key="t_duty_cmv").set_value("No").run()
        at.checkbox(key="t_duty_confirm").set_value(True).run()
        at.button(key="t_duty_finish").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        sheet = at.session_state["book"].tabs[duty.DUTY_SHEET]
        header = sheet.rows[0]
        self.assertEqual(sheet.rows[1][header.index("On Duty")], "08:00")
        self.assertEqual(sheet.rows[1][header.index("Off Duty")], "12:30")


class ForgottenClockOutTests(unittest.TestCase):
    def test_open_clock_in_is_flagged_after_twelve_hours_and_cleared_by_clock_out(self):
        now = datetime(2026, 12, 10, 8, 0, tzinfo=duty.PACIFIC)
        old = {
            "Employee": "Carl Mulvaney",
            "Week Of": "2026-12-06",
            "Timestamp": "2026-12-09 07:05:00",
            "Wed Clock In Time": "2026-12-09 07:00:00",
            "Wed Clock Out Time": "",
            "Thur Clock In Time": "2026-12-10 07:30:00",
            "Thur Clock Out Time": "",
        }
        fresh = {
            "Employee": "Carl Mulvaney",
            "Week Of": "2026-12-06",
            "Timestamp": "2026-12-09 18:00:00",
            "Wed Clock In Time": "2026-12-09 07:00:00",
            "Wed Clock Out Time": "2026-12-09 17:30:00",
            "Thur Clock In Time": "2026-12-10 07:30:00",
        }
        other = {
            "Employee": "Ron Cline",
            "Week Of": "2026-12-06",
            "Timestamp": "2026-12-09 08:00:00",
            "Wed Clock In Time": "2026-12-09 06:15:00",
        }
        open_shifts = duty.forgotten_clock_outs([old, fresh, other], now=now)
        self.assertEqual(
            [(item["employee"], item["date"].isoformat(), item["message"]) for item in open_shifts],
            [(
                "Ron Cline",
                "2026-12-09",
                "You've been clocked in 12+ hours since 06:15. Did you forget to clock out?",
            )],
        )
        recent = duty.forgotten_clock_outs([old], now=datetime(2026, 12, 9, 18, 0, tzinfo=duty.PACIFIC))
        self.assertEqual(recent, [])
        self.assertEqual(
            duty.forgotten_clock_outs([old], now=datetime(2026, 12, 9, 19, 0, tzinfo=duty.PACIFIC))[0]["clock_in"],
            "07:00",
        )


if __name__ == "__main__":
    unittest.main()
