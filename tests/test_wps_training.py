"""WPS handler training records, roster dates, and one-page PDFs. No live sheets."""
import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

import wps_training

EMPLOYEES = (
    "Ron Cline",
    "Carl Mulvaney",
    "Anthony Root",
    "Barry Markham",
    "Robert Rackley",
    "Gary Grant",
    "Skylar Fingerle",
)
WHEN = datetime(2026, 6, 15, 9, 30, tzinfo=ZoneInfo("America/Los_Angeles"))


def _session(attendees=("Carl Mulvaney", "Ron Cline"), day=date(2026, 6, 15)):
    return wps_training.build_session_rows(
        day, "Shop", attendees, EMPLOYEES, created_by="Ron Cline", when=WHEN,
    )


class MaterialsTests(unittest.TestCase):
    def test_official_perc_links_and_approval_numbers(self):
        self.assertEqual(wps_training.VIDEO_APPROVAL, "EPA WPS PST H 00031-0726")
        self.assertEqual(wps_training.SLIDES_APPROVAL, "EPA WPS PST H 00018-0826")
        self.assertIn("pesticideresources.org", wps_training.VIDEO_PAGE_URL)
        self.assertIn("pesticideresources.org", wps_training.SLIDES_PAGE_URL)
        self.assertTrue(wps_training.VIDEO_URL.startswith("https://www.youtube.com/watch?v=dk3DX1ZnCS4"))
        self.assertTrue(wps_training.SLIDES_URL.endswith("PERC-WPS-Training-Handlers_Rev_Aug2026V2.pptx"))
        self.assertIn("present for the entire session", wps_training.TRAINER_PRESENT_NOTE)
        self.assertIn("does not replace", wps_training.TRAINER_PRESENT_NOTE)
        self.assertIn(wps_training.VIDEO_APPROVAL, wps_training.default_approvals())
        self.assertIn(wps_training.SLIDES_APPROVAL, wps_training.default_approvals())
        self.assertEqual(
            wps_training.DEFAULT_QUALIFICATION,
            "Certified applicator, ch. 17.21 RCW, WSDA license no. 399",
        )
        self.assertIn("891 Prater Rd", wps_training.EMPLOYER)


class SessionTests(unittest.TestCase):
    def test_session_rows_use_defaults_and_leave_signatures_blank(self):
        rows = _session()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Session Id"], rows[1]["Session Id"])
        self.assertTrue(rows[0]["Session Id"].startswith("WPS-20260615-"))
        self.assertEqual(rows[0]["Trainer"], "Ron Cline")
        self.assertEqual(rows[0]["Trainer Qualification"], wps_training.DEFAULT_QUALIFICATION)
        self.assertEqual(rows[0]["Language"], "English")
        self.assertEqual(rows[0]["Employer"], wps_training.EMPLOYER)
        self.assertEqual(rows[0]["Materials"], wps_training.DEFAULT_MATERIALS)
        self.assertEqual(rows[0]["Approval Numbers"], wps_training.DEFAULT_APPROVALS)
        self.assertEqual(rows[0]["Printed Name"], "")
        self.assertEqual(rows[0]["Signature"], "")
        self.assertEqual(rows[0]["Signed At"], "")
        self.assertEqual([row["Employee"] for row in rows], ["Carl Mulvaney", "Ron Cline"])

    def test_only_ron_can_create_and_attendees_must_be_employees(self):
        with self.assertRaisesRegex(ValueError, "Ron Cline"):
            wps_training.build_session_rows(
                date(2026, 6, 15), "Shop", ["Carl Mulvaney"], EMPLOYEES, created_by="Patti", when=WHEN,
            )
        with self.assertRaisesRegex(ValueError, "employee list"):
            wps_training.build_session_rows(
                date(2026, 6, 15), "Shop", ["Someone Else"], EMPLOYEES, created_by="Ron Cline", when=WHEN,
            )
        with self.assertRaisesRegex(ValueError, "Location"):
            wps_training.build_session_rows(
                date(2026, 6, 15), "  ", ["Ron Cline"], EMPLOYEES, created_by="Ron Cline", when=WHEN,
            )

    def test_signoff_timestamps_one_person_and_refuses_a_second_tap(self):
        rows = _session()
        signed_at = datetime(2026, 6, 15, 11, 5, tzinfo=ZoneInfo("America/Los_Angeles"))
        signed = wps_training.apply_signoff(rows[0], "Carl Mulvaney", "Carl Mulvaney", "C. Mulvaney", signed_at)
        self.assertEqual(signed["Printed Name"], "Carl Mulvaney")
        self.assertEqual(signed["Signature"], "C. Mulvaney")
        self.assertEqual(signed["Signed At"], "2026-06-15 11:05:00")
        self.assertEqual(signed["Employee"], "Carl Mulvaney")
        self.assertEqual(rows[1]["Signature"], "")
        with self.assertRaisesRegex(ValueError, "different employee"):
            wps_training.apply_signoff(rows[1], "Carl Mulvaney", "Carl Mulvaney", "C. Mulvaney", signed_at)
        with self.assertRaisesRegex(ValueError, "already signed"):
            wps_training.apply_signoff(signed, "Carl Mulvaney", "Carl Mulvaney", "Again", signed_at)
        with self.assertRaisesRegex(ValueError, "Printed name"):
            wps_training.apply_signoff(rows[1], "Ron Cline", "R", "Ron", signed_at)


