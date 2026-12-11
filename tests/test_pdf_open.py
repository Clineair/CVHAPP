"""PDF links must leave the CVHAPP page in place on an iPhone.

Safari and a Home Screen icon (standalone, no back button) replace the
page when a PDF download is followed in the same view. The link has to
open a new tab instead, and Home must not wipe the generated batch.
"""
import unittest

import pdf_open


class PdfOpenTests(unittest.TestCase):
    def test_link_opens_a_new_tab_and_does_not_download_in_place(self):
        name = "Mixtruck_Heli4_N893PC_Batch_85.pdf"
        markup = pdf_open.pdf_link_markup(b"%PDF-1.4 batch", name)
        self.assertIn('target="_blank"', markup)
        self.assertIn('rel="noopener noreferrer"', markup)
        self.assertIn("data:application/pdf;base64,", markup)
        self.assertIn('title="' + name + '"', markup)
        self.assertNotIn("download=", markup)
        self.assertIn("Download PDF", markup)
        self.assertTrue(markup.startswith("<a "))
        page = pdf_open.pdf_blob_page(b"%PDF-1.4 sample", name, "Print Flight and Duty Report")
        self.assertIn("window.open(url, '_blank')", page)
        self.assertIn("Print Flight and Duty Report", page)
        self.assertNotIn("/media/", page)
        self.assertNotIn("File not found", page)
        self.assertNotIn("download=", page)
        self.assertEqual(
            pdf_open.PDF_NEW_TAB_HINT,
            "Opens in a new tab. Tap Done or close to return.",
        )
        self.assertEqual(
            pdf_open.PDF_OPEN_HINT,
            "Opens in a new tab. Swipe or tap Done to return.",
        )

    def test_home_keeps_the_generated_batch(self):
        state = {
            "current_mode": "Pilot",
            "selected_heli": "Heli4",
            "batch_sheet_show_output": True,
            "batch_sheet_jobs": [{"job_number": "1001"}],
            "batch_sheet_last_pdf": b"%PDF-1.4 batch",
            "batch_sheet_last_name": "Mixtruck_Heli4_N893PC_Batch_85",
        }
        pdf_open.apply_home(state)
        self.assertEqual(state["current_mode"], "Pilot")
        self.assertIsNone(state["selected_heli"])
        self.assertTrue(state["batch_sheet_show_output"])
        self.assertEqual(state["batch_sheet_jobs"][0]["job_number"], "1001")
        self.assertEqual(state["batch_sheet_last_pdf"], b"%PDF-1.4 batch")
        self.assertEqual(state["batch_sheet_last_name"], "Mixtruck_Heli4_N893PC_Batch_85")


if __name__ == "__main__":
    unittest.main()
