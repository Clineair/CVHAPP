"""Persistent Saved Batch Sheets history for pilots, drivers, and Ron.

Generated sheets, uploaded PDFs, and files dropped into the Drive folder
are listed together. Storage uses the same Google spreadsheet as FRAT and
inventory (frat_sheet_id / CVH FRAT Log) and the same service account.
HTML and PDF bytes are gzip-compressed and split across sheet cells so a
sheet with the logo still fits Google's 50,000-character cell limit.

A Drive folder named CVH Saved Batch Sheets is created when the service
account can use Drive. PDFs placed in that folder show up in the list
even when they were never saved from CVHAPP. Drive is optional: Sheets
alone is enough to save, list, and reopen a sheet.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import quote
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

INDEX_SHEET = "Batch_Sheets"
FILES_SHEET = "Batch_Sheet_Files"
DRIVE_FOLDER_NAME = "CVH Saved Batch Sheets"
# Documented CVH Receipts folder. Used only to place the batch-sheet folder
# beside a Drive folder the company already shares, when that folder is visible.
RECEIPTS_FOLDER_ID = "1rbnnAFHWNWbN3I_9WL25sm_5RVDnZ-dO"
DEFAULT_SHEET_ID = "1lLDnTMbyZ0JPs8m9I41MX6KsTMCZX8Gl7mVGN92M4E4"
CHUNK_CHARS = 40000
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
SAVE_FAILED_WARNING = (
    "The batch sheet was generated, but it could not be saved to Saved Batch Sheets. "
    "Download it now. You can try generating again later."
)
LIST_FAILED_WARNING = "Saved Batch Sheets could not be loaded right now."
SHEET_UNAVAILABLE_WARNING = (
    "Saved Batch Sheets could not open the CVH spreadsheet. "
    "Try again after Google Sheets is connected."
)
FOLDER_UNAVAILABLE_NOTE = (
    "The Drive folder for dropped-in PDFs is not available. "
    "Sheets saved from CVHAPP and uploads still appear here."
)

INDEX_COLUMNS = (
    "Saved At",
    "Sheet ID",
    "Source",
    "Label",
    "Batch Number",
    "Mixtruck",
    "Aircraft Tail",
    "Driver",
    "Customers",
    "Total Acres",
    "Compliance",
    "File Stem",
    "Has HTML",
    "Has PDF",
    "HTML SHA256",
    "PDF SHA256",
    "Drive PDF ID",
    "Drive HTML ID",
    "File Name",
)
FILES_COLUMNS = (
    "Sheet ID",
    "Kind",
    "Chunk Index",
    "Chunk Count",
    "Data",
)

SOURCE_GENERATED = "generated"
SOURCE_UPLOADED = "uploaded"
SOURCE_DRIVE = "drive"


class WorksheetNotFound(Exception):
    pass


def pacific_now(when=None):
    if when is None:
        return datetime.now(PACIFIC)
    if when.tzinfo is None:
        return when.replace(tzinfo=PACIFIC)
    return when.astimezone(PACIFIC)


def format_saved_at(when=None):
    when = pacific_now(when)
    return when.strftime("%Y-%m-%d %H:%M:%S ") + (when.tzname() or "PT")


def new_sheet_id(when=None):
    when = pacific_now(when)
    return "BS-" + when.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]


def _cell(value):
    if value is None:
        return ""
    return str(value).strip()


def _sha256(data):
    if not data:
        return ""
    return hashlib.sha256(data).hexdigest()


def compress_payload(data):
    raw = data if isinstance(data, (bytes, bytearray)) else str(data or "").encode("utf-8")
    return base64.b64encode(gzip.compress(bytes(raw), compresslevel=9)).decode("ascii")


def decompress_payload(text, as_bytes=False):
    blob = gzip.decompress(base64.b64decode(str(text or "").encode("ascii")))
    return blob if as_bytes else blob.decode("utf-8")


def split_chunks(text, size=CHUNK_CHARS):
    payload = str(text or "")
    if not payload:
        return [""]
    return [payload[i:i + size] for i in range(0, len(payload), size)]


def join_chunks(chunks):
    return "".join(chunks or [])


def customers_from_jobs(jobs):
    names = []
    seen = set()
    for job in jobs or []:
        if hasattr(job, "customer"):
            name = _cell(job.customer)
        elif isinstance(job, dict):
            name = _cell(job.get("customer") or job.get("grower") or job.get("display_name"))
        else:
            name = ""
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            names.append(name)
    return names


def total_acres_from_jobs(jobs):
    total = Decimal("0")
    for job in jobs or []:
        raw = job.acres if hasattr(job, "acres") else (job.get("acres") if isinstance(job, dict) else 0)
        try:
            total += Decimal(str(raw or "0"))
        except (InvalidOperation, ValueError, TypeError):
            continue
    text = format(total.normalize(), "f") if total == total.to_integral() else format(total, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def compliance_text(compliance):
    if compliance is None:
        return ""
    if isinstance(compliance, str):
        return _cell(compliance)
    status = _cell(getattr(compliance, "status", None) or (compliance.get("status") if isinstance(compliance, dict) else ""))
    if not status or status.casefold() in {"omit", "not checked", "not checked / omit"}:
        return ""
    bits = [status]
    date_checked = _cell(getattr(compliance, "date_checked", None) or (compliance.get("date_checked") if isinstance(compliance, dict) else ""))
    esa = _cell(getattr(compliance, "esa_pula", None) or (compliance.get("esa_pula") if isinstance(compliance, dict) else ""))
    source = _cell(getattr(compliance, "source", None) or (compliance.get("source") if isinstance(compliance, dict) else ""))
    note = _cell(getattr(compliance, "note", None) or (compliance.get("note") if isinstance(compliance, dict) else ""))
    if date_checked:
        bits.append("Checked " + date_checked)
    if esa:
        bits.append("ESA/PULA: " + esa)
    if source:
        bits.append("Source: " + source)
    if note:
        bits.append(note)
    return " · ".join(bits)


def summary_label(record):
    record = record or {}
    bits = []
    batch = _cell(record.get("Batch Number"))
    label = _cell(record.get("Label"))
    if batch:
        bits.append("Batch " + batch)
    elif label:
        bits.append(label)
    mixtruck = _cell(record.get("Mixtruck"))
    tail = _cell(record.get("Aircraft Tail"))
    driver = _cell(record.get("Driver"))
    if mixtruck:
        bits.append(mixtruck)
    if tail:
        bits.append(tail)
    if driver:
        bits.append(driver)
    customers = _cell(record.get("Customers"))
    acres = _cell(record.get("Total Acres"))
    if customers:
        bits.append(customers)
    if acres:
        bits.append(acres + " acres")
    saved = _cell(record.get("Saved At"))
    if saved:
        bits.append(saved)
    if not bits:
        bits.append(_cell(record.get("File Name")) or "Batch sheet")
    return " · ".join(bits)


def record_matches_query(record, query):
    needle = _cell(query).casefold()
    if not needle:
        return True
    hay = " ".join(_cell(record.get(col)) for col in INDEX_COLUMNS).casefold()
    hay += " " + _cell(record.get("File Name")).casefold()
    hay += " " + summary_label(record).casefold()
    return needle in hay


def parse_drop_in_name(filename):
    """Pull mixtruck, tail, and batch number out of a CVHAPP file name when present."""
    name = _cell(filename)
    stem = re.sub(r"\.(pdf|html?)$", "", name, flags=re.I)
    found = {
        "Label": stem or name or "Batch sheet",
        "Batch Number": "",
        "Mixtruck": "",
        "Aircraft Tail": "",
        "Driver": "",
        "File Name": name,
    }
    match = re.search(
        r"Mixtruck[_-]+(?P<truck>Heli[234])[_-]+(?P<tail>N[0-9A-Z]+)[_-]+Batch[_-]+(?P<batch>[A-Za-z0-9._-]+)",
        stem,
        flags=re.I,
    )
    if match:
        found["Mixtruck"] = match.group("truck")
        found["Aircraft Tail"] = match.group("tail").upper()
        found["Batch Number"] = match.group("batch")
        found["Label"] = "Batch " + found["Batch Number"]
        return found
    batch = re.search(r"\b(?:batch)[_-]?([A-Za-z0-9._-]+)", stem, flags=re.I)
    if batch:
        found["Batch Number"] = batch.group(1)
    truck = re.search(r"\b(Heli[234])\b", stem, flags=re.I)
    if truck:
        found["Mixtruck"] = truck.group(1)
    tail = re.search(r"\b(N[0-9A-Z]+)\b", stem, flags=re.I)
    if tail:
        found["Aircraft Tail"] = tail.group(1).upper()
    return found


def is_pdf_bytes(data):
    return bytes(data or b"").lstrip().startswith(b"%PDF")


def _worksheet(spreadsheet, title):
    try:
        return spreadsheet.worksheet(title)
    except Exception as exc:
        if exc.__class__.__name__ in {"WorksheetNotFound", "WorksheetNotFound"} or "not found" in str(exc).lower():
            return None
        if isinstance(exc, WorksheetNotFound):
            return None
        # Fake books and gspread both raise when the tab is missing.
        if exc.__class__.__name__.endswith("NotFound") or "WorksheetNotFound" in type(exc).__name__:
            return None
        raise


def _ensure_tab(spreadsheet, title, columns):
    ws = _worksheet(spreadsheet, title)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=title, rows=500, cols=max(len(columns), 8))
        created = True
    values = ws.get_all_values() if hasattr(ws, "get_all_values") else []
    if not values:
        ws.append_row(list(columns), value_input_option="RAW")
    return ws, created


def _header_map(header, columns):
    names = [_cell(item) for item in (header or [])]
    if not any(names):
        names = list(columns)
    return names


def _row_to_record(header, row):
    record = {}
    for idx, col in enumerate(header):
        if not col:
            continue
        record[col] = _cell(row[idx]) if idx < len(row) else ""
    return record


def _record_to_row(header, record):
    return [_cell(record.get(col)) for col in header]


def load_index_records(spreadsheet):
    if spreadsheet is None:
        return []
    ws = _worksheet(spreadsheet, INDEX_SHEET)
    if ws is None:
        return []
    values = ws.get_all_values() or []
    if not values:
        return []
    header = _header_map(values[0], INDEX_COLUMNS)
    records = []
    for row in values[1:]:
        record = _row_to_record(header, row)
        if _cell(record.get("Sheet ID")):
            records.append(record)
    return records


def _append_index(spreadsheet, record):
    ws, _created = _ensure_tab(spreadsheet, INDEX_SHEET, INDEX_COLUMNS)
    header = _header_map((ws.get_all_values() or [[]])[0], INDEX_COLUMNS)
    ws.append_row(_record_to_row(header, record), value_input_option="RAW")


def _append_file_chunks(spreadsheet, sheet_id, kind, payload_text):
    ws, _created = _ensure_tab(spreadsheet, FILES_SHEET, FILES_COLUMNS)
    chunks = split_chunks(payload_text)
    rows = []
    for index, chunk in enumerate(chunks):
        rows.append([sheet_id, kind, str(index), str(len(chunks)), chunk])
    if hasattr(ws, "append_rows"):
        ws.append_rows(rows, value_input_option="RAW")
    else:
        for row in rows:
            ws.append_row(row, value_input_option="RAW")


def load_file_payload(spreadsheet, sheet_id, kind, as_bytes=False):
    if spreadsheet is None or not sheet_id:
        return b"" if as_bytes else ""
    ws = _worksheet(spreadsheet, FILES_SHEET)
    if ws is None:
        return b"" if as_bytes else ""
    values = ws.get_all_values() or []
    if not values:
        return b"" if as_bytes else ""
    header = _header_map(values[0], FILES_COLUMNS)
    pieces = []
    for row in values[1:]:
        record = _row_to_record(header, row)
        if _cell(record.get("Sheet ID")) != sheet_id:
            continue
        if _cell(record.get("Kind")).casefold() != kind.casefold():
            continue
        try:
            index = int(record.get("Chunk Index") or 0)
        except ValueError:
            index = 0
        pieces.append((index, record.get("Data") or ""))
    if not pieces:
        return b"" if as_bytes else ""
    pieces.sort(key=lambda item: item[0])
    text = join_chunks([item[1] for item in pieces])
    return decompress_payload(text, as_bytes=as_bytes)


def _sort_key(record):
    saved = _cell(record.get("Saved At"))
    return saved


def list_saved_sheets(spreadsheet=None, drive=None, query=""):
    """Newest first. Drive-folder PDFs that are not already indexed are included."""
    records = []
    seen_drive_ids = set()
    if spreadsheet is not None:
        for record in load_index_records(spreadsheet):
            records.append(record)
            for key in ("Drive PDF ID", "Drive HTML ID"):
                ident = _cell(record.get(key))
                if ident:
                    seen_drive_ids.add(ident)
    folder_files = []
    if drive is not None:
        folder_files = list(drive.list_files() or [])
    pending = {}
    for item in folder_files:
        file_id = _cell(item.get("id"))
        name = _cell(item.get("name"))
        mime = _cell(item.get("mimeType")).lower()
        if not file_id or file_id in seen_drive_ids:
            continue
        lower = name.casefold()
        is_pdf = mime == "application/pdf" or lower.endswith(".pdf")
        is_html = mime in {"text/html", "application/xhtml+xml"} or lower.endswith(".html") or lower.endswith(".htm")
        if not is_pdf and not is_html:
            continue
        stem = re.sub(r"\.(pdf|html?)$", "", name, flags=re.I)
        bucket = pending.setdefault(stem.casefold() or file_id, {"stem": stem, "items": []})
        bucket["items"].append((item, is_pdf, is_html, file_id, name))
        seen_drive_ids.add(file_id)
    for bucket in pending.values():
        pdf_id = ""
        html_id = ""
        name = ""
        saved = ""
        for item, is_pdf, is_html, file_id, file_name in bucket["items"]:
            name = name or file_name
            saved = saved or _drive_time_to_pacific(item.get("modifiedTime") or item.get("createdTime"))
            if is_pdf:
                pdf_id = file_id
                name = file_name
            if is_html:
                html_id = file_id
        parsed = parse_drop_in_name(name or bucket["stem"])
        record = {col: "" for col in INDEX_COLUMNS}
        record.update(parsed)
        record["Saved At"] = saved
        record["Sheet ID"] = "drive:" + (pdf_id or html_id)
        record["Source"] = SOURCE_DRIVE
        record["Has HTML"] = "Yes" if html_id else ""
        record["Has PDF"] = "Yes" if pdf_id else ""
        record["Drive PDF ID"] = pdf_id
        record["Drive HTML ID"] = html_id
        record["File Stem"] = bucket["stem"]
        records.append(record)
    records.sort(key=_sort_key, reverse=True)
    return [record for record in records if record_matches_query(record, query)]


def _drive_time_to_pacific(value):
    text = _cell(value)
    if not text:
        return format_saved_at()
    try:
        cleaned = text.replace("Z", "+00:00")
        when = datetime.fromisoformat(cleaned)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return format_saved_at(when)
    except ValueError:
        return text


def retrieve_saved_sheet(record, spreadsheet=None, drive=None):
    """Return html text, pdf bytes, and the record. Missing parts stay empty."""
    record = dict(record or {})
    sheet_id = _cell(record.get("Sheet ID"))
    html = ""
    pdf = b""
    if sheet_id and not sheet_id.startswith("drive:") and spreadsheet is not None:
        if _cell(record.get("Has HTML")).casefold() in {"yes", "true", "1"} or not record.get("Has HTML"):
            try:
                html = load_file_payload(spreadsheet, sheet_id, "html", as_bytes=False) or ""
            except Exception:
                html = ""
        if _cell(record.get("Has PDF")).casefold() in {"yes", "true", "1"} or not record.get("Has PDF"):
            try:
                pdf = load_file_payload(spreadsheet, sheet_id, "pdf", as_bytes=True) or b""
            except Exception:
                pdf = b""
    if drive is not None:
        if not pdf and _cell(record.get("Drive PDF ID")):
            pdf = drive.download(_cell(record.get("Drive PDF ID"))) or b""
        if not html and _cell(record.get("Drive HTML ID")):
            raw = drive.download(_cell(record.get("Drive HTML ID"))) or b""
            html = raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw or "")
    return {"record": record, "html": html or "", "pdf": pdf or b""}


def _drive_upload(drive, filename, data, mime):
    if drive is None or not data:
        return ""
    uploaded = drive.upload(filename, data, mime)
    if isinstance(uploaded, dict):
        return _cell(uploaded.get("id"))
    return _cell(uploaded)


def save_generated_sheet(
    spreadsheet,
    html,
    pdf_bytes=b"",
    *,
    batch_number="",
    mixtruck="",
    aircraft="",
    driver="",
    jobs=None,
    compliance=None,
    file_stem="",
    drive=None,
    when=None,
):
    html = html or ""
    pdf_bytes = bytes(pdf_bytes or b"")
    if not html and not pdf_bytes:
        raise ValueError("Nothing to save")
    when = pacific_now(when)
    sheet_id = new_sheet_id(when)
    tail = _cell(aircraft)
    match = re.search(r"\bN[0-9A-Z]+\b", tail.upper())
    if match:
        tail = match.group(0)
    customers = customers_from_jobs(jobs)
    stem = _cell(file_stem) or ("Batch_" + (_cell(batch_number) or "sheet"))
    drive_pdf_id = ""
    drive_html_id = ""
    drive_error = ""
    if drive is not None:
        try:
            if pdf_bytes:
                drive_pdf_id = _drive_upload(drive, stem + ".pdf", pdf_bytes, "application/pdf")
            if html:
                drive_html_id = _drive_upload(drive, stem + ".html", html.encode("utf-8"), "text/html")
        except Exception as exc:
            drive_error = str(exc) or exc.__class__.__name__
    record = {
        "Saved At": format_saved_at(when),
        "Sheet ID": sheet_id,
        "Source": SOURCE_GENERATED,
        "Label": "Batch " + _cell(batch_number) if _cell(batch_number) else stem,
        "Batch Number": _cell(batch_number),
        "Mixtruck": _cell(mixtruck),
        "Aircraft Tail": tail,
        "Driver": _cell(driver),
        "Customers": ", ".join(customers),
        "Total Acres": total_acres_from_jobs(jobs),
        "Compliance": compliance_text(compliance),
        "File Stem": stem,
        "Has HTML": "Yes" if html else "",
        "Has PDF": "Yes" if pdf_bytes else "",
        "HTML SHA256": _sha256(html.encode("utf-8") if html else b""),
        "PDF SHA256": _sha256(pdf_bytes),
        "Drive PDF ID": drive_pdf_id,
        "Drive HTML ID": drive_html_id,
        "File Name": stem + (".pdf" if pdf_bytes else ".html"),
    }
    sheets_error = ""
    if spreadsheet is not None:
        try:
            if html:
                _append_file_chunks(spreadsheet, sheet_id, "html", compress_payload(html.encode("utf-8")))
            if pdf_bytes:
                _append_file_chunks(spreadsheet, sheet_id, "pdf", compress_payload(pdf_bytes))
            _append_index(spreadsheet, record)
        except Exception as exc:
            sheets_error = str(exc) or exc.__class__.__name__
    elif not drive_pdf_id and not drive_html_id:
        sheets_error = "Spreadsheet is not available"
    if sheets_error and not drive_pdf_id and not drive_html_id:
        raise RuntimeError(sheets_error)
    record["_sheets_error"] = sheets_error
    record["_drive_error"] = drive_error
    return record


def save_uploaded_pdf(
    spreadsheet,
    pdf_bytes,
    *,
    filename="",
    label="",
    batch_number="",
    mixtruck="",
    driver="",
    drive=None,
    when=None,
):
    pdf_bytes = bytes(pdf_bytes or b"")
    if not is_pdf_bytes(pdf_bytes):
        raise ValueError("Upload a PDF batch sheet.")
    if len(pdf_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("That PDF is larger than 15 MB.")
    when = pacific_now(when)
    sheet_id = new_sheet_id(when)
    parsed = parse_drop_in_name(filename or "batch-sheet.pdf")
    batch = _cell(batch_number) or parsed["Batch Number"]
    truck = _cell(mixtruck) or parsed["Mixtruck"]
    title = _cell(label) or (("Batch " + batch) if batch else parsed["Label"])
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", title).strip("_") or "batch_sheet"
    drive_pdf_id = ""
    drive_error = ""
    stored_name = (filename or (stem + ".pdf")).strip() or (stem + ".pdf")
    if not stored_name.lower().endswith(".pdf"):
        stored_name += ".pdf"
    if drive is not None:
        try:
            drive_pdf_id = _drive_upload(drive, stored_name, pdf_bytes, "application/pdf")
        except Exception as exc:
            drive_error = str(exc) or exc.__class__.__name__
    record = {
        "Saved At": format_saved_at(when),
        "Sheet ID": sheet_id,
        "Source": SOURCE_UPLOADED,
        "Label": title,
        "Batch Number": batch,
        "Mixtruck": truck,
        "Aircraft Tail": parsed["Aircraft Tail"],
        "Driver": _cell(driver),
        "Customers": "",
        "Total Acres": "",
        "Compliance": "",
        "File Stem": stem,
        "Has HTML": "",
        "Has PDF": "Yes",
        "HTML SHA256": "",
        "PDF SHA256": _sha256(pdf_bytes),
        "Drive PDF ID": drive_pdf_id,
        "Drive HTML ID": "",
        "File Name": stored_name,
    }
    sheets_error = ""
    if spreadsheet is not None:
        try:
            _append_file_chunks(spreadsheet, sheet_id, "pdf", compress_payload(pdf_bytes))
            _append_index(spreadsheet, record)
        except Exception as exc:
            sheets_error = str(exc) or exc.__class__.__name__
    elif not drive_pdf_id:
        sheets_error = "Spreadsheet is not available"
    if sheets_error and not drive_pdf_id:
        raise RuntimeError(sheets_error)
    record["_sheets_error"] = sheets_error
    record["_drive_error"] = drive_error
    return record


def try_save_generated_sheet(*args, **kwargs):
    """Save a generated sheet. Never raises. Returns (record or None, warning)."""
    try:
        record = save_generated_sheet(*args, **kwargs)
    except Exception:
        return None, SAVE_FAILED_WARNING
    warning = ""
    if record.get("_sheets_error") and (record.get("Drive PDF ID") or record.get("Drive HTML ID")):
        warning = "Saved to the Drive folder. The spreadsheet copy could not be written."
    return record, warning


def try_save_uploaded_pdf(*args, **kwargs):
    try:
        record = save_uploaded_pdf(*args, **kwargs)
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError(str(exc) or "The PDF could not be saved.") from exc
    return record


class DriveFolder:
    """Google Drive folder used for PDF drop-in and a second copy of saved files."""

    def __init__(self, session, folder_id, folder_name=DRIVE_FOLDER_NAME):
        self.session = session
        self.folder_id = folder_id
        self.folder_name = folder_name

    @property
    def url(self):
        if not self.folder_id:
            return ""
        return "https://drive.google.com/drive/folders/" + self.folder_id

    def list_files(self):
        files = []
        token = ""
        while True:
            query = "'" + self.folder_id + "' in parents and trashed = false"
            url = (
                "https://www.googleapis.com/drive/v3/files?q=" + quote(query)
                + "&fields=nextPageToken,files(id,name,mimeType,modifiedTime,createdTime,size)"
                + "&pageSize=100&supportsAllDrives=true&includeItemsFromAllDrives=true"
            )
            if token:
                url += "&pageToken=" + quote(token)
            resp = self.session.get(url, timeout=30)
            resp.raise_for_status()
            payload = resp.json() if hasattr(resp, "json") else {}
            files.extend(payload.get("files") or [])
            token = payload.get("nextPageToken") or ""
            if not token:
                break
        return files

    def download(self, file_id):
        file_id = _cell(file_id)
        if not file_id:
            return b""
        url = (
            "https://www.googleapis.com/drive/v3/files/" + quote(file_id, safe="")
            + "?alt=media&supportsAllDrives=true"
        )
        resp = self.session.get(url, timeout=60)
        resp.raise_for_status()
        return resp.content or b""

    def upload(self, filename, data, mime_type):
        metadata = {"name": filename, "parents": [self.folder_id]}
        boundary = "cvh_batch_" + uuid.uuid4().hex
        body = (
            "--" + boundary + "\r\n"
            "Content-Type: application/json; charset=UTF-8\r\n\r\n"
            + json.dumps(metadata)
            + "\r\n--" + boundary + "\r\n"
            "Content-Type: " + (mime_type or "application/octet-stream") + "\r\n\r\n"
        ).encode("utf-8") + bytes(data or b"") + ("\r\n--" + boundary + "--\r\n").encode("utf-8")
        url = (
            "https://www.googleapis.com/upload/drive/v3/files"
            "?uploadType=multipart&supportsAllDrives=true&fields=id,name,webViewLink"
        )
        resp = self.session.post(
            url,
            data=body,
            headers={"Content-Type": "multipart/related; boundary=" + boundary},
            timeout=60,
        )
        resp.raise_for_status()
        payload = resp.json() if hasattr(resp, "json") else {}
        return payload


def _secret_value(secrets, key, default=""):
    if secrets is None:
        return default
    try:
        if hasattr(secrets, "get"):
            value = secrets.get(key)
        else:
            value = secrets[key]
    except Exception:
        return default
    return _cell(value) or default


def _secret_section(secrets, name):
    if secrets is None:
        return {}
    try:
        section = secrets.get(name) if hasattr(secrets, "get") else secrets[name]
    except Exception:
        return {}
    try:
        return dict(section)
    except Exception:
        return {}


def service_account_info(secrets):
    info = _secret_section(secrets, "gcp_service_account")
    email = _cell(info.get("client_email"))
    key = _cell(info.get("private_key"))
    if not email or not key or "replace-with" in key.lower():
        return {}
    return info


def spreadsheet_id_from_secrets(secrets):
    return _secret_value(secrets, "frat_sheet_id", DEFAULT_SHEET_ID)


def _drive_session(secrets, session=None):
    if session is not None:
        return session
    info = service_account_info(secrets)
    if not info:
        raise RuntimeError("Google Drive service account is not configured")
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.service_account import Credentials

    creds = Credentials.from_service_account_info(info, scopes=[DRIVE_SCOPE])
    return AuthorizedSession(creds)


def _drive_get(session, url):
    resp = session.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json() if hasattr(resp, "json") else {}


def _find_folder_id(session, name=DRIVE_FOLDER_NAME):
    query = (
        "name = '" + name.replace("'", "\\'") + "' and "
        "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    url = (
        "https://www.googleapis.com/drive/v3/files?q=" + quote(query)
        + "&fields=files(id,name)&pageSize=10&supportsAllDrives=true&includeItemsFromAllDrives=true"
    )
    payload = _drive_get(session, url)
    files = payload.get("files") or []
    if files:
        return _cell(files[0].get("id"))
    return ""


def _file_parents(session, file_id):
    if not file_id:
        return []
    url = (
        "https://www.googleapis.com/drive/v3/files/" + quote(file_id, safe="")
        + "?fields=parents&supportsAllDrives=true"
    )
    try:
        payload = _drive_get(session, url)
    except Exception:
        return []
    return [_cell(item) for item in (payload.get("parents") or []) if _cell(item)]


def _create_folder(session, parent_id=""):
    metadata = {"name": DRIVE_FOLDER_NAME, "mimeType": "application/vnd.google-apps.folder"}
    if parent_id:
        metadata["parents"] = [parent_id]
    url = "https://www.googleapis.com/drive/v3/files?supportsAllDrives=true&fields=id,name"
    resp = session.post(url, json=metadata, timeout=30)
    resp.raise_for_status()
    payload = resp.json() if hasattr(resp, "json") else {}
    return _cell(payload.get("id"))


def _copy_spreadsheet_permissions(session, spreadsheet_id, folder_id):
    if not spreadsheet_id or not folder_id:
        return
    url = (
        "https://www.googleapis.com/drive/v3/files/" + quote(spreadsheet_id, safe="")
        + "/permissions?fields=permissions(type,role,emailAddress,domain)&supportsAllDrives=true"
    )
    try:
        payload = _drive_get(session, url)
    except Exception:
        return
    for perm in payload.get("permissions") or []:
        role = _cell(perm.get("role"))
        kind = _cell(perm.get("type"))
        if role in {"owner"} or kind not in {"user", "group", "domain"}:
            continue
        body = {"type": kind, "role": "writer" if role in {"writer", "fileOrganizer", "organizer"} else "reader"}
        if kind in {"user", "group"}:
            email = _cell(perm.get("emailAddress"))
            if not email:
                continue
            body["emailAddress"] = email
        elif kind == "domain":
            domain = _cell(perm.get("domain"))
            if not domain:
                continue
            body["domain"] = domain
        try:
            session.post(
                "https://www.googleapis.com/drive/v3/files/" + quote(folder_id, safe="")
                + "/permissions?supportsAllDrives=true&sendNotificationEmail=false",
                json=body,
                timeout=30,
            )
        except Exception:
            continue


def open_drive_folder(secrets=None, session=None, create=True):
    """Return a DriveFolder, or None when Drive cannot be used."""
    section = _secret_section(secrets, "batch_sheets")
    configured = _cell(section.get("folder_id")) or _secret_value(secrets, "batch_sheets_folder_id")
    client = _drive_session(secrets, session=session)
    folder_id = configured or _find_folder_id(client)
    created = False
    if not folder_id and create:
        parent = ""
        sheet_id = spreadsheet_id_from_secrets(secrets)
        parents = _file_parents(client, sheet_id)
        if parents:
            parent = parents[0]
        if not parent:
            receipt_parents = _file_parents(client, RECEIPTS_FOLDER_ID)
            if receipt_parents:
                parent = receipt_parents[0]
            else:
                # If the receipts folder itself is visible, put the new folder beside it
                # by using the receipts folder as a parent only when that is all we can see.
                try:
                    _drive_get(
                        client,
                        "https://www.googleapis.com/drive/v3/files/"
                        + quote(RECEIPTS_FOLDER_ID, safe="")
                        + "?fields=id&supportsAllDrives=true",
                    )
                    parent = RECEIPTS_FOLDER_ID
                except Exception:
                    parent = ""
        folder_id = _create_folder(client, parent)
        created = bool(folder_id)
        if created:
            _copy_spreadsheet_permissions(client, sheet_id, folder_id)
    if not folder_id:
        return None
    folder = DriveFolder(client, folder_id)
    folder.created = created
    return folder


def try_open_drive_folder(secrets=None, session=None, create=True):
    try:
        return open_drive_folder(secrets=secrets, session=session, create=create)
    except Exception:
        return None


def _open_spreadsheet(spreadsheet_fn):
    if spreadsheet_fn is None:
        return None
    return spreadsheet_fn()


def render_saved_batch_sheets(spreadsheet_fn=None, secrets=None, drivers=None, drive=None):
    """Mobile-friendly history: search, upload, preview, download."""
    import streamlit as st

    st.title("Saved Batch Sheets")
    st.caption(
        "Generated sheets, uploaded PDFs, and files dropped into the "
        + DRIVE_FOLDER_NAME
        + " folder. Newest first."
    )

    spreadsheet = None
    list_error = ""
    try:
        spreadsheet = _open_spreadsheet(spreadsheet_fn)
    except Exception:
        list_error = SHEET_UNAVAILABLE_WARNING

    folder = drive
    folder_note = ""
    if folder is None:
        folder = try_open_drive_folder(secrets=secrets, create=True)
        if folder is None:
            folder_note = FOLDER_UNAVAILABLE_NOTE
    if folder is not None and getattr(folder, "url", ""):
        st.caption("Drive folder: " + folder.url)

    with st.expander("Upload Batch Sheet PDF", expanded=False):
        st.caption("Use this for a sheet made outside CVHAPP, such as a chat PDF.")
        upload = st.file_uploader("Batch sheet PDF", type=["pdf"], key="saved_batch_upload_pdf")
        label = st.text_input("Label (optional)", key="saved_batch_upload_label")
        batch_number = st.text_input("Batch # (optional)", key="saved_batch_upload_batch")
        mixtruck = st.text_input("Mixtruck (optional)", key="saved_batch_upload_mixtruck")
        driver_choices = [""] + list(drivers or [])
        driver = st.selectbox("Driver (optional)", driver_choices, key="saved_batch_upload_driver")
        if st.button("Save uploaded PDF", key="saved_batch_upload_save", use_container_width=True):
            if upload is None:
                st.error("Choose a PDF first.")
            else:
                try:
                    save_uploaded_pdf(
                        spreadsheet,
                        upload.getvalue(),
                        filename=getattr(upload, "name", "") or "batch-sheet.pdf",
                        label=label,
                        batch_number=batch_number,
                        mixtruck=mixtruck,
                        driver=driver,
                        drive=folder,
                    )
                    st.success("PDF saved to Saved Batch Sheets.")
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("The PDF could not be saved. Try again in a minute.")

    query = st.text_input("Search", key="saved_batch_search", placeholder="Batch, driver, grower, mixtruck")
    records = []
    try:
        records = list_saved_sheets(spreadsheet, drive=folder, query=query)
    except Exception:
        list_error = LIST_FAILED_WARNING
    if list_error:
        st.warning(list_error)
    if folder_note:
        st.info(folder_note)
    if not records:
        st.info("No saved batch sheets yet.")
        return

    labels = [summary_label(record) for record in records]
    choice = st.selectbox("Saved sheets", labels, key="saved_batch_choice")
    index = labels.index(choice) if choice in labels else 0
    record = records[index]
    st.markdown("**" + summary_label(record) + "**")
    source = _cell(record.get("Source"))
    if source == SOURCE_DRIVE:
        st.caption("From the Drive folder: " + (_cell(record.get("File Name")) or "PDF"))
    elif source == SOURCE_UPLOADED:
        st.caption("Uploaded PDF")
    compliance = _cell(record.get("Compliance"))
    if compliance:
        st.caption("Compliance: " + compliance)

    try:
        loaded = retrieve_saved_sheet(record, spreadsheet=spreadsheet, drive=folder)
    except Exception:
        st.warning("That sheet could not be opened. Try again in a minute.")
        return
    html = loaded.get("html") or ""
    pdf = loaded.get("pdf") or b""
    stem = _cell(record.get("File Stem")) or "batch_sheet"
    if html:
        st.components.v1.html(html, height=720, scrolling=True)
        st.download_button(
            "Download HTML",
            data=html.encode("utf-8"),
            file_name=stem + ".html",
            mime="text/html",
            key="saved_batch_html_" + _cell(record.get("Sheet ID")),
            use_container_width=True,
        )
    if pdf:
        try:
            import pdf_open
            pdf_open.show_sheet_pdf(pdf, stem + ".pdf", key="saved_batch_pdf_" + _cell(record.get("Sheet ID")))
        except Exception:
            st.download_button(
                "Download PDF",
                data=pdf,
                file_name=stem + ".pdf",
                mime="application/pdf",
                key="saved_batch_pdf_fallback_" + _cell(record.get("Sheet ID")),
                use_container_width=True,
            )
    elif not html:
        st.warning("This saved sheet has no HTML or PDF to open.")