class RosterTests(unittest.TestCase):
    def test_status_is_current_due_soon_or_overdue(self):
        today = date(2026, 12, 14)
        rows = _session(day=date(2026, 6, 15))
        rows[0] = wps_training.apply_signoff(
            rows[0], "Carl Mulvaney", "Carl Mulvaney", "Carl", WHEN,
        )
        # Ron's row is unsigned, so he has never completed training.
        self.assertIsNone(wps_training.last_signed_date(rows, "Ron Cline"))
        self.assertEqual(wps_training.last_signed_date(rows, "Carl Mulvaney"), date(2026, 6, 15))
        self.assertEqual(wps_training.next_due_date(date(2026, 6, 15)), date(2027, 6, 15))
        self.assertEqual(wps_training.next_due_date(date(2024, 2, 29)), date(2025, 2, 28))
        self.assertEqual(wps_training.roster_status(date(2026, 6, 15), today), wps_training.STATUS_CURRENT)
        self.assertEqual(wps_training.roster_status(date(2025, 12, 20), today), wps_training.STATUS_DUE_SOON)
        self.assertEqual(wps_training.roster_status(date(2025, 6, 1), today), wps_training.STATUS_OVERDUE)
        self.assertEqual(wps_training.roster_status(None, today), wps_training.STATUS_OVERDUE)
        # Due in exactly 30 days is "due soon", not current.
        last = date(2026, 1, 13)
        self.assertEqual((wps_training.next_due_date(last) - today).days, 30)
        self.assertEqual(wps_training.roster_status(last, today), wps_training.STATUS_DUE_SOON)

        roster = {item["Employee"]: item for item in wps_training.roster_rows(rows, EMPLOYEES, today)}
        self.assertEqual(roster["Carl Mulvaney"]["Status"], wps_training.STATUS_CURRENT)
        self.assertEqual(roster["Carl Mulvaney"]["Next Due"], "2027-06-15")
        self.assertEqual(roster["Ron Cline"]["Status"], wps_training.STATUS_OVERDUE)
        self.assertEqual(roster["Ron Cline"]["Last Training"], "")
        self.assertEqual(roster["Anthony Root"]["Status"], wps_training.STATUS_OVERDUE)
        counts = wps_training.due_counts(rows, EMPLOYEES, today)
        self.assertEqual(counts[wps_training.STATUS_CURRENT], 1)
        self.assertEqual(counts[wps_training.STATUS_OVERDUE], 6)

    def test_records_inside_two_years_are_protected_and_nothing_deletes_them(self):
        today = date(2026, 12, 14)
        cutoff = wps_training.retention_cutoff(today)
        self.assertEqual(cutoff, date(2024, 12, 14))
        recent = {"Session Date": "2026-06-15"}
        on_cutoff = {"Session Date": "2024-12-14"}
        older = {"Session Date": "2024-12-13"}
        unknown = {"Session Date": ""}
        self.assertTrue(wps_training.record_protected_from_deletion(recent, today))
        self.assertTrue(wps_training.record_protected_from_deletion(on_cutoff, today))
        self.assertTrue(wps_training.record_protected_from_deletion(unknown, today))
        self.assertFalse(wps_training.record_protected_from_deletion(older, today))
        with open(wps_training.__file__, encoding="utf-8") as handle:
            source = handle.read()
        self.assertNotIn("delete_rows", source)
        self.assertNotIn(".delete(", source)
        self.assertNotIn("batch_clear", source)


