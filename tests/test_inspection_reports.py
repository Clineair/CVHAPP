"""Inspection report PDFs, aircraft due math, and the empty inspections sheet."""
import io
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pypdf import PdfReader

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
            when=when,
        )
        other_ship = flight_time.build_flight_record(
            "Carl Mulvaney", "N480ML", "91", 8, date(2026, 12, 3), "2026-12-03 16:00:00",
        )
        kept = flight_time.flight_edit_if_changed(more, "N893PC", 1.5, "137", when=when + timedelta(hours=1))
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
        self.assertEqual(list(kind.options), ["Aircraft inspections", "WSDA checklist", "Pilot duty"])
        long_day = [{
            "employee": "Ron Cline",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 21:00:00",
        }]
        packet = ir.pilot_duty_report(long_day, [], 2026, 12)
        self.assertEqual([person["name"] for person in packet["people"]], ["Ron Cline", "Anthony Root"])
        self.assertEqual(packet["people"][0]["rows"][8]["duty_hours"], Decimal("15"))
        text, pages, _streams = _pdf_text(ir.build_pilot_duty_pdf(packet))
        self.assertEqual(pages, 2)
        self.assertIn("Flight and Duty Report", text)
        self.assertIn("Name: Ron Cline", text)
        self.assertIn("12 /2026", text)
        self.assertIn("14 hours", text)
        self.assertNotIn("CDL", text)
        self.assertNotIn("Carl", text)
        with_carl = long_day + [{
            "employee": "Carl Mulvaney",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 22:00:00",
        }]
        only_two = ir.pilot_duty_report(with_carl, [], 2026, 12)
        self.assertEqual([person["name"] for person in only_two["people"]], ["Ron Cline", "Anthony Root"])
        self.assertFalse(any(item.label == "Duty records" for item in at.button))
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


class FlightAndDutyGridTests(unittest.TestCase):
    def test_april_has_a_blank_31st_and_august_does_not(self):
        april = ir.pilot_duty_report([], [], 2026, 4, pilots=["Ron Cline"])
        august = ir.pilot_duty_report([], [], 2026, 8, pilots=["Anthony Root"])
        self.assertEqual(len(april["people"][0]["rows"]), 31)
        self.assertEqual(len(august["people"][0]["rows"]), 31)
        self.assertFalse(april["people"][0]["rows"][30]["in_month"])
        self.assertTrue(august["people"][0]["rows"][30]["in_month"])
        self.assertEqual(april["label"], "04 /2026")
        self.assertEqual(august["label"], "08 /2026")

    def test_overnight_duty_continues_on_the_next_row(self):
        marks = [{
            "employee": "Ron Cline",
            "date": date(2026, 8, 1),
            "clock_in": "2026-08-01 22:30:00",
            "clock_out": "2026-08-01 06:15:00",
        }]
        report = ir.pilot_duty_report(marks, [], 2026, 8, pilots=["Ron Cline"])
        day1, day2 = report["people"][0]["rows"][0], report["people"][0]["rows"][1]
        self.assertEqual(day1["shades"][22], ((0.5, 1.0),))
        self.assertEqual(day1["shades"][23], ((0.0, 1.0),))
        self.assertIsNone(day1["shades"][21])
        self.assertEqual(day2["shades"][0], ((0.0, 1.0),))
        self.assertEqual(day2["shades"][5], ((0.0, 1.0),))
        self.assertEqual(day2["shades"][6], ((0.0, 0.25),))
        self.assertEqual(day1["duty_hours"], Decimal("1.5"))
        self.assertEqual(day2["duty_hours"], Decimal("6.25"))
        self.assertIsNone(day2["prior_rest"])
        self.assertEqual(report["people"][0]["totals"]["duty_hours"], Decimal("7.75"))
        _text, pages, streams = _pdf_text(ir.build_pilot_duty_pdf(report))
        self.assertEqual(pages, 1)
        self.assertIn(".75 .75 .75 rg", streams)

    def test_part_and_aircraft_totals_for_the_month(self):
        when = datetime(2026, 8, 2, 12, 0, tzinfo=PACIFIC)
        flights = [
            flight_time.build_flight_record(
                "Ron Cline", "N893PC", "135", 1.3, date(2026, 8, 2), "2026-08-02 11:00:00", when=when,
            ),
            flight_time.build_flight_record(
                "Ron Cline", "N480MT", "137", 2, date(2026, 8, 2), "2026-08-02 15:00:00", when=when,
            ),
            flight_time.build_flight_record(
                "Ron Cline", "N911WF", "91", 0.5, date(2026, 8, 3), "2026-08-03 10:00:00", when=when,
            ),
            flight_time.build_flight_record(
                "Carl Mulvaney", "N480ML", "135", 4, date(2026, 8, 2), "2026-08-02 16:00:00", when=when,
            ),
        ]
        report = ir.pilot_duty_report([], flights, 2026, 8, pilots=["Ron Cline"])
        day2 = report["people"][0]["rows"][1]
        day3 = report["people"][0]["rows"][2]
        self.assertEqual(day2["parts"]["135"], Decimal("1.3"))
        self.assertEqual(day2["parts"]["137"], Decimal("2"))
        self.assertEqual(day2["aircraft"]["PC"], Decimal("1.3"))
        self.assertEqual(day2["aircraft"]["MT"], Decimal("2"))
        self.assertEqual(day2["flight_total"], Decimal("3.3"))
        self.assertEqual(day3["parts"]["91"], Decimal("0.5"))
        self.assertEqual(day3["aircraft"]["WF"], Decimal("0.5"))
        self.assertEqual(day2["aircraft"]["ML"], Decimal("0"))
        totals = report["people"][0]["totals"]
        self.assertEqual(totals["parts"]["135"], Decimal("1.3"))
        self.assertEqual(totals["parts"]["137"], Decimal("2"))
        self.assertEqual(totals["parts"]["91"], Decimal("0.5"))
        self.assertEqual(totals["aircraft"]["PC"], Decimal("1.3"))
        self.assertEqual(totals["aircraft"]["WF"], Decimal("0.5"))
        self.assertEqual(totals["flight_total"], Decimal("3.8"))
        text, pages, streams = _pdf_text(ir.build_pilot_duty_pdf(report))
        self.assertEqual(pages, 1)
        self.assertIn("Flight and Duty Report", text)
        self.assertIn("Name: Ron Cline", text)
        self.assertIn("08 /2026", text)
        self.assertIn("HOURS", text)
        self.assertIn("Prior Rest", text)
        self.assertIn("PC", text)
        self.assertIn("WF", text)
        self.assertIn("1.3", text)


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
