"""Cancel and edit one job on a loaded batch. No live Sheets."""
import unittest
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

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
        self.rows[row - 1][col - 1] = value


class Book:
    def __init__(self):
        self.tabs = {}
        self.added = []

    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]

    def add_worksheet(self, title, rows, cols):
        self.added.append(title)
        sheet = Sheet(title)
        self.tabs[title] = sheet
        return sheet


WHEN = datetime(2026, 12, 15, 18, 5, tzinfo=ZoneInfo("UTC"))


def _jobs():
    return [
        {
            "job_number": "1003",
            "grower": "Casey Nguyen",
            "customer": "Casey Nguyen",
            "acres": "10",
            "gpa": "3",
            "fields_text": "North 40",
            "batch_number": "85",
            "products_text": "Stinger (1 gallons)",
            "products": [{
                "name": "Stinger", "rate": "1", "unit": "gallons",
                "total_volume": "", "total_unit": "", "gallons": "",
            }],
            "status": "Active",
        },
        {
            "job_number": "1004",
            "grower": "Morgan Ellis",
            "customer": "Morgan Ellis",
            "acres": "8",
            "gpa": "3",
            "fields_text": "South",
            "batch_number": "85",
            "products_text": "InterLock (4 floz)",
            "products": [{
                "name": "InterLock", "rate": "4", "unit": "floz",
                "total_volume": "", "total_unit": "", "gallons": "",
            }],
            "status": "Active",
        },
    ]


