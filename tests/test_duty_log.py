"""Clock-span math and the forgotten clock-out flag. No Duty Log sheet."""
import unittest
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import duty_log as duty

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


if __name__ == "__main__":
    unittest.main()
