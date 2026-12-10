"""Flight and Duty Report and the saved WSDA checklist print."""
import io
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from pypdf import PdfReader

import flight_time
import inspection_reports as ir

PACIFIC = ZoneInfo("America/Los_Angeles")


def _pdf_text(data):
    reader = PdfReader(io.BytesIO(data))
    pages = reader.pages
    text = "\n".join((page.extract_text() or "") for page in pages)
    streams = "\n".join(page.get_contents().get_data().decode("latin1", errors="replace") for page in pages)
    return text, len(pages), streams


class NoInspectionReportsLabelTests(unittest.TestCase):
    def test_the_phrase_is_not_in_the_app(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("app.py", "flight_time.py", "inspection_reports.py", "duty_log.py"):
            self.assertNotIn("Inspection reports", (root / name).read_text(), name)

    def test_ron_and_anthony_only_and_wsda_print_still_works(self):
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
        }, {
            "employee": "Skylar Fingerle",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 18:00:00",
        }]
        only_two = ir.pilot_duty_report(with_carl, [], 2026, 12)
        self.assertEqual([person["name"] for person in only_two["people"]], ["Ron Cline", "Anthony Root"])
        checklist = wsda_saved()
        extracted, pdf_pages, _streams = _pdf_text(ir.build_wsda_pdf(checklist))
        self.assertGreaterEqual(pdf_pages, 1)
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
