"""Employee receipts: photo read-back, the Receipts tab, totals, and Patti's summary mail.

No Streamlit imports, so tests and the bi-weekly script can use it directly.
The Streamlit page lives in app.py (show_employee_receipts).

Storage
- Photos and PDFs go to Google Drive through the receipts Apps Script web app
  (apps_script/receipt_upload), one subfolder per employee, so the original is
  kept for an audit. The sheet row links to that Drive file.
- One row per receipt in the "Receipts" tab of the CVH FRAT Log spreadsheet.
  The tab is created on the first save. Existing Receipts headers are never
  reordered. The FRAT log header is never touched.
- A deleted receipt's row is removed from Receipts and recorded on a
  "Receipts Deleted" tab (created on first use). Its Drive photo is moved
  to trash with the app's service account. If that trash step fails, the
  row is still removed and a warning is shown.

Mail
- The summary goes from the company Gmail mailbox (clineair891@gmail.com,
  [timesheet_company_mail], Gmail app password) to Patti
  (patti@centralvalleyheli.com, or [timesheet_mail].recipient).
- Automatic bi-weekly sending is OFF unless [receipts_mail].auto_send = true.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import re
import ssl
import uuid
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from zoneinfo import ZoneInfo

import timesheet_company_mail as company_mail
import timesheet_mail as tm

PACIFIC = ZoneInfo("America/Los_Angeles")

# ── Expense categories. Edit these lists to add, remove, or reorder choices. ──
# Older receipts used Job + Expense type. Those lists stay here so saved rows
# can still be read and totaled. New receipts use Category (and a sub-choice).
RECEIPT_JOBS = (
    "CVH",
    "BNSF",
    "Forestry",
    "Other",
)
RECEIPT_EXPENSE_TYPES = (
    "Fuel",
    "Parts",
    "Meals",
    "Lodging",
    "Supplies",
    "Other",
)

CATEGORY_DUES = "Dues"
CATEGORY_LICENSES = "Licenses & Permits"
CATEGORY_EQUIPMENT = "Equipment"
CATEGORY_BUILDINGS = "Buildings"
CATEGORY_OFFICE = "Office Supplies"
CATEGORY_SHOP = "Shop Supplies"
CATEGORY_HELIPORT = "Heliport"
CATEGORY_BNSF = "BNSF"
CATEGORY_FORESTRY = "Forestry"
CATEGORY_FUEL = "Fuel"
CATEGORY_TRAVEL = "Travel"
CATEGORY_SUBSCRIPTIONS = "Subscriptions"
CATEGORY_OTHER = "Other"
RECEIPT_CATEGORIES = (
    CATEGORY_DUES,
    CATEGORY_LICENSES,
    CATEGORY_EQUIPMENT,
    CATEGORY_BUILDINGS,
    CATEGORY_OFFICE,
    CATEGORY_SHOP,
    CATEGORY_HELIPORT,
    CATEGORY_BNSF,
    CATEGORY_FORESTRY,
    CATEGORY_FUEL,
    CATEGORY_TRAVEL,
    CATEGORY_SUBSCRIPTIONS,
    CATEGORY_OTHER,
)
# Buildings dropdown. Add names here when a new building should appear.
RECEIPT_BUILDINGS = (
    "Hangar House",
    "Enstrom Hangar",
    "TS",
    "R44 Hangar",
    "Other",
)
# Sub-menu for BNSF and Forestry.
RECEIPT_JOB_SUBCATEGORIES = (
    "Travel",
    "Supplies",
    "Heli fuel",
    "Vehicle fuel",
    "Other",
)
# Sub-menu for the Fuel category.
RECEIPT_FUEL_TYPES = (
    "Jet A",
    "AvGas",
    "Regular ground (gas)",
    "Diesel",
)
# Purpose menu when the category is Equipment.
RECEIPT_EQUIPMENT_PURPOSES = (
    "Diesel Fuel",
    "Gas",
    "JetA",
    "AvGas",
    "Parts",
)
RECEIPT_VENDOR_OTHER = "Other"
# Vendor menu on the receipt form. Edit this list when vendors change.
RECEIPT_VENDORS = (
    "Bruckners",
    "Mid State Co-Op",
    "Knudson",
    "Ranch & Home",
    "Kittitas County Solid Waste",
    "Napa",
    "Oxac",
    "Les Schwab",
    RECEIPT_VENDOR_OTHER,
)
RECEIPT_VENDORS_LISTED = tuple(v for v in RECEIPT_VENDORS if v != RECEIPT_VENDOR_OTHER)
VENDOR_NONE_LABEL = "(no vendor)"
# Older Statement Account values, including None, still appear on saved rows.
RECEIPT_STATEMENT_NONE = "None"
RECEIPT_STATEMENT_ACCOUNTS = (RECEIPT_STATEMENT_NONE,) + RECEIPT_VENDORS_LISTED
# IFTA member jurisdictions: 48 contiguous US states and 10 Canadian provinces.
# Same set the Equipment IFTA forms use.
IFTA_JURISDICTIONS = [
    ("AL", "Alabama"), ("AZ", "Arizona"), ("AR", "Arkansas"), ("CA", "California"),
    ("CO", "Colorado"), ("CT", "Connecticut"), ("DE", "Delaware"), ("FL", "Florida"),
    ("GA", "Georgia"), ("ID", "Idaho"), ("IL", "Illinois"), ("IN", "Indiana"),
    ("IA", "Iowa"), ("KS", "Kansas"), ("KY", "Kentucky"), ("LA", "Louisiana"),
    ("ME", "Maine"), ("MD", "Maryland"), ("MA", "Massachusetts"), ("MI", "Michigan"),
    ("MN", "Minnesota"), ("MS", "Mississippi"), ("MO", "Missouri"), ("MT", "Montana"),
    ("NE", "Nebraska"), ("NV", "Nevada"), ("NH", "New Hampshire"), ("NJ", "New Jersey"),
    ("NM", "New Mexico"), ("NY", "New York"), ("NC", "North Carolina"), ("ND", "North Dakota"),
    ("OH", "Ohio"), ("OK", "Oklahoma"), ("OR", "Oregon"), ("PA", "Pennsylvania"),
    ("RI", "Rhode Island"), ("SC", "South Carolina"), ("SD", "South Dakota"), ("TN", "Tennessee"),
    ("TX", "Texas"), ("UT", "Utah"), ("VT", "Vermont"), ("VA", "Virginia"),
    ("WA", "Washington"), ("WV", "West Virginia"), ("WI", "Wisconsin"), ("WY", "Wyoming"),
    ("AB", "Alberta"), ("BC", "British Columbia"), ("MB", "Manitoba"),
    ("NB", "New Brunswick"), ("NL", "Newfoundland and Labrador"), ("NS", "Nova Scotia"),
    ("ON", "Ontario"), ("PE", "Prince Edward Island"), ("QC", "Quebec"), ("SK", "Saskatchewan"),
]
IFTA_JURISDICTION_CODES = tuple(code for code, _name in IFTA_JURISDICTIONS)
IFTA_DEFAULT_JURISDICTION = "WA"

# People who may open the "Receipts summary" office page (EMPLOYEES -> Receipts summary)
# after their PIN. Patti is an office PIN user (timesheet_pin.PIN_OFFICE_USERS), not an employee.
RECEIPTS_OFFICE_USERS = ("Ron Cline", "Patti")

RECEIPTS_SHEET_TITLE = "Receipts"
# Never reorder these original headers on a live tab. New fields are appended.
RECEIPTS_ORIGINAL_COLUMNS = [
    "Saved At",
    "Entry ID",
    "Employee",
    "Date",
    "Amount",
    "Receipt Number",
    "Vendor",
    "Purpose",
    "Job",
    "Expense Type",
    "Photo Link",
    "Photo File",
    "Notes",
]
RECEIPTS_ADDED_COLUMNS = [
    "Category",
    "Subcategory",
    "Subcategory Detail",
    "Equipment Shares",
    "Equipment Purpose",
    "Memo",
    "IFTA State",
    "IFTA Gallons",
    "Statement Account",
    "Edited At",
    "Edited By",
]
RECEIPTS_COLUMNS = RECEIPTS_ORIGINAL_COLUMNS + RECEIPTS_ADDED_COLUMNS
RECEIPTS_PRESERVE_ON_EDIT = ("Saved At", "Entry ID", "Employee")
RECEIPTS_DELETED_SHEET_TITLE = "Receipts Deleted"
RECEIPTS_DELETED_COLUMNS = [
    "Deleted At",
    "Deleted By",
    "Entry ID",
    "Employee",
    "Date",
    "Amount",
    "Vendor",
    "Purpose",
    "Category",
    "Subcategory",
    "Photo Link",
    "Photo File",
    "Photo Trash",
    "Detail",
]
RECEIPT_DELETE_MATCH_FIELDS = ("Entry ID", "Employee", "Date", "Amount", "Vendor")
PHOTO_TRASH_TRASHED = "Trashed"
PHOTO_TRASH_FAILED = "Failed"
PHOTO_TRASH_SKIPPED = "No photo"
PHOTO_TRASH_FAILED_NOTE = (
    "The receipt was removed from the list, but the photo could not be moved "
    "to the Google Drive trash. You may need to remove it in Drive."
)
RECEIPT_PHOTO_TAKE = "Take a photo"
RECEIPT_PHOTO_UPLOAD = "Upload a photo or PDF"
RECEIPT_PHOTO_NO_COPY = "No receipt copy"
RECEIPT_PHOTO_SOURCES = (RECEIPT_PHOTO_TAKE, RECEIPT_PHOTO_UPLOAD)
RECEIPT_PHOTO_SOURCES_NEW = RECEIPT_PHOTO_SOURCES + (RECEIPT_PHOTO_NO_COPY,)
NO_RECEIPT_COPY_PREFIX = "No receipt copy: "
NO_RECEIPT_COPY_PHOTO_LABEL = "No photo"
NO_RECEIPT_COPY_REASON_MISSING = (
    "Enter a note explaining why there is no receipt copy."
)
RECEIPT_DELETE_CHANGED_NOTE = (
    "That receipt changed on the Receipts tab, so it was not deleted. Refresh and try again."
)

RECEIPTS_MAIL_SHEET_TITLE = "Receipts Mail"
RECEIPTS_MAIL_COLUMNS = [
    "Timestamp",
    "Period Start",
    "Period End",
    "Trigger",
    "Sent By",
    "Status",
    "To",
    "From",
    "Receipts",
    "Total",
    "Idempotency Key",
    "Detail",
]

RECEIPT_UPLOAD_SECTION = "receipts"
RECEIPT_MAIL_SECTION = "receipts_mail"
RECEIPT_MAX_BYTES = 15 * 1024 * 1024
RECEIPT_UPLOAD_TYPES = ("jpg", "jpeg", "png", "webp", "heic", "heif", "pdf")
RECEIPT_MIME_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "heic": "image/heic",
    "heif": "image/heif",
    "pdf": "application/pdf",
}

# Bi-weekly periods run Sunday through Saturday of the following week,
# counted from this Sunday. Change it to line up with the pay period.
RECEIPTS_PERIOD_ANCHOR = date(2026, 11, 15)
RECEIPTS_PERIOD_DAYS = 14
RANGE_ALL_DATES = "All dates"
RANGE_PERIOD_TO_DATE = "Period to date"
RANGE_THIS_MONTH = "This month"
RANGE_PAY_PERIOD = "Pay period"
RANGE_CUSTOM = "Custom dates"
# All dates is first so it is easy to pick on the office query page.
SUMMARY_RANGE_CHOICES = (
    RANGE_ALL_DATES,
    RANGE_PERIOD_TO_DATE,
    RANGE_THIS_MONTH,
    RANGE_PAY_PERIOD,
    RANGE_CUSTOM,
)
FILTER_ALL = "All"
OFFICE_TABLE_COLUMNS = (
    "Saved",
    "Employee",
    "Receipt date",
    "Vendor",
    "Purpose",
    "Receipt #",
    "Category",
    "Detail",
    "Amount",
    "Photo",
)

UPLOAD_NOT_SET_UP_NOTE = (
    "Receipt photo storage is not set up yet, so this photo was NOT saved to "
    "Google Drive. Keep the paper receipt and tell the office. Add [receipts] "
    "apps_script_url and upload_token in Streamlit secrets to turn it on."
)
UPLOAD_FAILED_NOTE = (
    "The receipt photo could not be saved to Google Drive. The receipt row was "
    "saved with the file name only. Keep the paper receipt and tell the office."
)
OCR_UNAVAILABLE_NOTE = (
    "This app cannot read photos on this server yet, so fill in the fields by hand."
)
NOT_READ_NOTE = "Could not read this receipt. Fill in the fields by hand."
READ_NOTE = "Filled in from the receipt. Check every field before you save."
MAIL_NOT_READY_MESSAGE = "email not set up yet - ask the office"
DISPLAY_NAME = "CVH Receipts"

STATUS_SENT = tm.TIMESHEET_MAIL_STATUS_SENT
STATUS_DENIED = tm.TIMESHEET_MAIL_STATUS_DENIED
STATUS_UNCERTAIN = tm.TIMESHEET_MAIL_STATUS_UNCERTAIN
STATUS_DUPLICATE = tm.TIMESHEET_MAIL_STATUS_DUPLICATE
STATUS_SKIPPED = "Skipped"


def _cell(value):
    if value is None:
        return ""
    return str(value).strip()


def _section(secrets, name):
    return tm.timesheet_secret_section(secrets, name)


def _flag(section, key):
    if section is None:
        return False
    try:
        if key not in section:
            return False
        value = section[key]
    except Exception:
        return False
    if value is True:
        return True
    return _cell(value).lower() == "true"


def now_pacific():
    return datetime.now(PACIFIC)


def _as_pacific(when):
    if when is None:
        return now_pacific()
    if when.tzinfo is None:
        return when.replace(tzinfo=PACIFIC)
    return when.astimezone(PACIFIC)


def format_saved_at(when=None):
    when = _as_pacific(when)
    return when.strftime("%Y-%m-%d %H:%M:%S ") + (when.tzname() or "PT")


def new_entry_id(when=None):
    when = _as_pacific(when)
    return "RC-" + when.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


# ── Amounts and dates ──

_AMOUNT_RE = re.compile(r"(?<![\d.])\$?\s*(\d{1,3}(?:,\d{3})+|\d+)[.,](\d{2})(?!\d)")


def parse_amount(value):
    """Return a float for "$1,234.56", "12.5", 12, or "-25.00". None for blank or bad input.

    A stored credit is a negative amount. Zero is 0.0 so the form can still reject it.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = _cell(value).replace("$", "").replace(",", "").replace(" ", "")
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    if number != number or abs(number) > 1_000_000:
        return None
    return round(number, 2)


