"""FPO Job Completed rows mark the matching job sprayed once. No live Sheets."""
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
        self.assertTrue(all(row["Acres sprayed"] == "55" for row in usage))
        self.assertGreater(abs(Decimal("58") - Decimal("55")), 1)
        rows = book.tabs[fpo.SHEET_TITLE].rows
        header = rows[0]
        statuses = [row[header.index("status")] for row in rows[1:]]
        self.assertEqual(statuses, ["mismatch", "unmatched", "processed"])
        self.assertIn("Not processed again", rows[3][header.index("note")])

    def test_missing_sheet_is_not_created_until_sync_asks(self):
        book = Book()
        quiet = inv.process_fpo_completions(book, [_job()], create=False)
        self.assertTrue(quiet["missing"])
        self.assertNotIn(fpo.SHEET_TITLE, book.tabs)
        created = inv.process_fpo_completions(book, [_job()], create=True)
        self.assertFalse(created["missing"])
        self.assertEqual(book.tabs[fpo.SHEET_TITLE].rows[0], list(fpo.COLUMNS))
