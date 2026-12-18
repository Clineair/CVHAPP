"""Vacation-day counting, period boundaries, and the Vacation Balances sheet."""
import unittest
from datetime import date

import vacation_balance as vb


def _row(
    entry_id,
    employee,
    kind,
    start,
    end=None,
    status="Active",
    action="Create",
    stamp="2026-06-01 08:00:00",
):
    start_text = start.isoformat() if hasattr(start, "isoformat") else start
    end_value = start if end is None else end
    end_text = end_value.isoformat() if hasattr(end_value, "isoformat") else end_value
    return {
        "Timestamp": stamp,
        "Entry ID": entry_id,
        "Action": action,
        "Employee": employee,
        "Type": kind,
        "Start Date": start_text,
        "End Date": end_text,
        "Status": status,
    }


def _days(employee, records, period, ignore_entry_id=None):
    summary = vb.balance_summary(
        employee, vb.default_allowances(), records, ignore_entry_id=ignore_entry_id,
    )
    return summary[period]


class VacationBalanceTests(unittest.TestCase):
    def test_weekdays_only_and_company_holidays_are_skipped(self):
        # Jan 5 2026 is Monday. The weekend and a company holiday drop out.
        counted = vb.count_range_days(date(2026, 1, 5), date(2026, 1, 11))
        self.assertEqual(len(counted[vb.PERIOD_2026]), 5)
        self.assertEqual(len(counted[vb.PERIOD_2027]), 0)
        self.assertNotIn(date(2026, 1, 10), counted[vb.PERIOD_2026])  # Saturday
        self.assertNotIn(date(2026, 1, 11), counted[vb.PERIOD_2026])  # Sunday

        weekend = vb.count_range_days(date(2026, 1, 3), date(2026, 1, 4))
        self.assertEqual(len(weekend[vb.PERIOD_2026]), 0)

        holiday = _row(
            "H1", "All employees", "Company Holiday", date(2026, 1, 7), date(2026, 1, 7),
        )
        carl = _row("V1", "Carl Mulvaney", "Vacation", date(2026, 1, 5), date(2026, 1, 9))
        used = _days("Carl Mulvaney", [holiday, carl], vb.PERIOD_2026)
        self.assertEqual(used["scheduled"], 4)
        self.assertNotIn(date(2026, 1, 7), used["dates"])

        # A cancelled holiday does not skip the day. A holiday for someone else does not either.
        cancelled = _row(
            "H1", "All employees", "Company Holiday", date(2026, 1, 7), date(2026, 1, 7),
            status="Cancelled", action="Cancel", stamp="2026-06-02 08:00:00",
        )
        self.assertEqual(
            _days("Carl Mulvaney", [holiday, cancelled, carl], vb.PERIOD_2026)["scheduled"],
            5,
        )
        ron_only = _row(
            "H2", "Ron Cline", "Company Holiday", date(2026, 1, 8), date(2026, 1, 8),
        )
        self.assertEqual(
            _days("Carl Mulvaney", [ron_only, carl], vb.PERIOD_2026)["scheduled"],
            5,
        )
        self.assertEqual(
            _days("Ron Cline", [ron_only, _row(
                "V2", "Ron Cline", "Vacation", date(2026, 1, 5), date(2026, 1, 9),
            )], vb.PERIOD_2026)["scheduled"],
            4,
        )

        # Full day off and Project are not vacation days. The same weekday twice is one day.
        other = [
            carl,
            _row("F1", "Carl Mulvaney", "Full day off", date(2026, 1, 12)),
            _row("P1", "Carl Mulvaney", "Project", date(2026, 1, 13), date(2026, 1, 13)),
            _row("V3", "Carl Mulvaney", "Vacation", date(2026, 1, 8), date(2026, 1, 12)),
        ]
        overlap = _days("Carl Mulvaney", other, vb.PERIOD_2026)
        self.assertEqual(overlap["dates"], {
            date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7),
            date(2026, 1, 8), date(2026, 1, 9), date(2026, 1, 12),
        })

        # An edited holiday follows the latest active row.
        moved = _row(
            "H2", "All employees", "Company Holiday", date(2026, 1, 9), date(2026, 1, 9),
            action="Edit", stamp="2026-06-03 09:00:00",
        )
        edited_holiday = _days("Carl Mulvaney", [ron_only, moved, carl], vb.PERIOD_2026)
        self.assertIn(date(2026, 1, 8), edited_holiday["dates"])
        self.assertNotIn(date(2026, 1, 9), edited_holiday["dates"])

    def test_2026_window_starts_january_1_and_2027_starts_january_4(self):
        self.assertEqual(vb.PERIOD_2026_START, date(2026, 1, 1))
        self.assertEqual(vb.PERIOD_2026_END, date(2027, 1, 3))
        self.assertEqual(vb.PERIOD_2027_START, date(2027, 1, 4))
        allowances = vb.default_allowances()
        self.assertEqual(allowances["Carl Mulvaney"], {"2026": 20, "2027": 20})
        self.assertEqual(allowances["Barry Markham"], {"2026": 15, "2027": 15})
        self.assertEqual(allowances["Robert Rackley"], {"2026": 15, "2027": 15})
        self.assertEqual(allowances["Gary Grant"], {"2026": 5, "2027": 5})
        self.assertEqual(allowances["Ron Cline"], {"2026": 0, "2027": 0})
        self.assertEqual(allowances["Anthony Root"], {"2026": 0, "2027": 0})
        self.assertEqual(allowances["Skylar Fingerle"], {"2026": 0, "2027": 10})

        # Days already on the calendar before Dec 18, 2026 still come off the 2026 total.
        early = _row("V1", "Carl Mulvaney", "Vacation", date(2026, 1, 1), date(2026, 1, 2))
        november = _row(
            "V2", "Skylar Fingerle", "Vacation", date(2026, 11, 24), date(2026, 11, 26),
        )
        before = _row(
            "V3", "Carl Mulvaney", "Vacation", date(2025, 12, 31), date(2025, 12, 31),
        )
        carl = _days("Carl Mulvaney", [early, november, before], vb.PERIOD_2026)
        self.assertEqual(carl["scheduled"], 2)  # Thu Jan 1 and Fri Jan 2
        self.assertEqual(carl["remaining"], 18)
        self.assertNotIn(date(2025, 12, 31), carl["dates"])
        skylar = _days("Skylar Fingerle", [early, november, before], vb.PERIOD_2026)
        self.assertEqual(skylar["scheduled"], 3)  # Tue–Thu
        self.assertEqual(skylar["remaining"], -3)

        # A range that crosses January 3 splits by date. Jan 1 2027 is a Friday.
        self.assertEqual(date(2027, 1, 1).weekday(), 4)
        self.assertEqual(date(2027, 1, 3).weekday(), 6)
        self.assertEqual(date(2027, 1, 4).weekday(), 0)
        span = _row(
            "V4", "Barry Markham", "Vacation", date(2026, 12, 31), date(2027, 1, 8),
        )
        holiday = _row(
            "H1", "All employees", "Company Holiday", date(2027, 1, 1), date(2027, 1, 1),
        )
        barry_2026 = _days("Barry Markham", [span, holiday], vb.PERIOD_2026)
        barry_2027 = _days("Barry Markham", [span, holiday], vb.PERIOD_2027)
        # Thu Dec 31 counts. Fri Jan 1 is a holiday. Sat–Sun do not. Mon–Fri Jan 4–8 do.
        self.assertEqual(barry_2026["dates"], {date(2026, 12, 31)})
        self.assertEqual(barry_2027["dates"], {
            date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6),
            date(2027, 1, 7), date(2027, 1, 8),
        })
        self.assertEqual(barry_2026["remaining"], 14)
        self.assertEqual(barry_2027["remaining"], 10)

        preview = vb.form_preview(
            "Skylar Fingerle",
            allowances,
            [span],
            date(2026, 12, 31),
            date(2027, 1, 8),
        )
        self.assertIn("January 1, 2026", "\n".join(preview["lines"]))
        self.assertIn("January 4, 2027", "\n".join(preview["lines"]))
        self.assertIn("After saving: -2 of 0 remaining.", preview["lines"])
        self.assertIn("After saving: 5 of 10 remaining.", preview["lines"])
        self.assertIn("You can still save this request.", preview["warning"])
        self.assertFalse(preview["blocks_save"])

    def test_edit_and_cancel_recalculate_and_preview_skips_the_open_entry(self):
        created = _row(
            "V1", "Carl Mulvaney", "Vacation", date(2026, 1, 5), date(2026, 1, 9),
            stamp="2026-06-01 08:00:00",
        )
        edited = _row(
            "V1", "Carl Mulvaney", "Vacation", date(2026, 1, 12), date(2026, 1, 16),
            action="Edit", stamp="2026-06-02 08:00:00",
        )
        self.assertEqual(
            _days("Carl Mulvaney", [created, edited], vb.PERIOD_2026)["dates"],
            {
                date(2026, 1, 12), date(2026, 1, 13), date(2026, 1, 14),
                date(2026, 1, 15), date(2026, 1, 16),
            },
        )
        cancelled = _row(
            "V1", "Carl Mulvaney", "Vacation", date(2026, 1, 12), date(2026, 1, 16),
            status="Cancelled", action="Cancel", stamp="2026-06-03 08:00:00",
        )
        self.assertEqual(
            _days("Carl Mulvaney", [created, edited, cancelled], vb.PERIOD_2026)["scheduled"],
            0,
        )
        self.assertEqual(
            _days("Carl Mulvaney", [created, edited, cancelled], vb.PERIOD_2026)["remaining"],
            20,
        )

        # The open entry's old week must not be added on top of the new week.
        preview = vb.form_preview(
            "Carl Mulvaney",
            vb.default_allowances(),
            [created, edited],
            date(2026, 1, 5),
            date(2026, 1, 9),
            ignore_entry_id="V1",
        )
        text = "\n".join(preview["lines"])
        self.assertIn("Not counting this entry", text)
        self.assertIn("0 scheduled on other requests", text)
        self.assertIn("This date range uses 5 vacation days.", text)
        self.assertIn("After saving: 15 of 20 remaining.", text)
        self.assertEqual(preview["warning"], "")
        self.assertFalse(preview["blocks_save"])

        # Without ignoring V1, the old week and the new week would both count.
        counted_twice = vb.form_preview(
            "Carl Mulvaney",
            vb.default_allowances(),
            [created, edited],
            date(2026, 1, 5),
            date(2026, 1, 9),
        )
        self.assertIn("After saving: 10 of 20 remaining.", "\n".join(counted_twice["lines"]))

    def test_over_balance_warns_and_does_not_block_save(self):
        # Jan 5–13 2026 is 7 weekdays. Gary's 2026 allowance is 5.
        preview = vb.form_preview(
            "Gary Grant",
            vb.default_allowances(),
            [],
            date(2026, 1, 5),
            date(2026, 1, 13),
        )
        self.assertIn("This date range uses 7 vacation days.", "\n".join(preview["lines"]))
        self.assertIn("After saving: -2 of 5 remaining.", preview["lines"])
        self.assertIn("Gary Grant", preview["warning"])
        self.assertIn("more vacation days", preview["warning"])
        self.assertIn("You can still save this request.", preview["warning"])
        self.assertFalse(preview["blocks_save"])

        banner = vb.timesheet_banner(
            "Gary Grant",
            vb.default_allowances(),
            [_row("V1", "Gary Grant", "Vacation", date(2026, 1, 5), date(2026, 1, 13))],
            date(2026, 12, 18),
        )
        self.assertTrue(banner["over"])
        self.assertIn("-2 of 5", banner["text"])
        self.assertIn("7 scheduled", banner["text"])

    def test_timesheet_banner_shows_the_current_period_and_the_2027_reset(self):
        allowances = vb.default_allowances()
        carl = vb.timesheet_banner("Carl Mulvaney", allowances, [], date(2026, 12, 18))
        self.assertFalse(carl["over"])
        self.assertIn("20 of 20", carl["text"])
        self.assertIn("0 scheduled", carl["text"])
        self.assertIn("January 1, 2026", carl["text"])
        self.assertIn("On January 4th it resets to full year (20 days).", carl["text"])
        self.assertNotIn("will remain", carl["text"])

        scheduled_2027 = _row(
            "V9", "Skylar Fingerle", "Vacation", date(2027, 1, 4), date(2027, 1, 7),
        )
        skylar = vb.timesheet_banner(
            "Skylar Fingerle", allowances, [scheduled_2027], date(2026, 12, 18),
        )
        self.assertIn("0 of 0", skylar["text"])
        self.assertIn("On January 4th it resets to full year (10 days).", skylar["text"])
        self.assertIn("4 already scheduled, so 6 of 10 will remain.", skylar["text"])
        self.assertFalse(skylar["over"])

        one_day = {name: dict(days) for name, days in allowances.items()}
        one_day["Ron Cline"] = {"2026": 0, "2027": 1}
        ron = vb.timesheet_banner("Ron Cline", one_day, [], date(2026, 12, 18))
        self.assertIn("On January 4th it resets to full year (1 day).", ron["text"])
        self.assertNotIn("1 days", ron["text"])

        after_reset = vb.timesheet_banner(
            "Skylar Fingerle", allowances, [scheduled_2027], date(2027, 1, 4),
        )
        self.assertIn("6 of 10", after_reset["text"])
        self.assertIn("January 4, 2027 onward", after_reset["text"])
        self.assertNotIn("resets to", after_reset["text"])

    def test_sheet_parsing_uses_edits_and_falls_back_to_defaults(self):
        self.assertEqual(vb.parse_allowances(vb.seed_rows()), vb.default_allowances())
        self.assertEqual(vb.allowances_from_sheet_values(None), vb.default_allowances())
        self.assertEqual(vb.allowances_from_sheet_values([]), vb.default_allowances())
        self.assertEqual(vb.allowances_from_sheet_values([["not a table"]]), vb.default_allowances())

        class Unreadable:
            def __iter__(self):
                raise RuntimeError("sheet unreadable")

        self.assertEqual(vb.allowances_from_sheet_values(Unreadable()), vb.default_allowances())
        self.assertEqual(vb.seed_rows_if_needed([]), vb.seed_rows())
        self.assertEqual(vb.seed_rows_if_needed(None), vb.seed_rows())
        self.assertEqual(vb.seed_rows_if_needed(vb.seed_rows()), [])

        custom = [
            ["Vacation Balances"],
            ["Leave this note here."],
            ["Employee", "Days for 2026", "Days for 2027"],
            ["carl mulvaney", "12", ""],
            ["Gary Grant", "0", "20 days"],
            ["New Hire", "4", "nope"],
        ]
        parsed = vb.parse_allowances(custom)
        self.assertEqual(parsed["Carl Mulvaney"], {"2026": 12, "2027": 20})
        self.assertEqual(parsed["Gary Grant"], {"2026": 0, "2027": 20})
        self.assertEqual(parsed["New Hire"], {"2026": 4, "2027": 0})
        self.assertEqual(parsed["Skylar Fingerle"]["2027"], 10)
        self.assertEqual(parsed["Barry Markham"]["2026"], 15)
        # A header is already present, so initializing must not append the defaults again.
        self.assertEqual(vb.seed_rows_if_needed(custom), [])

        fraction = [
            ["Employee", "2026 allowance", "2027 allowance"],
            ["Carl Mulvaney", "20.5", "20.0"],
        ]
        parsed_fraction = vb.parse_allowances(fraction)
        self.assertEqual(parsed_fraction["Carl Mulvaney"]["2026"], 20)
        self.assertEqual(parsed_fraction["Carl Mulvaney"]["2027"], 20)


