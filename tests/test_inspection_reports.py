"""Inspection report PDFs, aircraft due math, and the empty inspections sheet."""
import io
import unittest
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pypdf import PdfReader

import duty_log
import flight_time
import inspection_reports as ir

PACIFIC = ZoneInfo("America/Los_Angeles")
TODAY = date(2026, 12, 10)


def _pdf_text(data):
    reader = PdfReader(io.BytesIO(data))
    pages = reader.pages
    text = "\n".join((page.extract_text() or "") for page in pages)
    streams = "\n".join(page.get_contents().get_data().decode("latin1", errors="replace") for page in pages)
    return text, len(pages), streams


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


def _duty(employee, day, on_duty, off_duty, drove="N", truck="", corrects="", when=None):
    return duty_log.build_duty_record(
        employee, day, on_duty, off_duty, drove, truck, "",
        {"lat": "46.996", "lon": "-120.548"}, {"lat": "46.996", "lon": "-120.548"},
        employee, corrects=corrects, when=when,
    )


class DutyReportTests(unittest.TestCase):
    def test_latest_correction_flights_and_part135_only_for_ron_and_anthony(self):
        when = datetime(2026, 12, 9, 16, 0, tzinfo=PACIFIC)
        original = _duty("Ron Cline", date(2026, 12, 9), "07:00", "16:00", when=when)
        edited = _duty(
            "Ron Cline", date(2026, 12, 9), "08:00", "15:00", "Y", "Heli4",
            corrects=original["Entry ID"], when=when + timedelta(hours=2),
        )
        long_day = _duty("Carl Mulvaney", date(2026, 12, 9), "06:00", "21:00", when=when)
        flight = flight_time.build_flight_record(
            "Ron Cline", "N480ML", "137", 1.0, date(2026, 12, 9), "2026-12-09 15:00:00", when=when,
        )
        changed = flight_time.flight_edit_if_changed(flight, "N893PC", 1.3, "135", when=when + timedelta(minutes=5))
        heavy = flight_time.build_flight_record(
            "Ron Cline", "N893PC", "135", 9, date(2026, 12, 9), "2026-12-09 18:00:00", when=when,
        )
        carl_heavy = flight_time.build_flight_record(
            "Carl Mulvaney", "N480MT", "135", 9, date(2026, 12, 9), "2026-12-09 18:00:00", when=when,
        )
        report = ir.duty_report(
            [original, edited, long_day],
            [flight, changed, heavy, carl_heavy],
            ["Ron Cline", "Carl Mulvaney"],
            date(2026, 12, 1), date(2026, 12, 9),
        )
        ron = report["people"][0]
        self.assertEqual(len(ron["days"]), 1)
        self.assertEqual(ron["days"][0]["on"], "08:00")
        self.assertEqual(ron["days"][0]["off"], "15:00")
        self.assertTrue(ron["days"][0]["corrected"])
        self.assertEqual(ron["days"][0]["truck"], "Heli4")
        self.assertIn("N893PC 1.3 h Part 135", ron["days"][0]["flights"])
        self.assertIn("N893PC 9.0 h Part 135", ron["days"][0]["flights"])
        self.assertTrue(ron["part135"])
        self.assertTrue(any("Over 8 commercial" in item["message"] for item in ron["warnings"]))
        carl = report["people"][1]
        self.assertFalse(carl["part135"])
        self.assertFalse(any("Part 135" in item["message"] or "commercial" in item["message"].lower() for item in carl["warnings"]))
        self.assertTrue(any("14 hours" in item["message"] for item in carl["warnings"]))

        pdf = ir.build_duty_pdf(report)
        text, pages, streams = _pdf_text(pdf)
        self.assertGreaterEqual(pages, 1)
        self.assertIn("Central Valley Helicopters", text)
        self.assertNotIn("Cline Air Services", text)
        self.assertIn("Corrected. Original kept.", text)
        self.assertIn("08:00", text)
        self.assertNotIn("16:00", text)
        self.assertIn("N893PC 1.3 h Part 135", text)
        self.assertIn(ir.CORRECTION_NOTE, text)
        self.assertIn(duty_log.CERTIFICATION_TEXT, text)
        self.assertIn("Signature:", text)
        self.assertIn("Part 135 limits are not checked for this employee.", text)
        self.assertIn("1 0 0 rg", streams)
        warn_at = streams.find("Released more than 14 hours")
        self.assertGreater(warn_at, 0)
        self.assertIn("1 0 0 rg", streams[max(0, warn_at - 200):warn_at])

    def test_long_report_continues_on_another_page(self):
        when = datetime(2026, 12, 1, 17, 0, tzinfo=PACIFIC)
        rows = [
            _duty("Gary Grant", date(2026, 11, 1) + timedelta(days=offset), "07:00", "15:00", when=when)
            for offset in range(40)
        ]
        report = ir.duty_report(rows, [], ["Gary Grant"], date(2026, 11, 1), date(2026, 12, 31))
        pdf = ir.build_duty_pdf(report)
        text, pages, _streams = _pdf_text(pdf)
        self.assertGreaterEqual(pages, 2)
        self.assertGreaterEqual(text.count("Central Valley Helicopters"), 2)

    def test_duty_pdf_prints_the_cdl_vehicles(self):
        row = duty_log.build_duty_record(
            "Ron Cline", date(2026, 12, 9), "07:00", "15:00", "Y",
            ["PW + Helitrailer", "RAM + trailer"], "",
            certified_name="Ron Cline",
            when=datetime(2026, 12, 9, 16, 0, tzinfo=PACIFIC),
        )
        report = ir.duty_report([row], [], ["Ron Cline"], date(2026, 12, 9), date(2026, 12, 9))
        self.assertEqual(report["people"][0]["days"][0]["truck"], "PW + Helitrailer, RAM + trailer")
        text, _pages, _streams = _pdf_text(ir.build_duty_pdf(report))
        self.assertIn("CDL vehicle", text)
        self.assertIn("PW + Helitrailer, RAM + trailer", text)

    def test_report_uses_the_correction_and_flags_missing_wrapped_and_open_clocks(self):
        when = datetime(2026, 12, 9, 16, 0, tzinfo=PACIFIC)
        original = _duty("Ron Cline", date(2026, 12, 9), "07:00", "16:00", "N", "", when=when)
        edited = _duty(
            "Ron Cline", date(2026, 12, 9), "07:00", "17:30", "Y", "Heli4",
            corrects=original["Entry ID"], when=when + timedelta(hours=3),
        )
        wrapped = _duty("Ron Cline", date(2026, 12, 8), "07:00", "05:30", when=when)
        self.assertEqual(wrapped["Total On Duty Hours"], "22.50")
        marks = [
            {"employee": "Ron Cline", "date": date(2026, 12, 8), "clock_in": "2026-12-08 07:00:00", "clock_out": "2026-12-08 05:30:00"},
            {"employee": "Ron Cline", "date": date(2026, 12, 9), "clock_in": "2026-12-09 07:00:00", "clock_out": "2026-12-09 17:30:00"},
            {"employee": "Ron Cline", "date": date(2026, 12, 7), "clock_in": "2026-12-07 08:00:00", "clock_out": "2026-12-07 12:00:00"},
            {"employee": "Carl Mulvaney", "date": date(2020, 1, 6), "clock_in": "2020-01-06 06:15:00", "clock_out": ""},
            {"employee": "Ron Cline", "date": date(2020, 1, 6), "clock_in": "2020-01-06 07:00:00", "clock_out": ""},
        ]
        report = ir.duty_report(
            [original, edited, wrapped], [], ["Ron Cline", "Carl Mulvaney"],
            date(2020, 1, 6), date(2026, 12, 9), marks,
        )
        ron = report["people"][0]
        by_date = {day["date"]: day for day in ron["days"]}
        self.assertEqual(by_date["2026-12-09"]["off"], "17:30")
        self.assertEqual(by_date["2026-12-09"]["truck"], "Heli4")
        self.assertTrue(by_date["2026-12-09"]["corrected"])
        self.assertEqual(by_date["2026-12-09"]["hours"], "10.50")
        self.assertTrue(by_date["2026-12-08"]["wrapped"])
        self.assertEqual(by_date["2026-12-08"]["hours"], "")
        self.assertTrue(by_date["2026-12-07"]["missing"])
        self.assertEqual(ron["range_hours"], "10.50")
        self.assertEqual(ron["open_shifts"][0]["message"], "You've been clocked in 12+ hours since 07:00. Did you forget to clock out?")
        carl = report["people"][1]
        self.assertEqual(carl["open_shifts"][0]["employee"], "Carl Mulvaney")
        self.assertIn("06:15", carl["open_shifts"][0]["message"])

        text, _pages, streams = _pdf_text(ir.build_duty_pdf(report))
        self.assertIn("17:30", text)
        self.assertIn("Heli4", text)
        self.assertIn("Corrected. Original kept.", text)
        self.assertIn("Missing duty log", text)
        self.assertIn("Clock out is earlier than clock", text)
        self.assertIn("Did you forget to clock out?", text)
        self.assertNotIn("22.50", text)
        self.assertNotIn("16:00", text)
        missing_at = streams.find("Missing duty log")
        self.assertGreater(missing_at, 0)
        self.assertIn("1 0 0 rg", streams[max(0, missing_at - 80):missing_at])


