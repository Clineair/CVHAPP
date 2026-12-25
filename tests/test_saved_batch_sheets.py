"""Saved Batch Sheets storage, listing, retrieval, upload, and Drive drop-in."""
import unittest
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import batch_sheet as bs
import saved_batch_sheets as sbs

PT = ZoneInfo("America/Los_Angeles")


class WorksheetNotFound(Exception):
    pass


class Sheet:
    def __init__(self, title):
        self.title = title
        self.rows = []

    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))

    def append_rows(self, rows, value_input_option=None):
        for row in rows:
            self.append_row(row, value_input_option=value_input_option)

    def get_all_values(self):
        return [list(row) for row in self.rows]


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


class BoomBook:
    def worksheet(self, title):
        raise RuntimeError("sheets unavailable")

    def add_worksheet(self, title, rows, cols):
        raise RuntimeError("sheets unavailable")


class FakeDrive:
    def __init__(self, files=None):
        self.files = {}
        self.folder_id = "folder-1"
        self.url = "https://drive.google.com/drive/folders/folder-1"
        for item in files or []:
            self.files[item["id"]] = dict(item)

    def list_files(self):
        return [
            {
                "id": item["id"],
                "name": item["name"],
                "mimeType": item.get("mimeType") or "application/pdf",
                "modifiedTime": item.get("modifiedTime") or "2026-12-20T18:00:00Z",
            }
            for item in self.files.values()
        ]

    def download(self, file_id):
        item = self.files.get(file_id) or {}
        return item.get("data") or b""

    def upload(self, filename, data, mime_type):
        file_id = "up-" + str(len(self.files) + 1)
        self.files[file_id] = {
            "id": file_id,
            "name": filename,
            "mimeType": mime_type,
            "data": bytes(data or b""),
            "modifiedTime": "2026-12-25T20:00:00Z",
        }
        return {"id": file_id, "name": filename}


def _jobs():
    return [
        bs.JobInput(
            job_number="1",
            customer="Robert Schnebly",
            acres=Decimal("91"),
            gpa=Decimal("4"),
            products=[],
        ),
        bs.JobInput(
            job_number="2",
            customer="Tyler Deaton",
            acres=Decimal("84"),
            gpa=Decimal("4"),
            products=[],
        ),
    ]