def format_amount(value):
    number = parse_amount(value)
    if number is None:
        return ""
    return "%.2f" % number


def format_money(value):
    """$25.00 for a charge, -$25.00 for a credit or a negative total."""
    number = parse_amount(value)
    if number is None:
        number = 0.0
    body = "${:,.2f}".format(abs(number))
    if number < 0:
        return "-" + body
    return body


def format_receipt_amount(value):
    """Line-item amount. A credit reads '-$25.00 credit'."""
    number = parse_amount(value)
    if number is None:
        return ""
    text = format_money(number)
    if number < 0:
        return text + " credit"
    return text


def receipt_is_credit(record):
    number = parse_amount((record or {}).get("Amount"))
    return number is not None and number < 0


def signed_receipt_amount(amount, credit=False):
    """Positive typed amount. A credit is stored as the negative of that amount."""
    number = parse_amount(amount)
    if number is None or number <= 0:
        return None
    if credit:
        return -number
    return number


_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _safe_date(year, month, day):
    try:
        year = int(year)
        if year < 100:
            year += 2000
        result = date(year, int(month), int(day))
    except (TypeError, ValueError):
        return None
    if result.year < 2000 or result.year > 2100:
        return None
    return result


def parse_receipt_date(value):
    """Parse a stored or typed date. Returns a date or None."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _cell(value)
    if not text:
        return None
    found = find_dates(text)
    return found[0] if found else None


_DATE_PATTERNS = (
    (re.compile(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b"), ("y", "m", "d")),
    (re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b"), ("m", "d", "y")),
    (re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})\b"), ("M", "d", "y")),
    (re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b"), ("d", "M", "y")),
)


def find_dates(text):
    """Every plausible date in text, in the order found."""
    found = []
    for pattern, order in _DATE_PATTERNS:
        for match in pattern.finditer(text or ""):
            parts = dict(zip(order, match.groups()))
            month = parts.get("m")
            if "M" in parts:
                month = _MONTHS.get(parts["M"][:4].lower().rstrip(".")) or _MONTHS.get(parts["M"][:3].lower())
                if not month:
                    continue
            parsed = _safe_date(parts.get("y"), month, parts.get("d"))
            if parsed is not None:
                found.append((match.start(), parsed))
    found.sort(key=lambda item: item[0])
    return [d for _pos, d in found]


# ── Reading a receipt ──

_TOTAL_WORDS = re.compile(
    r"\b(grand\s*total|total\s*due|amount\s*due|balance\s*due|total|amount|sale|charged?|visa|mastercard|debit|credit)\b",
    re.I,
)
_NOT_TOTAL_WORDS = re.compile(r"\b(sub\s*-?\s*total|tax|tip|change|cash\s*back|savings?|discount|you\s+saved)\b", re.I)
_NUMBER_RE = re.compile(
    r"\b(?:receipt|invoice|inv|order|trans(?:action)?|ticket|ref(?:erence)?|confirmation|check|chk|auth)"
    r"\s*(?:no\.?|num(?:ber)?|#|id)?\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{2,24})",
    re.I,
)


def _amounts_in(line):
    values = []
    for match in _AMOUNT_RE.finditer(line or ""):
        whole = match.group(1).replace(",", "")
        try:
            values.append(round(float(whole + "." + match.group(2)), 2))
        except ValueError:
            continue
    return values


def find_total(text):
    """Best guess at the receipt total: the last amount on a TOTAL line, else the largest amount."""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    best = None
    for idx, line in enumerate(lines):
        if not _TOTAL_WORDS.search(line) or _NOT_TOTAL_WORDS.search(line):
            continue
        amounts = _amounts_in(line)
        if not amounts and idx + 1 < len(lines):
            amounts = _amounts_in(lines[idx + 1])
        if amounts:
            candidate = amounts[-1]
            if best is None or re.search(r"total", line, re.I):
                best = candidate if best is None else max(best, candidate)
    if best is not None:
        return best
    every = [a for line in lines for a in _amounts_in(line)]
    return max(every) if every else None


def find_receipt_number(text):
    for match in _NUMBER_RE.finditer(text or ""):
        token = match.group(1).strip("-")
        if any(ch.isdigit() for ch in token):
            return token
    return ""


def find_vendor(text):
    for line in (text or "").splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip(" *-=#|")
        letters = sum(ch.isalpha() for ch in cleaned)
        if letters >= 3 and letters >= len(cleaned) * 0.5 and not find_dates(cleaned):
            return cleaned[:60]
    return ""


def _vendor_tokens(text):
    """Lowercase words with punctuation stripped, for matching a listed vendor."""
    return re.sub(r"[^a-z0-9]+", " ", _cell(text).lower()).split()


def match_listed_vendor(text, vendors=None):
    """Return the listed vendor name if text matches one, case- and punctuation-insensitive.

    'NAPA Auto Parts' matches Napa. A listed name must appear as a whole-word
    sequence, so 'Home Depot' does not match Ranch & Home.
    """
    tokens = _vendor_tokens(text)
    if not tokens:
        return ""
    text_key = " ".join(tokens)
    compact = "".join(tokens)
    for name in (vendors if vendors is not None else RECEIPT_VENDORS_LISTED):
        if name == RECEIPT_VENDOR_OTHER:
            continue
        name_tokens = _vendor_tokens(name)
        if not name_tokens:
            continue
        name_key = " ".join(name_tokens)
        name_compact = "".join(name_tokens)
        if text_key == name_key or compact == name_compact:
            return name
        n = len(name_tokens)
        if any(tokens[i:i + n] == name_tokens for i in range(len(tokens) - n + 1)):
            return name
        # MidStateCoOp vs Mid State Co-Op (punctuation already stripped into tokens).
        if compact == name_compact:
            return name
    return ""


def vendor_choice_from_text(text):
    """(dropdown choice, Other-box text) from OCR or a saved vendor string.

    A listed vendor is preselected. Any other non-empty text selects Other and
    fills the box. Empty text leaves both blank so the employee can choose.
    """
    raw = _cell(text)
    if not raw:
        return "", ""
    matched = match_listed_vendor(raw)
    if matched:
        return matched, ""
    return RECEIPT_VENDOR_OTHER, raw


def resolve_vendor(choice, other=""):
    """Value stored in the Vendor column from the dropdown and Other box."""
    choice = _cell(choice)
    if not choice or choice == RECEIPT_VENDOR_OTHER:
        return _cell(other)
    return match_listed_vendor(choice) or choice


_GALLONS_AFTER_RE = re.compile(
    r"(?<![\d.])(\d{1,4}(?:\.\d{1,3})?)\s*(?:gal(?:lons?)?|gals)\b",
    re.I,
)
_GALLONS_LABEL_RE = re.compile(
    r"\b(?:gals?|gallons?)\s*(?:purchased|pumped|qty)?\s*[:#]?\s*(\d{1,4}(?:\.\d{1,3})?)\b",
    re.I,
)


def parse_gallons(value):
    """Return gallons as a float, or None for blank or bad input.

    A fuel credit stores a negative gallon count when gallons were entered.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = _cell(value).replace(",", "").replace(" ", "")
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    if number != number or abs(number) > 100_000:
        return None
    return round(number, 3)


def format_gallons(value):
    number = parse_gallons(value)
    if number is None:
        return ""
    text = ("%.3f" % number).rstrip("0").rstrip(".")
    return text or "0"


def find_gallons(text):
    """Best guess at gallons purchased from receipt text."""
    found = []
    for match in _GALLONS_AFTER_RE.finditer(text or ""):
        number = parse_gallons(match.group(1))
        if number is not None:
            found.append(number)
    for match in _GALLONS_LABEL_RE.finditer(text or ""):
        number = parse_gallons(match.group(1))
        if number is not None:
            found.append(number)
    return found[0] if found else None


def parse_receipt_text(text):
    """Fields read from receipt text. Missing ones are left out."""
    fields = {}
    dates = find_dates(text)
    if dates:
        fields["date"] = dates[0]
    total = find_total(text)
    if total is not None:
        fields["amount"] = "%.2f" % total
    number = find_receipt_number(text)
    if number:
        fields["number"] = number
    vendor = find_vendor(text)
    if vendor:
        fields["vendor"] = vendor
    gallons = find_gallons(text)
    if gallons is not None:
        fields["gallons"] = format_gallons(gallons)
    return fields


def upload_extension(filename, data=b""):
    name = _cell(filename).lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    if ext in RECEIPT_MIME_TYPES:
        return ext
    sniffed = sniff_kind(data)
    return sniffed or ""


def sniff_kind(data):
    data = bytes(data or b"")[:16]
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"mif1", b"msf1", b"heif"):
        return "heic"
    return ""


def mime_type_for(ext):
    return RECEIPT_MIME_TYPES.get(_cell(ext).lower(), "application/octet-stream")