class PdfTests(unittest.TestCase):
    def test_session_and_roster_pdfs_are_one_page_and_include_the_fields(self):
        import pymupdf
        rows = _session()
        rows[0] = wps_training.apply_signoff(
            rows[0], "Carl Mulvaney", "Carl Mulvaney", "C. Mulvaney", WHEN,
        )
        pdf = wps_training.build_session_pdf(rows)
        doc = pymupdf.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        self.assertEqual(tuple(doc[0].rect)[2:], (612.0, 792.0))
        text = doc[0].get_text()
        doc.close()
        for needle in (
            "WPS Handler Training",
            "891 Prater Rd",
            "2026-06-15",
            "Shop",
            "Ron Cline",
            "ch. 17.21 RCW",
            "EPA WPS PST H 00031-0726",
            "EPA WPS PST H 00018-0826",
            "English",
            "Carl Mulvaney",
            "C. Mulvaney",
            "present for the entire session",
            "at least 2 years",
        ):
            self.assertIn(needle, text, needle)
        self.assertEqual(wps_training.session_pdf_filename(rows[0]["Session Id"]).endswith(".pdf"), True)

        today = date(2026, 12, 14)
        roster = wps_training.roster_rows(rows, EMPLOYEES, today)
        roster_pdf = wps_training.build_roster_pdf(roster, today)
        roster_doc = pymupdf.open(stream=roster_pdf, filetype="pdf")
        self.assertEqual(roster_doc.page_count, 1)
        roster_text = roster_doc[0].get_text()
        roster_doc.close()
        self.assertIn("Carl Mulvaney", roster_text)
        self.assertIn("Current", roster_text)
        self.assertIn("Overdue/Never trained", roster_text)
        self.assertIn("2027-06-15", roster_text)
        self.assertIn("Skylar Fingerle", roster_text)


class PageTests(unittest.TestCase):
    def test_training_page_saves_a_session_and_a_phone_signoff(self):
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton
        from test_equipment_squawks import equipment_offline_app

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468")
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=60)
            at.session_state["timesheet_pin_employee"] = "Ron Cline"
            at.run()
            at.button(key="nav_yearly_items").click().run()
            self.assertFalse(list(at.exception))
            home = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("WPS Handler Training", home)
            self.assertIn("overdue or never trained", home)
            at.button(key="yearly_group_Training").click().run()
            self.assertFalse(list(at.exception))
            md = " ".join(m.value or "" for m in at.markdown)
            captions = " ".join(c.value or "" for c in at.caption)
            page = md + " " + captions
            self.assertIn("WPS Mixer/Loader", md)
            self.assertIn("WPS Handler Training", md)
            link_labels = [b.label for b in at.link_button]
            self.assertTrue(any("Pesticide Handlers" in label for label in link_labels))
            self.assertTrue(any("Handler Safety Training" in label for label in link_labels))
            self.assertIn(wps_training.VIDEO_APPROVAL, page)
            self.assertIn(wps_training.SLIDES_APPROVAL, page)
            self.assertIn("present for the entire session", page)
            self.assertIn("pesticideresources.org", page)
            next(d for d in at.date_input if d.label == "Session date").set_value(date(2026, 6, 15))
            next(t for t in at.text_input if t.label == "Location").set_value("Shop").run()
            next(m for m in at.multiselect if m.label == "Attendees").set_value(
                ["Carl Mulvaney", "Ron Cline"]
            ).run()
            next(b for b in at.button if b.label == "Save session").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved WPS Handler Training session" in (s.value or "") for s in at.success))
            book = at.session_state["_workbook"]
            wps_rows = book.sheets[wps_training.SHEET_TITLE].rows
            self.assertEqual(wps_rows[0], list(wps_training.COLUMNS))
            self.assertEqual(len(wps_rows), 3)
            header = wps_rows[0]
            employees = [row[header.index("Employee")] for row in wps_rows[1:]]
            self.assertEqual(employees, ["Carl Mulvaney", "Ron Cline"])
            self.assertEqual(wps_rows[1][header.index("Location")], "Shop")
            self.assertEqual(wps_rows[1][header.index("Signature")], "")
            yearly = book.sheets["Yearly Items"].rows
            yheader = yearly[0]
            self.assertEqual(yearly[1][yheader.index("Item")], "WPS Handler Training")
            self.assertEqual(yearly[1][yheader.index("Group")], "Training")
            self.assertEqual(yearly[1][yheader.index("Done By")], "Ron Cline")
            self.assertIn("Shop", yearly[1][yheader.index("Notes")])

            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.run()
            self.assertFalse(list(at.exception))
            next(t for t in at.text_input if t.label == "Printed name").set_value("Carl Mulvaney")
            next(t for t in at.text_input if t.label == "Signature").set_value("C. Mulvaney")
            next(b for b in at.button if b.label == "Sign").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Signed WPS training for Carl Mulvaney" in (s.value or "") for s in at.success))
            signed_rows = book.sheets[wps_training.SHEET_TITLE].rows
            carl = signed_rows[1]
            ron = signed_rows[2]
            self.assertEqual(carl[header.index("Printed Name")], "Carl Mulvaney")
            self.assertEqual(carl[header.index("Signature")], "C. Mulvaney")
            self.assertTrue(carl[header.index("Signed At")])
            self.assertEqual(ron[header.index("Signature")], "")
            roster_md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Current", roster_md)
            self.assertIn("#15803d", roster_md)
            self.assertIn("Overdue/Never trained", roster_md)
        finally:
            secrets_singleton._programmatic_secrets = previous


if __name__ == "__main__":
    unittest.main()
