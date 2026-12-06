"""Save delivery must not crash, and one tap writes one row per product."""
import unittest

from streamlit.testing.v1 import AppTest

SCRIPT = """
import streamlit as st
import inventory as inv

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self):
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
    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]
    def add_worksheet(self, title, rows, cols):
        sheet = Sheet()
        self.tabs[title] = sheet
        return sheet

if "book" not in st.session_state:
    st.session_state["book"] = Book()
    st.session_state["inventory_jobs_hydrated"] = True
    st.session_state["inventory_pending_jobs"] = [{
        "job_number": "1001",
        "grower": "Casey Nguyen",
        "customer": "Valley Ag Service",
        "batch_number": "85",
        "acres": "10",
        "products_text": "Stinger (1 gallons)",
        "products": [{
            "name": "Stinger",
            "rate": "1",
            "unit": "gallons",
            "total_volume": "10",
            "total_unit": "gallons",
            "gallons": "10",
        }],
    }]

inv.render_inventory(["Ron Cline"], lambda: st.session_state["book"])
"""


class SaveDeliveryUiTests(unittest.TestCase):
    def test_save_delivery_writes_once_and_uses_the_grower(self):
        at = AppTest.from_string(SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        jobs = next(widget for widget in at.segmented_control if widget.label == "Jobs")
        jobs.set_value(["1001"]).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        next(widget for widget in at.number_input if widget.label == "Delivered").set_value(4).run()
        next(widget for widget in at.segmented_control if widget.label == "Product delivered from").set_value("Valley Ag").run()
        next(widget for widget in at.segmented_control if widget.label == "Delivered to").set_value("Heli4").run()
        next(widget for widget in at.segmented_control if widget.label == "Ownership").set_value("Customer-provided").run()
        next(widget for widget in at.segmented_control if widget.label == "Received by").set_value("Ron Cline").run()
        at.button(key="inventory_fpo_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("Delivery saved" in (item.value or "") for item in list(at.success) + list(getattr(at, "toast", []))))
        book = at.session_state["book"]
        rows = book.tabs[inv_sheet()].rows
        self.assertEqual(len(rows), 2)
        header = rows[0]
        data = rows[1]
        self.assertEqual(data[header.index("Product")], "Stinger")
        self.assertEqual(data[header.index("Quantity")], "4")
        self.assertEqual(data[header.index("Customer")], "Casey Nguyen")
        self.assertEqual(data[header.index("Job #")], "1001")
        self.assertNotEqual(data[header.index("Customer")], "Valley Ag")


def inv_sheet():
    import inventory as inv
    return inv.DELIVERIES_SHEET


ADJUST_SCRIPT = """
import streamlit as st
import inventory as inv

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self):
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
        raise AssertionError("adjustments must not write one cell at a time")

class Book:
    def __init__(self):
        self.tabs = {}
    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]
    def add_worksheet(self, title, rows, cols):
        sheet = Sheet()
        self.tabs[title] = sheet
        return sheet

if "book" not in st.session_state:
    prior = inv.build_delivery_record(
        "Valley Ag", "Patriot", 10, "oz (dry)", "Shop (891 Prater)", "Customer-provided",
        customer="Casey Nguyen", job_number="1001", batch_number="85", received_by="Ron Cline",
        ticket_filename="ticket.jpg", photo_hash="ticket-hash",
    )
    prior["Entry ID"] = "INV-testpatriot"
    sheet = Sheet()
    sheet.rows = [list(inv.DELIVERY_COLUMNS), [prior.get(column, "") for column in inv.DELIVERY_COLUMNS]]
    book = Book()
    book.tabs[inv.DELIVERIES_SHEET] = sheet
    st.session_state["book"] = book
    st.session_state["inventory_jobs_hydrated"] = True

inv.render_inventory(["Ron Cline"], lambda: st.session_state["book"])
"""


class AdjustDeliveryUiTests(unittest.TestCase):
    def test_adjust_adds_the_misread_ounces_in_one_row(self):
        at = AppTest.from_string(ADJUST_SCRIPT, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        next(widget for widget in at.segmented_control if widget.label == "Inventory").set_value("Adjust / correct").run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        delivery = next(widget for widget in at.segmented_control if widget.label == "Delivery to correct")
        self.assertTrue(any("Patriot" in str(option) and "Job 1001" in str(option) for option in delivery.options))
        delivery.set_value("INV-testpatriot").run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        next(widget for widget in at.number_input if widget.label == "Adjustment (+ or -)").set_value(6).run()
        at.button(key="inventory_adjust_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("Saved adjustment" in (item.value or "") for item in list(at.success) + list(getattr(at, "toast", []))))
        book = at.session_state["book"]
        rows = book.tabs[inv_sheet()].rows
        self.assertEqual(len(rows), 3)
        header = rows[0]
        original = rows[1]
        added = rows[2]
        self.assertEqual(original[header.index("Entry ID")], "INV-testpatriot")
        self.assertEqual(original[header.index("Quantity")], "10")
        self.assertEqual(original[header.index("Photo hash")], "ticket-hash")
        self.assertTrue(added[header.index("Entry ID")].startswith("ADJ-"))
        self.assertEqual(added[header.index("Product")], "Patriot")
        self.assertEqual(added[header.index("Quantity")], "6")
        self.assertEqual(added[header.index("Unit")], "oz (dry)")
        self.assertEqual(added[header.index("Pounds")], "0.375")
        self.assertEqual(added[header.index("Supplier")], "Valley Ag")
        self.assertEqual(added[header.index("Delivered to")], "Shop (891 Prater)")
        self.assertEqual(added[header.index("Ownership")], "Customer-provided")
        self.assertEqual(added[header.index("Customer")], "Casey Nguyen")
        self.assertEqual(added[header.index("Job #")], "1001")
        self.assertEqual(added[header.index("Batch #")], "85")
        self.assertIn("Photo misread", added[header.index("Notes")])
        self.assertIn("INV-testpatriot", added[header.index("Notes")])
        self.assertEqual(added[header.index("Ticket photo")], "")
        self.assertEqual(added[header.index("Photo hash")], "")
        from decimal import Decimal
        import inventory as inv
        on_hand = {row["product"]: row for row in inv.on_hand(inv.load_deliveries(book), [], [])}
        self.assertEqual(on_hand["Patriot"]["left_quantity"], Decimal(16))
        self.assertEqual(on_hand["Patriot"]["pounds"], Decimal(1))
        self.assertEqual(on_hand["Patriot"]["adjustment_count"], 1)

    def test_a_negative_adjustment_warns_before_it_is_saved(self):
        at = AppTest.from_string(ADJUST_SCRIPT, default_timeout=30).run()
        next(widget for widget in at.segmented_control if widget.label == "Inventory").set_value("Adjust / correct").run()
        next(widget for widget in at.segmented_control if widget.label == "Delivery to correct").set_value("INV-testpatriot").run()
        next(widget for widget in at.number_input if widget.label == "Adjustment (+ or -)").set_value(-20).run()
        at.button(key="inventory_adjust_save").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("below zero" in (item.value or "") or "Patriot" in (item.value or "") for item in at.warning))
        book = at.session_state["book"]
        self.assertEqual(len(book.tabs[inv_sheet()].rows), 2)
        at.button(key="inventory_adjust_anyway").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        book = at.session_state["book"]
        rows = book.tabs[inv_sheet()].rows
        self.assertEqual(len(rows), 3)
        header = rows[0]
        self.assertEqual(rows[2][header.index("Quantity")], "-20")
        self.assertEqual(rows[2][header.index("Photo hash")], "")


if __name__ == "__main__":
    unittest.main()
