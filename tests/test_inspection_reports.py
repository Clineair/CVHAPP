"""Flight and Duty Report and the saved WSDA checklist print."""
import io
import os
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


class DutyPdfDownloadTests(unittest.TestCase):
    def _sample(self, year, month, pilots):
        marks = [
            {
                "employee": "Ron Cline",
                "date": date(year, month, 1),
                "clock_in": "%04d-%02d-01 22:30:00" % (year, month),
                "clock_out": "%04d-%02d-01 06:15:00" % (year, month),
            },
            {
                "employee": "Anthony Root",
                "date": date(year, month, 3),
                "clock_in": "%04d-%02d-03 06:00:00" % (year, month),
                "clock_out": "%04d-%02d-03 15:00:00" % (year, month),
            },
        ]
        when = datetime(year, month, 4, 12, tzinfo=PACIFIC)
        flights = [
            flight_time.build_flight_record(
                "Ron Cline", "N893PC", "135", 1.3, date(year, month, 1),
                "%04d-%02d-01 06:15:00" % (year, month), when=when,
            ),
        ]
        return ir.pilot_duty_report(
            marks, flights, year, month, pilots=pilots,
            now=datetime(year, month, 15, 12, tzinfo=PACIFIC),
        )

    def test_november_and_december_pdfs_for_each_pilot_and_both(self):
        for year, month, pages in ((2026, 12, 1), (2026, 11, 1)):
            for pilots in (["Ron Cline"], ["Anthony Root"]):
                pdf = ir.build_pilot_duty_pdf(self._sample(year, month, pilots))
                text, count, _streams = _pdf_text(pdf)
                self.assertTrue(pdf.startswith(b"%PDF"))
                self.assertEqual(count, pages)
                self.assertIn(pilots[0], text)
                self.assertIn("%02d /%04d" % (month, year), text)
        both = ir.build_pilot_duty_pdf(self._sample(2026, 12, ["Ron Cline", "Anthony Root"]))
        text, count, _streams = _pdf_text(both)
        self.assertEqual(count, 2)
        self.assertIn("Ron Cline", text)
        self.assertIn("Anthony Root", text)

    def test_missing_font_still_builds(self):
        real = os.path.isfile
        os.path.isfile = lambda path: False
        try:
            pdf = ir.build_pilot_duty_pdf(self._sample(2026, 12, ["Ron Cline"]))
        finally:
            os.path.isfile = real
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_a_build_failure_is_shown_instead_of_crashing(self):
        from streamlit.testing.v1 import AppTest

        original = ir.build_pilot_duty_pdf
        try:
            at = AppTest.from_string(BUILD_FAILS, default_timeout=30).run()
            self.assertFalse(list(at.exception), [str(item.value) for item in at.exception])
            messages = " ".join(item.value or "" for item in at.error)
            self.assertIn("Could not build the Flight and Duty Report", messages)
            self.assertIn("sample failure", messages)
            self.assertFalse(any(item.label == "Print Flight and Duty Report" for item in at.download_button))
        finally:
            ir.build_pilot_duty_pdf = original