class StorageTests(unittest.TestCase):
    def test_generated_sheet_saves_metadata_html_and_pdf(self):
        book = Book()
        when = datetime(2026, 12, 25, 11, 4, 5, tzinfo=PT)
        html = "<html>Batch 85 sheet</html>"
        pdf = b"%PDF-1.4 saved"
        compliance = bs.ComplianceInfo(
            status=bs.COMPLIANCE_COMPLIANT,
            date_checked="2026-12-25",
            esa_pula="No active PULA restrictions",
            source=bs.COMPLIANCE_SOURCE_DEFAULT,
        )
        record = sbs.save_generated_sheet(
            book, html, pdf,
            batch_number="85",
            mixtruck="Heli4",
            aircraft="Robinson R44 N893PC",
            driver="Ron Cline",
            jobs=_jobs(),
            compliance=compliance,
            file_stem="Mixtruck_Heli4_N893PC_Batch_85",
            when=when,
        )
        self.assertEqual(record["Batch Number"], "85")
        self.assertEqual(record["Mixtruck"], "Heli4")
        self.assertEqual(record["Aircraft Tail"], "N893PC")
        self.assertEqual(record["Driver"], "Ron Cline")
        self.assertEqual(record["Customers"], "Robert Schnebly, Tyler Deaton")
        self.assertEqual(record["Total Acres"], "175")
        self.assertIn("Compliant", record["Compliance"])
        self.assertIn("2026-12-25 11:04:05", record["Saved At"])
        self.assertTrue(record["Saved At"].endswith("PST") or record["Saved At"].endswith("PDT") or "PT" in record["Saved At"])
        self.assertIn(sbs.INDEX_SHEET, book.added)
        self.assertIn(sbs.FILES_SHEET, book.added)
        loaded = sbs.retrieve_saved_sheet(record, spreadsheet=book)
        self.assertEqual(loaded["html"], html)
        self.assertEqual(loaded["pdf"], pdf)

    def test_large_html_is_split_across_cells_and_round_trips(self):
        book = Book()
        html = "<html>" + "".join("job-%s-acres-%s;" % (i, i * 3) for i in range(20000)) + "</html>"
        self.assertGreater(len(sbs.compress_payload(html.encode("utf-8"))), sbs.CHUNK_CHARS)
        record = sbs.save_generated_sheet(book, html, b"", batch_number="90", jobs=_jobs())
        files = book.tabs[sbs.FILES_SHEET].rows
        html_chunks = [row for row in files[1:] if row[1] == "html"]
        self.assertGreater(len(html_chunks), 1)
        self.assertTrue(all(len(row[4]) <= sbs.CHUNK_CHARS for row in html_chunks))
        loaded = sbs.retrieve_saved_sheet(record, spreadsheet=book)
        self.assertEqual(loaded["html"], html)

    def test_list_is_newest_first_and_search_filters(self):
        book = Book()
        older = datetime(2026, 12, 20, 8, 0, tzinfo=PT)
        newer = datetime(2026, 12, 25, 9, 30, tzinfo=PT)
        sbs.save_generated_sheet(
            book, "<html>old</html>", b"%PDF-old",
            batch_number="80", mixtruck="Heli2", driver="Barry Markham",
            jobs=_jobs()[:1], when=older,
        )
        sbs.save_generated_sheet(
            book, "<html>new</html>", b"%PDF-new",
            batch_number="85", mixtruck="Heli4", driver="Ron Cline",
            jobs=_jobs(), when=newer,
        )
        listed = sbs.list_saved_sheets(book)
        self.assertEqual([row["Batch Number"] for row in listed], ["85", "80"])
        found = sbs.list_saved_sheets(book, query="Barry")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["Batch Number"], "80")
        growers = sbs.list_saved_sheets(book, query="Schnebly")
        self.assertEqual({row["Batch Number"] for row in growers}, {"80", "85"})

    def test_upload_pdf_with_optional_fields(self):
        book = Book()
        pdf = b"%PDF-1.4 washington bulb"
        record = sbs.save_uploaded_pdf(
            book, pdf,
            filename="Washington_Bulb_compliant.pdf",
            label="Washington Bulb compliant",
            batch_number="86",
            mixtruck="Heli4",
            driver="Barry Markham",
            when=datetime(2026, 12, 25, 12, 0, tzinfo=PT),
        )
        self.assertEqual(record["Source"], sbs.SOURCE_UPLOADED)
        self.assertEqual(record["Label"], "Washington Bulb compliant")
        self.assertEqual(record["Batch Number"], "86")
        loaded = sbs.retrieve_saved_sheet(record, spreadsheet=book)
        self.assertEqual(loaded["pdf"], pdf)
        self.assertEqual(loaded["html"], "")

    def test_upload_rejects_non_pdf(self):
        with self.assertRaises(ValueError):
            sbs.save_uploaded_pdf(Book(), b"not a pdf", filename="sheet.txt")

    def test_drive_folder_pdf_is_listed_and_opened(self):
        book = Book()
        drive = FakeDrive([
            {
                "id": "drop-1",
                "name": "Mixtruck_Heli4_N893PC_Batch_86.pdf",
                "mimeType": "application/pdf",
                "modifiedTime": "2026-12-24T20:15:00Z",
                "data": b"%PDF-1.4 dropped",
            }
        ])
        listed = sbs.list_saved_sheets(book, drive=drive)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["Source"], sbs.SOURCE_DRIVE)
        self.assertEqual(listed[0]["Batch Number"], "86")
        self.assertEqual(listed[0]["Mixtruck"], "Heli4")
        self.assertEqual(listed[0]["Aircraft Tail"], "N893PC")
        loaded = sbs.retrieve_saved_sheet(listed[0], spreadsheet=book, drive=drive)
        self.assertEqual(loaded["pdf"], b"%PDF-1.4 dropped")

    def test_generated_drive_copy_is_not_listed_twice(self):
        book = Book()
        drive = FakeDrive()
        record = sbs.save_generated_sheet(
            book, "<html>sheet</html>", b"%PDF-1.4 gen",
            batch_number="85", file_stem="Mixtruck_Heli4_N893PC_Batch_85",
            drive=drive,
        )
        self.assertTrue(record["Drive PDF ID"])
        listed = sbs.list_saved_sheets(book, drive=drive)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["Sheet ID"], record["Sheet ID"])

    def test_save_failure_is_non_blocking(self):
        record, warning = sbs.try_save_generated_sheet(
            BoomBook(), "<html>sheet</html>", b"%PDF-1.4",
            batch_number="85",
        )
        self.assertIsNone(record)
        self.assertEqual(warning, sbs.SAVE_FAILED_WARNING)

    def test_drive_save_still_keeps_the_sheet_when_spreadsheet_fails(self):
        drive = FakeDrive()
        record, warning = sbs.try_save_generated_sheet(
            BoomBook(), "<html>sheet</html>", b"%PDF-1.4 drive",
            batch_number="85",
            file_stem="Mixtruck_Heli4_N893PC_Batch_85",
            drive=drive,
        )
        self.assertIsNotNone(record)
        self.assertTrue(record["Drive PDF ID"])
        listed = sbs.list_saved_sheets(None, drive=drive)
        self.assertEqual(len(listed), 1)
        loaded = sbs.retrieve_saved_sheet(listed[0], spreadsheet=None, drive=drive)
        self.assertEqual(loaded["pdf"], b"%PDF-1.4 drive")
        self.assertIn("spreadsheet", warning.casefold())

    def test_list_without_storage_is_empty(self):
        self.assertEqual(sbs.list_saved_sheets(None), [])

    def test_summary_label_includes_helpful_fields(self):
        label = sbs.summary_label({
            "Batch Number": "85",
            "Mixtruck": "Heli4",
            "Aircraft Tail": "N893PC",
            "Driver": "Ron Cline",
            "Customers": "Robert Schnebly",
            "Total Acres": "91",
            "Saved At": "2026-12-25 11:04:05 PST",
        })
        self.assertIn("Batch 85", label)
        self.assertIn("Heli4", label)
        self.assertIn("Ron Cline", label)
        self.assertIn("91 acres", label)