class CancelAndEditTests(unittest.TestCase):
    def _book_with_spray(self):
        book = Book()
        jobs = _jobs()
        inv.save_loaded_jobs(jobs, book, loaded_at="2026-12-15 09:00:00")
        inv.build_delivery_record(
            "Valley Ag", "Stinger", 20, "gal", "Heli4", "CVH-owned", received_by="Ron Cline",
        )
        delivery = inv.build_delivery_record(
            "Valley Ag", "Stinger", 20, "gal", "Heli4", "CVH-owned", received_by="Ron Cline",
        )
        inv.save_delivery(delivery, book)
        inv.mark_job_sprayed(jobs[0], "10", "Heli4", "Ron Cline", book, vendors={"Stinger": "Valley Ag"})
        return book, jobs

    def test_cancel_keeps_the_row_and_returns_the_spray(self):
        book, jobs = self._book_with_spray()
        before_rows = len(book.tabs[inv.LOADED_SHEET].rows)
        on_hand_before = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]["gallons"]
        self.assertEqual(on_hand_before, Decimal(10))
        result = inv.cancel_loaded_job(jobs, "1003", "Ron Cline", book, batch_number="85", when=WHEN)
        self.assertTrue(inv.job_is_cancelled(jobs[0]))
        self.assertEqual(len(book.tabs[inv.LOADED_SHEET].rows), before_rows)
        header = book.tabs[inv.LOADED_SHEET].rows[0]
        status_at = header.index("Job status")
        job_rows = [row for row in book.tabs[inv.LOADED_SHEET].rows[1:] if row[header.index("Record")] == "job"]
        self.assertEqual(len(job_rows), 2)
        cancelled = next(row for row in job_rows if row[header.index("Job #")] == "1003")
        self.assertEqual(cancelled[status_at], "Cancelled")
        self.assertEqual(inv.sprayed_job_numbers(inv.load_usage(book)), set())
        on_hand = {row["product"]: row for row in inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))}
        self.assertEqual(on_hand["Stinger"]["gallons"], Decimal(20))
        self.assertIn("Returned to on hand", result["delta"])
        self.assertIn("Stinger", " ".join(result["on_hand"]))
        audit = inv.load_job_audit(book)
        self.assertEqual(audit[0]["Who"], "Ron Cline")
        self.assertEqual(audit[0]["Action"], "Cancel")
        self.assertEqual(audit[0]["Job #"], "1003")
        self.assertEqual(audit[0]["Timestamp"], "2026-12-15 10:05:00")
        self.assertIn("Stinger", audit[0]["Before"])
        with self.assertRaises(ValueError):
            inv.cancel_loaded_job(jobs, "1003", "Ron Cline", book, when=WHEN)

    def test_cancel_without_a_spray_does_not_add_inventory(self):
        book = Book()
        jobs = _jobs()
        inv.save_loaded_jobs(jobs, book)
        delivery = inv.build_delivery_record(
            "Valley Ag", "InterLock", 5, "gal", "Shop (891 Prater)", "CVH-owned", received_by="Ron Cline",
        )
        inv.save_delivery(delivery, book)
        result = inv.cancel_loaded_job(jobs, "1004", "Carl Mulvaney", book, when=WHEN)
        self.assertIn("stays on hand", result["delta"])
        rows = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))
        self.assertEqual(rows[0]["gallons"], Decimal(5))
        self.assertEqual(len(inv.load_usage(book)), 0)
        self.assertTrue(inv.job_is_cancelled(jobs[1]))

    def test_undo_cancel_restores_the_spray(self):
        book, jobs = self._book_with_spray()
        inv.cancel_loaded_job(jobs, "1003", "Ron Cline", book, when=WHEN)
        result = inv.undo_cancel_loaded_job(jobs, "1003", "Ron Cline", book, when=WHEN)
        self.assertFalse(inv.job_is_cancelled(jobs[0]))
        self.assertEqual(inv.sprayed_job_numbers(inv.load_usage(book)), {"1003"})
        on_hand = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]
        self.assertEqual(on_hand["gallons"], Decimal(10))
        self.assertIn("Deducted again", result["delta"])
        actions = [row["Action"] for row in inv.load_job_audit(book)]
        self.assertEqual(actions, ["Cancel", "Undo cancel"])

    def test_edit_swaps_product_and_warns_when_short(self):
        book, jobs = self._book_with_spray()
        result = inv.edit_loaded_job(
            jobs, "1003", "Ron Cline", book, acres="10",
            products=[{"name": "InterLock", "rate": "4", "unit": "floz"}],
            when=WHEN,
        )
        self.assertIn("Stinger", result["delta"])
        self.assertIn("InterLock", result["delta"])
        self.assertTrue(result["warnings"])
        self.assertIn("InterLock", result["warnings"][0])
        on_hand = {(row["product"]): row["gallons"] for row in inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))}
        self.assertEqual(on_hand["Stinger"], Decimal(20))
        self.assertTrue(on_hand["InterLock"] < 0)
        self.assertIn("InterLock", jobs[0]["products_text"])
        self.assertNotIn("Stinger", jobs[0]["products_text"])
        audit = inv.load_job_audit(book)[-1]
        self.assertEqual(audit["Action"], "Edit")
        self.assertIn("Stinger", audit["Before"])
        self.assertIn("InterLock", audit["After"])
        self.assertEqual(len([row for row in book.tabs[inv.LOADED_SHEET].rows[1:] if row[0] == "job"]), 2)

    def test_revised_sheet_drops_cancelled_jobs_and_keeps_the_layout(self):
        jobs = _jobs()
        jobs[1]["status"] = "Cancelled"
        html, stamp = inv.revised_batch_html(jobs, "85", "Heli4", "N893PC", "Ron Cline", when=WHEN)
        self.assertIn("Revised " + stamp, html)
        self.assertIn("1003", html)
        self.assertNotIn("1004", html)
        self.assertIn("Stinger", html)
        self.assertIn("gal", html)
        self.assertIn("oz", html)
        self.assertIn("Revised 2026-12-15 10:05:00", html)
        self.assertIn('<tr class="total">', html)
        self.assertIn("<td><b>Total</b></td>", html)

    def test_pin_name_is_required(self):
        book = Book()
        jobs = _jobs()
        with self.assertRaisesRegex(ValueError, "PIN"):
            inv.cancel_loaded_job(jobs, "1004", "  ", book, when=WHEN)

    def _book_with_partial_sprays(self):
        book = Book()
        jobs = _jobs()
        inv.save_loaded_jobs(jobs, book, loaded_at="2026-12-15 09:00:00")
        delivery = inv.build_delivery_record(
            "Valley Ag", "Stinger", 20, "gal", "Heli4", "CVH-owned", received_by="Ron Cline",
        )
        inv.save_delivery(delivery, book)
        inv.mark_job_sprayed(
            jobs[0], "6", "Heli4", "Ron Cline", book, vendors={"Stinger": "Valley Ag"},
            when=WHEN,
        )
        inv.mark_job_sprayed(
            jobs[0], "4", "Heli4", "Ron Cline", book, vendors={"Stinger": "Valley Ag"},
            when=WHEN,
        )
        return book, jobs

    def test_cancel_and_undo_cancel_restore_every_spray_pass(self):
        book, jobs = self._book_with_partial_sprays()
        self.assertEqual(len(inv.load_usage(book)), 2)
        self.assertEqual(inv.job_spray_progress(jobs[0], inv.load_usage(book))["sprayed"], Decimal(10))
        on_hand_before = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]["gallons"]
        self.assertEqual(on_hand_before, Decimal(10))
        result = inv.cancel_loaded_job(jobs, "1003", "Ron Cline", book, batch_number="85", when=WHEN)
        self.assertTrue(inv.job_is_cancelled(jobs[0]))
        self.assertEqual(inv.sprayed_job_numbers(inv.load_usage(book)), set())
        self.assertEqual(len(jobs[0]["released_usage_ids"]), 2)
        on_hand = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]
        self.assertEqual(on_hand["gallons"], Decimal(20))
        self.assertIn("Returned to on hand", result["delta"])
        restored = inv.undo_cancel_loaded_job(jobs, "1003", "Ron Cline", book, when=WHEN)
        self.assertFalse(inv.job_is_cancelled(jobs[0]))
        usage = inv.load_usage(book)
        self.assertEqual(inv.sprayed_job_numbers(usage), {"1003"})
        self.assertEqual(inv.job_spray_progress(jobs[0], usage)["sprayed"], Decimal(10))
        self.assertTrue(inv.job_spray_progress(jobs[0], usage)["complete"])
        on_hand = inv.on_hand(inv.load_deliveries(book), usage)[0]
        self.assertEqual(on_hand["gallons"], Decimal(10))
        self.assertIn("Deducted again", restored["delta"])
        self.assertEqual(len([row for row in usage if inv.usage_is_active(row)]), 2)

    def test_adjust_acres_up_and_down_updates_usage_on_hand_and_audit(self):
        book, jobs = self._book_with_spray()
        on_hand = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]
        self.assertEqual(on_hand["gallons"], Decimal(10))
        added = inv.adjust_job_acres(
            jobs, "1003", "Ron Cline", book, delta="5", reason="Extra strip", when=WHEN,
        )
        self.assertEqual(added["before_acres"], Decimal(10))
        self.assertEqual(added["after_acres"], Decimal(15))
        self.assertTrue(added["progress"]["complete"])
        self.assertTrue(added["progress"]["overage"])
        usage = [row for row in inv.load_usage(book) if inv.usage_is_active(row)]
        self.assertEqual(len(usage), 1)
        self.assertEqual(usage[0]["Acres sprayed"], "15")
        self.assertEqual(Decimal(usage[0]["Quantity"]), Decimal(15))
        on_hand = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]
        self.assertEqual(on_hand["gallons"], Decimal(5))
        audit = inv.load_job_audit(book)[-1]
        self.assertEqual(audit["Action"], "Adjust acres")
        self.assertEqual(audit["Who"], "Ron Cline")
        self.assertEqual(audit["Timestamp"], "2026-12-15 10:05:00")
        self.assertIn("10 acres sprayed", audit["Before"])
        self.assertIn("15 acres sprayed", audit["After"])
        self.assertIn("Extra strip", audit["After"])
        self.assertIn("Stinger", audit["Inventory delta"])

        lowered = inv.adjust_job_acres(
            jobs, "1003", "Ron Cline", book, new_total="8", reason="GPS overlap", when=WHEN,
        )
        self.assertEqual(lowered["after_acres"], Decimal(8))
        self.assertTrue(lowered["progress"]["partial"])
        self.assertEqual(lowered["progress"]["label"], "8 / 10 ac sprayed · 2 ac left")
        usage = [row for row in inv.load_usage(book) if inv.usage_is_active(row)]
        self.assertEqual(usage[0]["Acres sprayed"], "8")
        on_hand = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]
        self.assertEqual(on_hand["gallons"], Decimal(12))
        residual = inv.residual_groups(inv.load_deliveries(book), inv.load_usage(book))
        self.assertEqual(residual[0]["products"][0]["left_quantity"], Decimal(12))
        audit = inv.load_job_audit(book)[-1]
        self.assertIn("GPS overlap", audit["After"])
        self.assertIn("8 acres sprayed", audit["After"])

    def test_adjust_acres_warns_when_short_and_refuses_unsprayed(self):
        book, jobs = self._book_with_spray()
        result = inv.adjust_job_acres(
            jobs, "1003", "Ron Cline", book, delta="20", reason="Measured again", when=WHEN,
        )
        self.assertTrue(result["warnings"])
        self.assertIn("Stinger", result["warnings"][0])
        on_hand = inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]
        self.assertTrue(on_hand["gallons"] < 0)
        with self.assertRaisesRegex(ValueError, "sprayed"):
            inv.adjust_job_acres(
                jobs, "1004", "Ron Cline", book, delta="1", reason="Too soon", when=WHEN,
            )
        with self.assertRaisesRegex(ValueError, "reason"):
            inv.adjust_job_acres(
                jobs, "1003", "Ron Cline", book, delta="-1", reason="  ", when=WHEN,
            )
