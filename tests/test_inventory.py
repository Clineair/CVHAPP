"""Inventory conversion, on-hand math, and a sprayed job. No live Sheets."""
import unittest
from decimal import Decimal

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
    def __init__(self, tabs=None):
        self.tabs = {}
        for title, rows in (tabs or {}).items():
            sheet = Sheet(title)
            sheet.rows = [list(row) for row in rows]
            self.tabs[title] = sheet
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


class ConversionTests(unittest.TestCase):
    def test_liquids_become_gallons_and_dry_becomes_pounds(self):
        self.assertEqual(inv.to_gallons(4, "qt"), Decimal(1))
        self.assertEqual(inv.to_gallons(8, "pt"), Decimal(1))
        self.assertEqual(inv.to_gallons(128, "fl oz"), Decimal(1))
        self.assertEqual(inv.to_gallons(2, "gal"), Decimal(2))
        self.assertEqual(inv.to_pounds(16, "oz (dry)"), Decimal(1))
        self.assertEqual(inv.to_pounds("2.5", "lb"), Decimal("2.5"))
        self.assertIsNone(inv.to_gallons(3, "jug/case"))
        self.assertIsNone(inv.to_pounds(3, "jug/case"))
        self.assertIsNone(inv.to_gallons(4, "lb"))
        self.assertIsNone(inv.to_pounds(4, "gal"))

    def test_customer_defaults_to_the_supplier(self):
        self.assertEqual(inv.default_customer("Customer-provided", "Valley Ag", ""), "Valley Ag")
        self.assertEqual(inv.default_customer("Customer-provided", "Valley Ag", "Other grower"), "Other grower")
        self.assertEqual(inv.default_customer("CVH-owned", "Helena", ""), "")


class OnHandTests(unittest.TestCase):
    def test_sprayed_job_subtracts_rate_times_acres(self):
        job = {
            "job_number": "1001",
            "grower": "Casey Nguyen",
            "batch_number": "85",
            "acres": "10",
            "products_text": "InterLock (2.813 flozs); Patriot (0.1 ounces)",
        }
        amounts = inv.spray_amounts(job["products_text"], "10")
        by_name = {item["product"]: item for item in amounts}
        self.assertEqual(by_name["InterLock"]["quantity"], Decimal("28.13"))
        self.assertEqual(by_name["InterLock"]["unit"], "fl oz")
        self.assertEqual(by_name["Patriot"]["quantity"], Decimal("1.0"))
        self.assertEqual(by_name["Patriot"]["unit"], "oz (dry)")
        rows = inv.spray_usage_rows(job, "10", "Heli4", "Ron Cline")
        self.assertEqual(rows[0]["Acres sprayed"], "10")
        self.assertEqual(rows[0]["Driver"], "Ron Cline")
        self.assertEqual(rows[0]["Truck"], "Heli4")
        self.assertEqual(rows[0]["Batch #"], "85")

    def test_on_hand_is_delivered_minus_sprayed_by_product_name(self):
        deliveries = [
            {"Product": "InterLock", "Delivered to": "Heli4", "Quantity": "2", "Unit": "gal",
             "Ownership": "Customer-provided", "Customer": "Valley Ag", "Supplier": "Valley Ag"},
            {"Product": "Patriot", "Delivered to": "Heli4", "Quantity": "16", "Unit": "oz (dry)",
             "Ownership": "Customer-provided", "Customer": "Valley Ag"},
            {"Product": "Stinger", "Delivered to": "Shop (891 Prater)", "Quantity": "1", "Unit": "gal"},
        ]
        usages = [
            {"Product": "InterLock", "Truck": "Heli4", "Quantity": "128", "Unit": "fl oz", "Status": "Active", "Job #": "1001"},
            {"Product": "Patriot", "Truck": "Heli4", "Quantity": "8", "Unit": "oz (dry)", "Status": "Active", "Job #": "1001"},
        ]
        rows = {(row["product"], row["location"]): row for row in inv.on_hand(deliveries, usages)}
        interlock = rows[("InterLock", "Heli4")]
        self.assertEqual(interlock["gallons"], Decimal(1))
        self.assertIn("1 gal", interlock["summary"])
        patriot = rows[("Patriot", "Heli4")]
        self.assertEqual(patriot["pounds"], Decimal("0.5"))
        self.assertIn("0.5 lb", patriot["summary"])
        self.assertEqual(rows[("Stinger", "Shop (891 Prater)")]["gallons"], Decimal(1))

    def test_negative_on_hand_is_reported_and_undo_restores_it(self):
        book = Book({"FRAT Log": [["timestamp"]]})
        delivery = inv.build_delivery_record(
            "Valley Ag", "Stinger", 1, "gal", "Heli3", "Customer-provided", received_by="Ron Cline",
        )
        inv.save_delivery(delivery, book)
        self.assertEqual(book.added, [inv.DELIVERIES_SHEET])
        self.assertEqual(book.tabs["FRAT Log"].rows, [["timestamp"]])
        job = {
            "job_number": "2002",
            "grower": "Morgan Ellis",
            "batch_number": "12",
            "products_text": "Stinger (1 gallons)",
        }
        rows, warnings = inv.mark_job_sprayed(job, "2", "Heli3", "Ron Cline", book)
        self.assertTrue(warnings)
        self.assertIn("Stinger", warnings[0])
        self.assertEqual(inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]["gallons"], Decimal(-1))
        with self.assertRaises(ValueError):
            inv.mark_job_sprayed(job, "1", "Heli3", "Ron Cline", book)
        undone = inv.undo_last_spray(book)
        self.assertEqual(undone[0]["Job #"], "2002")
        self.assertEqual(inv.on_hand(inv.load_deliveries(book), inv.load_usage(book))[0]["gallons"], Decimal(1))
        self.assertEqual(inv.sprayed_job_numbers(inv.load_usage(book)), set())
        self.assertEqual(len(rows), 1)

    def test_pending_jobs_hide_one_that_was_sprayed(self):
        jobs = [
            {"job_number": "1", "grower": "Casey Nguyen"},
            {"job_number": "2", "grower": "Morgan Ellis"},
        ]
        usages = [{"Job #": "1", "Status": "Active", "Timestamp": "2026-12-05 10:00:00"}]
        waiting = inv.pending_jobs(jobs, usages)
        self.assertEqual([job["job_number"] for job in waiting], ["2"])
        self.assertEqual(inv.last_spray_group(usages)[0]["Job #"], "1")


if __name__ == "__main__":
    unittest.main()
