"""FPO Job Completed rows deduct each email's acres_applied. No live Sheets."""
import unittest
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import fpo_completions as fpo
import inventory as inv


class WorksheetNotFound(Exception):
    pass


class Sheet:
    def __init__(self, title):
        self.title = title
        self.rows = []

    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))

    def row_values(self, number):
        if not self.rows or number < 1 or number > len(self.rows):
            return []
        return list(self.rows[number - 1])

    def get_all_values(self):
        return [list(row) for row in self.rows]

    def update_cell(self, row, col, value):
        while len(self.rows) < row:
            self.rows.append([])
        current = self.rows[row - 1]
        while len(current) < col:
            current.append("")
        current[col - 1] = value


class Book:
    def __init__(self):
        self.tabs = {}

    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]

    def add_worksheet(self, title, rows=0, cols=0):
        sheet = Sheet(title)
        self.tabs[title] = sheet
        return sheet


def _job():
    return {
        "job_number": "3416714",
        "grower": "Tyler Deaton",
        "acres": "55",
        "batch_number": "85",
        "products_text": "Preference (2.813 flozs); InterLock (2.813 flozs); Patriot (0.1 ounces); Stinger (10.549 flozs)",
        "status": "Active",
    }


def _append(book, record):
    inv.ensure_inventory_worksheet(book, fpo.SHEET_TITLE, fpo.COLUMNS)
    inv._commit_records(book, fpo.SHEET_TITLE, fpo.COLUMNS, [record])


class FormatTests(unittest.TestCase):
    def test_header_order_and_pacific_received_at(self):
        self.assertEqual(fpo.COLUMNS, (
            "received_at",
            "email_message_id",
            "job_number",
            "application_date",
            "products",
            "acres_applied",
            "county",
            "state",
            "township",
            "legal_description",
            "status",
            "note",
        ))
        when = datetime(2026, 12, 15, 1, 30, tzinfo=ZoneInfo("UTC"))
        row = fpo.completion_row(
            "msg-1", "3416714", "December 14, 2026",
            products="Preference, InterLock, Patriot, Stinger",
            acres_applied="55", county="Kittitas", state="WA",
            township="18N", legal_description="S2 T18N R18E",
            received_at=when,
        )
        self.assertEqual(row["status"], "new")
        self.assertTrue(row["received_at"].startswith("2026-12-14T17:30:00"))
        values = fpo.row_values(row)
        self.assertEqual(values[0], row["received_at"])
        self.assertEqual(values[2], "3416714")
        self.assertEqual(len(values), len(fpo.COLUMNS))
        self.assertEqual(fpo.parse_application_date("December 14, 2026").isoformat(), "2026-12-14")