def extract_pdf_text(data):
    """Text from a PDF with pypdf, the same reader the BL2 bulletin pre-fill uses."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(bytes(data)))
    parts = []
    for page in reader.pages[:5]:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(parts)


HEIC_UNREADABLE_NOTE = (
    "This phone saved the photo as HEIC, which the app cannot read. " + NOT_READ_NOTE
)
MAX_OCR_EDGE = 2400


def ocr_available():
    """True when pytesseract and the tesseract program are both installed."""
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
    except Exception:
        return False
    return True


def heic_available():
    """True when pillow-heif can open HEIC/HEIF photos."""
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except Exception:
        return False
    return True


def register_heif_opener():
    if not heic_available():
        return False
    return True


def _open_receipt_image(data):
    """Open a receipt photo, including MPO/multi-frame files, without loading a huge raster first."""
    from PIL import Image, ImageOps
    image = Image.open(io.BytesIO(bytes(data)))
    if getattr(image, "n_frames", 1) > 1:
        try:
            image.seek(0)
        except Exception:
            pass
    # JPEG draft downscales while decoding so a large phone photo is less likely
    # to run the server out of memory before the later resize.
    if hasattr(image, "draft"):
        try:
            image.draft("RGB", (MAX_OCR_EDGE, MAX_OCR_EDGE))
        except Exception:
            pass
    return ImageOps.exif_transpose(image)


def _prepare_image(data):
    from PIL import ImageOps
    image = _open_receipt_image(data)
    image = image.convert("L")
    longest = max(image.size)
    if longest > MAX_OCR_EDGE:
        scale = MAX_OCR_EDGE / longest
        image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))))
    elif longest < 1000:
        scale = 1000.0 / max(1, longest)
        image = image.resize((int(image.width * scale), int(image.height * scale)))
    return ImageOps.autocontrast(image)


def extract_image_text(data):
    import pytesseract
    return pytesseract.image_to_string(_prepare_image(data), config="--psm 6")


def render_pdf_pages(data, max_pages=3, scale=2):
    """Rasterize PDF pages so a scanned (image-only) PDF can be read with OCR.

    pdf_renderer can replace this in tests. Returns a list of JPEG byte strings.
    """
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(bytes(data))
    pages = []
    try:
        count = min(len(pdf), max_pages)
        for index in range(count):
            page = pdf[index]
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil()
            buf = io.BytesIO()
            image.convert("RGB").save(buf, format="JPEG", quality=85)
            pages.append(buf.getvalue())
    finally:
        pdf.close()
    return pages


def pdf_renderer_available():
    try:
        import pypdfium2  # noqa: F401
    except Exception:
        return False
    return True


def extract_pdf_text_or_ocr(data, ocr=None, pdf_reader=None, pdf_renderer=None):
    """Use embedded PDF text when it has receipt fields; otherwise OCR rendered pages."""
    text = (pdf_reader or extract_pdf_text)(data)
    if parse_receipt_text(text or ""):
        return text
    if ocr is None:
        if not ocr_available():
            return text or ""
        ocr = extract_image_text
    renderer = pdf_renderer or render_pdf_pages
    try:
        pages = renderer(data)
    except Exception:
        return text or ""
    parts = [text or ""]
    for page in pages or []:
        try:
            parts.append(ocr(page) or "")
        except Exception:
            continue
    return "\n".join(parts)


def read_receipt(data, filename="", ocr=None, pdf_reader=None, pdf_renderer=None):
    """Return (fields, note) for a photo or PDF. Never raises.

    ocr, pdf_reader, and pdf_renderer can be injected in tests.
    """
    data = bytes(data or b"")
    if not data:
        return {}, ""
    ext = upload_extension(filename, data)
    try:
        if ext == "pdf":
            text = extract_pdf_text_or_ocr(
                data, ocr=ocr, pdf_reader=pdf_reader, pdf_renderer=pdf_renderer,
            )
        elif ext in ("heic", "heif"):
            if not heic_available():
                return {}, HEIC_UNREADABLE_NOTE
            try:
                _open_receipt_image(data)
            except Exception:
                return {}, HEIC_UNREADABLE_NOTE
            if ocr is None:
                if not ocr_available():
                    return {}, OCR_UNAVAILABLE_NOTE
                ocr = extract_image_text
            text = ocr(data)
        else:
            if ocr is None:
                if not ocr_available():
                    return {}, OCR_UNAVAILABLE_NOTE
                ocr = extract_image_text
            text = ocr(data)
    except Exception:
        return {}, NOT_READ_NOTE
    fields = parse_receipt_text(text or "")
    if not fields:
        return {}, NOT_READ_NOTE
    return fields, READ_NOTE


def fingerprint(data):
    data = bytes(data or b"")
    if not data:
        return ""
    return hashlib.sha256(data).hexdigest()[:16]


# ── Drive upload through the receipts Apps Script ──

def upload_config(secrets):
    """Return (apps_script_url, upload_token) or ("", ""). Never logs the values."""
    section = _section(secrets, RECEIPT_UPLOAD_SECTION)
    if section is None:
        return "", ""
    try:
        url = _cell(section["apps_script_url"]) if "apps_script_url" in section else ""
        token = _cell(section["upload_token"]) if "upload_token" in section else ""
    except Exception:
        return "", ""
    if not url or not token or "replace-with" in url or "replace-with" in token:
        return "", ""
    return url, token


def _token(value, fallback):
    text = "".join(ch if (ch.isalnum() or ch == "-") else "-" for ch in _cell(value))
    while "--" in text:
        text = text.replace("--", "-")
    return text.strip("-") or fallback


def drive_filename(employee, receipt_date, amount, ext, when=None):
    """YYYY-MM-DD_Employee_Amount_HHMMSS.ext, using the receipt date when known."""
    when = _as_pacific(when)
    day = parse_receipt_date(receipt_date) or when.date()
    money = format_amount(amount).replace(".", "-") or "0-00"
    ext = _cell(ext).lower() or "jpg"
    return "_".join((
        day.isoformat(),
        _token(employee, "Employee"),
        money,
        when.strftime("%H%M%S"),
    )) + "." + ext


def _response_json(resp):
    try:
        payload = resp.json() if hasattr(resp, "json") else None
    except Exception:
        payload = None
    if not isinstance(payload, dict) or not payload.get("ok"):
        raise RuntimeError("Receipt upload was not accepted")
    link = _cell(payload.get("url"))
    file_id = _cell(payload.get("fileId"))
    if link:
        return link
    if file_id:
        return "https://drive.google.com/file/d/" + file_id + "/view"
    raise RuntimeError("Receipt upload did not return a file link")


def _looks_like_json(resp):
    try:
        content_type = _cell((getattr(resp, "headers", None) or {}).get("Content-Type")).lower()
    except Exception:
        content_type = ""
    return "json" in content_type or _cell(getattr(resp, "text", "")).startswith("{")


def upload_via_apps_script(data, filename, mime_type, employee, url, token, session=None):
    """POST the file and follow Apps Script's 302 the same way the BL2 uploader does."""
    import requests as requests_lib
    from urllib.parse import urljoin

    if not data or not filename or not url or not token:
        raise ValueError("A file, filename, Apps Script URL, and token are required")
    if len(data) > RECEIPT_MAX_BYTES:
        raise ValueError("Receipt file is larger than 15 MB")
    payload = {
        "token": token,
        "employee": _cell(employee),
        "filename": filename,
        "mimeType": mime_type,
        "base64": base64.b64encode(bytes(data)).decode("ascii"),
    }
    client = session or requests_lib
    resp = client.post(url, json=payload, timeout=60, allow_redirects=False)
    if _looks_like_json(resp):
        if hasattr(resp, "raise_for_status"):
            resp.raise_for_status()
        return _response_json(resp)
    if getattr(resp, "status_code", None) in (301, 302, 303, 307, 308):
        headers = getattr(resp, "headers", None) or {}
        location = headers.get("Location") or headers.get("location")
        if not location:
            raise RuntimeError("Receipt upload redirected without a Location")
        location = urljoin(url, location)
        if resp.status_code in (307, 308):
            resp = client.post(location, json=payload, timeout=60, allow_redirects=True)
        else:
            resp = client.get(location, timeout=60, allow_redirects=True)
    if hasattr(resp, "raise_for_status"):
        resp.raise_for_status()
    return _response_json(resp)


def store_receipt_file(data, original_name, employee, receipt_date, amount, secrets, when=None, uploader=None, session=None):
    """Return (photo_link, stored_filename, notice). Never raises.

    photo_link is the Drive URL, or empty when the upload is not set up or failed.
    """
    data = bytes(data or b"")
    if not data:
        return "", "", ""
    ext = upload_extension(original_name, data) or "jpg"
    stored = drive_filename(employee, receipt_date, amount, ext, when=when)
    url, token = upload_config(secrets)
    if not url or not token:
        return "", stored, UPLOAD_NOT_SET_UP_NOTE
    if len(data) > RECEIPT_MAX_BYTES:
        return "", stored, UPLOAD_FAILED_NOTE
    try:
        link = _cell((uploader or upload_via_apps_script)(
            data, stored, mime_type_for(ext), employee, url, token, session=session,
        ))
    except Exception:
        return "", stored, UPLOAD_FAILED_NOTE
    if not link.startswith("http"):
        return "", stored, UPLOAD_FAILED_NOTE
    return link, stored, ""



# ── Categories, equipment shares, IFTA, statement accounts ──

def equipment_names_from_records(records, is_active=None, fallback=None):
    """Unit names from the Equipment page, in that page's order. Active units only.

    is_active(record) can be supplied by the app. When no records are passed,
    fallback (the official Equipment list) is used so the form still works.
    """
    names = []
    for rec in records or []:
        if is_active is not None and not is_active(rec):
            continue
        name = _cell(rec.get("Unit ID")) or _cell(rec.get("Name"))
        if name and name not in names:
            names.append(name)
    if names:
        return names
    for name in list(fallback or []):
        if _cell(name) and _cell(name) not in names:
            names.append(_cell(name))
    return names


def receipt_aircraft_names(registrations):
    """Tail numbers from the app's aircraft lists, in that order.

    A FRAT label such as 'N893PC – Robinson R44' keeps the tail. Blank and
    repeated names are dropped. This does not add a tail that is not passed in.
    """
    names = []
    for item in registrations or []:
        text = _cell(item)
        if "–" in text:
            text = text.split("–", 1)[0]
        elif " - " in text:
            text = text.split(" - ", 1)[0]
        text = text.strip()
        token = text.split()[0] if text else ""
        if token and token not in names:
            names.append(token)
    return names


def group_receipt_equipment(ground, aircraft, extra=()):
    """(aircraft names, ground names). A tail is not repeated under ground equipment.

    extra is stored shares from an older row, such as ('N480ML', 33.44). A tail
    that is already an aircraft stays in that section. Anything else is appended
    to ground equipment so the old row can still be edited.
    """
    aircraft_names = []
    seen_air = set()
    for name in aircraft or []:
        name = _cell(name)
        key = name.upper()
        if name and key not in seen_air:
            seen_air.add(key)
            aircraft_names.append(name)
    ground_names = []
    seen_ground = set()
    extras = []
    for item in extra or []:
        if isinstance(item, (list, tuple)) and item:
            extras.append(item[0])
        else:
            extras.append(item)
    for name in list(ground or []) + extras:
        name = _cell(name)
        key = name.upper()
        if not name or key in seen_air or key in seen_ground:
            continue
        seen_ground.add(key)
        ground_names.append(name)
    return aircraft_names, ground_names


def format_equipment_shares(shares, credit=False):
    """Store allocations as 'Ram=20.00; PW=10.00'. A credit stores negative shares."""
    parts = []
    for name, amount in shares or []:
        name = _cell(name)
        number = parse_amount(amount)
        if not name or number is None:
            continue
        if credit and number > 0:
            number = -number
        parts.append(name + "=" + format_amount(number))
    return "; ".join(parts)


def parse_equipment_shares(value):
    """List of (name, amount) from a stored Equipment Shares cell."""
    text = _cell(value)
    if not text:
        return []
    out = []
    chunks = text.replace("\n", ";").split(";")
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" in chunk:
            name, amount = chunk.split("=", 1)
        elif ":" in chunk:
            name, amount = chunk.split(":", 1)
        else:
            continue
        number = parse_amount(amount)
        name = _cell(name)
        if name and number is not None:
            out.append((name, number))
    return out


def equipment_share_remaining(total, shares):
    """Receipt total minus the typed shares, rounded to cents."""
    total_n = parse_amount(total) or 0.0
    used = round(sum((parse_amount(amount) or 0.0) for _name, amount in (shares or [])), 2)
    return round(total_n - used, 2)


def equipment_share_warning(total, shares):
    """Warning when Equipment shares do not add up to the receipt total. Empty if they do."""
    leftover = equipment_share_remaining(total, shares)
    if leftover == 0:
        return ""
    used = round((parse_amount(total) or 0.0) - leftover, 2)
    if leftover > 0:
        return (
            "The shares add up to " + format_money(used) + ". "
            + format_money(leftover) + " is still left. You can save anyway."
        )
    return (
        "The shares add up to " + format_money(used) + ", which is "
        + format_money(-leftover) + " over the receipt total. You can save anyway."
    )


def ifta_jurisdiction_label(code):
    code = _cell(code).upper()
    for item, name in IFTA_JURISDICTIONS:
        if item == code:
            return item + " — " + name
    return code


def ifta_jurisdiction_code(value):
    text = _cell(value)
    if not text:
        return ""
    code = text.split("—")[0].split("-")[0].strip().upper()
    if code in IFTA_JURISDICTION_CODES:
        return code
    return ""


def is_ifta_fuel(category, subcategory="", equipment_purpose=""):
    """True when this receipt is ground/vehicle fuel that belongs on the IFTA report."""
    category = _cell(category)
    subcategory = _cell(subcategory)
    purpose = _cell(equipment_purpose)
    if category == CATEGORY_FUEL and subcategory in ("Regular ground (gas)", "Diesel"):
        return True
    if category == CATEGORY_EQUIPMENT and purpose in ("Diesel Fuel", "Gas"):
        return True
    if category in (CATEGORY_BNSF, CATEGORY_FORESTRY) and subcategory == "Vehicle fuel":
        return True
    return False


