"""The open page and a half-typed receipt survive a new Streamlit session."""
import unittest
from datetime import date
from pathlib import Path

import page_place as place

APP = Path(__file__).resolve().parents[1] / "app.py"

EMPLOYEES = [
    "Ron Cline",
    "Carl Mulvaney",
    "Anthony Root",
    "Barry Markham",
    "Robert Rackley",
    "Gary Grant",
    "Skylar Fingerle",
]


def _robert_entry(**fields):
    state = {
        "current_mode": "EMPLOYEES",
        "employees_selected": "Robert Rackley",
        "employees_section": "Receipts",
        "rc_employee_btn_Robert_Rackley_step": "photo",
    }
    widget = "rc_employee_btn_Robert_Rackley_0_"
    state.update({widget + key: value for key, value in fields.items()})
    return state


class PagePlaceTests(unittest.TestCase):
    def test_employee_button_key_matches_the_roster_buttons(self):
        self.assertEqual(place.employee_button_key("Robert Rackley"), "employee_btn_Robert_Rackley")
        self.assertEqual(place.employee_button_key("Skylar Fingerle"), "employee_btn_Skylar_Fingerle")

    def test_a_blank_address_does_not_pick_a_page(self):
        self.assertIsNone(place.mode_from_params({}))
        self.assertIsNone(place.mode_from_params({"page": "not-a-page"}))
        state = {}
        self.assertEqual(place.params_for_state(state, EMPLOYEES), {"page": "pilot"})
        self.assertEqual(place.mode_from_params({"page": "checklists"}), "Checklists")
        self.assertEqual(place.params_for_state({"current_mode": "Checklists"}, EMPLOYEES), {"page": "checklists"})
        self.assertEqual(place.mode_from_params({"page": "emergency"}), "Emergency")
        self.assertEqual(place.mode_from_params({"page": "driver"}), "Driver")

    def test_receipt_address_reopens_roberts_draft(self):
        params = {
            "page": "employees",
            "who": "Robert Rackley",
            "section": "receipts",
            "rc": "entry",
            "da": "42.50",
            "dc": "1",
            "dd": "2026-11-20",
            "dp": "Fuel for the truck",
            "dv": "Napa",
            "dg": "Fuel",
            "ds": "No receipt copy",
            "dr": "Typed on the phone",
            "deq": "Ram=20.00; PW=10.00",
        }
        self.assertEqual(place.mode_from_params(params), "EMPLOYEES")
        state = {}
        place.apply_employee_place(state, params, EMPLOYEES)
        self.assertEqual(state["employees_selected"], "Robert Rackley")
        self.assertEqual(state["employees_section"], "Receipts")
        self.assertEqual(state["rc_employee_btn_Robert_Rackley_step"], "photo")
        widget = "rc_employee_btn_Robert_Rackley_0_"
        self.assertEqual(state[widget + "amount"], "42.50")
        self.assertIs(state[widget + "credit"], True)
        self.assertEqual(state[widget + "date"], date(2026, 11, 20))
        self.assertEqual(state[widget + "purpose"], "Fuel for the truck")
        self.assertEqual(state[widget + "source"], "No receipt copy")
        self.assertIs(state[widget + "eq_Ram"], True)
        self.assertEqual(state[widget + "eqshare_PW"], "10.00")
        self.assertFalse(state["employees_show_calendar"])
        again = dict(state)
        again[widget + "amount"] = "18.75"
        place.apply_employee_place(again, params, EMPLOYEES)
        self.assertEqual(again[widget + "amount"], "18.75")

    def test_typing_another_amount_is_what_a_reload_would_read(self):
        state = _robert_entry(
            amount="18.75",
            purpose="hydraulic hose",
            credit=True,
            source="Take a photo",
            date=date(2026, 12, 15),
        )
        params = place.params_for_state(state, EMPLOYEES)
        self.assertEqual(params["page"], "employees")
        self.assertEqual(params["who"], "Robert Rackley")
        self.assertEqual(params["section"], "receipts")
        self.assertEqual(params["rc"], "entry")
        self.assertEqual(params["da"], "18.75")
        self.assertEqual(params["dp"], "hydraulic hose")
        self.assertEqual(params["dc"], "1")
        self.assertEqual(params["ds"], "Take a photo")
        fresh = {}
        self.assertEqual(place.mode_from_params(params), "EMPLOYEES")
        place.apply_employee_place(fresh, params, EMPLOYEES)
        widget = "rc_employee_btn_Robert_Rackley_0_"
        self.assertEqual(fresh[widget + "amount"], "18.75")
        self.assertEqual(fresh[widget + "purpose"], "hydraulic hose")
        self.assertTrue(place.receipt_draft_started(fresh, widget))
        self.assertFalse(place.form_needs_photo_first(False, False, False, True))
        self.assertTrue(place.form_needs_photo_first(False, False, False, False))

    def test_leaving_receipts_drops_the_draft_from_the_address(self):
        state = _robert_entry(amount="18.75", purpose="hose")
        state["current_mode"] = "Pilot"
        params = place.params_for_state(state, EMPLOYEES)
        self.assertEqual(params, {"page": "pilot"})
        box = dict(place.params_for_state(_robert_entry(amount="18.75"), EMPLOYEES))
        self.assertTrue(place.write_params(box, params))
        self.assertEqual(box, {"page": "pilot"})

    def test_unknown_employee_does_not_open_a_receipt(self):
        state = {}
        place.apply_employee_place(
            state,
            {"page": "employees", "who": "Not A Person", "section": "receipts", "rc": "entry", "da": "5"},
            EMPLOYEES,
        )
        self.assertNotIn("employees_selected", state)
        self.assertFalse(any(key.startswith("rc_") for key in state))

    def test_app_restores_the_page_before_it_defaults_to_the_calculator(self):
        source = APP.read_text()
        self.assertLess(source.index("mode_from_params"), source.index('if "current_mode" not in st.session_state'))
        self.assertIn("apply_employee_place", source)
        self.assertIn("write_params", source)
        self.assertIn('key="nav_pilot"', source)
        self.assertIn("form_needs_photo_first", source)

    def test_write_params_leaves_unrelated_parameters(self):
        box = {"fix_clockout": "1", "page": "pilot"}
        place.write_params(box, {"page": "employees", "who": "Robert Rackley", "section": "receipts"})
        self.assertEqual(box["fix_clockout"], "1")
        self.assertEqual(box["page"], "employees")
        self.assertEqual(box["who"], "Robert Rackley")
        self.assertNotIn("da", box)


if __name__ == "__main__":
    unittest.main()
