"""Clock-span math, the forgotten clock-out flag, and Part 135 from clock times."""
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import duty_log as duty
import rest_log

PACIFIC = ZoneInfo("America/Los_Angeles")


class ClockMathTests(unittest.TestCase):
    def test_same_day_hours_do_not_wrap_past_midnight(self):
        self.assertEqual(duty.same_day_hours("08:00", "16:30"), Decimal("8.5"))
        self.assertIsNone(duty.same_day_hours("07:00", "05:30"))
        self.assertIsNone(duty.same_day_hours("07:00", None))
        self.assertTrue(duty.clocks_out_before_in("07:00", "05:30"))
        self.assertEqual(duty.period_hours("22:00", "06:00"), Decimal("8"))

    def test_open_clock_in_is_flagged_after_twelve_hours(self):
        now = datetime(2026, 12, 10, 8, 0, tzinfo=PACIFIC)
        old = {
            "Employee": "Carl Mulvaney",
            "Week Of": "2026-12-06",
            "Timestamp": "2026-12-09 07:05:00",
            "Wed Clock In Time": "2026-12-09 07:00:00",
            "Wed Clock Out Time": "",
            "Thur Clock In Time": "2026-12-10 07:30:00",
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
        self.assertEqual(duty.forgotten_clock_outs([old], now=datetime(2026, 12, 9, 18, 0, tzinfo=PACIFIC)), [])


class PilotDutyTests(unittest.TestCase):
    def test_part135_uses_clocks_for_ron_and_anthony_only(self):
        self.assertEqual(duty.PART135_PILOTS, ["Ron Cline", "Anthony Root"])
        self.assertFalse(duty.is_part135_pilot("Carl Mulvaney"))
        self.assertFalse(duty.is_part135_pilot("Skylar Fingerle"))
        when = datetime(2026, 12, 9, 21, 30, tzinfo=PACIFIC)
        long_day = duty.duty_rows_from_marks([
            {"employee": "Ron Cline", "date": date(2026, 12, 9), "clock_in": "2026-12-09 06:00:00", "clock_out": "2026-12-09 21:00:00"},
        ], now=when)
        self.assertEqual(long_day[0]["Total On Duty Hours"], "15.00")
        warnings = duty.part135_warnings("Ron Cline", when, long_day, [])
        self.assertTrue(any("14 hours" in text for level, text in warnings if level == "warn"))
        wrapped = duty.duty_rows_from_marks([
            {"employee": "Ron Cline", "date": date(2026, 12, 9), "clock_in": "2026-12-09 07:00:00", "clock_out": "2026-12-09 05:30:00"},
        ], now=when)
        self.assertEqual(wrapped[0]["Total On Duty Hours"], "")
        self.assertFalse(any(
            "14 hours" in text
            for level, text in duty.part135_warnings("Ron Cline", when, wrapped, [])
            if level == "warn"
        ))
        short_rest = duty.duty_rows_from_marks([
            {"employee": "Ron Cline", "date": date(2026, 12, 8), "clock_in": "2026-12-08 08:00:00", "clock_out": "2026-12-08 20:00:00"},
            {"employee": "Ron Cline", "date": date(2026, 12, 9), "clock_in": "2026-12-09 04:00:00", "clock_out": "2026-12-09 12:00:00"},
        ], now=when)
        rest_notes = duty.part135_warnings("Ron Cline", when, short_rest, [])
        self.assertTrue(any("10 consecutive" in text for level, text in rest_notes if level == "warn"))
        flights = [
            {"Pilot": "Ron Cline", "FAR Part": "137", "Hours": "8.1", "Clock Out": "2026-12-09 17:00:00", "Date": "2026-12-09"},
            {"Pilot": "Ron Cline", "FAR Part": "91", "Hours": "5.0", "Clock Out": "2026-12-09 12:00:00", "Date": "2026-12-09"},
            {"Pilot": "Carl Mulvaney", "FAR Part": "137", "Hours": "9.0", "Clock Out": "2026-12-09 17:00:00", "Date": "2026-12-09"},
        ]
        ron = duty.part135_warnings("Ron Cline", when, [], flights)
        self.assertTrue(any("Over 8 commercial" in text for level, text in ron if level == "warn"))
        self.assertEqual(duty.part135_warnings("Carl Mulvaney", when, [], flights), [])
        only_91 = duty.part135_warnings("Anthony Root", when, [], [
            {"Pilot": "Anthony Root", "FAR Part": "91", "Hours": "9.0", "Clock Out": "2026-12-09 17:00:00", "Date": "2026-12-09"},
        ])
        self.assertFalse(any("Over 8 commercial" in text for level, text in only_91 if level == "warn"))

    def test_quarter_limit_and_rest_periods_come_from_clocks(self):
        when = datetime(2026, 6, 15, 18, 0, tzinfo=PACIFIC)
        flights = [{
            "Pilot": "Anthony Root", "FAR Part": "135", "Hours": "500.1",
            "Clock Out": "2026-05-02 12:00:00", "Date": "2026-05-02",
        }]
        marks = []
        for offset in (0, 3):
            day = date(2026, 4, 1) + timedelta(days=offset)
            marks.append({
                "employee": "Anthony Root",
                "date": day,
                "clock_in": day.isoformat() + " 08:00:00",
                "clock_out": day.isoformat() + " 16:00:00",
            })
        rows = duty.duty_rows_from_marks(marks, now=when)
        self.assertEqual(duty.rest_periods_24h(rows, date(2026, 4, 1), date(2026, 6, 30)), 1)
        messages = duty.part135_warnings("Anthony Root", when, rows, flights)
        self.assertTrue(any("500 commercial" in text for level, text in messages if level == "warn"))
        self.assertTrue(any("1400" in text for _level, text in messages))
        self.assertTrue(any("Fewer than 13" in text for level, text in messages if level == "warn"))

    def test_logged_rest_is_not_duty_and_a_late_clock_out_is_checked(self):
        when = datetime(2026, 12, 9, 22, 0, tzinfo=PACIFIC)
        clock_in = datetime(2026, 12, 9, 6, 0, tzinfo=PACIFIC)
        self.assertEqual(duty.late_clock_out_error(clock_in, datetime(2026, 12, 9, 5, 0, tzinfo=PACIFIC), when), "Clock-out has to be after clock-in.")
        self.assertEqual(duty.late_clock_out_error(clock_in, datetime(2026, 12, 9, 23, 0, tzinfo=PACIFIC), when), "Clock-out can't be in the future.")
        self.assertEqual(duty.late_clock_out_error(clock_in, datetime(2026, 12, 9, 17, 30, tzinfo=PACIFIC), when), "")
        rows = duty.duty_rows_from_marks([{
            "employee": "Ron Cline",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 22:00:00",
        }], now=when)
        rests = [rest_log.build_rest_record(
            "Ron Cline", date(2026, 12, 9), "12:00", "15:00", "lunch",
            when=datetime(2026, 12, 9, 15, 0, tzinfo=PACIFIC),
        )]
        bare = duty.part135_warnings("Ron Cline", when, rows, [])
        self.assertTrue(any("14 hours" in text for level, text in bare if level == "warn"))
        with_rest = duty.part135_warnings("Ron Cline", when, rows, [], rests=rests)
        self.assertFalse(any("14 hours" in text for level, text in with_rest if level == "warn"))
        overnight = rest_log.build_rest_record(
            "Ron Cline", date(2026, 12, 9), "22:00", "06:00", "",
            when=datetime(2026, 12, 10, 6, 0, tzinfo=PACIFIC),
        )
        self.assertEqual(overnight["End"], "2026-12-10 06:00:00")
        removed = rest_log.rest_removal(overnight, when=datetime(2026, 12, 10, 7, 0, tzinfo=PACIFIC))
        self.assertEqual(rest_log.current_rests([overnight, removed]), [])
        import inspection_reports as ir
        report = ir.pilot_duty_report([{
            "employee": "Ron Cline",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 22:00:00",
        }], [], 2026, 12, pilots=["Ron Cline"], rests=rests, now=when)
        self.assertEqual(report["people"][0]["rows"][8]["duty_hours"], Decimal("13"))
        self.assertIn("12:00–12/09 15:00", report["people"][0]["rows"][8]["rest_lines"])
        ten = duty.part135_warnings("Ron Cline", when, duty.duty_rows_from_marks([{
            "employee": "Ron Cline",
            "date": date(2026, 12, 9),
            "clock_in": "2026-12-09 06:00:00",
            "clock_out": "2026-12-09 18:00:00",
        }], now=when), [], rests=[rest_log.build_rest_record(
            "Ron Cline", date(2026, 12, 9), "11:00", "13:00", "", when=when,
        )])
        self.assertFalse(any("14 hours" in text for level, text in ten if level == "warn"))
        sheet_hours = duty.part135_warnings(
            "Ron Cline", when, [], [],
            worked_hours={date(2026, 12, 9): Decimal("16")},
        )
        self.assertTrue(any("14 hours" in text for level, text in sheet_hours if level == "warn"))
        lunch = [rest_log.build_rest_record(
            "Ron Cline", date(2026, 12, 9), "11:00", "13:00", "", when=when,
        )]
        same = duty.duty_hours_on_day(
            date(2026, 12, 9),
            duty.subtract_intervals(
                duty.periods_from_marks([{
                    "employee": "Ron Cline",
                    "date": date(2026, 12, 9),
                    "clock_in": "2026-12-09 06:00:00",
                    "clock_out": "2026-12-09 18:00:00",
                }], "Ron Cline", when),
                rest_log.intervals_for(lunch, "Ron Cline"),
            ),
        )
        self.assertEqual(same[0], Decimal("10.0"))


if __name__ == "__main__":
    unittest.main()
