"""Duty-log hour math, rest gaps, rolling windows, and air miles. No live Sheets."""
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import duty_log as duty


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


if __name__ == "__main__":
    unittest.main()