class VacationBalanceUiTests(unittest.TestCase):
    def test_calendar_warns_without_blocking_save_and_timesheet_shows_balance(self):
        from datetime import date as date_cls
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton
        from test_equipment_squawks import equipment_offline_app

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=90).run()
            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.button(key="nav_employees").click().run()
            at.button(key="employees_calendar").click().run()
            self.assertFalse(list(at.exception))
            book = at.session_state["_workbook"]
            # Opening the calendar is read-only. The tab is seeded on the first Vacation save.
            self.assertNotIn("Vacation Balances", book.sheets)

            next(s for s in at.selectbox if s.label == "Employee").select("Gary Grant").run()
            next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
            next(d for d in at.date_input if d.label == "Start Date").set_value(date_cls(2026, 1, 5))
            next(d for d in at.date_input if d.label == "End Date").set_value(date_cls(2026, 1, 13))
            at.run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("You can still save this request." in (w.value or "") for w in at.warning))
            self.assertTrue(any("Gary Grant" in (w.value or "") for w in at.warning))
            self.assertTrue(any("uses 7 vacation days" in (i.value or "") for i in at.info))
            grid = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("toff-cal", grid)
            self.assertNotIn("Vacation days remaining", grid)
            self.assertNotIn("vacation days left", grid.lower())

            next(b for b in at.button if b.label == "Save request").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved the listed time-off request." in (s.value or "") for s in at.success))
            self.assertIn("Vacation Balances", book.sheets)
            header_row = next(row for row in book.sheets["Vacation Balances"].rows if row and row[0] == "Employee")
            gary = next(row for row in book.sheets["Vacation Balances"].rows if row and row[0] == "Gary Grant")
            skylar = next(row for row in book.sheets["Vacation Balances"].rows if row and row[0] == "Skylar Fingerle")
            self.assertIn("2026", header_row[1])
            self.assertIn("2027", header_row[2])
            self.assertEqual(gary[1], 5)
            self.assertEqual(skylar[2], 10)
            time_off = book.sheets["Time Off"]
            saved = time_off.rows[-1]
            header = time_off.rows[0]
            self.assertEqual(saved[header.index("Employee")], "Gary Grant")
            self.assertEqual(saved[header.index("Type")], "Vacation")
            self.assertEqual(saved[header.index("Status")], "Active")
            self.assertEqual(saved[header.index("Start Date")], "2026-01-05")
            self.assertEqual(saved[header.index("End Date")], "2026-01-13")

            next(s for s in at.selectbox if s.label == "Employee").select("Carl Mulvaney").run()
            next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
            next(d for d in at.date_input if d.label == "Start Date").set_value(date_cls(2026, 1, 5))
            next(d for d in at.date_input if d.label == "End Date").set_value(date_cls(2026, 1, 9))
            next(b for b in at.button if b.label == "Save request").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved the listed time-off request." in (s.value or "") for s in at.success))

            at.button(key="employees_calendar_back").click().run()
            at.button(key="employee_btn_Carl_Mulvaney").click().run()
            self.assertFalse(list(at.exception))
            banner = " ".join(i.value or "" for i in at.info)
            self.assertIn("Vacation days remaining: 15 of 20", banner)
            self.assertIn("5 scheduled", banner)
            self.assertIn("On January 4th it resets to full year (20 days).", banner)
            self.assertNotIn("15 of 20", " ".join(w.value or "" for w in at.warning))
        finally:
            secrets_singleton._programmatic_secrets = previous
