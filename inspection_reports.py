"""Printable inspection reports: aircraft inspections and WSDA.

Aircraft inspections live on their own sheet and start empty. Nothing here
invents annual dates, hobbs times, or airworthiness directives.
"""

from __future__ import annotations

import io
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import duty_log
import flight_time

PACIFIC = ZoneInfo("America/Los_Angeles")

INSPECTION_SHEET = "Aircraft Inspections"
INSPECTION_COLUMNS = (
    "Entry ID",
    "Updated At",
    "Aircraft",
    "Record Kind",
    "Last Annual",
    "Last 100-Hour Date",
    "Last 100-Hour Hours",
    "Hours Override",
    "Item",
    "Interval Hours",
    "Interval Months",
    "Last Done Date",
    "Last Done Hours",
    "Notes",
)

HUNDRED_HOUR = Decimal("100")
ANNUAL_MONTHS = 12
COMPANY = "Central Valley Helicopters"


def logo_path():
    """Flag artwork shipped with the app."""
    here = Path(__file__).resolve().parent
    for path in (here / "flaglogo.png", here / "flaglogo_report.png"):
        if path.is_file():
            return str(path)
    return None


def format_timestamp(when=None):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _parse_number(value):
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except Exception:
        return None


def _float_or_none(value):
    number = _parse_number(value)
    if number is None:
        return None
    return float(number)


def _int_or_none(value):
    number = _parse_number(value)
    if number is None:
        return None
    return int(number)


def _number_text(value):
    number = _parse_number(value)
    if number is None:
        return ""
    if number == number.to_integral():
        return str(int(number))
    return format(number.normalize(), "f")


def _date_text(value):
    day = value if isinstance(value, date) and not isinstance(value, datetime) else _parse_date(value)
    if isinstance(value, datetime):
        day = value.date()
    return day.isoformat() if isinstance(day, date) else ""


def add_months(day, months):
    """Calendar months after day. The day is clamped to the shorter month."""
    import calendar
    months = int(months)
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _worksheet(spreadsheet, title):
    try:
        return spreadsheet.worksheet(title)
    except Exception as exc:
        if exc.__class__.__name__ == "WorksheetNotFound":
            return None
        raise


def _header_cells(ws):
    if hasattr(ws, "row_values"):
        cells = ws.row_values(1) or []
    else:
        values = ws.get_all_values() if hasattr(ws, "get_all_values") else []
        cells = values[0] if values else []
    header = [str(cell).strip() for cell in cells]
    while header and header[-1] == "":
        header.pop()
    return header


def _append_rows(ws, rows):
    if hasattr(ws, "append_rows"):
        ws.append_rows(rows, value_input_option="RAW")
        return
    for row in rows:
        ws.append_row(row, value_input_option="RAW")


