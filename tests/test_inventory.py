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


class ChoiceTests(unittest.TestCase):
    def test_clear_is_not_a_saved_choice(self):
        self.assertIsNone(inv.picked(None))
        self.assertIsNone(inv.picked(inv.CLEAR_CHOICE))
        self.assertEqual(inv.picked("Valley Ag"), "Valley Ag")
        self.assertEqual(inv.choice_options(("Heli2", "Heli3")), ["Heli2", "Heli3", "Clear"])
        missing = inv._shared_delivery_missing("Clear", None, "CVH-owned", "Ron Cline", ["Ron Cline"])
        self.assertIn("Pick who delivered it", missing)
        self.assertIn("Pick where it was delivered", missing)
        self.assertNotIn("Pick who owns it", missing)


class HelpTests(unittest.TestCase):
    def test_how_to_follows_the_inventory_order(self):
        lines = inv.inventory_how_to_lines()
        text = " ".join(lines)
        self.assertEqual(len(lines), 9)
        self.assertIn("Adjust acres", text)
        self.assertIn("acres left", text)
        self.assertLess(text.index("Save delivery once"), text.index("Adjust / correct"))
        self.assertLess(text.index("Adjust / correct"), text.index("open Job sprayed"))
        self.assertLess(text.index("Loading Sheets"), text.index("Log delivery"))
        self.assertLess(text.index("Count from photo"), text.index("Save delivery once"))
        self.assertLess(text.index("Job sprayed"), text.index("Residual product"))
        self.assertLess(text.index("Residual product"), text.index("On hand"))
        self.assertIn("mix tank", inv.INVENTORY_MODE_HELP)
        self.assertIn("picks it up", inv.INVENTORY_MODE_HELP)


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

    def test_partial_job_stays_pending_with_remaining_acres(self):
        jobs = [
            {"job_number": "1", "grower": "Casey Nguyen", "acres": "100", "products_text": "Stinger (1 gallons)"},
            {"job_number": "2", "grower": "Morgan Ellis", "acres": "8", "products_text": "Stinger (1 gallons)"},
        ]
        usages = [{
            "Job #": "1", "Status": "Active", "Timestamp": "2026-12-05 10:00:00",
            "Acres sprayed": "60", "Source": "FPO email", "Driver": "FPO email", "Truck": "",
            "Product": "Stinger", "Entry ID": "USE-1",
        }]
        waiting = inv.pending_jobs(jobs, usages)
        self.assertEqual([job["job_number"] for job in waiting], ["1", "2"])
        progress = inv.job_spray_progress(jobs[0], usages)
        self.assertTrue(progress["partial"])
        self.assertFalse(progress["complete"])
        self.assertEqual(progress["sprayed"], Decimal(60))
        self.assertEqual(progress["remaining"], Decimal(40))
        self.assertEqual(progress["label"], "60 / 100 ac sprayed · 40 ac left")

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

    def test_fpo_customer_is_the_grower_and_one_tap_writes_once(self):
        job = {"job_number": "1001", "grower": "Casey Nguyen"}
        self.assertEqual(
            inv.customer_for_job(job, "", "Customer-provided", "Valley Ag"),
            "Casey Nguyen",
        )
        self.assertEqual(
            inv.customer_for_job(job, "Other grower", "Customer-provided", "Valley Ag"),
            "Other grower",
        )
        self.assertEqual(inv.customer_for_job({}, "", "Customer-provided", "Valley Ag"), "Valley Ag")
        state = {}
        self.assertTrue(inv.claim_submission(state, "tap-1", "claim", "written"))
        self.assertFalse(inv.claim_submission(state, "tap-1", "claim", "written"))
        inv.release_submission(state, "tap-1", "claim", "written")
        self.assertTrue(inv.claim_submission(state, "tap-1", "claim", "written"))
        inv.finish_submission(state, "tap-1", "claim", "written")
        self.assertFalse(inv.claim_submission(state, "tap-1", "claim", "written"))
        self.assertTrue(inv.claim_submission(state, "tap-2", "claim", "written"))

    def test_same_photo_is_blocked_and_a_blank_gap_is_filled(self):
        payload = b"ticket-photo-bytes"
        digest = inv.photo_digest(payload)
        self.assertEqual(digest, inv.photo_digest(payload))
        self.assertEqual(len(digest), 64)
        self.assertEqual(inv.photo_digest(b""), "")
        prior = {"Date": "2026-12-06", "Job #": "1001", "Photo hash": digest, "Product": "Stinger"}
        self.assertIs(inv.duplicate_photo_row([prior], digest), prior)
        self.assertEqual(
            inv.duplicate_photo_message(prior),
            "This photo was already saved on 2026-12-06 for Job# 1001 — nothing added.",
        )
        self.assertIsNone(inv.duplicate_photo_row([prior], inv.photo_digest(b"other")))
        book = Book()
        header = ["Entry ID", "Date", "Product", "Job #", "Ticket photo"]
        sheet = Sheet(inv.DELIVERIES_SHEET)
        sheet.rows = [list(header)] + [[""] * len(header) for _ in range(8)]
        book.tabs[inv.DELIVERIES_SHEET] = sheet
        record = inv.build_delivery_record(
            "Valley Ag", "Stinger", 4, "gal", "Heli4", "Customer-provided",
            customer="Casey Nguyen", job_number="1001", received_by="Ron Cline",
            ticket_filename="ticket.jpg", photo_hash=digest,
        )
        inv.save_delivery(record, book)
        self.assertEqual(sheet.rows[0][:len(header)], header)
        self.assertEqual(sheet.rows[0][-1], "Photo hash")
        self.assertEqual(sheet.rows[1][sheet.rows[0].index("Product")], "Stinger")
        self.assertEqual(sheet.rows[1][sheet.rows[0].index("Photo hash")], digest)
        self.assertEqual(sheet.rows[1][sheet.rows[0].index("Job #")], "1001")
        self.assertFalse(any(str(cell).strip() for cell in sheet.rows[2]))
        saved = inv.load_deliveries(book)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["Photo hash"], digest)

    def test_photo_hash_fits_a_19_column_sheet(self):
        class GridError(Exception):
            pass

        class NarrowSheet:
            def __init__(self):
                self.col_count = 19
                self.row_count = 1
                self.header = list(inv.DELIVERY_COLUMNS[:-1])
                self.cells = [list(self.header)]

            def add_cols(self, count):
                self.col_count += count

            def add_rows(self, count):
                self.row_count += count

            def row_values(self, number):
                if number < 1 or number > len(self.cells):
                    return []
                return list(self.cells[number - 1])

            def get_all_values(self):
                return [list(row) for row in self.cells]

            def update_cell(self, row, col, value):
                raise AssertionError("Save delivery must not write one cell at a time")

            def _parse_a1(self, label):
                def cell(token):
                    letters = "".join(ch for ch in token if ch.isalpha())
                    digits = "".join(ch for ch in token if ch.isdigit())
                    col = 0
                    for ch in letters:
                        col = col * 26 + (ord(ch.upper()) - 64)
                    return int(digits), col
                if ":" in label:
                    start, end = label.split(":")
                    row1, col1 = cell(start)
                    row2, col2 = cell(end)
                    return row1, col1, row2, col2
                row, col = cell(label)
                return row, col, row, col

            def batch_update(self, data, raw=True, **kwargs):
                parsed = []
                for item in data:
                    row1, col1, row2, col2 = self._parse_a1(item["range"])
                    if col2 > self.col_count or row2 > self.row_count:
                        raise GridError(
                            "[400]: Range (Inventory_Deliveries!%s) exceeds grid limits. Max rows: %d, max columns: %d"
                            % (item["range"], self.row_count, self.col_count)
                        )
                    parsed.append((row1, col1, item["values"]))
                for row1, col1, matrix in parsed:
                    for offset, line in enumerate(matrix):
                        row = row1 + offset
                        while len(self.cells) < row:
                            self.cells.append([])
                        current = self.cells[row - 1]
                        end = col1 - 1 + len(line)
                        while len(current) < end:
                            current.append("")
                        for index, value in enumerate(line):
                            current[col1 - 1 + index] = value

            def append_row(self, row, value_input_option=None):
                if len(row) > self.col_count or len(self.cells) + 1 > self.row_count:
                    raise GridError("exceeds grid limits")
                self.cells.append(list(row))

        self.assertEqual(len(inv.DELIVERY_COLUMNS), 20)
        self.assertEqual(inv.DELIVERY_COLUMNS[19], "Photo hash")
        sheet = NarrowSheet()
        book = Book()
        book.tabs[inv.DELIVERIES_SHEET] = sheet
        digest = inv.photo_digest(b"same-ticket")
        inv.save_delivery(inv.build_delivery_record(
            "Valley Ag", "Stinger", 4, "gal", "Heli4", "Customer-provided",
            job_number="1001", received_by="Ron Cline",
            ticket_filename="ticket.jpg", photo_hash=digest,
        ), book)
        self.assertEqual(sheet.col_count, 20)
        self.assertGreaterEqual(sheet.row_count, 2)
        self.assertEqual(sheet.cells[0][:19], list(inv.DELIVERY_COLUMNS[:-1]))
        self.assertEqual(sheet.cells[0][19], "Photo hash")
        self.assertEqual(sheet.cells[1][19], digest)
        self.assertEqual(sheet.cells[1][sheet.cells[0].index("Product")], "Stinger")

    def test_products_needed_uses_gallons_then_total_volume(self):
        job = {
            "job_number": "1001",
            "grower": "Casey Nguyen",
            "batch_number": "85",
            "acres": "91",
            "products": [
                {"name": "InterLock", "rate": "2.813", "unit": "flozs", "total_volume": "255.98", "total_unit": "flozs", "gallons": "2"},
                {"name": "Patriot", "rate": "0.1", "unit": "ounces", "total_volume": "9.1", "total_unit": "ounces", "gallons": "0"},
                {"name": "Preference", "rate": "2.813", "unit": "flozs", "total_volume": "255.98", "total_unit": "flozs", "gallons": "2.00"},
                {"name": "Stinger", "rate": "10.549", "unit": "flozs", "total_volume": "959.96", "total_unit": "flozs", "gallons": "7.5"},
                {"name": "Whetstone", "rate": "2", "unit": "pints", "total_volume": "", "total_unit": "", "gallons": ""},
            ],
        }
        lines = {row["product"]: row for row in inv.products_needed(job)}
        self.assertEqual(inv.job_needed_heading(job), "Casey Nguyen Job# 1001")
        self.assertEqual(lines["InterLock"]["label"], "2 gallons")
        self.assertEqual(lines["InterLock"]["unit"], "gal")
        self.assertEqual(lines["Patriot"]["label"], "9.1 oz")
        self.assertEqual(lines["Patriot"]["unit"], "oz (dry)")
        self.assertEqual(lines["Preference"]["label"], "2 gallons")
        self.assertEqual(lines["Stinger"]["label"], "7.5 gallons")
        self.assertEqual(lines["Whetstone"]["needed"], Decimal(182))
        self.assertEqual(lines["Whetstone"]["unit"], "pt")
        second = {
            "job_number": "1002",
            "grower": "Morgan Ellis",
            "batch_number": "85",
            "acres": "84",
            "products": [
                {"name": "InterLock", "rate": "3", "unit": "gallons", "total_volume": "3.25", "total_unit": "gallons", "gallons": "3.25"},
                {"name": "Patriot", "rate": "0.1", "unit": "ounces", "total_volume": "13.9", "total_unit": "ounces", "gallons": "0"},
            ],
        }
        doubled = [job, job, second]
        combined = {row["product"]: row for row in inv.delivery_lines_for_jobs(doubled)}
        self.assertEqual(combined["InterLock"]["needed"], Decimal("5.25"))
        self.assertEqual(combined["InterLock"]["label"], "5.25 gallons")
        self.assertEqual(combined["Patriot"]["needed"], Decimal("23"))
        self.assertEqual(combined["Patriot"]["label"], "23 oz")
        self.assertEqual(combined["InterLock"]["jobs"], "1001, 1002")

    def test_same_batch_loads_once_and_a_new_job_is_added(self):
        first = [
            {"job_number": "1001", "grower": "Casey Nguyen", "batch_number": "85", "file_hash": "aaa"},
            {"job_number": "1002", "grower": "Morgan Ellis", "batch_number": "85", "file_hash": "aaa"},
        ]
        again = inv.merge_loaded_jobs(first, first, "bbb")
        self.assertEqual(again["added"], [])
        self.assertEqual(again["note"], "Batch 85 is already loaded — nothing added.")
        self.assertEqual([job["job_number"] for job in again["jobs"]], ["1001", "1002"])
        newer = first + [{"job_number": "1003", "grower": "Riley Chen", "batch_number": "85"}]
        added = inv.merge_loaded_jobs(first, newer, "ccc")
        self.assertEqual([job["job_number"] for job in added["added"]], ["1003"])
        self.assertEqual(added["note"], "Added job 1003 to batch 85.")
        self.assertEqual([job["job_number"] for job in added["jobs"]], ["1001", "1002", "1003"])
        no_batch = [{"job_number": "2001", "grower": "Casey Nguyen", "batch_number": "", "file_hash": "hash-1"}]
        repeat = inv.merge_loaded_jobs(no_batch, [{"job_number": "2002", "grower": "Morgan Ellis", "batch_number": ""}], "hash-1")
        self.assertEqual(repeat["added"], [])
        self.assertEqual(repeat["note"], "That sheet is already loaded — nothing added.")

    def test_loaded_jobs_round_trip_and_last_sheet(self):
        self.assertEqual(inv.last_sheet_text(None), "None yet")
        job = {
            "job_number": "1001",
            "grower": "Casey Nguyen",
            "customer": "Valley Ag Service",
            "batch_number": "85",
            "acres": "91",
            "products_text": "InterLock (2.813 flozs)",
            "products": [
                {"name": "InterLock", "rate": "2.813", "unit": "flozs", "total_volume": "255.98", "total_unit": "flozs", "gallons": "2"},
            ],
            "provided_by": "Valley Ag Service",
        }
        book = Book()
        inv.save_loaded_jobs([job], book, "abc", "2026-12-05 14:41:00")
        last = {
            "batch_number": "85",
            "loaded_at": "2026-12-05 14:41:00",
            "file_hash": "abc",
            "jobs": [{"job_number": "1001", "grower": "Casey Nguyen"}],
        }
        inv.save_last_sheet(last, book)
        records = inv.load_loaded_records(book)
        restored = inv.jobs_from_loaded_records(records)
        self.assertEqual(restored[0]["job_number"], "1001")
        self.assertEqual(restored[0]["products"][0]["gallons"], "2")
        self.assertEqual(inv.products_needed(restored[0])[0]["label"], "2 gallons")
        shown = inv.last_sheet_from_records(records)
        self.assertEqual(shown["batch_number"], "85")
        self.assertEqual(shown["jobs"][0]["grower"], "Casey Nguyen")
        text = inv.last_sheet_text(shown)
        self.assertIn("Batch 85", text)
        self.assertIn("1001 Casey Nguyen", text)
        self.assertIn("2026-12-05 14:41:00 Pacific", text)
        self.assertIn("pdf", inv.TICKET_TYPES)

    def test_repeat_delivery_warns_for_the_same_job_and_product(self):
        deliveries = [{"Product": "Stinger", "Job #": "1001", "Quantity": "4", "Unit": "gal"}]
        pending = [
            {"job_number": "1001", "product": "Stinger", "quantity": "2", "unit": "gal"},
            {"job_number": "1002", "product": "Patriot", "quantity": "9.1", "unit": "oz (dry)"},
        ]
        warnings = inv.repeated_delivery_warnings(deliveries, pending)
        self.assertEqual(warnings, ["Stinger for job 1001 was already delivered."])
        self.assertEqual(inv.repeated_delivery_warnings(deliveries, [pending[1]]), [])

    def test_adjustment_corrects_ounces_and_warns_before_going_negative(self):
        prior = inv.build_delivery_record(
            "Valley Ag", "Patriot", 10, "oz (dry)", "Shop (891 Prater)", "Customer-provided",
            customer="Casey Nguyen", job_number="1001", batch_number="85", received_by="Ron Cline",
            ticket_filename="ticket.jpg", photo_hash="ticket-hash",
        )
        fix = inv.build_adjustment_record(
            prior["Supplier"], prior["Product"], 6, prior["Unit"], prior["Delivered to"], prior["Ownership"],
            customer=prior["Customer"], job_number=prior["Job #"], batch_number=prior["Batch #"],
            reason="Photo misread", corrects=prior["Entry ID"],
        )
        self.assertTrue(fix["Entry ID"].startswith("ADJ-"))
        self.assertEqual(fix["Quantity"], "6")
        self.assertEqual(fix["Unit"], "oz (dry)")
        self.assertEqual(fix["Pounds"], "0.375")
        self.assertEqual(fix["Gallons"], "")
        self.assertEqual(fix["Ticket photo"], "")
        self.assertEqual(fix["Photo hash"], "")
        self.assertIn("Photo misread", fix["Notes"])
        self.assertIn(prior["Entry ID"], fix["Notes"])
        self.assertEqual(fix["Job #"], "1001")
        self.assertEqual(fix["Batch #"], "85")
        self.assertEqual(inv.delivery_kind(fix), "Adjustment")
        self.assertEqual(inv.delivery_kind(prior), "Delivery")
        self.assertIn("Patriot", inv.delivery_choice_label(prior))
        self.assertIn("10", inv.delivery_choice_label(prior))
        self.assertIn("Job 1001", inv.delivery_choice_label(prior))
        rows = {row["product"]: row for row in inv.on_hand([prior, fix], [], [])}
        patriot = rows["Patriot"]
        self.assertEqual(patriot["left_quantity"], Decimal(16))
        self.assertEqual(patriot["unit"], "oz (dry)")
        self.assertEqual(patriot["pounds"], Decimal(1))
        self.assertEqual(patriot["adjustment_count"], 1)
        self.assertEqual(inv.residual_groups([prior, fix], [], [])[0]["products"][0]["adjustment_count"], 1)
        recent = inv.recent_deliveries([prior, fix])
        self.assertIn(fix["Entry ID"], [row["Entry ID"] for row in recent])
        too_much = inv.build_adjustment_record(
            prior["Supplier"], prior["Product"], -20, prior["Unit"], prior["Delivered to"], prior["Ownership"],
            customer=prior["Customer"], reason="Photo misread", corrects=prior["Entry ID"],
        )
        warnings = inv.adjustment_warnings([prior], [], too_much, [])
        self.assertTrue(warnings)
        self.assertIn("Patriot", warnings[0])
        self.assertIsNone(inv.duplicate_photo_row([fix], "ticket-hash"))
        self.assertIs(inv.duplicate_photo_row([prior, fix], "ticket-hash"), prior)