def receipt_date_or_saved(record):
    """Date on the receipt, or the day it was entered if that is missing."""
    return parse_receipt_date(record.get("Date")) or saved_date(record)


def ifta_quarter(day):
    """(year, quarter 1-4, start, end) for an IFTA quarter containing day."""
    if isinstance(day, datetime):
        day = _as_pacific(day).date()
    quarter = (day.month - 1) // 3 + 1
    start_month = (quarter - 1) * 3 + 1
    start = date(day.year, start_month, 1)
    if quarter == 4:
        end = date(day.year, 12, 31)
    else:
        end = date(day.year, start_month + 3, 1) - timedelta(days=1)
    return day.year, quarter, start, end


def ifta_quarter_label(year, quarter):
    return "Q" + str(int(quarter)) + " " + str(int(year))


def ifta_quarter_options(today=None, count=8):
    """Recent IFTA quarters, newest first, including the current one."""
    today = today or now_pacific().date()
    if isinstance(today, datetime):
        today = _as_pacific(today).date()
    year, quarter, start, end = ifta_quarter(today)
    options = []
    for _ in range(count):
        options.append((year, quarter, start, end))
        if quarter == 1:
            year, quarter = year - 1, 4
        else:
            quarter -= 1
        _y, _q, start, end = ifta_quarter(date(year, (quarter - 1) * 3 + 1, 1))
    return options


def map_legacy_category(job, expense_type):
    """Map an old Job + Expense type row onto the new category list."""
    job = _cell(job)
    expense_type = _cell(expense_type)
    if job in (CATEGORY_BNSF, CATEGORY_FORESTRY):
        return job
    if expense_type == "Fuel":
        return CATEGORY_FUEL
    if expense_type == "Parts":
        return CATEGORY_EQUIPMENT
    if expense_type in ("Meals", "Lodging"):
        return CATEGORY_TRAVEL
    if expense_type == "Supplies":
        return CATEGORY_SHOP
    if expense_type and expense_type in RECEIPT_CATEGORIES:
        return expense_type
    if expense_type:
        return expense_type
    return CATEGORY_OTHER


def map_legacy_subcategory(job, expense_type):
    """Sub-item for an old Job + Expense type row."""
    job = _cell(job)
    expense_type = _cell(expense_type)
    if job in (CATEGORY_BNSF, CATEGORY_FORESTRY):
        if expense_type in ("Meals", "Lodging"):
            return "Travel"
        if expense_type == "Supplies":
            return "Supplies"
        if expense_type == "Fuel":
            return "Fuel"
        return expense_type or "Other"
    if expense_type == "Fuel":
        return ""
    if expense_type == "Parts":
        return ""
    if expense_type in ("Meals", "Lodging"):
        return expense_type
    return ""


def derived_job_and_expense(category, subcategory="", equipment_purpose=""):
    """Fill the older Job and Expense Type columns on a new receipt."""
    category = _cell(category)
    subcategory = _cell(subcategory)
    purpose = _cell(equipment_purpose)
    if category in (CATEGORY_BNSF, CATEGORY_FORESTRY):
        return category, subcategory or "Other"
    if category == CATEGORY_FUEL:
        return "CVH", "Fuel"
    if category == CATEGORY_EQUIPMENT:
        if purpose in ("Diesel Fuel", "Gas", "JetA", "AvGas"):
            return "CVH", "Fuel"
        return "CVH", "Parts"
    if category == CATEGORY_TRAVEL:
        return "CVH", "Other"
    if category in (CATEGORY_OFFICE, CATEGORY_SHOP):
        return "CVH", "Supplies"
    # Dues, Licenses, Heliport, Subscriptions, and the rest: Job is CVH and
    # Expense Type is the category name. Other stays the catch-all.
    return "CVH", category or "Other"


def receipt_category(record):
    stored = _cell(record.get("Category"))
    if stored:
        return stored
    return map_legacy_category(record.get("Job"), record.get("Expense Type"))


def receipt_subcategory(record):
    stored = _cell(record.get("Subcategory"))
    if stored:
        return stored
    if _cell(record.get("Category")):
        return ""
    return map_legacy_subcategory(record.get("Job"), record.get("Expense Type"))


def receipt_detail(record):
    """One-line sub-item for tables, email, and CSV."""
    category = receipt_category(record)
    sub = receipt_subcategory(record)
    extra = _cell(record.get("Subcategory Detail"))
    purpose = _cell(record.get("Equipment Purpose"))
    shares = format_equipment_shares(parse_equipment_shares(record.get("Equipment Shares")))
    if category == CATEGORY_EQUIPMENT:
        bits = [shares] if shares else []
        if purpose:
            bits.append(purpose)
        return " · ".join(bits)
    if category == CATEGORY_BUILDINGS:
        if sub == "Other" and extra:
            return "Other: " + extra
        return sub
    if extra and sub == "Other":
        return "Other: " + extra
    return sub


def receipt_statement_account(record):
    value = _cell(record.get("Statement Account"))
    if not value or value == RECEIPT_STATEMENT_NONE:
        return ""
    return value


def receipt_vendor(record):
    """Vendor shown on the office page, filters, and totals.

    Old receipts: the saved statement-account vendor if it was set, otherwise
    the free-text Vendor. Listed names are canonicalized (NAPA -> Napa).
    """
    account = receipt_statement_account(record)
    if account:
        return match_listed_vendor(account) or account
    vendor = _cell(record.get("Vendor"))
    return match_listed_vendor(vendor) or vendor


def receipt_memo(record):
    """Memo text for the form: the Memo column, or older Notes when Memo is empty.

    For an Other receipt, Notes holds the required comment, so it is not used
    as a fallback for Memo. A "No receipt copy: ..." line is also omitted so
    it is not copied into the Memo box.
    """
    memo = _cell(record.get("Memo"))
    if memo:
        return memo
    if receipt_category(record) == CATEGORY_OTHER:
        return ""
    return notes_without_no_copy(record.get("Notes"))


def receipt_photo_display(record):
    """Table and CSV Photo cell: the Drive link, or 'No photo' when there is none."""
    link = _cell((record or {}).get("Photo Link"))
    if link.startswith("http"):
        return link
    return NO_RECEIPT_COPY_PHOTO_LABEL


def receipt_has_stored_photo(record):
    """True when the row already has a Drive link or a stored photo file name."""
    rec = record or {}
    return bool(_cell(rec.get("Photo Link")) or _cell(rec.get("Photo File")))


def receipt_has_photo_link(record):
    return _cell((record or {}).get("Photo Link")).startswith("http")


def no_copy_reason_and_rest(notes):
    """Split Notes into (no-copy reason, remaining comment)."""
    text = _cell(notes)
    if not text:
        return "", ""
    lines = text.split("\n")
    first = lines[0].strip()
    if first.startswith(NO_RECEIPT_COPY_PREFIX):
        reason = first[len(NO_RECEIPT_COPY_PREFIX):].strip()
        rest = "\n".join(lines[1:]).strip()
        return reason, rest
    return "", text


def receipt_no_copy_reason(record):
    reason, _rest = no_copy_reason_and_rest((record or {}).get("Notes"))
    return reason


def notes_without_no_copy(notes):
    _reason, rest = no_copy_reason_and_rest(notes)
    return rest


def combine_receipt_notes(category, memo="", other_comment="", no_copy_reason=""):
    """Build the Notes cell, prefixing a no-copy reason when one is given.

    Other receipts keep the required comment in Notes. Everyone else stores
    the memo there so older Notes-only readers still see it. A no-copy reason
    is always the first line: 'No receipt copy: <reason>'.
    """
    memo = _cell(memo)
    other_comment = _cell(other_comment)
    no_copy_reason = _cell(no_copy_reason)
    if other_comment or category == CATEGORY_OTHER:
        body = other_comment
    else:
        body = memo
    existing_reason, rest = no_copy_reason_and_rest(body)
    if existing_reason and not no_copy_reason:
        no_copy_reason = existing_reason
    body = rest if existing_reason else body
    if not no_copy_reason:
        return body
    headed = NO_RECEIPT_COPY_PREFIX + no_copy_reason
    if not body:
        return headed
    return headed + "\n" + body


def receipt_requires_no_copy_reason(has_new_photo=False, existing=None):
    """A reason is required when saving with no new photo and none already stored."""
    if has_new_photo:
        return False
    return not receipt_has_stored_photo(existing)


def validate_no_copy_reason(reason, required=False):
    if required and not _cell(reason):
        return [NO_RECEIPT_COPY_REASON_MISSING]
    return []


def is_ifta_record(record):
    return is_ifta_fuel(
        receipt_category(record),
        receipt_subcategory(record),
        record.get("Equipment Purpose"),
    )


def ifta_state(record):
    return ifta_jurisdiction_code(record.get("IFTA State"))


def ifta_gallons(record):
    return parse_gallons(record.get("IFTA Gallons"))


def ifta_warning(category, subcategory="", equipment_purpose="", state="", gallons=""):
    """Warning when IFTA fields are missing. Does not block a save."""
    if not is_ifta_fuel(category, subcategory, equipment_purpose):
        return ""
    missing = []
    if not ifta_jurisdiction_code(state):
        missing.append("the state or province")
    if parse_gallons(gallons) is None:
        missing.append("gallons purchased")
    if not missing:
        return ""
    return "This looks like ground fuel for IFTA. Add " + " and ".join(missing) + " if you have them. You can save anyway."


def _with_current(options, current=""):
    out = list(options)
    current = _cell(current)
    if current and current not in out:
        out.append(current)
    return out


def validate_receipt_allocation(fields, category, subcategory="", subcategory_detail="",
                                equipment_shares=None, equipment_purpose="", other_comment="",
                                existing=None):
    """Problems that block saving the category step. Equipment share leftovers warn, not block.

    When editing a receipt saved under the older menus, empty equipment shares
    or a leftover sub-choice already on the row are allowed so a typo can be
    fixed without re-filling the new fields first.
    """
    problems = []
    category = _cell(category)
    current_category = receipt_category(existing) if existing else ""
    if category not in _with_current(RECEIPT_CATEGORIES, current_category):
        problems.append("Choose a category.")
        return problems
    current_sub = receipt_subcategory(existing) if existing else ""
    if category == CATEGORY_EQUIPMENT:
        shares = list(equipment_shares or [])
        had_shares = parse_equipment_shares((existing or {}).get("Equipment Shares"))
        if not shares and (had_shares or not existing):
            problems.append("Choose at least one piece of equipment.")
        current_purpose = _cell((existing or {}).get("Equipment Purpose"))
        purpose = _cell(equipment_purpose)
        allowed_purposes = _with_current(RECEIPT_EQUIPMENT_PURPOSES, current_purpose)
        if not purpose:
            if not existing or current_purpose:
                problems.append("Choose a purpose for this equipment receipt.")
        elif purpose not in allowed_purposes:
            problems.append("Choose a purpose for this equipment receipt.")
    elif category == CATEGORY_BUILDINGS:
        if _cell(subcategory) not in _with_current(RECEIPT_BUILDINGS, current_sub):
            problems.append("Choose a building.")
        elif subcategory == "Other" and not _cell(subcategory_detail) and not _cell((existing or {}).get("Subcategory Detail")):
            problems.append("Enter the building name.")
    elif category in (CATEGORY_BNSF, CATEGORY_FORESTRY):
        if _cell(subcategory) not in _with_current(RECEIPT_JOB_SUBCATEGORIES, current_sub):
            problems.append("Choose a " + category + " type.")
    elif category == CATEGORY_FUEL:
        if _cell(subcategory) not in _with_current(RECEIPT_FUEL_TYPES, current_sub):
            problems.append("Choose a fuel type.")
    elif category == CATEGORY_OTHER:
        comment = _cell(other_comment) or _cell(fields.get("notes")) or _cell(fields.get("purpose"))
        if not comment:
            problems.append("Enter a comment for this Other receipt.")
    return problems

# ── Records ──

def validate_receipt(fields):
    """List of problems that block saving. Empty list means OK."""
    problems = []
    if parse_receipt_date(fields.get("date")) is None:
        problems.append("Enter the receipt date.")
    amount = parse_amount(fields.get("amount"))
    if amount is None or amount <= 0:
        problems.append("Enter the amount, like 42.50.")
    if not _cell(fields.get("purpose")):
        problems.append("Enter the purpose.")
    return problems


