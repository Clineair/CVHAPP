"""Flight and Duty Report, and a print of a saved WSDA checklist.

Aircraft inspection entry is not in the app. This file does not read or
write an inspections sheet.
"""

from __future__ import annotations

import calendar
import io
import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import duty_log
import flight_time
import rest_log

PACIFIC = ZoneInfo("America/Los_Angeles")
COMPANY = "Central Valley Helicopters"


def logo_path():
    """Flag artwork shipped with the app."""
    here = Path(__file__).resolve().parent
    for path in (here / "flaglogo.png", here / "flaglogo_report.png"):
        if path.is_file():
            return str(path)
    return None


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
        "rest_lines": [],
    }


def _month_rows(name, year, month, marks, flights, now, rests=None, cvh_by_date=None):
    days_in_month = calendar.monthrange(year, month)[1]
    periods = duty_log.subtract_intervals(
        _pilot_intervals(marks, name, now),
        rest_log.intervals_for(rests, name),
    )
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
        clock_hours = _overlap_hours(periods, day)
        cvh_hours = None
        if cvh_by_date:
            cvh_hours = cvh_by_date.get(day)
            if cvh_hours is not None and Decimal(str(cvh_hours)) <= 0:
                cvh_hours = None
        if clock_hours:
            duty_hours = clock_hours
            duty_from = "clock"
        elif cvh_hours is not None:
            duty_hours = Decimal(str(cvh_hours))
            duty_from = "cvh"
        else:
            duty_hours = None
            duty_from = ""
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
        rest_lines = []
        day_start = datetime(day.year, day.month, day.day, tzinfo=PACIFIC)
        day_end = day_start + timedelta(days=1)
        for start, finish in rest_log.intervals_for(rests, name):
            if finish <= day_start or start >= day_end:
                continue
            rest_lines.append(
                start.strftime("%H:%M") + "–" + finish.strftime("%m/%d %H:%M")
            )
        rows.append({
            "day": day_number,
            "in_month": True,
            "shades": shades,
            "prior_rest": prior,
            "duty_hours": duty_hours if duty_hours else None,
            "duty_from": duty_from if duty_hours else "",
            "duty_missing": bool(flight_total) and not duty_hours,
            "parts": parts,
            "aircraft": aircraft,
            "flight_total": flight_total if flight_total else None,
            "rest_lines": rest_lines,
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


def pilot_duty_report(marks, flights, year, month, pilots=None, now=None, rests=None, cvh_hours=None):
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
        person_cvh = {}
        for key, value in (cvh_hours or {}).items():
            if isinstance(key, tuple) and len(key) == 2 and key[0] == name:
                person_cvh[key[1]] = value
        rows = _month_rows(name, year, month, marks, flights, now, rests=rests, cvh_by_date=person_cvh)
        duty_rows = duty_log.duty_rows_from_marks(
            [mark for mark in marks or [] if " ".join(str(mark.get("employee") or "").split()) == name],
            now=now,
        )
        warnings = []
        for row in rows:
            if not row.get("in_month") or row.get("duty_hours") is None:
                continue
            if row.get("duty_from") == "cvh":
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
        for level, message in duty_log.part135_warnings(name, as_of, duty_rows, flights, rests=rests):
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


def _report_fonts():
    """Arial-like faces when the system font is installed. Helvetica otherwise."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    regular = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    bold = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    if os.path.isfile(regular) and os.path.isfile(bold):
        try:
            if "Arial" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("Arial", regular))
                pdfmetrics.registerFont(TTFont("Arial-Bold", bold))
            return "Arial", "Arial-Bold"
        except Exception:
            pass
    return "Helvetica", "Helvetica-Bold"


def build_pilot_duty_pdf(report):
    """Landscape Flight and Duty Report. One page per pilot for the month."""
    from reportlab.lib.colors import HexColor, black
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font, font_bold = _report_fonts()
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
                if row.get("duty_missing"):
                    cells.append("Duty missing")
                else:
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
        for row in person.get("rows") or []:
            if not row.get("in_month") or not row.get("rest_lines"):
                continue
            story.append(Paragraph(
                "Day " + str(row["day"]) + " rest (not duty): " + _esc(", ".join(row["rest_lines"])),
                small,
            ))
    doc.build(story)
    return buf.getvalue()


def _offer_missing_duty(spreadsheet, pilot, missing_days):
    """Clock in and clock out for a flight day, written onto that week's existing row."""
    import streamlit as st

    if spreadsheet is None or not missing_days:
        return
    st.caption("Set the clock-in and clock-out for that day. Saving writes only those two times on the existing week.")
    labels = [item.strftime("%m/%d") for item in missing_days]
    picked = st.selectbox(
        "Add duty for",
        labels,
        key="duty_missing_day_" + pilot.replace(" ", "_"),
    )
    day = missing_days[labels.index(picked)] if picked in labels else missing_days[0]
    in_col, out_col = st.columns(2)
    with in_col:
        clock_in = st.time_input(
            "Clock in",
            key="duty_missing_in_" + day.isoformat(),
            step=timedelta(minutes=1),
        )
    with out_col:
        clock_out = st.time_input(
            "Clock out",
            key="duty_missing_out_" + day.isoformat(),
            step=timedelta(minutes=1),
        )
    if st.button("Save duty for " + day.strftime("%m/%d"), key="duty_missing_save_" + day.isoformat(), use_container_width=True):
        if clock_in is None or clock_out is None:
            st.error("Enter both a clock-in and a clock-out.")
            return
        try:
            wrote = duty_log.write_clock_times(spreadsheet, pilot, day, clock_in, clock_out)
        except Exception as exc:
            st.error("Could not save duty. " + str(exc)[:200])
            return
        if not wrote:
            st.error("That week is not on the time sheet yet. Open the week and save it, then add these times.")
            return
        try:
            import app as cvh
            cvh.clear_sheet_records_cache(None, spreadsheet=spreadsheet)
        except Exception:
            pass
        st.success("Duty saved for " + day.strftime("%m/%d") + ". Other days on that week were left as they were.")
        st.rerun()


def render_flight_duty_print(spreadsheet_fn, pilot):
    """Monthly Flight and Duty Report for one Part 135 pilot. Shown under Flight Time."""
    if not duty_log.is_part135_pilot(pilot):
        return
    _render_pilot_duty(spreadsheet_fn, pilot)


def _render_pilot_duty(spreadsheet_fn, pilot):
    import streamlit as st
    import pdf_open

    today = datetime.now(PACIFIC).date()
    month_names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    years = [str(today.year - 1), str(today.year)]
    if "insp_pilot_month" not in st.session_state:
        st.session_state["insp_pilot_month"] = month_names[today.month - 1]
    if "insp_pilot_year" not in st.session_state:
        st.session_state["insp_pilot_year"] = str(today.year)
    month_col, year_col = st.columns(2)
    with month_col:
        month_name = st.segmented_control(
            "Month", list(month_names), key="insp_pilot_month", required=True, wrap=True,
        )
    with year_col:
        year_text = st.segmented_control(
            "Year", years, key="insp_pilot_year", required=True, wrap=True,
        )
    if not month_name or not year_text:
        return
    year = int(year_text)
    month = month_names.index(month_name) + 1
    try:
        spreadsheet = spreadsheet_fn()
        marks = duty_log.read_clock_marks(spreadsheet)
        flights = flight_time.load_flight_records(spreadsheet) if spreadsheet is not None else []
        rests = rest_log.load_rest_records(spreadsheet) if spreadsheet is not None else []
        cvh_hours = duty_log.read_cvh_hours(spreadsheet)
    except Exception as exc:
        st.error("Could not open clock times or flight time: " + str(exc)[:200])
        return
    report = pilot_duty_report(
        marks, flights, year, month, pilots=[pilot], rests=rests, cvh_hours=cvh_hours,
    )
    st.markdown("**Flight and Duty Report**")
    st.caption(
        "One landscape page for " + pilot + ", " + report["label"].strip()
        + ". Duty is a clock-in and clock-out. If those are missing, that day's CVH hours are used. "
        + "A flight with neither is marked Duty missing. Skylar Fingerle and Carl Mulvaney are not on this report."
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
        missing_days = [
            date(year, month, row["day"])
            for row in person.get("rows") or []
            if row.get("in_month") and row.get("duty_missing")
        ]
        if missing_days:
            listed = ", ".join(item.strftime("%m/%d") for item in missing_days)
            st.error("Duty missing on " + listed + ". Flight time is logged and that day has no clock pair and no CVH hours.")
            _offer_missing_duty(spreadsheet, pilot, missing_days)
    filename = "CVH_Flight_and_Duty_" + "%04d-%02d" % (year, month) + "_" + pilot.replace(" ", "_") + ".pdf"
    try:
        with st.spinner("Preparing the Flight and Duty Report..."):
            pdf = build_pilot_duty_pdf(report)
    except Exception as exc:
        st.error("Could not build the Flight and Duty Report: " + str(exc)[:300])
        return
    if not pdf:
        st.error("Could not build the Flight and Duty Report.")
        return
    pdf_open.show_pdf_file_button(
        pdf, filename, "Print Flight and Duty Report",
        key="flight_duty_pdf_" + pilot.replace(" ", "_") + "_" + "%04d_%02d" % (year, month),
    )