class AircraftInspectionTests(unittest.TestCase):
    def test_sheet_starts_empty_and_hours_come_from_flight_time(self):
        book = Book()
        self.assertEqual(ir.load_inspection_records(book), [])
        when = datetime(2026, 12, 10, 9, 0, tzinfo=PACIFIC)
        status = ir.build_status_record(
            "N893PC", date(2025, 1, 15), date(2026, 12, 1), 1000, None, when=when,
        )
        later = ir.build_status_record(
            "N893PC", date(2026, 3, 1), date(2026, 12, 1), 1000, None, when=when + timedelta(hours=1),
        )
        same_day = flight_time.build_flight_record(
            "Ron Cline", "N893PC", "137", 2, date(2026, 12, 1), "2026-12-01 16:00:00",
        )
        after = flight_time.build_flight_record(
            "Ron Cline", "N893PC", "91", 3.5, date(2026, 12, 2), "2026-12-02 16:00:00",
        )
        more = flight_time.build_flight_record(
            "Anthony Root", "N893PC", "137", 1, date(2026, 12, 3), "2026-12-03 16:00:00",
        )
        other_ship = flight_time.build_flight_record(
            "Carl Mulvaney", "N480ML", "91", 8, date(2026, 12, 3), "2026-12-03 16:00:00",
        )
        kept = flight_time.flight_edit_if_changed(more, "N893PC", 1.5, "137", when=when)
        ad = ir.build_item_record("N893PC", "Tail rotor AD", 50, 12, date(2026, 6, 1), 1000, "see log", when=when)
        gone = ir.build_item_record("N893PC", "Old chip detector", 10, None, date(2026, 1, 1), 900, removed=True, when=when)
        worn = ir.build_item_record("N893PC", "Generator", 10, None, None, 990, when=when)
        ir.save_inspection_rows([status, later, ad, gone, worn], book)
        loaded = ir.load_inspection_records(book)
        self.assertEqual(ir.latest_status(loaded, "N893PC")["Last Annual"], "2026-03-01")
        self.assertEqual(
            {item["Item"] for item in ir.latest_items(loaded, "N893PC")},
            {"Tail rotor AD", "Generator"},
        )
        self.assertEqual(ir.latest_status(loaded, "N480ML"), None)
        header = book.tabs[ir.INSPECTION_SHEET].rows[0]
        self.assertEqual(header, list(ir.INSPECTION_COLUMNS))
        joined = " ".join(" ".join(row) for row in book.tabs[ir.INSPECTION_SHEET].rows)
        self.assertNotIn("N480MT", joined)
        self.assertNotIn("N911WF", joined)
        self.assertNotIn("N952RB", joined)

        flights = [same_day, after, more, kept, other_ship]
        self.assertEqual(ir.hours_since_100(flights, "N893PC", date(2026, 12, 1)), ir._parse_number("5.0"))
        hours, manual = ir.hours_since_for_status(later, flights, "N893PC")
        self.assertFalse(manual)
        self.assertEqual(hours, ir._parse_number("5.0"))
        override = dict(later)
        override["Hours Override"] = "12"
        hours, manual = ir.hours_since_for_status(override, flights, "N893PC")
        self.assertTrue(manual)
        self.assertEqual(hours, ir._parse_number("12"))

        lines = {line["name"]: line for line in ir.due_lines(later, [ad], flights, "N893PC", today=TODAY)}
        self.assertFalse(lines["100-hour"]["overdue"])
        self.assertIn("5.0 h since", lines["100-hour"]["detail"])
        self.assertIn("95.0 h", lines["100-hour"]["remaining"])
        self.assertFalse(lines["Annual"]["overdue"])
        self.assertEqual(lines["Annual"]["detail"], "Last 2026-03-01. Due 2027-03-01")
        old = dict(later)
        old["Last Annual"] = "2025-01-15"
        old_annual = {line["name"]: line for line in ir.due_lines(old, [], flights, "N893PC", today=TODAY)}["Annual"]
        self.assertTrue(old_annual["overdue"])
        self.assertIn("Due 2026-01-15", old_annual["detail"])
        self.assertFalse(lines["Tail rotor AD"]["overdue"])
        self.assertIn("45.0 h", lines["Tail rotor AD"]["remaining"])
        self.assertNotIn("Old chip detector", lines)

        exact = dict(later)
        exact["Hours Override"] = "100"
        exact_lines = {line["name"]: line for line in ir.due_lines(exact, [], flights, "N893PC", today=TODAY)}
        self.assertTrue(exact_lines["100-hour"]["overdue"])

        worn = ir.build_item_record("N893PC", "Generator", 10, None, None, 990, when=when)
        worn_lines = {line["name"]: line for line in ir.due_lines(later, [worn], flights, "N893PC", today=TODAY)}
        self.assertTrue(worn_lines["Generator"]["overdue"])

        report = ir.aircraft_report(loaded, flights, list(flight_time.FLIGHT_AIRCRAFT), today=TODAY)
        empty = [section for section in report["sections"] if section["aircraft"] == "N911WF"][0]
        self.assertTrue(empty["empty"])
        pdf = ir.build_aircraft_pdf(report)
        text, _pages, streams = _pdf_text(pdf)
        self.assertIn("Central Valley Helicopters", text)
        self.assertIn("N911WF", text)
        self.assertNotIn("N952RB", text)
        self.assertIn("No inspection dates entered.", text)
        self.assertIn("Overdue", text)
        overdue_at = streams.find("Overdue")
        self.assertGreater(overdue_at, 0)
        self.assertIn("1 0 0 rg", streams[max(0, overdue_at - 120):overdue_at])
        self.assertNotIn("Cline Air Services", text)

    def test_add_months_clamps_the_short_month(self):
        self.assertEqual(ir.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))