class QuotaError(Exception):
    def __init__(self, status, text):
        super().__init__(text)
        self.response = type("Response", (), {"status_code": status})()


class WriteCountTests(unittest.TestCase):
    def _ready_book(self):
        class CountingSheet:
            def __init__(self):
                self.writes = []
                self.col_count = 26
                self.row_count = 200
                self.cells = [list(inv.DELIVERY_COLUMNS)]

            def row_values(self, number):
                if number < 1 or number > len(self.cells):
                    return []
                return list(self.cells[number - 1])

            def get_all_values(self):
                return [list(row) for row in self.cells]

            def add_cols(self, count):
                self.writes.append(("add_cols", count))
                self.col_count += count

            def add_rows(self, count):
                self.writes.append(("add_rows", count))
                self.row_count += count

            def update_cell(self, row, col, value):
                self.writes.append(("update_cell", row, col))
                raise AssertionError("Save delivery must not write one cell at a time")

            def batch_update(self, data, raw=True, **kwargs):
                self.writes.append(("batch_update", len(data)))
                for item in data:
                    start, end = item["range"].split(":")
                    row = int("".join(ch for ch in start if ch.isdigit()))
                    col = 0
                    for ch in start:
                        if ch.isalpha():
                            col = col * 26 + (ord(ch.upper()) - 64)
                    for offset, line in enumerate(item["values"]):
                        while len(self.cells) < row + offset:
                            self.cells.append([])
                        current = self.cells[row + offset - 1]
                        while len(current) < col - 1 + len(line):
                            current.append("")
                        for index, value in enumerate(line):
                            current[col - 1 + index] = value

        class Book:
            def __init__(self, sheet):
                self.sheet = sheet
                self.id = "inventory-write-count"

            def worksheet(self, title):
                return self.sheet

        inv._SHEET_READY.clear()
        sheet = CountingSheet()
        return Book(sheet), sheet

    def test_one_save_delivery_is_a_single_write(self):
        # Before this change one product was 20 update_cell writes, and three
        # products were 60, which is the per-minute Sheets write quota.
        book, sheet = self._ready_book()
        records = [
            inv.build_delivery_record(
                "Valley Ag", product, 1, "gal", "Heli4", "Customer-provided",
                customer="Robert Schnebly", job_number="3416597", received_by="Ron Cline",
                photo_hash="same-ticket",
            )
            for product in ("InterLock", "Patriot", "Preference")
        ]
        inv.save_deliveries(records, book)
        self.assertLessEqual(len(sheet.writes), 1)
        self.assertEqual(sheet.writes, [("batch_update", 1)])
        self.assertEqual(
            [row[sheet.cells[0].index("Product")] for row in sheet.cells[1:]],
            ["InterLock", "Patriot", "Preference"],
        )
        saved = inv.load_deliveries(book)
        self.assertEqual(len(saved), 3)

    def test_a_retry_does_not_write_the_delivery_twice(self):
        book, sheet = self._ready_book()
        sheet.failures = 1
        original = sheet.batch_update

        def flaky(data, raw=True, **kwargs):
            original(data, raw=raw, **kwargs)
            if sheet.failures:
                sheet.failures -= 1
                raise QuotaError(500, "[500]: backend error")

        sheet.batch_update = flaky
        slept = []
        previous = inv._sheets_sleep
        inv._sheets_sleep = slept.append
        inv._SHEET_READY.clear()
        record = inv.build_delivery_record(
            "Valley Ag", "Stinger", 4, "gal", "Heli4", "Customer-provided",
            job_number="3416597", received_by="Ron Cline", photo_hash="abc123",
        )
        try:
            inv.save_delivery(record, book)
        finally:
            inv._sheets_sleep = previous
        self.assertEqual(slept, [2])
        saved = inv.load_deliveries(book)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["Product"], "Stinger")
        self.assertEqual(saved[0]["Photo hash"], "abc123")

    def test_quota_errors_use_the_short_message(self):
        slept = []
        previous = inv._sheets_sleep
        inv._sheets_sleep = slept.append

        def always_busy():
            raise QuotaError(
                429,
                "[429]: Quota exceeded for quota metric 'Write requests' and limit "
                "'Write requests per minute per user'",
            )

        try:
            with self.assertRaises(inv.SheetsBusy) as caught:
                inv.sheets_io(always_busy)
        finally:
            inv._sheets_sleep = previous
        self.assertEqual(str(caught.exception), "Google is busy, try again in a minute.")
        self.assertEqual(slept, [2, 5, 10])
        self.assertEqual(inv._sheet_message(caught.exception), inv.SHEETS_BUSY_MESSAGE)
        self.assertNotIn("project_number", inv._sheet_message(caught.exception.__cause__))
        self.assertEqual(inv._sheet_message(caught.exception.__cause__), inv.SHEETS_BUSY_MESSAGE)


if __name__ == "__main__":
    unittest.main()
