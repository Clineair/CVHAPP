"""Checklists header button and every checklist under that page. Offline only."""
import unittest
from pathlib import Path

from test_equipment_squawks import equipment_offline_app


APP = Path(__file__).resolve().parents[1] / "app.py"


class ChecklistsPageTests(unittest.TestCase):
    def test_header_opens_checklists_and_lists_every_checklist(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(equipment_offline_app(), default_timeout=60).run()
        self.assertFalse(list(at.exception))
        labels = [b.label[2:] if (b.label or "").startswith("● ") else (b.label or "") for b in at.button]
        self.assertIn("Checklists", labels)
        self.assertTrue(any(getattr(b, "key", "") == "pilot_checklists_home_btn" for b in at.button))
        at.button(key="nav_checklists").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Checklists" for t in at.title))
        groups = next(s for s in at.segmented_control if s.label == "Checklists")
        self.assertEqual(list(groups.options), ["Job Type", "Emergency Response", "WSDA Inspection"])
        job = next(s for s in at.segmented_control if s.label == "Select Job Type Checklist")
        self.assertEqual(
            list(job.options),
            ["Forestry", "Mt. Vernon", "Seeding", "Local Spraying", "BNSF HELI2 Spray", "Survey"],
        )
        self.assertTrue(any((e.label or "").startswith("✅ Forestry Checklist") for e in at.expander))
        self.assertTrue(any(c.label == "Fuel: Aircraft / Vehicle / 2-Gal Fuel Can for Pump (1 per truck) – Full" for c in at.checkbox))

        at.segmented_control(key="job_type_checklist").set_value("Survey").run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(c.label == "Fuel for Aircraft/Vehicle – Full" for c in at.checkbox))
        self.assertTrue(any(c.label == "50' Extension Cord – 1" for c in at.checkbox))

        at.segmented_control(key="job_type_checklist").set_value("Mt. Vernon").run()
        self.assertTrue(any(c.label == "Temp Gun – 1" for c in at.checkbox))
        self.assertTrue(any(c.label == "Wind Meter – 1" for c in at.checkbox))

        at.segmented_control(key="job_type_checklist").set_value("Seeding").run()
        self.assertTrue(any(c.label == "Check seed hopper calibration and rate" for c in at.checkbox))

        at.segmented_control(key="job_type_checklist").set_value("Local Spraying").run()
        self.assertTrue(any(c.label == "Verify local spraying permits" for c in at.checkbox))

        at.segmented_control(key="job_type_checklist").set_value("BNSF HELI2 Spray").run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("RR Spray Check List", md)
        self.assertIn("Red = must check", md)
        self.assertTrue(any((c.key or "") == "bnsf_heli2_spray_1" for c in at.checkbox))

        next(b for b in at.button if (b.label or "").startswith("✅ Mark BNSF HELI2 Spray")).click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("BNSF HELI2 Spray Checklist completed" in (s.value or "") for s in at.success))
        self.assertTrue(any(s.value == "Completed Checklists" for s in at.subheader))
        self.assertTrue(any("BNSF HELI2 Spray" in (s.value or "") for s in at.success))

    def test_emergency_and_wsda_open_from_the_checklists_picker(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(equipment_offline_app(), default_timeout=60).run()
        at.button(key="nav_checklists").click().run()
        at.segmented_control(key="checklists_group").set_value("Emergency Response").run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(s.value == "🚨 Emergency Response Checklist" for s in at.subheader))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Aviate", md)
        self.assertIn("Poison Control", md)
        self.assertTrue(any("Quick-reference only" in (i.value or "") for i in at.info))

        at.segmented_control(key="checklists_group").set_value("WSDA Inspection").run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("WSDA Pesticide Inspection Readiness – Aerial Application (Self-Inspection Checklist)", md)
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertTrue(any(s.label == "Inspected by" for s in at.selectbox))
        self.assertTrue(any(s.label == "Year" for s in at.selectbox))
        boxes = list(at.checkbox)
        self.assertEqual(boxes[0].label, "N893PC")
        self.assertEqual(boxes[1].label, "N480ML")
        self.assertGreaterEqual(len(boxes), 42)

    def test_driver_shortcut_and_emergency_header_still_open_the_same_lists(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(equipment_offline_app(), default_timeout=60).run()
        self.assertTrue(any(getattr(b, "key", "") == "pilot_checklists_home_btn" for b in at.button))
        at.button(key="pilot_checklists_home_btn").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Checklists" for t in at.title))
        at.button(key="nav_pilot").click().run()
        at.button(key="nav_driver").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Driver Pre-Trip" in (t.value or "") for t in at.title))
        self.assertFalse(any(s.label == "Select Job Type Checklist" for s in at.selectbox))
        self.assertFalse(any(s.label == "Select Job Type Checklist" for s in at.segmented_control))
        self.assertFalse(any(s.value == "📋 Saved Job Type Checklists" for s in at.subheader))
        at.button(key="driver_checklists_btn").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Checklists" for t in at.title))
        self.assertTrue(any(s.label == "Select Job Type Checklist" for s in at.segmented_control))

        at.button(key="nav_emergency").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(s.value == "🚨 Emergency Response Checklist" for s in at.subheader))

        at.button(key="nav_yearly_items").click().run()
        at.button(key="yearly_group_WSDA_Inspection").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("WSDA Pesticide Inspection Readiness – Aerial Application (Self-Inspection Checklist)", md)

    def test_source_keeps_job_type_wording_and_header_key(self):
        source = APP.read_text(encoding="utf-8")
        self.assertIn('"nav_checklists"', source)
        self.assertIn("def show_checklists_page", source)
        self.assertIn("def show_job_type_checklists", source)
        self.assertIn("def show_emergency_response_checklist", source)
        self.assertIn('st.checkbox("Fuel for Aircraft/Vehicle – Full")', source)


if __name__ == "__main__":
    unittest.main()