def build_receipt_record(employee, fields, category, subcategory="", subcategory_detail="",
                         equipment_shares=None, equipment_purpose="", memo="",
                         statement_account="", ifta_state="", ifta_gallons="",
                         photo_link="", photo_file="", when=None, entry_id=None):
    when = _as_pacific(when)
    category = _cell(category)
    if category not in RECEIPT_CATEGORIES:
        raise ValueError("Choose a category from the list")
    subcategory = _cell(subcategory)
    subcategory_detail = _cell(subcategory_detail)
    equipment_purpose = _cell(equipment_purpose)
    memo = _cell(memo) or _cell(fields.get("memo")) or notes_without_no_copy(fields.get("notes"))
    other_comment = _cell(fields.get("other_comment"))
    no_copy_reason = _cell(fields.get("no_copy_reason"))
    # Other receipts keep the required comment in Notes. Everyone else stores
    # the memo in both Memo and Notes so older Notes-only readers still see it.
    # A no-copy reason is prefixed so Patti can see why there is no photo.
    notes = combine_receipt_notes(
        category, memo=memo, other_comment=other_comment, no_copy_reason=no_copy_reason,
    )
    job, expense_type = derived_job_and_expense(category, subcategory, equipment_purpose)
    credit = bool(fields.get("credit"))
    stored_amount = signed_receipt_amount(fields.get("amount"), credit=credit)
    gallons_n = parse_gallons(ifta_gallons)
    if credit and gallons_n is not None and gallons_n > 0:
        gallons_n = -gallons_n
    receipt_date = parse_receipt_date(fields.get("date"))
    vendor = resolve_vendor(fields.get("vendor_choice"), fields.get("vendor_other"))
    if not vendor:
        vendor = _cell(fields.get("vendor"))
    listed = match_listed_vendor(vendor)
    # Keep the Statement Account column (append-only; never delete it). Write
    # the listed vendor there so old statement-based totals stay in sync, and
    # clear it for a typed Other vendor so a leftover account cannot override
    # the new choice on a later edit.
    account = listed
    return {
        "Saved At": format_saved_at(when),
        "Entry ID": entry_id or new_entry_id(when),
        "Employee": _cell(employee),
        "Date": receipt_date.isoformat() if receipt_date else "",
        "Amount": format_amount(stored_amount),
        "Receipt Number": _cell(fields.get("number")),
        "Vendor": listed or vendor,
        "Purpose": _cell(fields.get("purpose")),
        "Job": job,
        "Expense Type": expense_type,
        "Photo Link": _cell(photo_link),
        "Photo File": _cell(photo_file),
        "Notes": notes,
        "Category": category,
        "Subcategory": subcategory,
        "Subcategory Detail": subcategory_detail,
        "Equipment Shares": format_equipment_shares(equipment_shares, credit=credit),
        "Equipment Purpose": equipment_purpose,
        "Memo": memo,
        "IFTA State": ifta_jurisdiction_code(ifta_state),
        "IFTA Gallons": format_gallons(gallons_n) if gallons_n is not None else _cell(ifta_gallons),
        "Statement Account": account,
    }


def _worksheet_or_none(spreadsheet, title):
    try:
        return spreadsheet.worksheet(title)
    except Exception as exc:
        name = type(exc).__name__
        message = str(exc).lower()
        if name in {"WorksheetNotFound", "NotFound"} or ("worksheet" in message and "not found" in message):
            return None
        raise


def _worksheet_column_count(ws):
    """Best known grid width for this worksheet, in columns."""
    count = getattr(ws, "col_count", None)
    if isinstance(count, int) and count > 0:
        return count
    try:
        header = ws.row_values(1)
    except Exception:
        return 0
    return len(header or [])


def _ensure_worksheet_width(ws, columns_needed):
    """Grow the worksheet so later header or row writes stay inside the grid.

    Google Sheets rejects update_cell and append_row past the tab's columnCount
    with APIError 'exceeds grid limits'. Tabs created before new Receipts
    columns were added are often only as wide as the original header.
    """
    columns_needed = int(columns_needed or 0)
    if columns_needed <= 0:
        return
    current = _worksheet_column_count(ws)
    if current >= columns_needed:
        return
    grow = columns_needed - current
    if hasattr(ws, "add_cols"):
        ws.add_cols(grow)
        return
    if hasattr(ws, "resize"):
        rows = getattr(ws, "row_count", None)
        if isinstance(rows, int) and rows > 0:
            ws.resize(rows=rows, cols=columns_needed)
        else:
            ws.resize(cols=columns_needed)


def format_sheets_save_error(exc):
    """Short on-screen caption for a Sheets save failure. No secrets."""
    name = type(exc).__name__ if exc is not None else "Error"
    code = getattr(exc, "code", None)
    message = ""
    error = getattr(exc, "error", None)
    if isinstance(error, dict):
        if code is None:
            code = error.get("code")
        message = _cell(error.get("message"))
    if not message and exc is not None:
        message = _cell(exc)
        prefix = name + ":"
        if message.startswith(prefix):
            message = message[len(prefix):].strip()
    if isinstance(code, int) and code < 0:
        code = None
    message = _short_sheets_error_message(message, code)
    parts = ["Save error:", name]
    if code not in (None, ""):
        parts.append(str(code))
    if message:
        parts.append(message)
    return " ".join(parts)


def _short_sheets_error_message(text, code=None, limit=200):
    """Keep status text short and drop anything that looks like a secret."""
    text = " ".join(_cell(text).split())
    if not text:
        return ""
    lowered = text.lower()
    secret_markers = (
        "private_key",
        "begin rsa",
        "begin private",
        "password=",
        'password:"',
        "password:'",
        "upload_token",
        "bearer ",
        "api_key",
        "client_secret",
        "-----begin",
    )
    if any(marker in lowered for marker in secret_markers):
        return "error details omitted"
    if code not in (None, ""):
        code_s = str(code)
        for prefix in (f"[{code_s}]:", f"{code_s}:", f"[{code_s}]"):
            if text.startswith(prefix):
                text = text[len(prefix):].strip()
                break
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _ensure_tab(spreadsheet, title, columns):
    """Create this tab with a header on first use. Leaves an existing header alone."""
    ws = _worksheet_or_none(spreadsheet, title)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=title, rows=500, cols=max(len(columns), 12))
        ws.append_row(list(columns), value_input_option="RAW")
        return ws, True
    header = [_cell(c) for c in ws.row_values(1)]
    if not header:
        _ensure_worksheet_width(ws, len(columns))
        ws.append_row(list(columns), value_input_option="RAW")
        return ws, True
    return ws, False


def ensure_receipts_columns(ws, columns=None):
    """Append any missing Receipts columns on the right. Never reorder existing headers."""
    columns = columns or RECEIPTS_COLUMNS
    header = [_cell(c) for c in ws.row_values(1)]
    if not header:
        return False
    missing = [col for col in columns if col not in header]
    if not missing:
        return False
    start = len(header) + 1
    _ensure_worksheet_width(ws, start + len(missing) - 1)
    for offset, col in enumerate(missing):
        ws.update_cell(1, start + offset, col)
    return True


def ensure_receipts_worksheet(spreadsheet):
    ws, created = _ensure_tab(spreadsheet, RECEIPTS_SHEET_TITLE, RECEIPTS_COLUMNS)
    if not created:
        ensure_receipts_columns(ws)
    return ws, created


def save_receipt_record(record, spreadsheet):
    """Append one receipt to the Receipts tab only."""
    ws, _created = ensure_receipts_worksheet(spreadsheet)
    header = [_cell(c) for c in ws.row_values(1)]
    if not header:
        raise RuntimeError("Receipts worksheet has no header")
    values = [str(record.get(c, "")) for c in header]
    _ensure_worksheet_width(ws, len(values))
    ws.append_row(values, value_input_option="RAW")
    return "Google Sheets (Receipts)"


def receipt_entry_id(record):
    return _cell((record or {}).get("Entry ID"))


def can_edit_receipt(record, user, office=False):
    """Employees may edit their own receipts. Ron and Patti may edit any from the office page."""
    user = _cell(user)
    if not user or not receipt_entry_id(record):
        return False
    if office:
        return user in RECEIPTS_OFFICE_USERS
    return _cell(record.get("Employee")) == user


def can_delete_receipt(record, user, office=False):
    """Same permission as editing: own receipts, or any from the office page."""
    return can_edit_receipt(record, user, office=office)


def receipt_picker_label(record, include_employee=False):
    """One-line label for the Saved receipts picker."""
    parts = []
    if include_employee:
        parts.append(_cell(record.get("Employee")) or "Unknown")
    parts.append(_cell(record.get("Date")) or "no date")
    parts.append(format_receipt_amount(record.get("Amount")))
    category = receipt_category(record)
    detail = receipt_detail(record)
    parts.append(category + ((" / " + detail) if detail else ""))
    if _cell(record.get("Vendor")):
        parts.append(_cell(record.get("Vendor")))
    entry = receipt_entry_id(record)
    if entry:
        parts.append(entry)
    return " | ".join(parts)


def prepare_receipt_edit(existing, updated, edited_by, when=None):
    """Keep the original entry, employee, saved time, and Drive photo unless a new photo was stored."""
    out = dict(updated or {})
    existing = existing or {}
    for col in RECEIPTS_PRESERVE_ON_EDIT:
        out[col] = existing.get(col, "")
    if not _cell(out.get("Photo Link")) and _cell(existing.get("Photo Link")):
        out["Photo Link"] = _cell(existing.get("Photo Link"))
        out["Photo File"] = _cell(existing.get("Photo File")) or _cell(out.get("Photo File"))
    elif not _cell(out.get("Photo File")) and _cell(existing.get("Photo File")):
        out["Photo File"] = _cell(existing.get("Photo File"))
    out["Edited At"] = format_saved_at(when)
    out["Edited By"] = _cell(edited_by)
    return out


def find_receipt_row_number(ws, entry_id):
    """1-based sheet row for this Entry ID. Uses the last match if a duplicate is already there."""
    values = ws.get_all_values()
    return _receipt_row_number_in_values(values, entry_id)


def _receipt_row_number_in_values(values, entry_id):
    entry_id = _cell(entry_id)
    if not entry_id:
        raise ValueError("This receipt has no entry id")
    if not values:
        raise RuntimeError("Receipts worksheet has no header")
    header = [_cell(c) for c in values[0]]
    try:
        idx = header.index("Entry ID")
    except ValueError as exc:
        raise RuntimeError("Receipts worksheet is missing the Entry ID column") from exc
    matches = []
    for row_number, row in enumerate(values[1:], start=2):
        if _cell(row[idx] if idx < len(row) else "") == entry_id:
            matches.append(row_number)
    if not matches:
        raise RuntimeError("Could not find that receipt on the Receipts tab")
    return matches[-1]


def receipt_delete_snapshot(record):
    """Stable fields used to confirm we are still looking at the same receipt."""
    record = record or {}
    return {field: _cell(record.get(field)) for field in RECEIPT_DELETE_MATCH_FIELDS}


def receipt_delete_preview(record):
    """Date, employee, vendor, and amount shown on the delete confirmation screen."""
    record = record or {}
    return {
        "Employee": _cell(record.get("Employee")) or "Unknown",
        "Date": _cell(record.get("Date")) or "no date",
        "Vendor": _cell(record.get("Vendor")) or "(no vendor)",
        "Amount": format_receipt_amount(record.get("Amount")),
    }


def format_receipt_delete_preview(record):
    preview = receipt_delete_preview(record)
    return "  •  ".join((preview["Employee"], preview["Date"], preview["Vendor"], preview["Amount"]))


def _same_receipt_delete_field(name, left, right):
    if name == "Amount":
        a, b = parse_amount(left), parse_amount(right)
        if a is not None and b is not None:
            return a == b
    if name == "Date":
        a, b = parse_receipt_date(left), parse_receipt_date(right)
        if a is not None and b is not None:
            return a == b
        return _cell(left) == _cell(right)
    return _cell(left) == _cell(right)


def receipt_matches_delete_snapshot(existing, expected):
    """True when the live row is still the same receipt the user confirmed."""
    if not expected:
        return bool(receipt_entry_id(existing))
    for field in RECEIPT_DELETE_MATCH_FIELDS:
        if not _same_receipt_delete_field(field, existing.get(field), expected.get(field)):
            return False
    return True


