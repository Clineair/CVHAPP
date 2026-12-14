"""Worker Protection Standard handler training records.

No Streamlit and no Google API. The app stores one row per attendee on the
WPS Handler Training sheet and a short Yearly Items row for the session year.
Nothing in this module deletes a row. A record dated within the last two
years is marked protected so a later cleanup cannot drop it.
"""
from __future__ import annotations

from datetime import date, datetime
from io import BytesIO

ITEM_NAME = "WPS Handler Training"
SHEET_TITLE = "WPS Handler Training"
GROUP_NAME = "Training"
ADMIN_NAME = "Ron Cline"
RETENTION_YEARS = 2
DUE_SOON_DAYS = 30
EMPLOYER = "Central Valley Helicopters, 891 Prater Rd, Ellensburg, WA 98926"
DEFAULT_TRAINER = "Ron Cline"
DEFAULT_QUALIFICATION = "Certified applicator, ch. 17.21 RCW, WSDA license no. 399"
DEFAULT_LANGUAGE = "English"
LANGUAGES = ("English", "Spanish")

VIDEO_TITLE = "Worker Protection Standard (WPS) for Pesticide Handlers"
VIDEO_APPROVAL = "EPA WPS PST H 00031-0726"
VIDEO_PAGE_URL = (
    "https://www.pesticideresources.org/wps-resources/"
    "worker-protection-standard-wps-for-pesticide-handlers/"
)
# English Version link on that PERC page. About 38 minutes.
VIDEO_URL = "https://www.youtube.com/watch?v=dk3DX1ZnCS4"

SLIDES_TITLE = "WPS Pesticide Handler Safety Training"
SLIDES_APPROVAL = "EPA WPS PST H 00018-0826"
SLIDES_PAGE_URL = (
    "https://www.pesticideresources.org/wps-resources/"
    "wps-pesticide-handler-safety-training/"
)
# Download English Version on that PERC page.
SLIDES_URL = (
    "https://www.pesticideresources.org/wp-content/uploads/2026/08/"
    "PERC-WPS-Training-Handlers_Rev_Aug2026V2.pptx"
)

DEFAULT_MATERIALS = VIDEO_TITLE + " (video, English, about 38 min); " + SLIDES_TITLE + " (slides)"
DEFAULT_APPROVALS = VIDEO_APPROVAL + "; " + SLIDES_APPROVAL
TRAINER_PRESENT_NOTE = (
    "The trainer must be present for the entire session and answer questions. "
    "This app does not replace the in-person session."
)
RETENTION_NOTE = (
    "Training records are kept at least 2 years. "
    "The app does not delete a record newer than 2 years."
)

STATUS_CURRENT = "Current"
STATUS_DUE_SOON = "Due within 30 days"
STATUS_OVERDUE = "Overdue/Never trained"
STATUS_COLORS = {
    STATUS_CURRENT: "#15803d",
    STATUS_DUE_SOON: "#b45309",
    STATUS_OVERDUE: "#b91c1c",
}

COLUMNS = (
    "Timestamp",
    "Session Id",
    "Session Date",
    "Location",
    "Trainer",
    "Trainer Qualification",
    "Materials",
    "Approval Numbers",
    "Language",
    "Employer",
    "Employee",
    "Printed Name",
    "Signature",
    "Signed At",
    "Created By",
)


def _cell(value):
    if value is None:
        return ""
    return str(value).strip()


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _cell(value)
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def format_date(value):
    parsed = parse_date(value)
    if parsed is None:
        return ""
    return parsed.strftime("%Y-%m-%d")


