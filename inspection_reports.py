"""Printable inspection reports: aircraft inspections and WSDA.

Aircraft inspections live on their own sheet and start empty. Nothing here
invents annual dates, hobbs times, or airworthiness directives.
"""

from __future__ import annotations

import calendar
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


FLIGHT_DUTY_AIRCRAFT = (
    ("PC", "N893PC"),
    ("MT", "N480MT"),
    ("ML", "N480ML"),
    ("WF", "N911WF"),
)
FLIGHT_DUTY_PARTS = ("91", "133", "135", "137")
_HOUR_LABELS = tuple(str(hour) for hour in range(1, 25))


def _pacific(when):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        return when.replace(tzinfo=PACIFIC)
    return when.astimezone(PACIFIC)


def _sheet_hours(value):
    """Blank when there is nothing to print. Whole hours drop the decimal."""
    if value is None:
        return ""
    number = Decimal(str(value))
    if number == 0:
        return ""
    text = f"{number.quantize(Decimal('0.01')):.2f}".rstrip("0").rstrip(".")
    return text


def _pilot_intervals(marks, name, now):
    """Clock in/out as timed periods. A clock-out earlier than clock-in ends the next day."""
    periods = []
    for mark in marks or []:
        if " ".join(str(mark.get("employee") or "").split()) != name:
            continue
        day = mark.get("date")
        if isinstance(day, datetime):
            day = day.date()
        elif not hasattr(day, "isoformat"):
            day = duty_log._parse_date(day)
        if day is None:
            continue
        on = duty_log._clock_face(mark.get("clock_in"))
        off = duty_log._clock_face(mark.get("clock_out")) if str(mark.get("clock_out") or "").strip() else ""
        if not on:
            continue
        start = duty_log._as_datetime(day, on)
        if start is None:
            continue
        if not off:
            if now is not None and day == now.date():
                end = now
            else:
                continue
        else:
            end = duty_log._as_datetime(day, off)
            if end is None:
                continue
            if end <= start:
                end += timedelta(days=1)
        if end > start:
            periods.append((start, end))
    periods.sort(key=lambda item: item[0])
    return periods


def _hour_shades(periods, day):
    """For each clock hour 0–23, the shaded fraction of that hour that is on duty."""
    day_start = datetime(day.year, day.month, day.day, tzinfo=PACIFIC)
    shades = []
    for hour in range(24):
        h0 = day_start + timedelta(hours=hour)
        h1 = h0 + timedelta(hours=1)
        pieces = []
        for start, end in periods:
            lo = max(start, h0)
            hi = min(end, h1)
            if hi > lo:
                pieces.append((
                    round((lo - h0).total_seconds() / 3600, 4),
                    round((hi - h0).total_seconds() / 3600, 4),
                ))
        if not pieces:
            shades.append(None)
            continue
        pieces.sort()
        merged = [list(pieces[0])]
        for left, right in pieces[1:]:
            if left <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], right)
            else:
                merged.append([left, right])
        shades.append(tuple((left, right) for left, right in merged))
    return shades


def _overlap_hours(periods, day):
    start = datetime(day.year, day.month, day.day, tzinfo=PACIFIC)
    end = start + timedelta(days=1)
    total = Decimal(0)
    for begin, finish in periods:
        lo = max(begin, start)
        hi = min(finish, end)
        if hi > lo:
            total += Decimal(str(round((hi - lo).total_seconds()))) / Decimal(3600)
    return total


def _blank_month_row(day_number):
    return {
        "day": day_number,
        "in_month": False,
        "shades": [None] * 24,
        "prior_rest": None,
        "duty_hours": None,
        "parts": {part: Decimal(0) for part in FLIGHT_DUTY_PARTS},
        "aircraft": {code: Decimal(0) for code, _tail in FLIGHT_DUTY_AIRCRAFT},
        "flight_total": None,
    }