def drive_file_id(link):
    """Drive file id from a Photo Link, or empty when the link is not a Drive file URL."""
    text = _cell(link)
    if not text or "drive.google.com" not in text.lower():
        return ""
    patterns = (
        r"/file/d/([A-Za-z0-9_-]{4,})",
        r"/d/([A-Za-z0-9_-]{4,})",
        r"[?&]id=([A-Za-z0-9_-]{4,})",
        r"/open\?id=([A-Za-z0-9_-]{4,})",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return ""


def gcp_service_account_info(secrets):
    """Service account dict from secrets, or {} if it is missing or a placeholder. Never logs values."""
    section = _section(secrets, "gcp_service_account")
    if section is None:
        return {}
    try:
        info = dict(section)
    except Exception:
        return {}
    email = _cell(info.get("client_email"))
    key = _cell(info.get("private_key"))
    if not email or not key:
        return {}
    if "replace-with" in key.lower() or "replace-with" in email.lower():
        return {}
    return info


def trash_receipt_photo(file_id, secrets, trasher=None, session=None):
    """Move one Drive file to trash with the app service account. Never logs secrets."""
    file_id = _cell(file_id)
    if not file_id:
        raise ValueError("No Drive file id")
    if trasher is not None:
        return trasher(file_id, secrets, session=session)
    info = gcp_service_account_info(secrets)
    if not info:
        raise RuntimeError("Google Drive service account is not configured")
    from urllib.parse import quote

    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.service_account import Credentials

    creds = Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive"],
    )
    client = session or AuthorizedSession(creds)
    url = "https://www.googleapis.com/drive/v3/files/" + quote(file_id, safe="") + "?supportsAllDrives=true"
    resp = client.patch(url, json={"trashed": True}, timeout=30)
    if hasattr(resp, "raise_for_status"):
        resp.raise_for_status()
    return True


def _record_from_sheet_row(header, row):
    return {col: (_cell(row[idx]) if idx < len(row) else "") for idx, col in enumerate(header) if col}


def build_deleted_audit_record(record, deleted_by, photo_trash, when=None, detail=""):
    when = _as_pacific(when)
    record = record or {}
    return {
        "Deleted At": format_saved_at(when),
        "Deleted By": _cell(deleted_by),
        "Entry ID": receipt_entry_id(record),
        "Employee": _cell(record.get("Employee")),
        "Date": _cell(record.get("Date")),
        "Amount": format_amount(record.get("Amount")) or _cell(record.get("Amount")),
        "Vendor": _cell(record.get("Vendor")),
        "Purpose": _cell(record.get("Purpose")),
        "Category": receipt_category(record),
        "Subcategory": receipt_subcategory(record),
        "Photo Link": _cell(record.get("Photo Link")),
        "Photo File": _cell(record.get("Photo File")),
        "Photo Trash": _cell(photo_trash),
        "Detail": _cell(detail),
    }


def save_deleted_audit_record(record, spreadsheet):
    ws, _created = _ensure_tab(spreadsheet, RECEIPTS_DELETED_SHEET_TITLE, RECEIPTS_DELETED_COLUMNS)
    header = [_cell(c) for c in ws.row_values(1)]
    if not header:
        _ensure_worksheet_width(ws, len(RECEIPTS_DELETED_COLUMNS))
        ws.append_row(list(RECEIPTS_DELETED_COLUMNS), value_input_option="RAW")
        header = list(RECEIPTS_DELETED_COLUMNS)
    values = [str(record.get(c, "")) for c in header]
    _ensure_worksheet_width(ws, len(values))
    ws.append_row(values, value_input_option="RAW")


def delete_receipt_record(record, spreadsheet, deleted_by, office=False, when=None,
                          secrets=None, trasher=None, expected=None):
    """Remove the Receipts row for this Entry ID and move its Drive photo to trash.

    Locates the row by Entry ID and refuses to delete if the live row no longer
    matches the confirmed receipt. Existing Receipts headers are not changed.
    A photo-trash failure does not keep the row; a warning is returned instead.
    """
    entry_id = receipt_entry_id(record)
    if not entry_id:
        raise ValueError("This receipt has no entry id")
    deleted_by = _cell(deleted_by)
    if not deleted_by:
        raise ValueError("A person is required to delete a receipt")
    if not can_delete_receipt(record, deleted_by, office=office):
        raise ValueError("You can only delete your own receipts.")
    ws = _worksheet_or_none(spreadsheet, RECEIPTS_SHEET_TITLE)
    if ws is None:
        raise RuntimeError("Receipts worksheet was not found")
    values = ws.get_all_values()
    row_number = _receipt_row_number_in_values(values, entry_id)
    if row_number < 2:
        raise RuntimeError("Refusing to delete the Receipts header row")
    header = [_cell(c) for c in values[0]]
    existing = _record_from_sheet_row(header, values[row_number - 1])
    if not can_delete_receipt(existing, deleted_by, office=office):
        raise ValueError("You can only delete your own receipts.")
    snapshot = expected if expected is not None else receipt_delete_snapshot(record)
    if not receipt_matches_delete_snapshot(existing, snapshot):
        raise RuntimeError(RECEIPT_DELETE_CHANGED_NOTE)
    if not hasattr(ws, "delete_rows"):
        raise RuntimeError("This spreadsheet cannot delete a Receipts row")
    ws.delete_rows(row_number)

    file_id = drive_file_id(existing.get("Photo Link"))
    photo_trash = PHOTO_TRASH_SKIPPED
    warning = ""
    detail = ""
    if file_id:
        try:
            trash_receipt_photo(file_id, secrets, trasher=trasher)
            photo_trash = PHOTO_TRASH_TRASHED
        except Exception:
            photo_trash = PHOTO_TRASH_FAILED
            warning = PHOTO_TRASH_FAILED_NOTE
            detail = "Photo could not be moved to the Drive trash."

    audit_error = ""
    try:
        save_deleted_audit_record(
            build_deleted_audit_record(
                existing, deleted_by, photo_trash, when=when, detail=detail,
            ),
            spreadsheet,
        )
    except Exception:
        audit_error = "The deletion was not logged on the Receipts Deleted tab."
        warning = (warning + " " if warning else "") + audit_error

    return {
        "status": "deleted",
        "entry_id": entry_id,
        "photo_trash": photo_trash,
        "warning": warning,
        "audit_error": audit_error,
    }


def update_receipt_record(record, spreadsheet, edited_by, office=False, when=None):
    """Update the existing Receipts row for this Entry ID. Never appends a second row."""
    entry_id = receipt_entry_id(record)
    if not entry_id:
        raise ValueError("This receipt has no entry id")
    edited_by = _cell(edited_by)
    if not edited_by:
        raise ValueError("An editor is required")
    ws, _created = ensure_receipts_worksheet(spreadsheet)
    ensure_receipts_columns(ws)
    values = ws.get_all_values()
    if not values:
        raise RuntimeError("Receipts worksheet has no header")
    header = [_cell(c) for c in values[0]]
    row_number = find_receipt_row_number(ws, entry_id)
    existing_row = values[row_number - 1]
    existing = {col: (_cell(existing_row[idx]) if idx < len(existing_row) else "") for idx, col in enumerate(header) if col}
    if not can_edit_receipt(existing, edited_by, office=office):
        raise ValueError("You can only edit your own receipts.")
    merged = prepare_receipt_edit(existing, record, edited_by, when=when)
    for col_name in header:
        if not col_name or col_name in RECEIPTS_PRESERVE_ON_EDIT:
            continue
        if col_name not in merged and col_name not in ("Edited At", "Edited By"):
            continue
        col_number = header.index(col_name) + 1
        ws.update_cell(row_number, col_number, str(merged.get(col_name, "")))
    return "Google Sheets (Receipts)"


def _records(ws, columns):
    values = ws.get_all_values()
    if not values:
        return []
    header = [_cell(c) for c in values[0]]
    out = []
    for row in values[1:]:
        if not any(_cell(c) for c in row):
            continue
        rec = {c: "" for c in columns}
        for idx, col in enumerate(header):
            if col:
                rec[col] = _cell(row[idx]) if idx < len(row) else ""
        out.append(rec)
    return out


def load_receipts_readonly(spreadsheet, employee=None):
    """Read the Receipts tab without creating it. Optionally one employee only."""
    ws = _worksheet_or_none(spreadsheet, RECEIPTS_SHEET_TITLE)
    if ws is None:
        return []
    records = _records(ws, RECEIPTS_COLUMNS)
    if employee:
        records = [r for r in records if _cell(r.get("Employee")) == _cell(employee)]
    return sort_receipts(records)


def sort_receipts(records):
    """Newest receipt date first, then newest save."""
    return sorted(
        list(records or []),
        key=lambda r: (_cell(r.get("Date")), _cell(r.get("Saved At"))),
        reverse=True,
    )


def saved_date(record):
    """Pacific calendar date the row was saved."""
    return parse_receipt_date(_cell(record.get("Saved At"))[:10])


# ── Periods ──

def period_for(day, anchor=None):
    """(start Sunday, end Saturday) of the bi-weekly period that holds day."""
    anchor = anchor or RECEIPTS_PERIOD_ANCHOR
    if isinstance(day, datetime):
        day = _as_pacific(day).date()
    offset = (day - anchor).days // RECEIPTS_PERIOD_DAYS
    start = anchor + timedelta(days=offset * RECEIPTS_PERIOD_DAYS)
    return start, start + timedelta(days=RECEIPTS_PERIOD_DAYS - 1)


def previous_period(day, anchor=None):
    start, _end = period_for(day, anchor)
    return period_for(start - timedelta(days=1), anchor)


def summary_due_on(day, anchor=None):
    """True on the Monday right after a period ends. That is when the auto send would run."""
    if isinstance(day, datetime):
        day = _as_pacific(day).date()
    if day.weekday() != 0:
        return False
    start, _end = period_for(day, anchor)
    return (day - start).days == 1


def period_label(start, end):
    if start.year == end.year:
        return start.strftime("%b %-d") + " – " + end.strftime("%b %-d, %Y")
    return start.strftime("%b %-d, %Y") + " – " + end.strftime("%b %-d, %Y")


def in_period(record, start, end):
    """A receipt belongs to the period it was saved in (Pacific), so none is missed or counted twice."""
    day = saved_date(record)
    return day is not None and start <= day <= end


def period_to_date(day, anchor=None):
    """Start of the in-progress pay period through day (Pacific)."""
    if isinstance(day, datetime):
        day = _as_pacific(day).date()
    start, _end = period_for(day, anchor)
    return start, day


def month_to_date(day):
    """First day of day's calendar month through day (Pacific)."""
    if isinstance(day, datetime):
        day = _as_pacific(day).date()
    return day.replace(day=1), day


def _ordered_dates(start, end):
    if start is None or end is None:
        return start, end
    if end < start:
        return end, start
    return start, end


def resolve_summary_range(kind, today=None, period=None, custom_start=None, custom_end=None, anchor=None):
    """(start, end) for a live-view range choice. Dates are inclusive, counted by day entered.

    All dates returns (None, None), meaning no date filter.
    """
    today = today or now_pacific().date()
    if isinstance(today, datetime):
        today = _as_pacific(today).date()
    if kind == RANGE_ALL_DATES:
        return None, None
    if kind == RANGE_PERIOD_TO_DATE:
        return period_to_date(today, anchor)
    if kind == RANGE_THIS_MONTH:
        return month_to_date(today)
    if kind == RANGE_PAY_PERIOD:
        if period:
            return period[0], period[1]
        return period_for(today, anchor)
    start, end = _ordered_dates(custom_start, custom_end)
    if start is None or end is None:
        return period_to_date(today, anchor)
    return start, end


def summary_range_label(start, end, kind=""):
    if kind == RANGE_ALL_DATES or start is None or end is None:
        return "All dates"
    label = period_label(start, end)
    if kind == RANGE_PERIOD_TO_DATE:
        return label + " (period to date)"
    if kind == RANGE_THIS_MONTH:
        return label + " (this month)"
    return label


def _filter_value(value):
    text = _cell(value)
    if not text or text == FILTER_ALL:
        return ""
    return text


def filter_receipts(records, start, end, employee=None, category=None, subcategory=None,
                    vendor=None, statement_account=None, job=None, expense_type=None):
    """Receipts saved in [start, end] (Pacific), optionally narrowed by employee, category, or vendor."""
    employee = _filter_value(employee)
    category = _filter_value(category)
    subcategory = _filter_value(subcategory)
    vendor = _filter_value(vendor) or _filter_value(statement_account)
    job = _filter_value(job)
    expense_type = _filter_value(expense_type)
    if start is None or end is None:
        out = list(records or [])
    else:
        out = [r for r in (records or []) if in_period(r, start, end)]
    if employee:
        out = [r for r in out if _cell(r.get("Employee")) == employee]
    if category:
        out = [r for r in out if receipt_category(r) == category]
    if subcategory:
        out = [r for r in out if receipt_subcategory(r) == subcategory]
    if vendor:
        if vendor in (RECEIPT_STATEMENT_NONE, VENDOR_NONE_LABEL):
            out = [r for r in out if not receipt_vendor(r)]
        else:
            wanted = match_listed_vendor(vendor) or vendor
            out = [r for r in out if receipt_vendor(r) == wanted]
    if job:
        out = [r for r in out if receipt_job(r) == job]
    if expense_type:
        out = [r for r in out if receipt_expense_type(r) == expense_type]
    return out