def add_years(day, years):
    """Shift a date by whole years. Feb 29 lands on Feb 28 in a non-leap year."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def new_session_id(when):
    stamp = when.strftime("%Y%m%d-%H%M%S")
    return "WPS-" + stamp


def default_materials():
    return DEFAULT_MATERIALS


def default_approvals():
    return DEFAULT_APPROVALS


def build_session_rows(
    session_date,
    location,
    attendees,
    employees,
    trainer=None,
    qualification=None,
    materials=None,
    approvals=None,
    language=None,
    created_by=None,
    when=None,
    session_id=None,
):
    """One unsigned row per attendee. The caller appends them; nothing is deleted."""
    when = when or datetime.now()
    day = parse_date(session_date)
    if day is None:
        raise ValueError("Session date is required")
    place = _cell(location)
    if not place:
        raise ValueError("Location is required")
    roster = [_cell(name) for name in (employees or []) if _cell(name)]
    chosen = []
    for name in attendees or []:
        person = _cell(name)
        if not person:
            continue
        if person not in roster:
            raise ValueError("Attendee is not on the employee list: " + person)
        if person not in chosen:
            chosen.append(person)
    if not chosen:
        raise ValueError("Pick at least one attendee")
    who = _cell(trainer) or DEFAULT_TRAINER
    qual = _cell(qualification) or DEFAULT_QUALIFICATION
    used = _cell(materials) or DEFAULT_MATERIALS
    numbers = _cell(approvals) or DEFAULT_APPROVALS
    spoken = _cell(language) or DEFAULT_LANGUAGE
    if spoken not in LANGUAGES:
        raise ValueError("Language must be English or Spanish")
    maker = _cell(created_by) or ADMIN_NAME
    if maker != ADMIN_NAME:
        raise ValueError("Only Ron Cline can create a training session")
    sid = _cell(session_id) or new_session_id(when)
    stamp = when.strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for person in chosen:
        rows.append({
            "Timestamp": stamp,
            "Session Id": sid,
            "Session Date": format_date(day),
            "Location": place,
            "Trainer": who,
            "Trainer Qualification": qual,
            "Materials": used,
            "Approval Numbers": numbers,
            "Language": spoken,
            "Employer": EMPLOYER,
            "Employee": person,
            "Printed Name": "",
            "Signature": "",
            "Signed At": "",
            "Created By": maker,
        })
    return rows


def row_is_signed(row):
    return bool(_cell((row or {}).get("Signature"))) and bool(_cell((row or {}).get("Signed At")))


def apply_signoff(row, employee, printed_name, signature, when):
    """Return a copy of one attendee row with a typed signature and timestamp.

    A different employee's row is refused. A row that already has a signature
    is left unchanged by raising, so a second tap cannot replace it.
    """
    current = dict(row or {})
    person = _cell(employee)
    if _cell(current.get("Employee")) != person:
        raise ValueError("This sign-off is for a different employee")
    if row_is_signed(current):
        raise ValueError("This attendee already signed")
    printed = _cell(printed_name)
    signed = _cell(signature)
    if len(printed) < 2:
        raise ValueError("Printed name is required")
    if len(signed) < 2:
        raise ValueError("Signature is required")
    when = when or datetime.now()
    current["Printed Name"] = printed
    current["Signature"] = signed
    current["Signed At"] = when.strftime("%Y-%m-%d %H:%M:%S")
    return current


def sessions_from_rows(rows):
    """Group attendee rows into sessions, newest session date first."""
    grouped = {}
    order = []
    for row in rows or []:
        sid = _cell(row.get("Session Id"))
        if not sid:
            continue
        if sid not in grouped:
            grouped[sid] = []
            order.append(sid)
        grouped[sid].append(row)
    def _key(sid):
        sample = grouped[sid][0]
        return (parse_date(sample.get("Session Date")) or date.min, _cell(sample.get("Timestamp")))
    order.sort(key=_key, reverse=True)
    return [(sid, grouped[sid]) for sid in order]


def last_signed_date(rows, employee):
    """Latest session date this employee actually signed. Unsigned rows do not count."""
    person = _cell(employee)
    latest = None
    for row in rows or []:
        if _cell(row.get("Employee")) != person or not row_is_signed(row):
            continue
        day = parse_date(row.get("Session Date"))
        if day is None:
            continue
        if latest is None or day > latest:
            latest = day
    return latest


def next_due_date(last):
    if last is None:
        return None
    return add_years(last, 1)


def roster_status(last, today):
    """Current, due within 30 days, or overdue / never trained."""
    today = parse_date(today) or date.today()
    if last is None:
        return STATUS_OVERDUE
    due = next_due_date(last)
    if due < today:
        return STATUS_OVERDUE
    if (due - today).days <= DUE_SOON_DAYS:
        return STATUS_DUE_SOON
    return STATUS_CURRENT


def roster_rows(rows, employees, today):
    today = parse_date(today) or date.today()
    result = []
    for name in employees or []:
        person = _cell(name)
        if not person:
            continue
        last = last_signed_date(rows, person)
        due = next_due_date(last)
        status = roster_status(last, today)
        result.append({
            "Employee": person,
            "Last Training": format_date(last),
            "Next Due": format_date(due),
            "Status": status,
        })
    return result


def due_counts(rows, employees, today):
    counts = {STATUS_CURRENT: 0, STATUS_DUE_SOON: 0, STATUS_OVERDUE: 0}
    for item in roster_rows(rows, employees, today):
        counts[item["Status"]] = counts.get(item["Status"], 0) + 1
    return counts


def retention_cutoff(today):
    today = parse_date(today) or date.today()
    return add_years(today, -RETENTION_YEARS)


def record_protected_from_deletion(row, today):
    """True when this row must be kept. Unknown dates are kept.

    A session on the cutoff day is still inside the two-year window.
    This module has no delete function; callers must refuse a delete when
    this returns True.
    """
    day = parse_date((row or {}).get("Session Date"))
    if day is None:
        return True
    return day >= retention_cutoff(today)


def _esc(value):
    return _cell(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def roster_html(items):
    """Colored roster table. Phone width can scroll; type matches the timesheet table."""
    parts = [
        "<style>"
        ".cvh-wps-wrap{overflow-x:auto;margin:0.25rem 0 0.6rem 0;}"
        ".cvh-wps-roster{width:100%;border-collapse:collapse;font-size:18px;}"
        ".cvh-wps-roster th,.cvh-wps-roster td{padding:0.28rem 0.4rem;text-align:left;"
        "border-bottom:1px solid #ddd;vertical-align:top;}"
        ".cvh-wps-roster th{border-bottom:1px solid #bbb;}"
        "@media (min-width:560px){.cvh-wps-roster{font-size:20px;}}"
        "</style>",
        "<div class='cvh-wps-wrap'><table class='cvh-wps-roster'><thead><tr>",
        "<th>Employee</th><th>Last training</th><th>Next due</th><th>Status</th>",
        "</tr></thead><tbody>",
    ]
    for item in items or []:
        status = _cell(item.get("Status"))
        color = STATUS_COLORS.get(status, "#111111")
        parts.append("<tr>")
        parts.append("<td>" + _esc(item.get("Employee")) + "</td>")
        parts.append("<td>" + _esc(item.get("Last Training") or "—") + "</td>")
        parts.append("<td>" + _esc(item.get("Next Due") or "—") + "</td>")
        parts.append(
            "<td style='color:" + color + ";font-weight:700'>" + _esc(status) + "</td>"
        )
        parts.append("</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def _wrap(text, width):
    words = _cell(text).split()
    if not words:
        return [""]
    lines = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _draw_lines(c, text, x, y, size, width, step, bold=False):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    # width is in points; estimate characters from the font size
    approx = max(20, int(width / (size * 0.52)))
    for line in _wrap(text, approx):
        while stringWidth(line, "Helvetica-Bold" if bold else "Helvetica", size) > width and len(line) > 8:
            line = line[:-1]
        c.drawString(x, y, line)
        y -= step
    return y


def _start_page(title):
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setTitle(title)
    width, height = letter
    return buf, c, width, height


def _finish_page(buf, c):
    c.showPage()
    c.save()
    return buf.getvalue()


def build_session_pdf(rows):
    """One-page letter PDF for a single session, including each signature."""
    rows = list(rows or [])
    if not rows:
        raise ValueError("Session has no attendees")
    sample = rows[0]
    sid = _cell(sample.get("Session Id")) or "session"
    buf, c, width, height = _start_page("WPS Handler Training " + sid)
    left = 40
    right = width - 40
    usable = right - left
    y = height - 42
    c.setFont("Helvetica-Bold", 16)
    c.drawString(left, y, "WPS Handler Training")
    y -= 16
    c.setFont("Helvetica", 11)
    c.drawString(left, y, EMPLOYER)
    y -= 18
    fields = [
        ("Date", format_date(sample.get("Session Date"))),
        ("Location", sample.get("Location")),
        ("Trainer", sample.get("Trainer")),
        ("Trainer qualification", sample.get("Trainer Qualification")),
        ("Materials", sample.get("Materials")),
        ("EPA approval numbers", sample.get("Approval Numbers")),
        ("Language", sample.get("Language")),
        ("Session", sid),
    ]
    for label, value in fields:
        y = _draw_lines(c, label + ": " + (_cell(value) or "—"), left, y, 11, usable, 13, bold=False)
        y -= 1
    y -= 4
    y = _draw_lines(c, TRAINER_PRESENT_NOTE, left, y, 10, usable, 12)
    y -= 8
    c.setFont("Helvetica-Bold", 11)
    c.drawString(left, y, "Attendee sign-off")
    y -= 4
    c.line(left, y, right, y)
    y -= 14
    c.setFont("Helvetica-Bold", 10)
    cols = [left, left + 130, left + 270, left + 420]
    headers = ("Employee", "Printed name", "Signature", "Signed at")
    for x, header in zip(cols, headers):
        c.drawString(x, y, header)
    y -= 4
    c.line(left, y, right, y)
    y -= 13
    c.setFont("Helvetica", 10)
    for row in rows:
        if y < 48:
            break
        values = (
            _cell(row.get("Employee"))[:22],
            _cell(row.get("Printed Name"))[:22] or "—",
            _cell(row.get("Signature"))[:24] or "—",
            _cell(row.get("Signed At"))[:19] or "—",
        )
        for x, value in zip(cols, values):
            c.drawString(x, y, value)
        y -= 14
    y -= 8
    if y > 36:
        _draw_lines(c, RETENTION_NOTE, left, y, 9, usable, 11)
    return _finish_page(buf, c)


def build_roster_pdf(items, today=None):
    """One-page letter roster: last training, next due, and status."""
    today = parse_date(today) or date.today()
    buf, c, width, height = _start_page("WPS Handler Training roster")
    left = 40
    right = width - 40
    y = height - 42
    c.setFont("Helvetica-Bold", 16)
    c.drawString(left, y, "WPS Handler Training roster")
    y -= 16
    c.setFont("Helvetica", 11)
    c.drawString(left, y, EMPLOYER)
    y -= 14
    c.drawString(left, y, "As of " + format_date(today) + ". Next due is 12 months after the last signed training.")
    y -= 16
    c.setFont("Helvetica-Bold", 11)
    cols = [left, left + 170, left + 290, left + 400]
    for x, header in zip(cols, ("Employee", "Last training", "Next due", "Status")):
        c.drawString(x, y, header)
    y -= 4
    c.line(left, y, right, y)
    y -= 14
    c.setFont("Helvetica", 11)
    for item in items or []:
        if y < 48:
            break
        values = (
            _cell(item.get("Employee"))[:28],
            _cell(item.get("Last Training")) or "—",
            _cell(item.get("Next Due")) or "—",
            _cell(item.get("Status")),
        )
        for x, value in zip(cols, values):
            c.drawString(x, y, value)
        y -= 16
    y -= 8
    if y > 36:
        _draw_lines(c, RETENTION_NOTE, left, y, 9, right - left, 11)
    return _finish_page(buf, c)


def session_pdf_filename(session_id):
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in _cell(session_id))
    return "WPS_Handler_Training_" + (safe or "session") + ".pdf"


def roster_pdf_filename(today=None):
    today = parse_date(today) or date.today()
    return "WPS_Handler_Roster_" + format_date(today) + ".pdf"