BUILD_FAILS = '''
import inspection_reports as ir

class WorksheetNotFound(Exception):
    pass

class Book:
    def worksheet(self, title):
        raise WorksheetNotFound(title)

def boom(report):
    raise RuntimeError("sample failure")

ir.build_pilot_duty_pdf = boom
ir.render_flight_duty_print(lambda: Book(), "Ron Cline")
'''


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
                "Ron Cline", "N480ML", "91", 0.5, date(2026, 8, 3), "2026-08-03 10:00:00", when=when,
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
        self.assertEqual(day3["aircraft"]["ML"], Decimal("0.5"))
        self.assertEqual(day2["aircraft"]["ML"], Decimal("0"))
        self.assertNotIn("WF", day3["aircraft"])
        totals = report["people"][0]["totals"]
        self.assertEqual(totals["parts"]["135"], Decimal("1.3"))
        self.assertEqual(totals["parts"]["137"], Decimal("2"))
        self.assertEqual(totals["parts"]["91"], Decimal("0.5"))
        self.assertEqual(totals["aircraft"]["PC"], Decimal("1.3"))
        self.assertEqual(totals["aircraft"]["ML"], Decimal("0.5"))
        self.assertNotIn("WF", totals["aircraft"])
        self.assertEqual(totals["flight_total"], Decimal("3.8"))
        text, pages, streams = _pdf_text(ir.build_pilot_duty_pdf(report))
        self.assertEqual(pages, 1)
        self.assertIn("Flight and Duty Report", text)
        self.assertIn("Name: Ron Cline", text)
        self.assertIn("08 /2026", text)
        self.assertIn("HOURS", text)
        self.assertIn("Prior Rest", text)
        self.assertIn("PC", text)
        self.assertIn("ML", text)
        self.assertNotIn("WF", text)
        self.assertIn("1.3", text)
        self.assertTrue(day2["duty_missing"])
        self.assertIn("Duty missing", text)

    def test_a_saved_n911wf_flight_still_prints(self):
        when = datetime(2026, 8, 3, 12, 0, tzinfo=PACIFIC)
        saved = flight_time.build_flight_record(
            "Ron Cline", "N911WF", "91", 0.5, date(2026, 8, 3), "2026-08-03 10:00:00",
            when=when, allow_saved=True,
        )
        report = ir.pilot_duty_report([], [saved], 2026, 8, pilots=["Ron Cline"])
        day = report["people"][0]["rows"][2]
        self.assertEqual(day["flight_total"], Decimal("0.5"))
        self.assertEqual(day["parts"]["91"], Decimal("0.5"))
        self.assertNotIn("WF", day["aircraft"])
        text, pages, _streams = _pdf_text(ir.build_pilot_duty_pdf(report))
        self.assertEqual(pages, 1)
        self.assertIn("0.5", text)
        self.assertNotIn("N911WF", text)
        self.assertNotIn("WF", text)
        totals = flight_time.summarize_flights([saved])
        self.assertEqual(totals["by_aircraft"]["N911WF"], Decimal("0.5"))

    def test_cvh_hours_show_as_duty_when_the_clock_pair_is_incomplete(self):
        when = datetime(2026, 12, 11, 12, tzinfo=PACIFIC)
        marks = [
            {
                "employee": "Ron Cline",
                "date": date(2026, 12, 7),
                "clock_in": "2026-12-07 07:00:00",
                "clock_out": "2026-12-07 16:00:00",
            },
            {
                "employee": "Ron Cline",
                "date": date(2026, 12, 8),
                "clock_in": "2026-12-08 17:00:00",
                "clock_out": "",
            },
        ]
        flights = [
            flight_time.build_flight_record(
                "Ron Cline", "N893PC", "137", 1.2, date(2026, 12, 9), "2026-12-09 16:00:00", when=when,
            ),
        ]
        cvh = {("Ron Cline", date(2026, 12, 8)): Decimal("9")}
        report = ir.pilot_duty_report(
            marks, flights, 2026, 12, pilots=["Ron Cline"], now=when, cvh_hours=cvh,
        )
        rows = report["people"][0]["rows"]
        self.assertEqual(rows[6]["duty_hours"], Decimal("9"))
        self.assertEqual(rows[6]["duty_from"], "clock")
        self.assertEqual(rows[6]["shades"][7], ((0.0, 1.0),))
        self.assertEqual(rows[7]["duty_hours"], Decimal("9"))
        self.assertEqual(rows[7]["duty_from"], "hours")
        self.assertTrue(all(item is None for item in rows[7]["shades"]))
        self.assertFalse(rows[7]["duty_missing"])
        self.assertTrue(rows[8]["duty_missing"])
        self.assertIsNone(rows[8]["duty_hours"])
        text, _pages, _streams = _pdf_text(ir.build_pilot_duty_pdf(report))
        self.assertIn("Duty missing", text)
        self.assertIn("9", text)

    def test_adding_duty_writes_one_day_and_leaves_the_other_days(self):
        from datetime import time as clock_time
        import duty_log

        class Missing(Exception):
            pass

        class Sheet:
            def __init__(self):
                self.rows = [[
                    "Employee", "Week Of", "Timestamp", "Entry ID",
                    "Mon Clock In Time", "Tues Clock In Time", "Wed Clock In Time", "Wed Clock Out Time",
                ], [
                    "Ron Cline", "2026-12-06", "2026-12-10 05:28:16", "TS-1",
                    "2026-12-07 07:00:00", "2026-12-08 17:00:00", "", "",
                ]]

            def get_all_values(self):
                return [list(row) for row in self.rows]

            def update_cell(self, row, col, value):
                while len(self.rows[row - 1]) < col:
                    self.rows[row - 1].append("")
                self.rows[row - 1][col - 1] = value

        class Book:
            def __init__(self, sheet):
                self.sheet = sheet

            def worksheet(self, title):
                if title != "Time Sheets":
                    raise Missing(title)
                return self.sheet

        sheet = Sheet()
        book = Book(sheet)
        self.assertTrue(duty_log.write_clock_times(
            book, "Ron Cline", date(2026, 12, 9), clock_time(8, 0), clock_time(16, 0),
        ))
        header = sheet.rows[0]
        row = sheet.rows[1]
        self.assertEqual(len(sheet.rows), 2)
        self.assertEqual(row[header.index("Mon Clock In Time")], "2026-12-07 07:00:00")
        self.assertEqual(row[header.index("Tues Clock In Time")], "2026-12-08 17:00:00")
        self.assertEqual(row[header.index("Wed Clock In Time")], "2026-12-09 08:00:00")
        self.assertEqual(row[header.index("Wed Clock Out Time")], "2026-12-09 16:00:00")
        self.assertFalse(duty_log.write_clock_times(book, "Ron Cline", date(2026, 12, 20), clock_time(8, 0), clock_time(9, 0)))

    def test_duty_is_timesheet_time_minus_rest_and_the_bar_keeps_the_gap(self):
        import rest_log
        when = datetime(2026, 12, 11, 12, tzinfo=PACIFIC)
        rests = [rest_log.build_rest_record(
            "Ron Cline", date(2026, 12, 9), "11:00", "13:00", "lunch", when=when,
        )]
        marks = [{
            "employee": "Ron Cline",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 18:00:00",
        }]
        report = ir.pilot_duty_report(
            marks, [], 2026, 12, pilots=["Ron Cline"], rests=rests, now=when,
        )
        day = report["people"][0]["rows"][8]
        self.assertEqual(day["duty_hours"], Decimal("10.0"))
        self.assertEqual(day["duty_from"], "clock")
        self.assertEqual(day["shades"][6], ((0.0, 1.0),))
        self.assertEqual(day["shades"][10], ((0.0, 1.0),))
        self.assertIsNone(day["shades"][11])
        self.assertIsNone(day["shades"][12])
        self.assertEqual(day["shades"][13], ((0.0, 1.0),))
        self.assertIsNone(day["shades"][18])
        self.assertFalse(any("14 hours" in item["message"] for item in report["people"][0]["warnings"]))

        overnight_rest = [rest_log.build_rest_record(
            "Ron Cline", date(2026, 12, 9), "23:00", "01:00", "", when=when,
        )]
        overnight = ir.pilot_duty_report([{
            "employee": "Ron Cline",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 20:00:00",
            "clock_out": "2026-12-09 08:00:00",
        }], [], 2026, 12, pilots=["Ron Cline"], rests=overnight_rest, now=when)
        rows = overnight["people"][0]["rows"]
        self.assertEqual(rows[8]["duty_hours"], Decimal("3"))
        self.assertEqual(rows[9]["duty_hours"], Decimal("7"))
        self.assertIsNone(rows[8]["shades"][23])
        self.assertIsNone(rows[9]["shades"][0])
        self.assertEqual(rows[9]["shades"][1], ((0.0, 1.0),))

        hours_only = ir.pilot_duty_report(
            [], [], 2026, 12, pilots=["Ron Cline"], rests=rests, now=when,
            worked_hours={
                ("Ron Cline", date(2026, 12, 8)): Decimal("9"),
                ("Ron Cline", date(2026, 12, 9)): Decimal("8") + Decimal("1") + Decimal("1"),
            },
        )
        hour_rows = hours_only["people"][0]["rows"]
        self.assertEqual(hour_rows[7]["duty_hours"], Decimal("9"))
        self.assertEqual(hour_rows[7]["duty_from"], "hours")
        self.assertTrue(all(item is None for item in hour_rows[7]["shades"]))
        self.assertEqual(hour_rows[8]["duty_hours"], Decimal("8"))
        self.assertEqual(hour_rows[8]["duty_from"], "hours")
        long_hours = ir.pilot_duty_report(
            [], [], 2026, 12, pilots=["Ron Cline"], now=when,
            worked_hours={("Ron Cline", date(2026, 12, 9)): Decimal("15")},
        )
        self.assertTrue(any(
            "14 hours" in item["message"] for item in long_hours["people"][0]["warnings"]
        ))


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