GENERATE_SAVE_APP = """
import streamlit as st
import batch_sheet as bs

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self, title):
        self.title = title
        self.rows = []
    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))
    def append_rows(self, rows, value_input_option=None):
        for row in rows:
            self.append_row(row)
    def get_all_values(self):
        return [list(row) for row in self.rows]

class Book:
    def __init__(self):
        self.tabs = {}
    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]
    def add_worksheet(self, title, rows, cols):
        sheet = Sheet(title)
        self.tabs[title] = sheet
        return sheet

if "book" not in st.session_state:
    st.session_state["book"] = Book()
if not st.session_state.get("_seeded"):
    st.session_state["batch_sheet_jobs"] = [{
        "job_number": "1",
        "display_name": "Washington Bulb Co.",
        "customer": "Washington Bulb Co.",
        "acres": "40",
        "gpa": "5",
        "products_text": "Stinger (2 flozs); Preference (2 flozs)",
        "fields_text": "1",
        "crop": "Tulips",
        "pest": "Weeds",
    }]
    st.session_state["batch_sheet_active_number"] = "9"
    st.session_state["batch_sheet_form_number"] = "9"
    st.session_state["_seeded"] = True
bs.render_batch_sheet_panel(
    "Heli4", "N893PC", "Ron Cline",
    spreadsheet_fn=lambda: st.session_state["book"],
)
"""

GENERATE_SAVE_FAIL_APP = """
import streamlit as st
import batch_sheet as bs

class Boom:
    def worksheet(self, title):
        raise RuntimeError("sheets unavailable")
    def add_worksheet(self, title, rows, cols):
        raise RuntimeError("sheets unavailable")

if not st.session_state.get("_seeded"):
    st.session_state["batch_sheet_jobs"] = [{
        "job_number": "1",
        "display_name": "Washington Bulb Co.",
        "customer": "Washington Bulb Co.",
        "acres": "40",
        "gpa": "5",
        "products_text": "Stinger (2 flozs); Preference (2 flozs)",
        "fields_text": "1",
        "crop": "Tulips",
        "pest": "Weeds",
    }]
    st.session_state["batch_sheet_active_number"] = "9"
    st.session_state["batch_sheet_form_number"] = "9"
    st.session_state["_seeded"] = True
bs.render_batch_sheet_panel(
    "Heli4", "N893PC", "Ron Cline",
    spreadsheet_fn=lambda: Boom(),
)
"""

