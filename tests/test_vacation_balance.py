"""Vacation-day counting from January 4, 2027, and the Vacation Balances sheet."""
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


def _days(employee, records, ignore_entry_id=None):
    summary = vb.balance_summary(
        employee, vb.default_allowances(), records, ignore_entry_id=ignore_entry_id,
    )
    return summary[vb.PERIOD_2027]


class VacationBalanceTests(unittest.TestCase):
    def test_weekdays_only_and_company_holidays_are_skipped(self):
        # Jan 4 2027 is Monday. The weekend and a company holiday drop out.
        counted = vb.count_range_days(date(2027, 1, 4), date(2027, 1, 10))
        self.assertEqual(counted, {
            date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6),
            date(2027, 1, 7), date(2027, 1, 8),
        })

        holiday = _row(
            "H1", "All employees", "Company Holiday", date(2027, 1, 6), date(2027, 1, 6),
        )
        carl = _row("V1", "Carl Mulvaney", "Vacation", date(2027, 1, 4), date(2027, 1, 8))
        used = _days("Carl Mulvaney", [holiday, carl])
        self.assertEqual(used["scheduled"], 4)
        self.assertNotIn(date(2027, 1, 6), used["dates"])

        cancelled = _row(
            "H1", "All employees", "Company Holiday", date(2027, 1, 6), date(2027, 1, 6),
            status="Cancelled", action="Cancel", stamp="2026-06-02 08:00:00",
        )
        self.assertEqual(_days("Carl Mulvaney", [holiday, cancelled, carl])["scheduled"], 5)
        ron_only = _row(
            "H2", "Ron Cline", "Company Holiday", date(2027, 1, 7), date(2027, 1, 7),
        )
        self.assertEqual(_days("Carl Mulvaney", [ron_only, carl])["scheduled"], 5)
        self.assertEqual(
            _days("Ron Cline", [ron_only, _row(
                "V2", "Ron Cline", "Vacation", date(2027, 1, 4), date(2027, 1, 8),
            )])["scheduled"],
            4,
        )

        other = [
            carl,
            _row("F1", "Carl Mulvaney", "Full day off", date(2027, 1, 11)),
            _row("P1", "Carl Mulvaney", "Project", date(2027, 1, 12), date(2027, 1, 12)),
            _row("V3", "Carl Mulvaney", "Vacation", date(2027, 1, 7), date(2027, 1, 11)),
        ]
        overlap = _days("Carl Mulvaney", other)
        self.assertEqual(overlap["dates"], {
            date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6),
            date(2027, 1, 7), date(2027, 1, 8), date(2027, 1, 11),
        })

        moved = _row(
            "H2", "All employees", "Company Holiday", date(2027, 1, 8), date(2027, 1, 8),
            action="Edit", stamp="2026-06-03 09:00:00",
        )
        edited_holiday = _days("Carl Mulvaney", [ron_only, moved, carl])
        self.assertIn(date(2027, 1, 7), edited_holiday["dates"])
        self.assertNotIn(date(2027, 1, 8), edited_holiday["dates"])

    def test_calculation_starts_january_4_2027_and_ignores_earlier_vacation(self):
        self.assertEqual(vb.PERIOD_2027_START, date(2027, 1, 4))
        allowances = vb.default_allowances()
        self.assertEqual(allowances["Carl Mulvaney"], {"2027": 20})
        self.assertEqual(allowances["Barry Markham"], {"2027": 15})
        self.assertEqual(allowances["Robert Rackley"], {"2027": 15})
        self.assertEqual(allowances["Gary Grant"], {"2027": 5})
        self.assertEqual(allowances["Ron Cline"], {"2027": 0})
        self.assertEqual(allowances["Anthony Root"], {"2027": 0})
        self.assertEqual(allowances["Skylar Fingerle"], {"2027": 10})
        self.assertNotIn("2026", allowances["Carl Mulvaney"])

        early = _row("V1", "Carl Mulvaney", "Vacation", date(2026, 1, 1), date(2026, 1, 2))
        november = _row(
            "V2", "Skylar Fingerle", "Vacation", date(2026, 11, 24), date(2026, 11, 26),
        )
        before = _row(
            "V3", "Carl Mulvaney", "Vacation", date(2026, 12, 28), date(2027, 1, 3),
        )
        carl = _days("Carl Mulvaney", [early, november, before])
        self.assertEqual(carl["scheduled"], 0)
        self.assertEqual(carl["remaining"], 20)
        skylar = _days("Skylar Fingerle", [early, november, before])
        self.assertEqual(skylar["scheduled"], 0)
        self.assertEqual(skylar["remaining"], 10)

        self.assertEqual(date(2027, 1, 1).weekday(), 4)
        self.assertEqual(date(2027, 1, 3).weekday(), 6)
        self.assertEqual(date(2027, 1, 4).weekday(), 0)
        span = _row(
            "V4", "Barry Markham", "Vacation", date(2026, 12, 31), date(2027, 1, 8),
        )
        holiday = _row(
            "H1", "All employees", "Company Holiday", date(2027, 1, 1), date(2027, 1, 1),
        )
        barry = _days("Barry Markham", [span, holiday])
        # Dec 31 through Jan 3 are before the start. Mon–Fri Jan 4–8 count.
        # The Jan 1 holiday is before the start, so it does not change the count.
        self.assertEqual(barry["dates"], {
            date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6),
            date(2027, 1, 7), date(2027, 1, 8),
        })
        self.assertEqual(barry["remaining"], 10)

        preview = vb.form_preview(
            "Skylar Fingerle",
            allowances,
            [span],
            date(2026, 12, 31),
            date(2027, 1, 8),
        )
        text = "\n".join(preview["lines"])
        self.assertIn("January 4, 2027 onward", text)
        self.assertIn("This date range uses 5 vacation days.", text)
        self.assertIn("After saving: 5 of 10 remaining.", text)
        self.assertNotIn("2026", text)
        self.assertEqual(preview["warning"], "")
        self.assertFalse(preview["blocks_save"])

        before_only = vb.form_preview(
            "Gary Grant",
            allowances,
            [_row("V9", "Gary Grant", "Vacation", date(2026, 1, 5), date(2026, 1, 13))],
            date(2026, 1, 5),
            date(2026, 1, 13),
        )
        self.assertEqual(before_only["lines"], [vb.CALCULATION_START_NOTE])
        self.assertEqual(before_only["warning"], "")
        self.assertFalse(before_only["blocks_save"])

    def test_edit_and_cancel_recalculate_and_preview_skips_the_open_entry(self):
        created = _row(
            "V1", "Carl Mulvaney", "Vacation", date(2027, 1, 4), date(2027, 1, 8),
            stamp="2026-06-01 08:00:00",
        )
        edited = _row(
            "V1", "Carl Mulvaney", "Vacation", date(2027, 1, 11), date(2027, 1, 15),
            action="Edit", stamp="2026-06-02 08:00:00",
        )
        self.assertEqual(_days("Carl Mulvaney", [created, edited])["dates"], {
            date(2027, 1, 11), date(2027, 1, 12), date(2027, 1, 13),
            date(2027, 1, 14), date(2027, 1, 15),
        })
        cancelled = _row(
            "V1", "Carl Mulvaney", "Vacation", date(2027, 1, 11), date(2027, 1, 15),
            status="Cancelled", action="Cancel", stamp="2026-06-03 08:00:00",
        )
        cleared = _days("Carl Mulvaney", [created, edited, cancelled])
        self.assertEqual(cleared["scheduled"], 0)
        self.assertEqual(cleared["remaining"], 20)

        preview = vb.form_preview(
            "Carl Mulvaney",
            vb.default_allowances(),
            [created, edited],
            date(2027, 1, 4),
            date(2027, 1, 8),
            ignore_entry_id="V1",
        )
        text = "\n".join(preview["lines"])
        self.assertIn("Not counting this entry", text)
        self.assertIn("0 scheduled on other requests", text)
        self.assertIn("This date range uses 5 vacation days.", text)
        self.assertIn("After saving: 15 of 20 remaining.", text)
        self.assertEqual(preview["warning"], "")
        self.assertFalse(preview["blocks_save"])

        # Editing a 2026 entry to another 2026 week still uses no 2027 days.
        old_year = vb.form_preview(
            "Carl Mulvaney",
            vb.default_allowances(),
            [_row("V8", "Carl Mulvaney", "Vacation", date(2026, 1, 5), date(2026, 1, 9))],
            date(2026, 1, 12),
            date(2026, 1, 16),
            ignore_entry_id="V8",
        )
        self.assertEqual(old_year["lines"], [vb.CALCULATION_START_NOTE])
        self.assertEqual(old_year["warning"], "")

        counted_twice = vb.form_preview(
            "Carl Mulvaney",
            vb.default_allowances(),
            [created, edited],
            date(2027, 1, 4),
            date(2027, 1, 8),
        )
        self.assertIn("After saving: 10 of 20 remaining.", "\n".join(counted_twice["lines"]))

    def test_over_balance_warns_and_does_not_block_save(self):
        # Jan 4–12 2027 is 7 weekdays. Gary's allowance is 5. A 2026 range is not.
        preview = vb.form_preview(
            "Gary Grant",
            vb.default_allowances(),
            [],
            date(2027, 1, 4),
            date(2027, 1, 12),
        )
        self.assertIn("This date range uses 7 vacation days.", "\n".join(preview["lines"]))
        self.assertIn("After saving: -2 of 5 remaining.", preview["lines"])
        self.assertIn("Gary Grant", preview["warning"])
        self.assertIn("more vacation days", preview["warning"])
        self.assertIn("You can still save this request.", preview["warning"])
        self.assertFalse(preview["blocks_save"])

        earlier = vb.form_preview(
            "Gary Grant",
            vb.default_allowances(),
            [],
            date(2026, 1, 5),
            date(2026, 1, 13),
        )
        self.assertEqual(earlier["warning"], "")
        self.assertFalse(earlier["blocks_save"])

        banner = vb.timesheet_banner(
            "Gary Grant",
            vb.default_allowances(),
            [_row("V1", "Gary Grant", "Vacation", date(2026, 1, 5), date(2026, 1, 13))],
            date(2026, 12, 18),
        )
        self.assertFalse(banner["over"])
        self.assertIn("resets to full year: 5 days", banner["text"])
        self.assertNotIn("Vacation days remaining", banner["text"])
        self.assertNotIn("-2", banner["text"])

        later = vb.timesheet_banner(
            "Gary Grant",
            vb.default_allowances(),
            [_row("V1", "Gary Grant", "Vacation", date(2027, 1, 4), date(2027, 1, 12))],
            date(2027, 1, 4),
        )
        self.assertTrue(later["over"])
        self.assertIn("Vacation days remaining: -2 of 5", later["text"])
        self.assertIn("7 scheduled", later["text"])

    def test_timesheet_banner_before_and_after_january_4(self):
        allowances = vb.default_allowances()
        carl = vb.timesheet_banner("Carl Mulvaney", allowances, [], date(2026, 12, 18))
        self.assertFalse(carl["over"])
        self.assertEqual(
            carl["text"],
            "CVHAPP vacation calculation starts January 4, 2027 (resets to full year: 20 days).",
        )
        self.assertNotIn("Vacation days remaining", carl["text"])
        self.assertNotIn("will remain", carl["text"])

        scheduled_2027 = _row(
            "V9", "Skylar Fingerle", "Vacation", date(2027, 1, 4), date(2027, 1, 7),
        )
        skylar = vb.timesheet_banner(
            "Skylar Fingerle", allowances, [scheduled_2027], date(2026, 12, 18),
        )
        self.assertEqual(
            skylar["text"],
            "CVHAPP vacation calculation starts January 4, 2027 (resets to full year: 10 days). "
            "4 already scheduled for 2027, so 6 of 10 will remain.",
        )
        self.assertFalse(skylar["over"])

        one_day = {name: dict(days) for name, days in allowances.items()}
        one_day["Ron Cline"] = {"2027": 1}
        ron = vb.timesheet_banner("Ron Cline", one_day, [], date(2026, 12, 18))
        self.assertIn("resets to full year: 1 day).", ron["text"])
        self.assertNotIn("1 days", ron["text"])

        after_reset = vb.timesheet_banner(
            "Skylar Fingerle", allowances, [scheduled_2027], date(2027, 1, 4),
        )
        self.assertEqual(
            after_reset["text"],
            "Vacation days remaining: 6 of 10 (4 scheduled) for January 4, 2027 onward.",
        )
        self.assertNotIn("CVHAPP vacation calculation starts", after_reset["text"])
        self.assertFalse(after_reset["over"])

    def test_sheet_parsing_uses_edits_and_falls_back_to_defaults(self):
        self.assertEqual(vb.parse_allowances(vb.seed_rows()), vb.default_allowances())
        self.assertEqual(vb.allowances_from_sheet_values(None), vb.default_allowances())
        self.assertEqual(vb.allowances_from_sheet_values([]), vb.default_allowances())
        self.assertEqual(vb.allowances_from_sheet_values([["not a table"]]), vb.default_allowances())
        header = next(row for row in vb.seed_rows() if row and row[0] == "Employee")
        self.assertEqual(header, [vb.HEADER_EMPLOYEE, vb.HEADER_2027])
        self.assertNotIn("2026", " ".join(header))

        class Unreadable:
            def __iter__(self):
                raise RuntimeError("sheet unreadable")

        self.assertEqual(vb.allowances_from_sheet_values(Unreadable()), vb.default_allowances())
        self.assertEqual(vb.seed_rows_if_needed([]), vb.seed_rows())
        self.assertEqual(vb.seed_rows_if_needed(None), vb.seed_rows())
        self.assertEqual(vb.seed_rows_if_needed(vb.seed_rows()), [])

        # An older tab with a 2026 column still parses. The header is not replaced.
        custom = [
            ["Vacation Balances"],
            ["Leave this note here."],
            ["Employee", "Days for 2026", "Days for 2027"],
            ["carl mulvaney", "12", ""],
            ["Gary Grant", "0", "20 days"],
            ["New Hire", "4", "nope"],
        ]
        parsed = vb.parse_allowances(custom)
        self.assertEqual(parsed["Carl Mulvaney"]["2027"], 20)
        self.assertEqual(parsed["Carl Mulvaney"]["2026"], 12)
        self.assertEqual(parsed["Gary Grant"]["2027"], 20)
        self.assertEqual(parsed["Gary Grant"]["2026"], 0)
        self.assertEqual(parsed["New Hire"]["2027"], 0)
        self.assertEqual(parsed["New Hire"]["2026"], 4)
        self.assertEqual(parsed["Skylar Fingerle"]["2027"], 10)
        self.assertEqual(parsed["Barry Markham"]["2027"], 15)
        self.assertEqual(vb.seed_rows_if_needed(custom), [])
        # The stored 2026 number does not change the 2027 balance.
        untouched = vb.balance_summary(
            "Carl Mulvaney",
            parsed,
            [_row("V1", "Carl Mulvaney", "Vacation", date(2026, 6, 1), date(2026, 6, 5))],
        )
        self.assertEqual(untouched["2027"]["scheduled"], 0)
        self.assertEqual(untouched["2027"]["remaining"], 20)

        fraction = [
            ["Employee", "2026 allowance", "2027 allowance"],
            ["Carl Mulvaney", "20.5", "20.0"],
        ]
        parsed_fraction = vb.parse_allowances(fraction)
        self.assertEqual(parsed_fraction["Carl Mulvaney"]["2027"], 20)
        self.assertNotIn("2026", parsed_fraction["Carl Mulvaney"])

        only_2027 = [
            ["Employee", "2027 allowance (from Jan 4, 2027)"],
            ["Carl Mulvaney", "18"],
        ]
        parsed_only = vb.parse_allowances(only_2027)
        self.assertEqual(parsed_only["Carl Mulvaney"], {"2027": 18})
        self.assertEqual(parsed_only["Skylar Fingerle"]["2027"], 10)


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
            self.assertNotIn("Vacation Balances", book.sheets)

            next(s for s in at.selectbox if s.label == "Employee").select("Gary Grant").run()
            next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
            next(d for d in at.date_input if d.label == "Start Date").set_value(date_cls(2026, 1, 5))
            next(d for d in at.date_input if d.label == "End Date").set_value(date_cls(2026, 1, 13))
            at.run()
            self.assertFalse(list(at.exception))
            info = " ".join(i.value or "" for i in at.info)
            self.assertIn("CVHAPP vacation calculation starts January 4, 2027.", info)
            self.assertFalse(any("You can still save this request." in (w.value or "") for w in at.warning))
            self.assertFalse(any("more vacation days" in (w.value or "") for w in at.warning))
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
            self.assertEqual(header_row, ["Employee", "2027 allowance (from Jan 4, 2027)"])
            self.assertNotIn("2026", " ".join(str(cell) for cell in header_row))
            self.assertEqual(gary[1], 5)
            self.assertEqual(skylar[1], 10)

            next(s for s in at.selectbox if s.label == "Employee").select("Gary Grant").run()
            next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
            next(d for d in at.date_input if d.label == "Start Date").set_value(date_cls(2027, 1, 4))
            next(d for d in at.date_input if d.label == "End Date").set_value(date_cls(2027, 1, 12))
            at.run()
            self.assertTrue(any("You can still save this request." in (w.value or "") for w in at.warning))
            self.assertTrue(any("uses 7 vacation days" in (i.value or "") for i in at.info))
            next(b for b in at.button if b.label == "Save request").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved the listed time-off request." in (s.value or "") for s in at.success))

            next(s for s in at.selectbox if s.label == "Employee").select("Carl Mulvaney").run()
            next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
            next(d for d in at.date_input if d.label == "Start Date").set_value(date_cls(2027, 1, 4))
            next(d for d in at.date_input if d.label == "End Date").set_value(date_cls(2027, 1, 7))
            next(b for b in at.button if b.label == "Save request").click().run()
            self.assertFalse(list(at.exception))

            at.button(key="employees_calendar_back").click().run()
            at.button(key="employee_btn_Carl_Mulvaney").click().run()
            self.assertFalse(list(at.exception))
            banner = " ".join(i.value or "" for i in at.info)
            self.assertIn(
                "CVHAPP vacation calculation starts January 4, 2027 (resets to full year: 20 days).",
                banner,
            )
            self.assertIn("4 already scheduled for 2027, so 16 of 20 will remain.", banner)
            self.assertNotIn("Vacation days remaining", banner)
        finally:
            secrets_singleton._programmatic_secrets = previous