def _month_rows(name, year, month, marks, flights, now):
    days_in_month = calendar.monthrange(year, month)[1]
    periods = _pilot_intervals(marks, name, now)
    by_day = {}
    for record in flight_time.current_flights(flights or []):
        if " ".join(str(record.get("Pilot") or "").split()) != name:
            continue
        day = flight_time._parse_date(record.get("Date"))
        if day is None or day.year != year or day.month != month:
            continue
        by_day.setdefault(day, []).append(record)
    rows = []
    for day_number in range(1, 32):
        if day_number > days_in_month:
            rows.append(_blank_month_row(day_number))
            continue
        day = date(year, month, day_number)
        shades = _hour_shades(periods, day)
        duty_hours = _overlap_hours(periods, day)
        starts_today = [start for start, _end in periods if start.date() == day]
        prior = None
        if starts_today:
            first = min(starts_today)
            previous = None
            for _start, end in periods:
                if end <= first and (previous is None or end > previous):
                    previous = end
            if previous is not None:
                prior = Decimal(str(round((first - previous).total_seconds()))) / Decimal(3600)
        parts = {part: Decimal(0) for part in FLIGHT_DUTY_PARTS}
        aircraft = {code: Decimal(0) for code, _tail in FLIGHT_DUTY_AIRCRAFT}
        flight_total = Decimal(0)
        tails = {tail: code for code, tail in FLIGHT_DUTY_AIRCRAFT}
        for record in by_day.get(day, []):
            try:
                hours = Decimal(str(record.get("Hours") or "0"))
            except Exception:
                continue
            part = str(record.get("FAR Part") or "").strip()
            if part in parts:
                parts[part] += hours
            flight_total += hours
            code = tails.get(str(record.get("Aircraft") or "").strip())
            if code:
                aircraft[code] += hours
        rows.append({
            "day": day_number,
            "in_month": True,
            "shades": shades,
            "prior_rest": prior,
            "duty_hours": duty_hours if duty_hours else None,
            "parts": parts,
            "aircraft": aircraft,
            "flight_total": flight_total if flight_total else None,
        })
    return rows


def _sum_rows(rows):
    totals = {
        "prior_rest": Decimal(0),
        "duty_hours": Decimal(0),
        "parts": {part: Decimal(0) for part in FLIGHT_DUTY_PARTS},
        "aircraft": {code: Decimal(0) for code, _tail in FLIGHT_DUTY_AIRCRAFT},
        "flight_total": Decimal(0),
    }
    for row in rows:
        if not row.get("in_month"):
            continue
        if row.get("prior_rest") is not None:
            totals["prior_rest"] += row["prior_rest"]
        if row.get("duty_hours") is not None:
            totals["duty_hours"] += row["duty_hours"]
        for part in FLIGHT_DUTY_PARTS:
            totals["parts"][part] += row["parts"][part]
        for code, _tail in FLIGHT_DUTY_AIRCRAFT:
            totals["aircraft"][code] += row["aircraft"][code]
        if row.get("flight_total") is not None:
            totals["flight_total"] += row["flight_total"]
    return totals


def pilot_duty_report(marks, flights, year, month, pilots=None, now=None):
    """One Flight and Duty sheet per Part 135 pilot for a calendar month."""
    now = _pacific(now)
    chosen = [name for name in (pilots or duty_log.PART135_PILOTS) if duty_log.is_part135_pilot(name)]
    last_day = calendar.monthrange(year, month)[1]
    if now.year == year and now.month == month:
        as_of = now
    else:
        as_of = datetime(year, month, last_day, 23, 59, tzinfo=PACIFIC)
    people = []
    for name in chosen:
        rows = _month_rows(name, year, month, marks, flights, now)
        duty_rows = duty_log.duty_rows_from_marks(
            [mark for mark in marks or [] if " ".join(str(mark.get("employee") or "").split()) == name],
            now=now,
        )
        warnings = []
        for row in rows:
            if not row.get("in_month") or row.get("duty_hours") is None:
                continue
            if row["duty_hours"] > duty_log.MAX_DUTY_WINDOW_HOURS:
                warnings.append({
                    "level": "warn",
                    "message": "Day " + str(row["day"]) + ": duty day is over 14 hours ("
                    + duty_log.format_hours(row["duty_hours"]) + " hours) from clock in to clock out.",
                })
            if row.get("prior_rest") is not None and row["prior_rest"] < duty_log.MIN_OFF_DUTY_HOURS:
                warnings.append({
                    "level": "warn",
                    "message": "Day " + str(row["day"]) + ": less than 10 consecutive hours off before this shift ("
                    + duty_log.format_hours(row["prior_rest"]) + " hours).",
                })
        for level, message in duty_log.part135_warnings(name, as_of, duty_rows, flights):
            if message.startswith("Duty day is over 14") or message.startswith("Less than 10 consecutive"):
                continue
            warnings.append({"level": level, "message": message})
        people.append({
            "name": name,
            "rows": rows,
            "totals": _sum_rows(rows),
            "warnings": warnings,
        })
    return {
        "year": year,
        "month": month,
        "label": "%02d /%04d" % (month, year),
        "people": people,
    }


