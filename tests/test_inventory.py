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
             "Ownership": "Customer-provided", "Customer": "Valley Ag", "Supplier": "Valley Ag"},
            {"Product": "Stinger", "Delivered to": "Shop (891 Prater)", "Quantity": "1", "Unit": "gal", "Supplier": "Helena"},
        ]
        usages = [
            {"Product": "InterLock", "Vendor": "Valley Ag", "Truck": "Heli4", "Quantity": "128", "Unit": "fl oz", "Status": "Active", "Job #": "1001"},
            {"Product": "Patriot", "Vendor": "Valley Ag", "Truck": "Heli4", "Quantity": "8", "Unit": "oz (dry)", "Status": "Active", "Job #": "1001"},
        ]
        rows = {(row["vendor"], row["product"]): row for row in inv.on_hand(deliveries, usages)}
        interlock = rows[("Valley Ag", "InterLock")]
        self.assertEqual(interlock["gallons"], Decimal(1))
        self.assertIn("1 gal", interlock["summary"])
        self.assertIn("Heli4", interlock["location"])
        patriot = rows[("Valley Ag", "Patriot")]
        self.assertEqual(patriot["pounds"], Decimal("0.5"))
        self.assertIn("0.5 lb", patriot["summary"])
        self.assertEqual(rows[("Helena", "Stinger")]["gallons"], Decimal(1))
        self.assertIn("Shop (891 Prater)", rows[("Helena", "Stinger")]["location"])
        self.assertNotIn(("Valley Ag", "Stinger"), rows)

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

    def test_valley_ag_service_maps_to_valley_ag_and_fifo_is_oldest(self):
        self.assertEqual(inv.match_supplier("Valley Ag Service"), "Valley Ag")
        self.assertEqual(inv.match_supplier("helena"), "Helena")
        self.assertEqual(inv.match_supplier("Wilbur Ellis"), "")
        deliveries = [
            {"Timestamp": "2026-12-01 08:00:00", "Entry ID": "A", "Supplier": "Helena", "Product": "Stinger", "Quantity": "1", "Unit": "gal", "Delivered to": "Heli2"},
            {"Timestamp": "2026-12-02 08:00:00", "Entry ID": "B", "Supplier": "Valley Ag", "Product": "Stinger", "Quantity": "4", "Unit": "gal", "Delivered to": "Heli3"},
        ]
        self.assertEqual(inv.fifo_vendor("Stinger", deliveries, [], []), "Helena")
        self.assertEqual(
            inv.choose_vendor("Stinger", {"customer": "Valley Ag Service"}, deliveries, [], []),
            "Valley Ag",
        )

    def test_pickup_subtracts_and_keeps_initials(self):
        book = Book()
        inv.save_delivery(inv.build_delivery_record(
            "McGregor", "Preference", 8, "qt", "Heli2", "Customer-provided", received_by="Ron Cline",
        ), book)
        record = inv.build_pickup_record(
            "McGregor", "Preference", 2, "qt", "Pat Vendor", "pv", released_by="Ron Cline", notes="left on the dock",
        )
        self.assertEqual(record["initials"], "PV")
        self.assertEqual(record["picked_up_by_name"], "Pat Vendor")
        self.assertEqual(record["released_by"], "Ron Cline")
        self.assertEqual(inv.normalize_initials("ab"), "AB")
        self.assertEqual(inv.normalize_initials("A"), "")
        self.assertEqual(inv.normalize_initials("ABCDE"), "")
        self.assertTrue(inv.pickup_exceeds_left("9", "8"))
        inv.save_pickup(record, book)
        self.assertIn(inv.PICKUPS_SHEET, book.added)
        left = inv.on_hand(inv.load_deliveries(book), [], inv.load_pickups(book))[0]
        self.assertEqual(left["vendor"], "McGregor")
        self.assertEqual(left["left_quantity"], Decimal(6))
        self.assertEqual(left["unit"], "qt")
        groups = inv.residual_groups(inv.load_deliveries(book), [], inv.load_pickups(book))
        self.assertEqual(groups[0]["products"][0]["product"], "Preference")
        inv.save_pickup(inv.build_pickup_record(
            "McGregor", "Preference", 6, "qt", "Pat Vendor", "PV",
        ), book)
        empty = inv.residual_groups(inv.load_deliveries(book), [], inv.load_pickups(book))
        self.assertTrue(empty[0]["empty"])
        self.assertEqual(empty[0]["products"], [])

    def test_fpo_jobs_combine_products_and_skip_zero_amounts(self):
        jobs = [
            {
                "job_number": "1001",
                "grower": "Casey Nguyen",
                "customer": "Valley Ag Service",
                "batch_number": "85",
                "acres": "10",
                "products_text": "Stinger (1 gallons); Patriot (0.1 ounces)",
            },
            {
                "job_number": "1002",
                "grower": "Morgan Ellis",
                "customer": "Valley Ag Service",
                "batch_number": "85",
                "acres": "5",
                "products_text": "Stinger (1 gallons)",
            },
        ]
        self.assertEqual(inv.supplier_for_jobs(jobs), "Valley Ag")
        lines = inv.delivery_lines_for_jobs(jobs)
        by_name = {line["product"]: line for line in lines}
        self.assertEqual(by_name["Stinger"]["needed"], Decimal(15))
        self.assertEqual(by_name["Stinger"]["unit"], "gal")
        self.assertEqual(by_name["Stinger"]["jobs"], "1001, 1002")
        self.assertEqual(by_name["Patriot"]["needed"], Decimal("1.0"))
        self.assertEqual(by_name["Patriot"]["jobs"], "1001")
        spray = {item["product"]: item["unit"] for item in inv.spray_amounts(jobs[0]["products_text"], "10")}
        self.assertEqual(spray["Stinger"], by_name["Stinger"]["unit"])
        self.assertEqual(spray["Patriot"], by_name["Patriot"]["unit"])
        records = inv.delivery_records_for_lines(
            lines,
            {
                (inv.canon_name("Stinger"), "gal"): "4",
                (inv.canon_name("Patriot"), "oz (dry)"): "0",
            },
            {},
            {},
            {},
            {
                "supplier": "Valley Ag",
                "delivered_to": "Heli4",
                "ownership": "Customer-provided",
                "received_by": "Ron Cline",
            },
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["Product"], "Stinger")
        self.assertEqual(records[0]["Quantity"], "4")
        self.assertEqual(records[0]["Job #"], "1001, 1002")
        self.assertEqual(records[0]["Batch #"], "85")
        self.assertEqual(records[0]["Customer"], "Valley Ag")


if __name__ == "__main__":
    unittest.main()