def filter_key(employee=None, category=None, subcategory=None, vendor=None,
               statement_account=None, job=None, expense_type=None):
    """Stable suffix for the send-dedupe key. Empty when no filters are on."""
    parts = []
    employee = _filter_value(employee)
    category = _filter_value(category)
    subcategory = _filter_value(subcategory)
    vendor = _filter_value(vendor) or _filter_value(statement_account)
    job = _filter_value(job)
    expense_type = _filter_value(expense_type)
    if employee:
        parts.append("emp=" + employee)
    if category:
        parts.append("cat=" + category)
    if subcategory:
        parts.append("sub=" + subcategory)
    if vendor:
        parts.append("vendor=" + vendor)
    if job:
        parts.append("job=" + job)
    if expense_type:
        parts.append("type=" + expense_type)
    return "|".join(parts)


# ── Totals and summary ──

def _ordered(totals, order):
    out = {k: totals[k] for k in order if k in totals}
    for key in sorted(k for k in totals if k not in out):
        out[key] = totals[key]
    return out


def receipt_job(record):
    return _cell(record.get("Job")) or "Other"


def receipt_expense_type(record):
    return _cell(record.get("Expense Type")) or "Other"


def expense_type_totals(records):
    """{expense type: total} in RECEIPT_EXPENSE_TYPES order, only types that have receipts."""
    totals = {}
    for rec in records or []:
        key = receipt_expense_type(rec)
        totals[key] = round(totals.get(key, 0.0) + (parse_amount(rec.get("Amount")) or 0.0), 2)
    return _ordered(totals, RECEIPT_EXPENSE_TYPES)


def job_expense_totals(records):
    """{job: {"total": x, "types": {expense type: y}}} in menu order, only jobs that have receipts."""
    by_job = {}
    for rec in records or []:
        by_job.setdefault(receipt_job(rec), []).append(rec)
    out = {}
    for job, mine in _ordered(by_job, RECEIPT_JOBS).items():
        out[job] = {"total": grand_total(mine), "types": expense_type_totals(mine)}
    return out


def subcategory_totals(records):
    """{detail or category: total} for one category's receipts."""
    totals = {}
    for rec in records or []:
        key = receipt_detail(rec) or receipt_category(rec)
        totals[key] = round(totals.get(key, 0.0) + (parse_amount(rec.get("Amount")) or 0.0), 2)
    return totals


def category_totals(records):
    """{category: {"total": x, "details": {sub-item: y}}} in menu order."""
    by_cat = {}
    for rec in records or []:
        by_cat.setdefault(receipt_category(rec), []).append(rec)
    out = {}
    for category, mine in _ordered(by_cat, RECEIPT_CATEGORIES).items():
        details = subcategory_totals(mine)
        # A category with no sub-item (Dues, Office Supplies, ...) does not need a detail row.
        if list(details.keys()) == [category]:
            details = {}
        out[category] = {"total": grand_total(mine), "details": details}
    return out


def totals_rows(records):
    """Rows for a Category / Detail / Total table, then each category subtotal, then the grand total."""
    rows = []
    for category, info in category_totals(records).items():
        if info["details"]:
            for kind, amount in info["details"].items():
                rows.append({"Category": category, "Detail": kind, "Total": amount})
        rows.append({"Category": category + " total", "Detail": "", "Total": info["total"]})
    if rows:
        rows.append({"Category": "All categories", "Detail": "", "Total": grand_total(records)})
    return rows


def statement_month_key(record):
    day = saved_date(record) or parse_receipt_date(record.get("Date"))
    return day.strftime("%Y-%m") if day else ""


def statement_month_label(key):
    parsed = parse_receipt_date(key + "-01") if key else None
    return parsed.strftime("%b %Y") if parsed else key


def vendor_totals(records):
    """{vendor: {"total": x, "months": {YYYY-MM: y}}} including a no-vendor bucket."""
    by_vendor = {}
    for rec in records or []:
        name = receipt_vendor(rec) or VENDOR_NONE_LABEL
        by_vendor.setdefault(name, []).append(rec)
    order = list(RECEIPT_VENDORS_LISTED)
    out = {}
    for name, mine in _ordered(by_vendor, order).items():
        months = {}
        for rec in mine:
            key = statement_month_key(rec)
            if not key:
                continue
            months[key] = round(months.get(key, 0.0) + (parse_amount(rec.get("Amount")) or 0.0), 2)
        out[name] = {"total": grand_total(mine), "months": dict(sorted(months.items()))}
    return out


def vendor_totals_rows(records):
    """Rows for Vendor / Month / Total, then each vendor subtotal, then the grand total."""
    rows = []
    grouped = vendor_totals(records)
    for name, info in grouped.items():
        for month, amount in info["months"].items():
            rows.append({"Vendor": name, "Month": statement_month_label(month), "Total": amount})
        rows.append({"Vendor": name + " total", "Month": "", "Total": info["total"]})
    if rows:
        rows.append({"Vendor": "All vendors", "Month": "", "Total": grand_total(records)})
    return rows


def statement_account_totals(records):
    """Back-compat alias for vendor_totals."""
    return vendor_totals(records)


def statement_totals_rows(records):
    """Back-compat rows using the Vendor heading."""
    return vendor_totals_rows(records)


def query_subtotal_sections(employee=None, vendor=None, category=None):
    """Headings and kinds of sub-total tables for the current office query.

    One employee: break down by category (and vendor). One vendor: by employee
    (and category). One category: by employee (and vendor). Otherwise show all
    three breakdowns.
    """
    emp = _filter_value(employee)
    vend = _filter_value(vendor)
    cat = _filter_value(category)
    if emp and not vend and not cat:
        return (
            ("Totals by category", "category"),
            ("Totals by vendor and month", "vendor"),
        )
    if vend and not emp and not cat:
        return (
            ("Totals by employee", "employee"),
            ("Totals by category", "category"),
        )
    if cat and not emp and not vend:
        return (
            ("Totals by employee", "employee"),
            ("Totals by vendor and month", "vendor"),
        )
    return (
        ("Totals by employee", "employee"),
        ("Totals by category", "category"),
        ("Totals by vendor and month", "vendor"),
    )


def grand_total(records):
    return round(sum(parse_amount(r.get("Amount")) or 0.0 for r in records or []), 2)


def employee_totals_rows(records):
    """One row per employee, in first-seen order, then a grand total when there is more than one person."""
    names = []
    by_name = {}
    for rec in records or []:
        name = _cell(rec.get("Employee")) or "Unknown"
        if name not in by_name:
            names.append(name)
            by_name[name] = []
        by_name[name].append(rec)
    rows = [{"Employee": name, "Receipts": len(by_name[name]), "Total": grand_total(by_name[name])} for name in names]
    if len(rows) > 1:
        rows.append({"Employee": "All employees", "Receipts": len(records or []), "Total": grand_total(records)})
    return rows


def office_table_rows(records):
    """Rows for the live office table and CSV: saved date, employee, receipt fields, photo link."""
    rows = []
    for rec in sort_receipts(records):
        saved = _cell(rec.get("Saved At"))
        rows.append({
            "Saved": saved[:10] if saved else "",
            "Employee": _cell(rec.get("Employee")),
            "Receipt date": _cell(rec.get("Date")),
            "Vendor": receipt_vendor(rec),
            "Purpose": _cell(rec.get("Purpose")),
            "Receipt #": _cell(rec.get("Receipt Number")),
            "Category": receipt_category(rec),
            "Detail": receipt_detail(rec),
            "Amount": format_receipt_amount(rec.get("Amount")),
            "Photo": receipt_photo_display(rec),
        })
    return rows