SCREEN = '''
import streamlit as st
import inspection_reports as ir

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

def wsda():
    return [{
        "year": 2026,
        "date": "2026-11-02",
        "inspected_by": "Ron Cline",
        "aircraft": ["N893PC"],
        "label": "2026 — Ron Cline — 2026-11-02",
        "footer": "Not an official WSDA form.",
        "sections": [{
            "heading": "Licenses & Insurance",
            "citation": "WAC 16-228",
            "items": [
                {"text": "License on file", "checked": True},
                {"text": "FRIC on file", "checked": False},
            ],
        }],
    }], ""

ir.render_reports(lambda: st.session_state["book"], ["Ron Cline", "Carl Mulvaney"], wsda, b"%PDF-1.4 blank")
'''


class ScreenTests(unittest.TestCase):
    def test_three_reports_and_aircraft_form_starts_blank(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(SCREEN, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item.value) for item in at.exception])
        self.assertTrue(any(item.value == "Inspection reports" for item in at.subheader))
        kind = next(item for item in at.segmented_control if item.label == "Report")
        self.assertEqual(list(kind.options), ["Duty records", "Aircraft inspections", "WSDA checklist"])
        self.assertTrue(any(item.label == "Ron Cline" for item in at.checkbox))
        kind.set_value("Aircraft inspections").run()
        self.assertFalse(list(at.exception), [str(item.value) for item in at.exception])
        captions = " ".join(item.value or "" for item in at.caption)
        self.assertIn("No inspection dates entered.", captions)
        hobbs = next(item for item in at.number_input if item.label == "Hobbs or tach at last 100-hour")
        self.assertIsNone(hobbs.value)
        next(item for item in at.button if item.label == "Save N893PC").click().run()
        self.assertTrue(any("Enter an annual" in (item.value or "") for item in at.error))
        sheet = at.session_state["book"].tabs[ir.INSPECTION_SHEET]
        self.assertEqual(len(sheet.rows), 1)
        next(item for item in at.date_input if item.label == "Last annual").set_value(date(2026, 3, 1)).run()
        next(item for item in at.button if item.label == "Save N893PC").click().run()
        self.assertFalse(list(at.exception), [str(item.value) for item in at.exception])
        self.assertTrue(any("Saved inspections for N893PC" in (item.value or "") for item in at.success))
        saved = ir.load_inspection_records(at.session_state["book"])
        self.assertEqual(ir.latest_status(saved, "N893PC")["Last Annual"], "2026-03-01")
        self.assertEqual(ir.latest_status(saved, "N480ML"), None)
        self.assertEqual(ir.latest_items(saved, "N893PC"), [])

        kind = next(item for item in at.segmented_control if item.label == "Report")
        kind.set_value("WSDA checklist").run()
        self.assertFalse(list(at.exception), [str(item.value) for item in at.exception])
        text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("1 of 2 checked", text)
        self.assertIn("Blank checklist form", text)
        pdf_text = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("WSDA_Aerial_Inspection_Checklist.pdf", pdf_text)
        checklist = wsda_saved()
        pdf = ir.build_wsda_pdf(checklist)
        extracted, pages, _streams = _pdf_text(pdf)
        self.assertGreaterEqual(pages, 1)
        self.assertIn("Yes — License on file", extracted)
        self.assertIn("No — FRIC on file", extracted)
        self.assertIn("Ron Cline", extracted)
        self.assertIn("Central Valley Helicopters", extracted)


def wsda_saved():
    return {
        "year": 2026,
        "date": "2026-11-02",
        "inspected_by": "Ron Cline",
        "aircraft": ["N893PC"],
        "footer": "Not an official WSDA form.",
        "sections": [{
            "heading": "Licenses & Insurance",
            "citation": "WAC 16-228",
            "items": [
                {"text": "License on file", "checked": True},
                {"text": "FRIC on file", "checked": False},
            ],
        }],
    }


if __name__ == "__main__":
    unittest.main()