def _hour_flowable(spans, width, height):
    """Gray bar for the on-duty fraction of one clock hour."""
    from reportlab.lib.colors import Color
    from reportlab.platypus import Flowable

    class HourShade(Flowable):
        def __init__(self):
            super().__init__()
            self.spans = spans or ()
            self._width = width
            self._height = height

        def wrap(self, _aw, _ah):
            return self._width, self._height

        def draw(self):
            self.canv.setFillColor(Color(0.75, 0.75, 0.75))
            for left, right in self.spans:
                left = max(0.0, min(1.0, left))
                right = max(left, min(1.0, right))
                if right <= left:
                    continue
                self.canv.rect(
                    self._width * left, 0,
                    self._width * (right - left), self._height,
                    fill=1, stroke=0,
                )

    return HourShade()


def build_pilot_duty_pdf(report):
    """Landscape Flight and Duty Report. One page per pilot for the month."""
    from reportlab.lib.colors import HexColor, black
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    regular = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    bold = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    if "Arial" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Arial", regular))
        pdfmetrics.registerFont(TTFont("Arial-Bold", bold))
    font = "Arial"
    font_bold = "Arial-Bold"
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(letter),
        leftMargin=0.28 * inch, rightMargin=0.28 * inch,
        topMargin=0.22 * inch, bottomMargin=0.18 * inch,
        title="Flight and Duty Report", author=COMPANY,
    )
    title_style = ParagraphStyle("fdr_title", fontName=font_bold, fontSize=11, leading=13, textColor=black)
    small = ParagraphStyle("fdr_small", fontName=font, fontSize=6, leading=7, textColor=black)
    red = ParagraphStyle("fdr_red", fontName=font, fontSize=6, leading=7, textColor=HexColor("#b91c1c"))
    page_width = landscape(letter)[0] - doc.leftMargin - doc.rightMargin
    day_w = 0.28 * inch
    duty_w = 0.48 * inch
    part_w = 0.32 * inch
    tail_w = 0.30 * inch
    total_w = 0.38 * inch
    used = day_w * 2 + duty_w * 2 + part_w * 4 + tail_w * 4 + total_w
    hour_w = (page_width - used) / 24
    shade_h = 9
    story = []
    for index, person in enumerate(report.get("people") or []):
        if index:
            story.append(PageBreak())
        header = Table(
            [[
                Paragraph("Flight and Duty Report", title_style),
                Paragraph("Name: " + _esc(person.get("name")), title_style),
                Paragraph(_esc(report.get("label")), title_style),
            ]],
            colWidths=[page_width * 0.42, page_width * 0.36, page_width * 0.22],
        )
        header.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (2, 0), (2, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 1),
            ("RIGHTPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(header)
        group = (
            ["Day", "HOURS"] + [""] * 23 + ["Day", "DUTY TIME", ""]
            + ["COMMERCIAL FLIGHT TIME"] + [""] * 3
            + ["TOTAL HOURS"] + [""] * 4
        )
        detail = (
            ["", *_HOUR_LABELS, "", "Prior Rest", "Daily Duty Hours",
             *FLIGHT_DUTY_PARTS, *[code for code, _tail in FLIGHT_DUTY_AIRCRAFT], "Total"]
        )
        data = [group, detail]
        for row in person.get("rows") or []:
            cells = [str(row["day"])]
            if row.get("in_month"):
                for spans in row["shades"]:
                    cells.append(_hour_flowable(spans, hour_w - 1, shade_h) if spans else "")
            else:
                cells.extend([""] * 24)
            cells.append(str(row["day"]))
            if row.get("in_month"):
                cells.append(_sheet_hours(row.get("prior_rest")))
                cells.append(_sheet_hours(row.get("duty_hours")))
                cells.extend(_sheet_hours(row["parts"][part]) for part in FLIGHT_DUTY_PARTS)
                cells.extend(_sheet_hours(row["aircraft"][code]) for code, _tail in FLIGHT_DUTY_AIRCRAFT)
                cells.append(_sheet_hours(row.get("flight_total")))
            else:
                cells.extend([""] * (2 + len(FLIGHT_DUTY_PARTS) + len(FLIGHT_DUTY_AIRCRAFT) + 1))
            data.append(cells)
        totals = person.get("totals") or {}
        data.append(
            ["", *[""] * 24, "",
             _sheet_hours(totals.get("prior_rest")),
             _sheet_hours(totals.get("duty_hours")),
             *[_sheet_hours((totals.get("parts") or {}).get(part)) for part in FLIGHT_DUTY_PARTS],
             *[_sheet_hours((totals.get("aircraft") or {}).get(code)) for code, _tail in FLIGHT_DUTY_AIRCRAFT],
             _sheet_hours(totals.get("flight_total"))]
        )
        col_widths = (
            [day_w] + [hour_w] * 24 + [day_w, duty_w, duty_w]
            + [part_w] * 4 + [tail_w] * 4 + [total_w]
        )
        table = Table(data, colWidths=col_widths, repeatRows=2)
        style_cmds = [
            ("FONTNAME", (0, 0), (-1, 1), font_bold),
            ("FONTNAME", (0, 2), (-1, -1), font),
            ("FONTSIZE", (0, 0), (-1, -1), 6),
            ("FONTSIZE", (1, 1), (24, 1), 5),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.2, HexColor("#666666")),
            ("BACKGROUND", (0, 0), (-1, 1), HexColor("#f3f4f6")),
            ("BACKGROUND", (0, -1), (-1, -1), HexColor("#f3f4f6")),
            ("SPAN", (1, 0), (24, 0)),
            ("SPAN", (26, 0), (27, 0)),
            ("SPAN", (28, 0), (31, 0)),
            ("SPAN", (32, 0), (36, 0)),
            ("SPAN", (0, 0), (0, 1)),
            ("SPAN", (25, 0), (25, 1)),
            ("LEFTPADDING", (0, 0), (-1, -1), 0.4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0.4),
            ("TOPPADDING", (0, 2), (-1, -2), 0),
            ("BOTTOMPADDING", (0, 2), (-1, -2), 0),
            ("FONTNAME", (0, -1), (-1, -1), font_bold),
        ]
        table.setStyle(TableStyle(style_cmds))
        story.append(table)
        story.append(Spacer(1, 4))
        for warning in person.get("warnings") or []:
            style = red if warning.get("level") == "warn" else small
            story.append(Paragraph(_esc(warning.get("message")), style))
        if not person.get("warnings"):
            story.append(Paragraph("No Part 135 warnings for this month.", small))
    doc.build(story)
    return buf.getvalue()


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
    month_names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    years = [str(today.year - 1), str(today.year)]
    if "insp_pilot_month" not in st.session_state:
        st.session_state["insp_pilot_month"] = month_names[today.month - 1]
    if "insp_pilot_year" not in st.session_state:
        st.session_state["insp_pilot_year"] = str(today.year)
    if "insp_pilot_who" not in st.session_state:
        st.session_state["insp_pilot_who"] = "Both"
    month_col, year_col = st.columns(2)
    with month_col:
        month_name = st.segmented_control(
            "Month", list(month_names), key="insp_pilot_month", required=True, wrap=True,
        )
    with year_col:
        year_text = st.segmented_control(
            "Year", years, key="insp_pilot_year", required=True, wrap=True,
        )
    who = st.segmented_control(
        "Pilot", ["Ron Cline", "Anthony Root", "Both"],
        key="insp_pilot_who", required=True, wrap=True,
    )
    if not month_name or not year_text or not who:
        return
    year = int(year_text)
    month = month_names.index(month_name) + 1
    pilots = list(duty_log.PART135_PILOTS) if who == "Both" else [who]
    try:
        spreadsheet = spreadsheet_fn()
        marks = duty_log.read_clock_marks(spreadsheet)
        flights = flight_time.load_flight_records(spreadsheet) if spreadsheet is not None else []
    except Exception as exc:
        st.error("Could not open clock times or flight time: " + str(exc)[:200])
        return
    report = pilot_duty_report(marks, flights, year, month, pilots=pilots)
    st.caption(
        "Flight and Duty Report for " + report["label"].strip()
        + ". One landscape page per pilot. Only Ron Cline and Anthony Root. "
        + "Duty is clock in and clock out. The Duty Log sheet is not used."
    )
    for person in report["people"]:
        st.markdown("**" + person["name"] + "**")
        duty_total = (person.get("totals") or {}).get("duty_hours") or 0
        flight_total = (person.get("totals") or {}).get("flight_total") or 0
        st.caption(
            "Duty hours " + (_sheet_hours(duty_total) or "0")
            + " · Flight hours " + (_sheet_hours(flight_total) or "0")
        )
        for warning in person["warnings"]:
            if warning["level"] == "warn":
                st.warning(warning["message"])
            else:
                st.caption(warning["message"])
    pdf = build_pilot_duty_pdf(report)
    pdf_open.show_pdf_download(
        pdf, "CVH_Flight_and_Duty_" + "%04d-%02d" % (year, month) + ".pdf", preview=False,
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