SAVED_VIEW_APP = """
import streamlit as st
import saved_batch_sheets as sbs

class WorksheetNotFound(Exception):
    pass

class Sheet:
    def __init__(self, title):
        self.title = title
        self.rows = []
    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))
    def append_rows(self, rows, value_input_option=None):
        for row in rows:
            self.append_row(row)
    def get_all_values(self):
        return [list(row) for row in self.rows]

class Book:
    def __init__(self):
        self.tabs = {}
    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]
    def add_worksheet(self, title, rows, cols):
        sheet = Sheet(title)
        self.tabs[title] = sheet
        return sheet

class FakeDrive:
    def __init__(self):
        self.files = {
            "drop-9": {
                "id": "drop-9",
                "name": "Washington_Bulb_chat.pdf",
                "mimeType": "application/pdf",
                "data": b"%PDF-1.4 chat",
                "modifiedTime": "2026-12-26T01:00:00Z",
            }
        }
    def list_files(self):
        return list(self.files.values())
    def download(self, file_id):
        return (self.files.get(file_id) or {}).get("data") or b""
    def upload(self, filename, data, mime_type):
        return {"id": "x"}

if "book" not in st.session_state:
    book = Book()
    sbs.save_generated_sheet(
        book, "<html><body>Saved batch 85</body></html>", b"%PDF-1.4 saved-view",
        batch_number="85", mixtruck="Heli4", aircraft="N893PC", driver="Ron Cline",
        file_stem="Mixtruck_Heli4_N893PC_Batch_85",
    )
    st.session_state["book"] = book
    st.session_state["drive"] = FakeDrive()
sbs.render_saved_batch_sheets(
    spreadsheet_fn=lambda: st.session_state["book"],
    drive=st.session_state["drive"],
    drivers=["Ron Cline"],
)
"""


class PanelAndViewTests(unittest.TestCase):
    def test_generate_saves_the_sheet_and_still_offers_downloads(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(GENERATE_SAVE_APP, default_timeout=60).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        at.button(key="batch_sheet_generate").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(at.session_state.get("batch_sheet_last_html"))
        book = at.session_state["book"]
        listed = sbs.list_saved_sheets(book)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["Batch Number"], "9")
        self.assertEqual(listed[0]["Driver"], "Ron Cline")
        loaded = sbs.retrieve_saved_sheet(listed[0], spreadsheet=book)
        self.assertIn("Washington Bulb", loaded["html"])
        self.assertTrue(any(widget.label == "Download HTML" for widget in at.download_button))

    def test_generate_still_works_when_save_fails(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(GENERATE_SAVE_FAIL_APP, default_timeout=60).run()
        at.button(key="batch_sheet_generate").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(at.session_state.get("batch_sheet_last_html"))
        self.assertTrue(any(sbs.SAVE_FAILED_WARNING in (item.value or "") for item in at.warning))
        self.assertTrue(any(widget.label == "Download HTML" for widget in at.download_button))

    def test_saved_view_lists_generated_and_drive_pdfs(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(SAVED_VIEW_APP, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("Saved Batch Sheets" in (item.value or "") for item in at.title))
        labels = []
        for widget in at.selectbox:
            if widget.label == "Saved sheets":
                labels = list(widget.options)
        joined = " ".join(labels)
        self.assertIn("Batch 85", joined)
        self.assertIn("Washington_Bulb_chat", joined)
        self.assertTrue(any(widget.label == "Save uploaded PDF" for widget in at.button))

    def test_missing_spreadsheet_shows_a_plain_warning(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(
            """
import saved_batch_sheets as sbs

def boom():
    raise RuntimeError("No secrets found. Valid paths for a secrets.toml file")

sbs.render_saved_batch_sheets(spreadsheet_fn=boom, drive=None)
""",
            default_timeout=30,
        ).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        warnings = " ".join(item.value or "" for item in at.warning)
        self.assertIn(sbs.SHEET_UNAVAILABLE_WARNING, warnings)
        self.assertNotIn("secrets.toml", warnings)