def summary_csv(records):
    """CSV of the shown office rows. Amounts keep the dollar sign used on the page."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(OFFICE_TABLE_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in office_table_rows(records):
        writer.writerow({k: row.get(k, "") for k in OFFICE_TABLE_COLUMNS})
    return buf.getvalue()


def build_summary(records, start, end, employees=None, employee=None, category=None, subcategory=None,
                  vendor=None, statement_account=None, job=None, expense_type=None, range_kind=""):
    """Per-employee totals and line items for receipts saved in [start, end], optionally filtered."""
    chosen = filter_receipts(
        records, start, end, employee=employee, category=category, subcategory=subcategory,
        vendor=vendor, statement_account=statement_account, job=job, expense_type=expense_type,
    )
    names = []
    for name in list(employees or []) + [_cell(r.get("Employee")) for r in chosen]:
        if name and name not in names:
            names.append(name)
    people = []
    for name in names:
        mine = sort_receipts([r for r in chosen if _cell(r.get("Employee")) == name])
        if not mine:
            continue
        people.append({
            "employee": name,
            "categories": category_totals(mine),
            "jobs": job_expense_totals(mine),
            "types": expense_type_totals(mine),
            "total": grand_total(mine),
            "items": list(reversed(mine)),
        })
    return {
        "start": start,
        "end": end,
        "label": summary_range_label(start, end, range_kind),
        "range_kind": range_kind or "",
        "employee_filter": _filter_value(employee),
        "category_filter": _filter_value(category),
        "subcategory_filter": _filter_value(subcategory),
        "vendor_filter": _filter_value(vendor) or _filter_value(statement_account),
        "job_filter": _filter_value(job),
        "expense_type_filter": _filter_value(expense_type),
        "employees": people,
        "count": len(chosen),
        "total": grand_total(chosen),
    }


def summary_filters_label(summary):
    parts = []
    if summary.get("employee_filter"):
        parts.append("Employee: " + summary["employee_filter"])
    if summary.get("category_filter"):
        parts.append("Category: " + summary["category_filter"])
    if summary.get("subcategory_filter"):
        parts.append("Detail: " + summary["subcategory_filter"])
    if summary.get("vendor_filter"):
        parts.append("Vendor: " + summary["vendor_filter"])
    if summary.get("job_filter"):
        parts.append("Job: " + summary["job_filter"])
    if summary.get("expense_type_filter"):
        parts.append("Expense type: " + summary["expense_type_filter"])
    return ", ".join(parts)


def summary_subject(summary):
    return "CVH employee receipts: " + summary["label"]


def summary_intro(summary):
    if summary.get("range_kind") == RANGE_ALL_DATES or not summary.get("start"):
        return "All employee receipts."
    return "Employee receipts saved " + summary["label"] + "."


def summary_text(summary):
    lines = [
        summary_intro(summary),
        "Receipts: " + str(summary["count"]) + "   Total: " + format_receipt_amount(summary["total"]),
    ]
    filters = summary_filters_label(summary)
    if filters:
        lines.append("Filters: " + filters)
    lines.append("")
    if not summary["employees"]:
        lines.append("No receipts were saved in this range.")
    for person in summary["employees"]:
        lines.append(person["employee"] + " – " + format_receipt_amount(person["total"]))
        for category, info in person["categories"].items():
            lines.append("  " + category + ": " + format_receipt_amount(info["total"]))
            for kind, amount in info["details"].items():
                lines.append("    " + kind + ": " + format_receipt_amount(amount))
        lines.append("  By category: " + ", ".join(
            category + " " + format_receipt_amount(info["total"]) for category, info in person["categories"].items()))
        lines.append("  Receipts:")
        for rec in person["items"]:
            bits = [
                rec.get("Date") or "no date",
                format_receipt_amount(rec.get("Amount")),
                receipt_category(rec) + ((" / " + receipt_detail(rec)) if receipt_detail(rec) else ""),
                rec.get("Purpose") or "",
            ]
            if receipt_vendor(rec):
                bits.append(receipt_vendor(rec))
            if rec.get("Receipt Number"):
                bits.append("#" + rec["Receipt Number"])
            lines.append("  - " + " | ".join(b for b in bits if b))
            link = _cell(rec.get("Photo Link"))
            lines.append("    Photo: " + (link if link.startswith("http") else NO_RECEIPT_COPY_PHOTO_LABEL))
        lines.append("")
    lines.append("Sent by the CVH Employee Tool.")
    return "\n".join(lines)


def summary_html(summary):
    out = [
        "<p>" + escape(summary_intro(summary)) + "<br>",
        "Receipts: " + str(summary["count"]) + " &nbsp; Total: <b>" + escape(format_receipt_amount(summary["total"])) + "</b>",
    ]
    filters = summary_filters_label(summary)
    if filters:
        out.append("<br>Filters: " + escape(filters))
    out.append("</p>")
    if not summary["employees"]:
        out.append("<p>No receipts were saved in this range.</p>")
    cell = 'style="border:1px solid #ccc;padding:4px 6px;text-align:left"'
    for person in summary["employees"]:
        out.append("<h3>" + escape(person["employee"]) + " – " + escape(format_receipt_amount(person["total"])) + "</h3>")
        out.append('<table style="border-collapse:collapse"><tr><th ' + cell + ">Category</th><th " + cell
                   + ">Detail</th><th " + cell + ">Total</th></tr>")
        for category, info in person["categories"].items():
            for kind, amount in info["details"].items():
                out.append("<tr><td " + cell + ">" + escape(category) + "</td><td " + cell + ">" + escape(kind) + "</td><td "
                           + cell + ">" + escape(format_receipt_amount(amount)) + "</td></tr>")
            out.append("<tr><td " + cell + "><b>" + escape(category) + " total</b></td><td " + cell + "></td><td " + cell
                       + "><b>" + escape(format_receipt_amount(info["total"])) + "</b></td></tr>")
        out.append("</table>")
        out.append("<p>By category: " + escape(", ".join(
            category + " " + format_receipt_amount(info["total"]) for category, info in person["categories"].items())) + "</p>")
        out.append('<table style="border-collapse:collapse"><tr>' + "".join(
            "<th " + cell + ">" + h + "</th>" for h in ("Date", "Amount", "Category", "Detail", "Purpose", "Vendor", "Receipt #", "Photo")
        ) + "</tr>")
        for rec in person["items"]:
            link = _cell(rec.get("Photo Link"))
            photo = ('<a href="' + escape(link, quote=True) + '">Open photo</a>') if link.startswith("http") else escape(
                NO_RECEIPT_COPY_PHOTO_LABEL)
            out.append("<tr>" + "".join("<td " + cell + ">" + v + "</td>" for v in (
                escape(rec.get("Date") or ""), escape(format_receipt_amount(rec.get("Amount"))), escape(receipt_category(rec)),
                escape(receipt_detail(rec)),
                escape(rec.get("Purpose") or ""), escape(receipt_vendor(rec)), escape(rec.get("Receipt Number") or ""),
                photo,
            )) + "</tr>")
        out.append("</table>")
    out.append("<p style=\"color:#666\">Sent by the CVH Employee Tool.</p>")
    return "".join(out)



# ── IFTA report (from employee receipts, by the date on the receipt) ──

IFTA_TABLE_COLUMNS = (
    "Receipt date",
    "Employee",
    "Vendor",
    "Category",
    "Detail",
    "State",
    "Gallons",
    "Amount",
    "Photo",
)


def ifta_receipts_in_quarter(records, year, quarter):
    """Ground/vehicle fuel receipts whose receipt date falls in this IFTA quarter."""
    _year, _q, start, end = ifta_quarter(date(int(year), (int(quarter) - 1) * 3 + 1, 1))
    out = []
    for rec in records or []:
        if not is_ifta_record(rec):
            continue
        day = receipt_date_or_saved(rec)
        if day is not None and start <= day <= end:
            out.append(rec)
    return sort_receipts(out)


def ifta_gallons_by_state(records):
    """{state code: gallons} in jurisdiction order, then any unknown codes."""
    totals = {}
    unknown = 0.0
    for rec in records or []:
        gallons = ifta_gallons(rec) or 0.0
        state = ifta_state(rec)
        if not state:
            unknown = round(unknown + gallons, 3)
            continue
        totals[state] = round(totals.get(state, 0.0) + gallons, 3)
    out = _ordered(totals, IFTA_JURISDICTION_CODES)
    if unknown:
        out["(no state)"] = unknown
    return out


def ifta_state_rows(records):
    rows = []
    totals = ifta_gallons_by_state(records)
    for state, gallons in totals.items():
        label = ifta_jurisdiction_label(state) if state in IFTA_JURISDICTION_CODES else state
        rows.append({"State": label, "Gallons": format_gallons(gallons)})
    if rows:
        total = round(sum(parse_gallons(r["Gallons"]) or 0.0 for r in rows), 3)
        rows.append({"State": "All states", "Gallons": format_gallons(total)})
    return rows


def ifta_table_rows(records):
    rows = []
    for rec in sort_receipts(records):
        rows.append({
            "Receipt date": _cell(rec.get("Date")),
            "Employee": _cell(rec.get("Employee")),
            "Vendor": _cell(rec.get("Vendor")),
            "Category": receipt_category(rec),
            "Detail": receipt_detail(rec),
            "State": ifta_state(rec),
            "Gallons": format_gallons(rec.get("IFTA Gallons")) if parse_gallons(rec.get("IFTA Gallons")) is not None else "",
            "Amount": format_receipt_amount(rec.get("Amount")),
            "Photo": receipt_photo_display(rec),
        })
    return rows


def ifta_csv(records, year=None, quarter=None):
    """CSV of gallons by state, then the fuel receipts in the quarter."""
    buf = io.StringIO()
    if year and quarter:
        _y, _q, start, end = ifta_quarter(date(int(year), (int(quarter) - 1) * 3 + 1, 1))
        buf.write("IFTA gallons " + ifta_quarter_label(year, quarter) + " (" + period_label(start, end) + ")\n")
    writer = csv.DictWriter(buf, fieldnames=("State", "Gallons"), lineterminator="\n")
    writer.writeheader()
    for row in ifta_state_rows(records):
        writer.writerow(row)
    buf.write("\n")
    writer = csv.DictWriter(buf, fieldnames=list(IFTA_TABLE_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in ifta_table_rows(records):
        writer.writerow({k: row.get(k, "") for k in IFTA_TABLE_COLUMNS})
    return buf.getvalue()


# ── Sending ──

def mail_ready(secrets):
    """True when the company Gmail mailbox (the timesheet one) is enabled and has its app password."""
    if not company_mail.company_mail_ready(secrets):
        return False
    return company_mail.company_backend(secrets) in ("gmail_smtp", "smtp")


def auto_send_enabled(secrets):
    """Automatic bi-weekly sending. OFF unless [receipts_mail].auto_send = true."""
    return _flag(_section(secrets, RECEIPT_MAIL_SECTION), "auto_send")


def recipient(secrets):
    section = _section(secrets, RECEIPT_MAIL_SECTION)
    if section is not None:
        try:
            if "recipient" in section:
                value = tm._lower_email(section["recipient"])
                if value:
                    return value
        except Exception:
            pass
    return tm.timesheet_mail_recipient(secrets)


def idempotency_key(summary):
    """Dedupe key for a send. Includes the date range, and any filters, so a custom range
    or a filtered view does not clash with a different period or unfiltered send."""
    if summary.get("range_kind") == RANGE_ALL_DATES or not summary.get("start") or not summary.get("end"):
        key = "receipts:all"
    else:
        key = "receipts:" + summary["start"].isoformat() + ":" + summary["end"].isoformat()
    suffix = filter_key(
        employee=summary.get("employee_filter"),
        category=summary.get("category_filter"),
        subcategory=summary.get("subcategory_filter"),
        vendor=summary.get("vendor_filter"),
        job=summary.get("job_filter"),
        expense_type=summary.get("expense_type_filter"),
    )
    if suffix:
        key += ":" + suffix
    return key


def already_sent(audit_records, summary):
    key = idempotency_key(summary)
    return any(
        _cell(r.get("Idempotency Key")) == key and _cell(r.get("Status")) in (STATUS_SENT, STATUS_UNCERTAIN)
        for r in (audit_records or [])
    )


def build_message(summary, secrets, to=None, subject_prefix=""):
    address = company_mail.mailbox_address(secrets)
    msg = EmailMessage()
    msg["From"] = formataddr((DISPLAY_NAME, address))
    msg["To"] = to or recipient(secrets)
    msg["Subject"] = (subject_prefix or "") + summary_subject(summary)
    msg.set_content(summary_text(summary))
    msg.add_alternative(summary_html(summary), subtype="html")
    return msg


def _default_smtp_send(username, password, message, backend="gmail_smtp"):
    if backend == "gmail_smtp":
        return company_mail._default_gmail_smtp_send(username, password, message)
    return company_mail._default_office_smtp_send(username, password, message)


def send_summary(summary, secrets, *, trigger="Manual", audit_records=None, allow_resend=False, smtp_send=None,
                 to=None, subject_prefix=""):
    """Send the summary from the company mailbox. Inject smtp_send in tests; nothing else sends.

    to and subject_prefix are for a one-off test send. A test send ("Test" trigger) is never
    treated as the period's real send and skips the duplicate check.
    """
    to = tm._lower_email(to) if to else ""
    is_test = trigger == "Test"
    if is_test and not to:
        raise ValueError("A test send needs an explicit --to address")
    result = {
        "status": STATUS_DENIED,
        "error": "",
        "idempotency_key": ("test:" if is_test else "") + idempotency_key(summary),
        "to": to or recipient(secrets),
        "from": company_mail.mailbox_address(secrets),
        "trigger": trigger,
    }
    if not mail_ready(secrets):
        result["error"] = MAIL_NOT_READY_MESSAGE
        return result
    if trigger == "Automatic" and not auto_send_enabled(secrets):
        result["status"] = STATUS_SKIPPED
        result["error"] = "Automatic receipts email is off."
        return result
    if not is_test and already_sent(audit_records, summary) and not allow_resend:
        result["status"] = STATUS_DUPLICATE
        result["error"] = "This receipts summary was already sent."
        return result
    section = _section(secrets, company_mail.COMPANY_SECTION)
    address = company_mail.mailbox_address(secrets)
    username = company_mail._login_username(section, address)
    password = company_mail._secret_text(section, "password")
    backend = company_mail.company_backend(secrets)
    try:
        message = build_message(summary, secrets, to=to or None, subject_prefix=subject_prefix)
        if smtp_send is not None:
            smtp_send(username, password, message)
        else:
            _default_smtp_send(username, password, message, backend=backend)
        result["status"] = STATUS_SENT
    except Exception as exc:
        text = tm.sanitize_mail_error(exc, extra=(password,))
        lowered = text.lower()
        if "535" in lowered or "auth" in lowered:
            result["status"] = STATUS_DENIED
            result["error"] = "The company mailbox rejected the login. Ask the office."
        else:
            result["status"] = STATUS_UNCERTAIN
            result["error"] = "The company mailbox did not return a clear result. Check the Sent folder."
        if password and password in result["error"]:
            result["error"] = result["error"].replace(password, "[redacted]")
    return result


def build_mail_audit_record(summary, result, when=None, sent_by=""):
    return {
        "Timestamp": format_saved_at(when),
        "Period Start": summary["start"].isoformat() if summary.get("start") else "",
        "Period End": summary["end"].isoformat() if summary.get("end") else "",
        "Trigger": _cell(result.get("trigger")),
        "Sent By": _cell(sent_by) or ("Schedule" if result.get("trigger") == "Automatic" else ""),
        "Status": _cell(result.get("status")),
        "To": _cell(result.get("to")),
        "From": _cell(result.get("from")),
        "Receipts": str(summary["count"]),
        "Total": "%.2f" % summary["total"],
        "Idempotency Key": _cell(result.get("idempotency_key")),
        "Detail": _cell(result.get("error")),
    }


def load_mail_audit_readonly(spreadsheet):
    ws = _worksheet_or_none(spreadsheet, RECEIPTS_MAIL_SHEET_TITLE)
    if ws is None:
        return []
    return _records(ws, RECEIPTS_MAIL_COLUMNS)


def save_mail_audit_record(record, spreadsheet):
    ws, _created = _ensure_tab(spreadsheet, RECEIPTS_MAIL_SHEET_TITLE, RECEIPTS_MAIL_COLUMNS)
    header = [_cell(c) for c in ws.row_values(1)]
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")


def run_scheduled_send(spreadsheet, secrets, today=None, smtp_send=None, force_period=None):
    """What the bi-weekly job runs. Returns (status, detail). Sends only when every gate is open."""
    today = today or now_pacific().date()
    if not auto_send_enabled(secrets):
        return STATUS_SKIPPED, "Automatic receipts email is off ([receipts_mail].auto_send is not true)."
    if force_period is None and not summary_due_on(today):
        return STATUS_SKIPPED, "Not a send day. The next send is the Monday after the period ends."
    start, end = force_period or previous_period(today)
    records = load_receipts_readonly(spreadsheet)
    summary = build_summary(records, start, end)
    audit = load_mail_audit_readonly(spreadsheet)
    result = send_summary(summary, secrets, trigger="Automatic", audit_records=audit, smtp_send=smtp_send)
    if result["status"] in (STATUS_SENT, STATUS_UNCERTAIN, STATUS_DENIED):
        save_mail_audit_record(build_mail_audit_record(summary, result), spreadsheet)
    return result["status"], result.get("error") or summary["label"]