def ensure_inspection_worksheet(spreadsheet):
    """Create the Aircraft Inspections tab the first time it is needed."""
    ws = _worksheet(spreadsheet, INSPECTION_SHEET)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=INSPECTION_SHEET, rows=500, cols=max(len(INSPECTION_COLUMNS), 8))
        ws.append_row(list(INSPECTION_COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        ws.append_row(list(INSPECTION_COLUMNS), value_input_option="RAW")
        return ws
    missing = [name for name in INSPECTION_COLUMNS if name not in header]
    if missing:
        updated = list(header) + missing
        rows = getattr(ws, "rows", None)
        if isinstance(rows, list) and not hasattr(ws, "update"):
            rows[0] = updated
        elif hasattr(ws, "update"):
            ws.update("A1", [updated], value_input_option="RAW")
    return ws


def load_inspection_records(spreadsheet):
    ws = _worksheet(spreadsheet, INSPECTION_SHEET)
    if ws is None:
        return []
    values = ws.get_all_values() if hasattr(ws, "get_all_values") else []
    if not values:
        return []
    header = [str(cell).strip() for cell in values[0]]
    records = []
    for row in values[1:]:
        if not any(str(cell).strip() for cell in row):
            continue
        record = {column: "" for column in INSPECTION_COLUMNS}
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return records


def save_inspection_rows(records, spreadsheet):
    if not records:
        return []
    ws = ensure_inspection_worksheet(spreadsheet)
    header = _header_cells(ws) or list(INSPECTION_COLUMNS)
    _append_rows(ws, [[record.get(column, "") for column in header] for record in records])
    return list(records)


def _new_id():
    return "AIN-" + uuid.uuid4().hex[:12]


def build_status_record(aircraft, last_annual, last_100_date, last_100_hours, hours_override, notes="", when=None):
    aircraft = str(aircraft or "").strip()
    if aircraft not in flight_time.FLIGHT_AIRCRAFT:
        raise ValueError("Pick an aircraft.")
    return {
        "Entry ID": _new_id(),
        "Updated At": format_timestamp(when),
        "Aircraft": aircraft,
        "Record Kind": "Status",
        "Last Annual": _date_text(last_annual),
        "Last 100-Hour Date": _date_text(last_100_date),
        "Last 100-Hour Hours": _number_text(last_100_hours),
        "Hours Override": _number_text(hours_override),
        "Item": "",
        "Interval Hours": "",
        "Interval Months": "",
        "Last Done Date": "",
        "Last Done Hours": "",
        "Notes": str(notes or "").strip(),
    }


def build_item_record(aircraft, name, interval_hours, interval_months, last_done_date, last_done_hours, notes="", removed=False, when=None):
    aircraft = str(aircraft or "").strip()
    name = str(name or "").strip()
    if aircraft not in flight_time.FLIGHT_AIRCRAFT:
        raise ValueError("Pick an aircraft.")
    if not name:
        raise ValueError("Each due item needs a name.")
    return {
        "Entry ID": _new_id(),
        "Updated At": format_timestamp(when),
        "Aircraft": aircraft,
        "Record Kind": "Removed" if removed else "Item",
        "Last Annual": "",
        "Last 100-Hour Date": "",
        "Last 100-Hour Hours": "",
        "Hours Override": "",
        "Item": name,
        "Interval Hours": "" if removed else _number_text(interval_hours),
        "Interval Months": "" if removed else _number_text(interval_months),
        "Last Done Date": "" if removed else _date_text(last_done_date),
        "Last Done Hours": "" if removed else _number_text(last_done_hours),
        "Notes": "" if removed else str(notes or "").strip(),
    }


def latest_status(records, aircraft):
    rows = [
        record for record in records or []
        if str(record.get("Aircraft") or "").strip() == aircraft
        and str(record.get("Record Kind") or "") == "Status"
    ]
    if not rows:
        return None
    rows.sort(key=lambda record: str(record.get("Updated At") or ""))
    return rows[-1]


def latest_items(records, aircraft):
    """Newest row for each item name. A Removed row drops that item."""
    grouped = {}
    for record in records or []:
        if str(record.get("Aircraft") or "").strip() != aircraft:
            continue
        if str(record.get("Record Kind") or "") not in ("Item", "Removed"):
            continue
        name = str(record.get("Item") or "").strip()
        if not name:
            continue
        grouped.setdefault(name, []).append(record)
    chosen = []
    for name in sorted(grouped):
        rows = grouped[name]
        rows.sort(key=lambda record: str(record.get("Updated At") or ""))
        latest = rows[-1]
        if str(latest.get("Record Kind") or "") == "Removed":
            continue
        chosen.append(latest)
    return chosen


def hours_since_100(flights, aircraft, since):
    """Flight Time hours after the 100-hour date. That date itself is not counted."""
    if since is None:
        return None
    total = Decimal("0")
    for record in flight_time.current_flights(flights or []):
        if str(record.get("Aircraft") or "").strip() != aircraft:
            continue
        day = flight_time._parse_date(record.get("Date"))
        if day is None or day <= since:
            continue
        try:
            total += Decimal(str(record.get("Hours") or "0"))
        except Exception:
            continue
    return total


def hours_since_for_status(status, flights, aircraft):
    """Manual override when it is filled. Otherwise Flight Time after the 100-hour date."""
    if status is None:
        return None, False
    override = _parse_number(status.get("Hours Override"))
    if override is not None:
        return override, True
    return hours_since_100(flights, aircraft, _parse_date(status.get("Last 100-Hour Date"))), False


def _current_hobbs(status, hours_since):
    base = _parse_number((status or {}).get("Last 100-Hour Hours"))
    if base is None or hours_since is None:
        return None
    return base + hours_since


def due_lines(status, items, flights, aircraft, today=None):
    """100-hour, annual, and each recurring item. Overdue lines are marked."""
    today = today or datetime.now(PACIFIC).date()
    hours_since, manual = hours_since_for_status(status, flights, aircraft)
    hobbs = _current_hobbs(status, hours_since)
    lines = []

    if hours_since is None:
        lines.append({
            "name": "100-hour",
            "detail": "Hours not entered",
            "remaining": "",
            "overdue": False,
        })
    else:
        remaining = HUNDRED_HOUR - hours_since
        source = "manual hours" if manual else "Flight Time after " + _date_text(status.get("Last 100-Hour Date"))
        lines.append({
            "name": "100-hour",
            "detail": flight_time.format_hours(hours_since) + " h since (" + source + ")",
            "remaining": flight_time.format_hours(remaining) + " h",
            "overdue": remaining <= 0,
        })

    annual = _parse_date((status or {}).get("Last Annual"))
    if annual is None:
        lines.append({"name": "Annual", "detail": "No annual date", "remaining": "", "overdue": False})
    else:
        due = add_months(annual, ANNUAL_MONTHS)
        late = today > due
        lines.append({
            "name": "Annual",
            "detail": "Last " + annual.isoformat() + ". Due " + due.isoformat(),
            "remaining": str((due - today).days) + " days",
            "overdue": late,
        })

    for item in items or []:
        name = str(item.get("Item") or "").strip()
        interval_hours = _parse_number(item.get("Interval Hours"))
        interval_months = _parse_number(item.get("Interval Months"))
        last_date = _parse_date(item.get("Last Done Date"))
        last_hours = _parse_number(item.get("Last Done Hours"))
        bits = []
        overdue = False
        remaining_bits = []
        if interval_hours is not None:
            if hobbs is None or last_hours is None:
                bits.append("Needs hobbs at the last 100-hour and hours when this was last done")
            else:
                left = interval_hours - (hobbs - last_hours)
                remaining_bits.append(flight_time.format_hours(left) + " h")
                if left <= 0:
                    overdue = True
        if interval_months is not None:
            if last_date is None:
                bits.append("Needs a last done date")
            else:
                due = add_months(last_date, int(interval_months))
                remaining_bits.append(str((due - today).days) + " days")
                bits.append("Due " + due.isoformat())
                if today > due:
                    overdue = True
        if interval_hours is None and interval_months is None:
            bits.append("No interval")
        if item.get("Notes"):
            bits.append(str(item.get("Notes")))
        lines.append({
            "name": name,
            "detail": "; ".join(bits),
            "remaining": ", ".join(remaining_bits),
            "overdue": overdue,
        })
    return lines


def _esc(value):
    text = str(value if value is not None else "")
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def _styles():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    base = getSampleStyleSheet()
    body = ParagraphStyle("ir_body", parent=base["Normal"], fontName="Helvetica", fontSize=9, leading=12, alignment=TA_LEFT)
    small = ParagraphStyle("ir_small", parent=body, fontSize=8, leading=10)
    title = ParagraphStyle("ir_title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=14, leading=17, spaceAfter=6, alignment=TA_LEFT)
    heading = ParagraphStyle("ir_head", parent=body, fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=8, spaceAfter=3)
    red = ParagraphStyle("ir_red", parent=small, textColor=colors.red)
    return {"body": body, "small": small, "title": title, "heading": heading, "red": red}


def _draw_letterhead(canvas, doc):
    from reportlab.lib.colors import HexColor, black
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch

    canvas.saveState()
    width, height = letter
    logo = logo_path()
    if logo:
        try:
            canvas.drawImage(
                logo, 0.65 * inch, height - 0.95 * inch,
                width=0.9 * inch, height=0.9 * inch * 214 / 320,
                preserveAspectRatio=True, mask="auto",
            )
        except Exception:
            logo = None
    canvas.setFillColor(black)
    canvas.setFont("Helvetica-Bold", 14)
    name_x = 1.7 * inch if logo else 0.7 * inch
    canvas.drawString(name_x, height - 0.62 * inch, COMPANY)
    canvas.setStrokeColor(HexColor("#8B0000"))
    canvas.setLineWidth(1)
    canvas.line(0.65 * inch, height - 1.05 * inch, width - 0.65 * inch, height - 1.05 * inch)
    canvas.restoreState()


def _document(title):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter,
        leftMargin=0.65 * inch, rightMargin=0.65 * inch,
        topMargin=1.2 * inch, bottomMargin=0.6 * inch,
        title=title, author=COMPANY,
    )
    return buf, doc


def _build(story, title):
    buf, doc = _document(title)
    doc.build(story, onFirstPage=_draw_letterhead, onLaterPages=_draw_letterhead)
    return buf.getvalue()


def aircraft_report(records, flights, aircraft_list, today=None):
    today = today or datetime.now(PACIFIC).date()
    sections = []
    for aircraft in aircraft_list or []:
        status = latest_status(records, aircraft)
        items = latest_items(records, aircraft)
        lines = due_lines(status, items, flights, aircraft, today=today) if status or items else []
        sections.append({
            "aircraft": aircraft,
            "empty": not status and not items,
            "lines": lines,
        })
    return {"today": today.isoformat(), "sections": sections}


def build_aircraft_pdf(report):
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    styles = _styles()
    story = [Paragraph("Aircraft inspections", styles["title"])]
    story.append(Paragraph("As of " + _esc(report.get("today")), styles["body"]))
    story.append(Spacer(1, 6))
    for section in report.get("sections") or []:
        story.append(Paragraph(_esc(section.get("aircraft")), styles["heading"]))
        if section.get("empty"):
            story.append(Paragraph("No inspection dates entered.", styles["body"]))
            continue
        data = [[Paragraph("<b>" + label + "</b>", styles["small"]) for label in ("Item", "Detail", "Remaining", "Status")]]
        for line in section.get("lines") or []:
            status = "Overdue" if line.get("overdue") else "OK"
            status_style = styles["red"] if line.get("overdue") else styles["small"]
            data.append([
                Paragraph(_esc(line.get("name")), styles["small"]),
                Paragraph(_esc(line.get("detail")), styles["small"]),
                Paragraph(_esc(line.get("remaining")), styles["small"]),
                Paragraph(status, status_style),
            ])
        table = Table(data, colWidths=[1.3*inch, 3.3*inch, 1.2*inch, 0.9*inch])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3f4f6")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(table)
    return _build(story, "Aircraft inspections")


def build_wsda_pdf(checklist):
    """Saved checklist lines on letterhead. The blank form PDF is a separate file."""
    from reportlab.platypus import Paragraph, Spacer

    styles = _styles()
    year = str((checklist or {}).get("year") or "")
    story = [Paragraph("WSDA self-inspection " + _esc(year), styles["title"])]
    story.append(Paragraph("Date: " + _esc(checklist.get("date") or "—"), styles["body"]))
    story.append(Paragraph("Inspected by: " + _esc(checklist.get("inspected_by") or "—"), styles["body"]))
    aircraft = ", ".join(checklist.get("aircraft") or []) or "—"
    story.append(Paragraph("Aircraft: " + _esc(aircraft), styles["body"]))
    for section in checklist.get("sections") or []:
        story.append(Paragraph(_esc(section.get("heading")) + " — " + _esc(section.get("citation")), styles["heading"]))
        for item in section.get("items") or []:
            mark = "Yes" if item.get("checked") else "No"
            story.append(Paragraph(mark + " — " + _esc(item.get("text")), styles["small"]))
    if checklist.get("footer"):
        story.append(Spacer(1, 8))
        story.append(Paragraph(_esc(checklist.get("footer")), styles["small"]))
    return _build(story, "WSDA self-inspection " + year)


def pilot_duty_report(marks, flights, start, end, now=None):
    """Part 135 duty from clock times plus commercial flight time. No Duty Log sheet."""
    now = now or datetime.now(PACIFIC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PACIFIC)
    else:
        now = now.astimezone(PACIFIC)
    as_of = datetime(end.year, end.month, end.day, 23, 59, tzinfo=PACIFIC)
    people = []
    for name in duty_log.PART135_PILOTS:
        mine = []
        for mark in marks or []:
            if str(mark.get("employee") or "").strip() != name:
                continue
            day = mark.get("date")
            if day is None or day < start or day > end:
                continue
            mine.append(mark)
        rows = duty_log.duty_rows_from_marks(mine, now=now)
        people.append({
            "name": name,
            "days": rows,
            "warnings": [
                {"level": level, "message": message}
                for level, message in duty_log.part135_warnings(name, as_of, rows, flights)
            ],
        })
    return {"start": start.isoformat(), "end": end.isoformat(), "people": people}


def build_pilot_duty_pdf(report):
    from reportlab.platypus import Paragraph, Spacer

    styles = _styles()
    story = [Paragraph("Pilot duty and Part 135", styles["title"])]
    story.append(Paragraph(
        _esc(report.get("start")) + " through " + _esc(report.get("end"))
        + ". Duty is the time-sheet clock in and clock out. Flight time is Part 135 and Part 137.",
        styles["body"],
    ))
    story.append(Spacer(1, 6))
    for person in report.get("people") or []:
        story.append(Paragraph(_esc(person.get("name")), styles["heading"]))
        if not person.get("days"):
            story.append(Paragraph("No clock times in this range.", styles["small"]))
        for day in person.get("days") or []:
            off = "still clocked in" if day.get("Still In") else _esc(day.get("Off Duty"))
            hours = _esc(day.get("Total On Duty Hours")) or "—"
            story.append(Paragraph(
                _esc(day.get("Date")) + "  " + _esc(day.get("On Duty")) + "–" + off + "  " + hours + " h",
                styles["body"],
            ))
        for warning in person.get("warnings") or []:
            style = styles["red"] if warning.get("level") == "warn" else styles["small"]
            story.append(Paragraph(_esc(warning.get("message")), style))
        story.append(Spacer(1, 8))
    return _build(story, "Pilot duty and Part 135")


def render_reports(spreadsheet_fn, employees, wsda_loader, blank_checklist):
    """Aircraft inspections, a saved WSDA checklist, and pilot duty from clock times."""
    import streamlit as st

    st.subheader("Inspection reports")
    st.caption("Print aircraft inspections, a saved WSDA checklist, or pilot duty from clock times.")
    which = st.segmented_control(
        "Report",
        ["Aircraft inspections", "WSDA checklist", "Pilot duty"],
        default="Aircraft inspections",
        key="inspection_report_kind",
        required=False,
        wrap=True,
    )
    if which == "WSDA checklist":
        _render_wsda(wsda_loader, blank_checklist)
        return
    if which == "Pilot duty":
        _render_pilot_duty(spreadsheet_fn)
        return
    _render_aircraft(spreadsheet_fn)


def _render_pilot_duty(spreadsheet_fn):
    import streamlit as st
    import pdf_open

    today = datetime.now(PACIFIC).date()
    if "insp_pilot_from" not in st.session_state:
        st.session_state["insp_pilot_from"] = today - timedelta(days=7)
    if "insp_pilot_through" not in st.session_state:
        st.session_state["insp_pilot_through"] = today
    start_col, end_col = st.columns(2)
    with start_col:
        start = st.date_input("From", key="insp_pilot_from")
    with end_col:
        end = st.date_input("Through", key="insp_pilot_through")
    if start is None or end is None or start > end:
        st.caption("The From date has to be on or before Through.")
        return
    try:
        spreadsheet = spreadsheet_fn()
        marks = duty_log.read_clock_marks(spreadsheet)
        flights = flight_time.load_flight_records(spreadsheet) if spreadsheet is not None else []
    except Exception as exc:
        st.error("Could not open clock times or flight time: " + str(exc)[:200])
        return
    report = pilot_duty_report(marks, flights, start, end)
    st.caption("Only Ron Cline and Anthony Root. Duty is clock in and clock out. The Duty Log sheet is not used.")
    for person in report["people"]:
        st.markdown("**" + person["name"] + "**")
        if not person["days"]:
            st.caption("No clock times in this range.")
        for day in person["days"]:
            off = "still clocked in" if day.get("Still In") else day.get("Off Duty")
            hours = day.get("Total On Duty Hours") or "—"
            st.markdown(day.get("Date") + "  " + day.get("On Duty") + "–" + off + "  " + hours + " h")
        for warning in person["warnings"]:
            if warning["level"] == "warn":
                st.warning(warning["message"])
            else:
                st.caption(warning["message"])
    pdf = build_pilot_duty_pdf(report)
    pdf_open.show_pdf_download(
        pdf, "CVH_Pilot_Duty_" + start.isoformat() + ".pdf", preview=False,
    )


def _render_aircraft(spreadsheet_fn):
    import streamlit as st
    import pdf_open

    try:
        spreadsheet = spreadsheet_fn()
        if spreadsheet is not None:
            ensure_inspection_worksheet(spreadsheet)
        records = load_inspection_records(spreadsheet) if spreadsheet is not None else []
        try:
            flights = flight_time.load_flight_records(spreadsheet) if spreadsheet is not None else []
        except Exception:
            flights = []
    except Exception as exc:
        st.error("Could not open aircraft inspections: " + str(exc)[:200])
        records = []
        flights = []
    tails = list(flight_time.FLIGHT_AIRCRAFT)
    print_choice = st.segmented_control(
        "Print",
        ["All"] + tails,
        default="All",
        key="insp_ac_print",
        required=False,
        wrap=True,
    )
    chosen = tails if not print_choice or print_choice == "All" else [print_choice]
    report = aircraft_report(records, flights, chosen)
    for section in report["sections"]:
        st.markdown("**" + section["aircraft"] + "**")
        if section["empty"]:
            st.caption("No inspection dates entered.")
            continue
        for line in section["lines"]:
            label = line["name"] + " — " + ("Overdue. " if line["overdue"] else "") + (line["remaining"] or line["detail"])
            if line["overdue"]:
                st.markdown(
                    "<span style='color:#b91c1c;font-weight:600'>" + _esc(label) + "</span>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(label)
    pdf = build_aircraft_pdf(report)
    file_tail = "all" if len(chosen) != 1 else chosen[0]
    pdf_open.show_pdf_download(pdf, "CVH_Aircraft_Inspections_" + file_tail + ".pdf", preview=False)

    edit = st.segmented_control(
        "Edit aircraft",
        tails,
        default=tails[0],
        key="insp_ac_edit",
        required=False,
        wrap=True,
    )
    if not edit:
        return
    _render_aircraft_form(spreadsheet_fn, records, edit)


def _render_aircraft_form(spreadsheet_fn, records, aircraft):
    import streamlit as st

    status = latest_status(records, aircraft)
    items = latest_items(records, aircraft)
    gen = int(st.session_state.get("insp_ac_gen_" + aircraft) or 0)
    prefix = "insp_" + aircraft + "_" + str(gen) + "_"
    st.markdown("**" + aircraft + "**")
    st.caption("Leave hours blank to use Flight Time logged after the 100-hour date. The inspection day is not counted.")

    def _preset(key, value):
        if key not in st.session_state:
            st.session_state[key] = value

    _preset(prefix + "annual", _parse_date((status or {}).get("Last Annual")))
    _preset(prefix + "hdate", _parse_date((status or {}).get("Last 100-Hour Date")))
    _preset(prefix + "hhours", _float_or_none((status or {}).get("Last 100-Hour Hours")))
    _preset(prefix + "hover", _float_or_none((status or {}).get("Hours Override")))
    _preset(prefix + "notes", (status or {}).get("Notes") or "")
    st.date_input("Last annual", key=prefix + "annual")
    st.date_input("Last 100-hour date", key=prefix + "hdate")
    st.number_input("Hobbs or tach at last 100-hour", min_value=0.0, step=0.1, key=prefix + "hhours")
    st.number_input("Hours since last 100-hour (blank uses Flight Time)", min_value=0.0, step=0.1, key=prefix + "hover")
    st.text_input("Notes", key=prefix + "notes")

    count_key = prefix + "count"
    if count_key not in st.session_state:
        st.session_state[count_key] = max(len(items), 1)
    count = int(st.session_state.get(count_key) or 1)
    st.markdown("**Recurring items**")
    for index in range(count):
        saved = items[index] if index < len(items) else None
        st.caption("Item " + str(index + 1))
        _preset(prefix + "item_" + str(index) + "_name", (saved or {}).get("Item") or "")
        _preset(prefix + "item_" + str(index) + "_ih", _float_or_none((saved or {}).get("Interval Hours")))
        _preset(prefix + "item_" + str(index) + "_im", _int_or_none((saved or {}).get("Interval Months")))
        _preset(prefix + "item_" + str(index) + "_date", _parse_date((saved or {}).get("Last Done Date")))
        _preset(prefix + "item_" + str(index) + "_hours", _float_or_none((saved or {}).get("Last Done Hours")))
        _preset(prefix + "item_" + str(index) + "_notes", (saved or {}).get("Notes") or "")
        _preset(prefix + "item_" + str(index) + "_remove", False)
        st.text_input("Name", key=prefix + "item_" + str(index) + "_name")
        st.number_input("Interval hours", min_value=0.0, step=0.1, key=prefix + "item_" + str(index) + "_ih")
        st.number_input("Interval months", min_value=0, step=1, key=prefix + "item_" + str(index) + "_im")
        st.date_input("Last done", key=prefix + "item_" + str(index) + "_date")
        st.number_input("Hours when last done", min_value=0.0, step=0.1, key=prefix + "item_" + str(index) + "_hours")
        st.text_input("Item notes", key=prefix + "item_" + str(index) + "_notes")
        if saved is not None:
            st.checkbox("Remove this item", key=prefix + "item_" + str(index) + "_remove")
    if st.button("Add item", key=prefix + "add", use_container_width=True):
        st.session_state[count_key] = count + 1
        st.rerun()
    if st.button("Save " + aircraft, type="primary", key=prefix + "save", use_container_width=True):
        try:
            when = datetime.now(PACIFIC)
            rows = []
            annual = st.session_state.get(prefix + "annual")
            hdate = st.session_state.get(prefix + "hdate")
            hhours = st.session_state.get(prefix + "hhours")
            hover = st.session_state.get(prefix + "hover")
            notes = st.session_state.get(prefix + "notes") or ""
            has_status = any(value not in (None, "") for value in (annual, hdate, hhours, hover, notes.strip()))
            if has_status or status is not None:
                rows.append(build_status_record(aircraft, annual, hdate, hhours, hover, notes, when=when))
            for index in range(count):
                name = str(st.session_state.get(prefix + "item_" + str(index) + "_name") or "").strip()
                if not name:
                    continue
                remove = bool(st.session_state.get(prefix + "item_" + str(index) + "_remove"))
                rows.append(build_item_record(
                    aircraft, name,
                    st.session_state.get(prefix + "item_" + str(index) + "_ih"),
                    st.session_state.get(prefix + "item_" + str(index) + "_im"),
                    st.session_state.get(prefix + "item_" + str(index) + "_date"),
                    st.session_state.get(prefix + "item_" + str(index) + "_hours"),
                    st.session_state.get(prefix + "item_" + str(index) + "_notes") or "",
                    removed=remove, when=when,
                ))
            if not rows:
                st.error("Enter an annual, a 100-hour, or a named item before saving.")
            else:
                save_inspection_rows(rows, spreadsheet_fn())
                st.session_state["insp_ac_gen_" + aircraft] = gen + 1
                st.session_state["insp_ac_saved"] = "Saved inspections for " + aircraft + "."
                st.rerun()
        except Exception as exc:
            st.error("Could not save aircraft inspections: " + str(exc)[:240])
    if st.session_state.get("insp_ac_saved"):
        st.success(st.session_state.pop("insp_ac_saved"))


def _render_wsda(wsda_loader, blank_checklist):
    import streamlit as st
    import pdf_open

    saved, error = wsda_loader() if wsda_loader else ([], "")
    if error:
        st.error(error)
    if not saved:
        st.caption("No saved WSDA checklist yet. Save one under Yearly Items.")
    else:
        labels = [item.get("label") or str(item.get("year")) for item in saved]
        choice = st.segmented_control(
            "Saved checklist",
            labels,
            default=labels[0],
            key="insp_wsda_choice",
            required=False,
            wrap=True,
        )
        selected = next((item for item in saved if (item.get("label") or str(item.get("year"))) == choice), saved[0])
        checked = sum(1 for section in selected.get("sections") or [] for item in section.get("items") or [] if item.get("checked"))
        total = sum(len(section.get("items") or []) for section in selected.get("sections") or [])
        st.markdown("**" + str(selected.get("year")) + "** — " + str(checked) + " of " + str(total) + " checked")
        pdf = build_wsda_pdf(selected)
        pdf_open.show_pdf_download(pdf, "CVH_WSDA_Inspection_" + str(selected.get("year")) + ".pdf", preview=False)
    if blank_checklist:
        st.markdown("**Blank checklist form**")
        pdf_open.show_pdf_download(blank_checklist, "WSDA_Aerial_Inspection_Checklist.pdf", "Blank WSDA checklist", preview=False)