class ProcessTests(unittest.TestCase):
    def test_match_marks_sprayed_once_and_a_second_pass_does_nothing(self):
        book = Book()
        job = _job()
        _append(book, fpo.completion_row(
            "msg-55", "3416714", "December 14, 2026",
            products="Preference, InterLock, Patriot, Stinger",
            acres_applied="55", county="Kittitas", state="WA",
        ))
        first = inv.process_fpo_completions(book, [job])
        self.assertEqual(first["unmatched"], [])
        self.assertEqual(first["mismatch"], [])
        usage = inv.load_usage(book)
        self.assertEqual(len(usage), 4)
        self.assertTrue(all(row["Source"] == "FPO email" for row in usage))
        self.assertTrue(all(row["Date"] == "2026-12-14" for row in usage))
        self.assertEqual(usage[0]["Acres sprayed"], "55")
        self.assertEqual(usage[0]["Driver"], "FPO email")
        rows = book.tabs[fpo.SHEET_TITLE].rows
        header = rows[0]
        self.assertEqual(rows[1][header.index("status")], "processed")
        again = inv.process_fpo_completions(book, [job])
        self.assertEqual(again["acted"], [])
        self.assertEqual(len(inv.load_usage(book)), 4)
        mark = inv.fpo_completion_mark(inv.load_usage(book), "3416714")
        self.assertEqual(mark["date"], "2026-12-14")
        self.assertTrue(mark["via_email"])

    def test_acre_mismatch_still_completes_and_unmatched_stays_listed(self):
        book = Book()
        job = _job()
        _append(book, fpo.completion_row("msg-off", "3416714", "2026-12-14", acres_applied="58"))
        _append(book, fpo.completion_row("msg-missing", "999999", "2026-12-14", acres_applied="10"))
        _append(book, fpo.completion_row("msg-off", "3416714", "2026-12-14", acres_applied="58"))
        result = inv.process_fpo_completions(book, [job])
        self.assertEqual(len(result["mismatch"]), 1)
        self.assertEqual(result["mismatch"][0]["job_number"], "3416714")
        self.assertEqual(len(result["unmatched"]), 1)
        self.assertEqual(result["unmatched"][0]["job_number"], "999999")
        usage = inv.load_usage(book)
        self.assertEqual(len(usage), 4)
        self.assertTrue(all(row["Acres sprayed"] == "58" for row in usage))
        self.assertGreater(abs(Decimal("58") - Decimal("55")), 1)
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["complete"])
        self.assertTrue(progress["overage"])
        self.assertIn("3 ac over", progress["label"])
        rows = book.tabs[fpo.SHEET_TITLE].rows
        header = rows[0]
        statuses = [row[header.index("status")] for row in rows[1:]]
        self.assertEqual(statuses, ["mismatch", "unmatched", "processed"])
        self.assertIn("Not processed again", rows[3][header.index("note")])
        self.assertIn("Overage", rows[1][header.index("note")])

    def test_missing_sheet_is_not_created_until_sync_asks(self):
        book = Book()
        quiet = inv.process_fpo_completions(book, [_job()], create=False)
        self.assertTrue(quiet["missing"])
        self.assertNotIn(fpo.SHEET_TITLE, book.tabs)
        created = inv.process_fpo_completions(book, [_job()], create=True)
        self.assertFalse(created["missing"])
        self.assertEqual(book.tabs[fpo.SHEET_TITLE].rows[0], list(fpo.COLUMNS))

    def test_two_and_three_pass_partial_completions_sum_to_planned_acres(self):
        book = Book()
        job = _job()
        job["acres"] = "100"
        _append(book, fpo.completion_row("msg-a", "3416714", "2026-12-14", acres_applied="60"))
        first = inv.process_fpo_completions(book, [job])
        self.assertEqual(first["mismatch"], [])
        usage = inv.load_usage(book)
        self.assertEqual(len(usage), 4)
        self.assertTrue(all(row["Acres sprayed"] == "60" for row in usage))
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["partial"])
        self.assertEqual(progress["label"], "60 / 100 ac sprayed · 40 ac left")
        self.assertEqual(inv.pending_jobs([job], usage)[0]["job_number"], "3416714")
        preference = next(row for row in usage if row["Product"] == "Preference")
        self.assertEqual(Decimal(preference["Quantity"]), Decimal("2.813") * Decimal(60))

        _append(book, fpo.completion_row("msg-b", "3416714", "2026-12-15", acres_applied="25"))
        second = inv.process_fpo_completions(book, [job])
        self.assertEqual(second["mismatch"], [])
        usage = inv.load_usage(book)
        self.assertEqual(len(usage), 8)
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["partial"])
        self.assertEqual(progress["sprayed"], Decimal(85))
        self.assertEqual(progress["remaining"], Decimal(15))

        _append(book, fpo.completion_row("msg-c", "3416714", "2026-12-16", acres_applied="15"))
        third = inv.process_fpo_completions(book, [job])
        self.assertEqual(third["mismatch"], [])
        usage = inv.load_usage(book)
        self.assertEqual(len(usage), 12)
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["complete"])
        self.assertFalse(progress["partial"])
        self.assertEqual(progress["sprayed"], Decimal(100))
        self.assertEqual(inv.pending_jobs([job], usage), [])
        mark = inv.fpo_completion_mark(usage, "3416714", job)
        self.assertTrue(mark["complete"])
        self.assertTrue(mark["via_email"])
        stamps = {row["Timestamp"] for row in usage}
        self.assertEqual(len(stamps), 3)
        acres_by_stamp = {}
        for row in usage:
            acres_by_stamp.setdefault(row["Timestamp"], row["Acres sprayed"])
        self.assertEqual(sorted(acres_by_stamp.values()), ["15", "25", "60"])

    def test_partial_fpo_then_manual_spray_finishes_remaining_acres(self):
        book = Book()
        job = _job()
        job["acres"] = "100"
        _append(book, fpo.completion_row("msg-partial", "3416714", "2026-12-14", acres_applied="60"))
        inv.process_fpo_completions(book, [job])
        usage = inv.load_usage(book)
        self.assertTrue(inv.job_spray_progress(job, usage)["partial"])
        rows, warnings = inv.mark_job_sprayed(job, "40", "Heli4", "Ron Cline", book)
        self.assertEqual(warnings, [])
        self.assertTrue(all(row["Acres sprayed"] == "40" for row in rows))
        usage = inv.load_usage(book)
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["complete"])
        self.assertEqual(progress["sprayed"], Decimal(100))
        self.assertEqual(inv.pending_jobs([job], usage), [])
        undone = inv.undo_last_spray(book)
        self.assertTrue(all(row["Acres sprayed"] == "40" for row in undone))
        usage = inv.load_usage(book)
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["partial"])
        self.assertEqual(progress["sprayed"], Decimal(60))
        self.assertEqual(inv.pending_jobs([job], usage)[0]["job_number"], "3416714")

    def test_duplicate_message_id_is_not_processed_twice(self):
        book = Book()
        job = _job()
        job["acres"] = "100"
        _append(book, fpo.completion_row("msg-same", "3416714", "2026-12-14", acres_applied="60"))
        inv.process_fpo_completions(book, [job])
        _append(book, fpo.completion_row("msg-same", "3416714", "2026-12-14", acres_applied="60"))
        again = inv.process_fpo_completions(book, [job])
        self.assertEqual(len(inv.load_usage(book)), 4)
        rows = book.tabs[fpo.SHEET_TITLE].rows
        header = rows[0]
        self.assertEqual(rows[2][header.index("status")], "processed")
        self.assertIn("Not processed again", rows[2][header.index("note")])
        self.assertEqual(again["acted"][0]["spray"], False)

    def test_blank_acres_use_remaining_planned_and_flag_mismatch(self):
        book = Book()
        job = _job()
        job["acres"] = "100"
        _append(book, fpo.completion_row("msg-first", "3416714", "2026-12-14", acres_applied="60"))
        inv.process_fpo_completions(book, [job])
        _append(book, fpo.completion_row("msg-blank", "3416714", "2026-12-15", acres_applied=""))
        result = inv.process_fpo_completions(book, [job])
        self.assertEqual(len(result["mismatch"]), 1)
        usage = inv.load_usage(book)
        progress = inv.job_spray_progress(job, usage)
        self.assertTrue(progress["complete"])
        self.assertEqual(progress["sprayed"], Decimal(100))
        blank_rows = [row for row in usage if row["Acres sprayed"] == "40"]
        self.assertEqual(len(blank_rows), 4)
        again = inv.process_fpo_completions(book, [job])
        self.assertEqual(again["acted"], [])
        self.assertEqual(len(inv.load_usage(book)), 8)

    def test_extra_email_after_complete_applies_positive_acres(self):
        book = Book()
        job = _job()
        _append(book, fpo.completion_row("msg-full", "3416714", "2026-12-14", acres_applied="55"))
        inv.process_fpo_completions(book, [job])
        _append(book, fpo.completion_row("msg-extra", "3416714", "2026-12-15", acres_applied="6"))
        result = inv.process_fpo_completions(book, [job])
        self.assertEqual(len(result["mismatch"]), 1)
        self.assertIn("additional pass", result["mismatch"][0]["note"])
        usage = inv.load_usage(book)
        progress = inv.job_spray_progress(job, usage)
        self.assertEqual(progress["sprayed"], Decimal(61))
        self.assertTrue(progress["overage"])
        self.assertEqual(len(usage), 8)

    def test_product_without_rate_uses_planned_amount_in_proportion(self):
        job = {
            "job_number": "3416714",
            "grower": "Tyler Deaton",
            "acres": "100",
            "batch_number": "85",
            "products_text": "TankMix",
            "products": [{
                "name": "TankMix", "rate": "", "unit": "",
                "total_volume": "50", "total_unit": "gallons", "gallons": "50",
            }],
        }
        amounts = inv.spray_amounts_for_job(job, "60")
        self.assertEqual(len(amounts), 1)
        self.assertEqual(amounts[0]["product"], "TankMix")
        self.assertEqual(amounts[0]["quantity"], Decimal(30))
        self.assertEqual(amounts[0]["unit"], "gal")
