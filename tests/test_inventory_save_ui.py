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


if __name__ == "__main__":
    unittest.main()
