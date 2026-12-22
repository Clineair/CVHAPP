"""Flight time asked when a pilot clocks out.

Hours are stored to a tenth (1.3). The pilot list and aircraft list are the
only places to edit who is asked and which tails they can pick.
"""

from __future__ import annotations

import calendar
import uuid
from datetime import datetime, date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

# Employees page order for the Flight Time list. Add a name here to ask for flight time at clock-out.
# Part 135 duty stays on duty_log.PART135_PILOTS (Ron Cline and Anthony Root only).
FLIGHT_PILOTS = (
    "Anthony Root",
    "Ron Cline",
    "Skylar Fingerle",
    "Carl Mulvaney",
)

# Tail numbers. N480ML stays until Ron says otherwise. Add a registration here to offer it at clock-out.
FLIGHT_AIRCRAFT = (
    "N893PC",
    "N480ML",
    "N480MT",
)

# Engine for total time. N893PC is the Robinson R44 Raven II in the aircraft list, a piston ship.
# N480ML and N480MT are Enstrom 480 turbines.
FLIGHT_ENGINE = {
    "N893PC": "piston",
    "N480ML": "turbine",
    "N480MT": "turbine",
}

FAR_PARTS = ("91", "133", "135", "137")

FLIGHT_SHEET = "Flight Time"
FLIGHT_TOTALS_SHEET = "Flight Time Totals"
FLIGHT_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Date",
    "Pilot",
    "Aircraft",
    "FAR Part",
    "Hours",
    "Clock Out",
    "Corrects",
    "Record Kind",
)

# Total Flight Time is fixed wing plus rotor wing as of that date.
# Rows saved before this column existed leave the cell blank.
FLIGHT_TOTALS_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Pilot",
    "As Of",
    "Turbine TT",
    "Piston TT",
    "Last 12 Months",
    "Last 90 Days",
    "Total Flight Time",
)


def is_flight_pilot(name):
    return " ".join(str(name or "").split()) in FLIGHT_PILOTS


def aircraft_choices(current=None):
    """Tails a pilot can pick. A saved tail that is no longer offered stays on that row."""
    options = list(FLIGHT_AIRCRAFT)
    extra = str(current or "").strip()
    if extra and extra not in options:
        options.append(extra)
    return options


def pending_key(employee, week):
    week_text = week.isoformat() if hasattr(week, "isoformat") else str(week or "")
    return "flight_time_pending_" + " ".join(str(employee or "").split()) + "_" + week_text


def format_timestamp(when=None):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def format_hours(value):
    """Hours to the nearest tenth. 1.25 becomes 1.3."""
    number = Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{number:.1f}"


def _parse_date(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def build_flight_record(pilot, aircraft, far_part, hours, entry_date, clock_out, when=None, allow_saved=False):
    """One flight row linked to a clock-out. entry_date is the Pacific work day."""
    pilot = " ".join(str(pilot or "").split())
    aircraft = str(aircraft or "").strip()
    part = str(far_part or "").strip()
    if not aircraft or (aircraft not in FLIGHT_AIRCRAFT and not allow_saved):
        raise ValueError("Pick an aircraft.")
    if part not in FAR_PARTS:
        raise ValueError("Pick a FAR part.")
    if isinstance(entry_date, datetime):
        if entry_date.tzinfo is None:
            entry_date = entry_date.replace(tzinfo=PACIFIC)
        else:
            entry_date = entry_date.astimezone(PACIFIC)
        entry_date = entry_date.date()
    if not isinstance(entry_date, date):
        entry_date = _parse_date(entry_date)
    if entry_date is None:
        raise ValueError("Flight date is missing.")
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    hours_text = format_hours(hours)
    if Decimal(hours_text) <= 0:
        raise ValueError("Enter flight time in hours.")
    clock_out_text = str(clock_out or "").strip() or format_timestamp(when)
    return {
        "Entry ID": "FLT-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": entry_date.isoformat(),
        "Pilot": pilot,
        "Aircraft": aircraft,
        "FAR Part": part,
        "Hours": hours_text,
        "Clock Out": clock_out_text,
        "Corrects": "",
        "Record Kind": "Original",
    }


def flight_draft_key(employee):
    """Session store for flights typed on a day that is not on screen."""
    return "flight_drafts_" + " ".join(str(employee or "").split())


def new_flight_draft():
    return {"local_id": uuid.uuid4().hex[:8], "aircraft": "", "hours": 0.0, "part": ""}


def flight_drafts(store, employee, day):
    """Draft rows for one pilot and one work day. The list lives in store, not in a widget."""
    bucket = store.setdefault(flight_draft_key(employee), {})
    if isinstance(day, datetime):
        day = day.date()
    iso = day.isoformat() if hasattr(day, "isoformat") else str(day or "")[:10]
    return bucket.setdefault(iso, [])


def remember_flight_draft(draft, aircraft, hours, part, widgets_present):
    """Copy the on-screen fields into the draft. A hidden day keeps what was already stored."""
    if not widgets_present:
        return draft
    draft["aircraft"] = "" if aircraft is None else str(aircraft)
    try:
        draft["hours"] = float(hours or 0)
    except (TypeError, ValueError):
        draft["hours"] = 0.0
    draft["part"] = "" if part is None else str(part)
    return draft


def draft_is_complete(draft):
    aircraft = str((draft or {}).get("aircraft") or "").strip()
    part = str((draft or {}).get("part") or "").strip()
    if aircraft not in FLIGHT_AIRCRAFT or part not in FAR_PARTS:
        return False
    try:
        return Decimal(format_hours((draft or {}).get("hours") or 0)) > 0
    except Exception:
        return False


def draft_to_record(employee, day, draft, clock_out, when=None):
    """A new flight row for that work day, with its own Entry ID."""
    return build_flight_record(
        employee,
        (draft or {}).get("aircraft"),
        (draft or {}).get("part"),
        (draft or {}).get("hours"),
        day,
        clock_out,
        when=when,
    )


def take_complete_drafts(employee, day, drafts, clock_out, when=None):
    """Pull finished drafts out as records. Unfinished ones stay in the list."""
    ready = []
    remain = []
    for draft in drafts or []:
        if draft_is_complete(draft):
            ready.append(draft_to_record(employee, day, draft, clock_out, when=when))
        else:
            remain.append(draft)
    return ready, remain


def flight_rows_from_entries(pilot, entry_date, clock_out, entries, when=None):
    """Turn filled form rows into records. A blank row is skipped. A half-filled row is an error."""
    records = []
    for entry in entries or []:
        aircraft = str((entry or {}).get("aircraft") or "").strip()
        part = str((entry or {}).get("part") or "").strip()
        hours = (entry or {}).get("hours")
        empty_hours = hours in (None, "", 0, 0.0)
        if not aircraft and not part and empty_hours:
            continue
        if not aircraft or not part or empty_hours:
            raise ValueError("Each flight needs an aircraft, hours, and a FAR part.")
        records.append(build_flight_record(pilot, aircraft, part, hours, entry_date, clock_out, when=when))
    if not records:
        raise ValueError("Add a flight, or tap No flight time today.")
    return records


def current_flights(records):
    """Latest row in each correction chain. Older flight rows stay on the sheet."""
    by_id = {str(record.get("Entry ID") or ""): record for record in records or [] if record.get("Entry ID")}
    groups = {}
    for record in records or []:
        root = record
        seen = set()
        while str(root.get("Corrects") or "").strip():
            entry_id = str(root.get("Entry ID") or "")
            if entry_id in seen:
                break
            seen.add(entry_id)
            parent = by_id.get(str(root.get("Corrects") or "").strip())
            if parent is None:
                break
            root = parent
        groups.setdefault(str(root.get("Entry ID") or id(record)), []).append(record)
    chosen = []
    for group in groups.values():
        group.sort(key=lambda record: str(record.get("Timestamp") or ""))
        chosen.append(group[-1])
    return chosen


def flight_edit_if_changed(original, aircraft, hours, part, when=None, entry_date=None):
    """A correction row when aircraft, hours, FAR part, or the flight date differ. None when unchanged."""
    new_date = original.get("Date")
    if entry_date is not None:
        if isinstance(entry_date, datetime):
            if entry_date.tzinfo is None:
                entry_date = entry_date.replace(tzinfo=PACIFIC)
            else:
                entry_date = entry_date.astimezone(PACIFIC)
            entry_date = entry_date.date()
        if isinstance(entry_date, date):
            new_date = entry_date.isoformat()
        else:
            parsed = _parse_date(entry_date)
            if parsed is not None:
                new_date = parsed.isoformat()
    same_date = str(original.get("Date") or "")[:10] == str(new_date or "")[:10]
    if (
        same_date
        and str(original.get("Aircraft") or "").strip() == str(aircraft or "").strip()
        and str(original.get("FAR Part") or "").strip() == str(part or "").strip()
        and format_hours(original.get("Hours") or 0) == format_hours(hours)
    ):
        return None
    saved_tail = str(original.get("Aircraft") or "").strip()
    chosen = str(aircraft or "").strip()
    edited = build_flight_record(
        original.get("Pilot"), aircraft, part, hours, new_date,
        original.get("Clock Out") or "", when=when,
        allow_saved=bool(saved_tail) and chosen == saved_tail and saved_tail not in FLIGHT_AIRCRAFT,
    )
    edited["Corrects"] = str(original.get("Entry ID") or "")
    edited["Record Kind"] = "Edit"
    return edited


def filter_flights(records, pilot="", start=None, end=None):
    """Keep the latest rows for one pilot and an inclusive date range. Blank pilot means everyone."""
    records = current_flights(records)
    wanted = " ".join(str(pilot or "").split())
    start_day = start.date() if isinstance(start, datetime) else start
    end_day = end.date() if isinstance(end, datetime) else end
    chosen = []
    for record in records or []:
        if wanted and wanted != "All" and str(record.get("Pilot") or "").strip() != wanted:
            continue
        day = _parse_date(record.get("Date"))
        if start_day and (day is None or day < start_day):
            continue
        if end_day and (day is None or day > end_day):
            continue
        chosen.append(record)
    return chosen


def summarize_flights(records):
    """Hours per aircraft and per FAR part."""
    by_aircraft = {aircraft: Decimal("0.0") for aircraft in FLIGHT_AIRCRAFT}
    by_part = {part: Decimal("0.0") for part in FAR_PARTS}
    for record in records or []:
        hours = Decimal(str(record.get("Hours") or "0"))
        aircraft = str(record.get("Aircraft") or "").strip()
        part = str(record.get("FAR Part") or "").strip()
        if aircraft:
            by_aircraft[aircraft] = by_aircraft.get(aircraft, Decimal("0.0")) + hours
        if part:
            by_part[part] = by_part.get(part, Decimal("0.0")) + hours
    return {"by_aircraft": by_aircraft, "by_part": by_part}


def aircraft_tail(aircraft):
    """Registration at the front of a label such as 'N893PC – Robinson R44'."""
    text = str(aircraft or "").strip()
    for sep in (" – ", " — ", " - ", "–", "—"):
        if sep in text:
            text = text.split(sep, 1)[0].strip()
            break
    return text


def engine_type(aircraft):
    """'turbine', 'piston', or '' when this tail is not on the engine map."""
    return FLIGHT_ENGINE.get(aircraft_tail(aircraft), "")


def shift_months(day, months):
    """The same calendar day, months earlier. A short month keeps its last day."""
    if isinstance(day, datetime):
        day = day.date()
    month_index = day.month - 1 - int(months)
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def window_start(today, kind):
    """First day of a last-12-months or last-90-days window, through today."""
    if isinstance(today, datetime):
        today = today.date()
    if kind == "90":
        return today - timedelta(days=90)
    return shift_months(today, 12)


def _tenths(value, label):
    try:
        text = format_hours(value if value not in (None, "") else 0)
    except Exception as exc:
        raise ValueError(label + " needs a number.") from exc
    if Decimal(text) < 0:
        raise ValueError(label + " cannot be negative.")
    return text


def _hours_value(value):
    try:
        return Decimal(format_hours(value if value not in (None, "") else 0))
    except Exception:
        return Decimal("0.0")


def _entered_hours(value):
    """Tenths from a filled cell, or None when that cell was left blank."""
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    try:
        return Decimal(format_hours(text))
    except Exception:
        return None


def _total_flight_cell(total, turbine_text, piston_text):
    """Blank when total was omitted. A number cannot be under turbine plus piston."""
    if total is None:
        return ""
    if isinstance(total, str) and not total.strip():
        return ""
    total_text = _tenths(total, "Total flight time")
    rotor = Decimal(turbine_text) + Decimal(piston_text)
    if Decimal(total_text) < rotor:
        raise ValueError(
            "Total flight time includes rotor wing, so it cannot be less than TT rotorcraft ("
            + format_hours(rotor) + ")."
        )
    return total_text


def build_totals_record(pilot, as_of, turbine, piston, last_12, last_90, when=None, total=None):
    """One starting-totals row. Hours are stored to a tenth.

    Rotorcraft is turbine plus piston and is not stored. Total flight time is
    fixed wing plus rotor wing. Omit total, or pass a blank string, to leave
    that cell empty. The page treats an empty cell as not entered.
    """
    pilot = " ".join(str(pilot or "").split())
    if pilot not in FLIGHT_PILOTS:
        raise ValueError("Pick a pilot.")
    if isinstance(as_of, datetime):
        as_of = as_of.date()
    if not isinstance(as_of, date):
        as_of = _parse_date(as_of)
    if as_of is None:
        raise ValueError("Enter the as-of date.")
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    turbine_text = _tenths(turbine, "Turbine TT")
    piston_text = _tenths(piston, "Piston TT")
    return {
        "Entry ID": "FTT-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Pilot": pilot,
        "As Of": as_of.isoformat(),
        "Turbine TT": turbine_text,
        "Piston TT": piston_text,
        "Last 12 Months": _tenths(last_12, "Last 12 months"),
        "Last 90 Days": _tenths(last_90, "Last 90 days"),
        "Total Flight Time": _total_flight_cell(total, turbine_text, piston_text),
    }


def latest_pilot_total(records, pilot):
    """The newest starting-totals row for this pilot. Later rows replace earlier ones."""
    wanted = " ".join(str(pilot or "").split())
    chosen = None
    chosen_key = None
    for index, record in enumerate(records or []):
        if " ".join(str(record.get("Pilot") or "").split()) != wanted:
            continue
        key = (str(record.get("Timestamp") or ""), index)
        if chosen is None or key >= chosen_key:
            chosen = record
            chosen_key = key
    return chosen


def _flight_hours(record):
    return _hours_value(record.get("Hours"))


def _logged_rotorcraft(flights, predicate):
    """Turbine and piston hours whose flight date passes predicate. Other tails are skipped."""
    turbine = Decimal("0.0")
    piston = Decimal("0.0")
    for record in flights or []:
        day = _parse_date(record.get("Date"))
        if day is None or not predicate(day):
            continue
        kind = engine_type(record.get("Aircraft"))
        hours = _flight_hours(record)
        if kind == "turbine":
            turbine += hours
        elif kind == "piston":
            piston += hours
    return turbine, piston


def _logged_hours(flights, predicate):
    """Every logged hour whose date passes predicate, rotor wing and fixed wing."""
    total = Decimal("0.0")
    for record in flights or []:
        day = _parse_date(record.get("Date"))
        if day is None or not predicate(day):
            continue
        total += _flight_hours(record)
    return total


def _total_flight_note(as_of, from_rotor, has_starting_total):
    if from_rotor and as_of is not None:
        return (
            "Starting total flight time is not saved. This is TT rotorcraft, plus any logged flights after "
            + as_of.isoformat()
            + " that are not rotorcraft. Enter a starting total to include fixed-wing hours from before that date."
        )
    if has_starting_total and as_of is not None:
        return "Fixed wing and rotor wing. Includes the starting total as of " + as_of.isoformat() + "."
    return "Fixed wing and rotor wing."


def pilot_time_summary(flights, starting, today):
    """Career and rolling totals for one pilot.

    Flights dated on or before the as-of date stay inside the starting numbers.
    Flights after that date are added. A rolling window that still reaches the
    as-of date keeps that window's starting number. Once the window begins
    after the as-of date, only logged flights are used.

    Total flight time starts from the saved fixed-wing-plus-rotor number.
    Every logged flight after the as-of date is added once. Rotor starting
    hours are already inside that number, so they are not added again.
    A blank starting total falls back to TT rotorcraft plus logged flights
    after the as-of date that are not rotorcraft.
    """
    if isinstance(today, datetime):
        today = today.date()
    as_of = _parse_date((starting or {}).get("As Of")) if starting else None
    start_turbine = _hours_value((starting or {}).get("Turbine TT")) if starting else Decimal("0.0")
    start_piston = _hours_value((starting or {}).get("Piston TT")) if starting else Decimal("0.0")
    start_total = _entered_hours((starting or {}).get("Total Flight Time")) if starting else None

    def after_start(day):
        if as_of is None:
            return day <= today
        return as_of < day <= today

    added_turbine, added_piston = _logged_rotorcraft(flights, after_start)
    turbine = start_turbine + added_turbine
    piston = start_piston + added_piston
    added_all = _logged_hours(flights, after_start)
    if starting and start_total is not None:
        total_flight = start_total + added_all
        total_from_rotor = False
    elif starting:
        total_flight = start_turbine + start_piston + added_all
        total_from_rotor = True
    else:
        total_flight = added_all
        total_from_rotor = False

    def window_total(kind, start_field):
        start = window_start(today, kind)
        if starting and as_of is not None and start <= as_of:
            added, _piston = _logged_rotorcraft(flights, lambda day: as_of < day <= today)
            logged = added + _piston
            return _hours_value((starting or {}).get(start_field)) + logged, True
        logged_turbine, logged_piston = _logged_rotorcraft(
            flights, lambda day: start <= day <= today,
        )
        return logged_turbine + logged_piston, False

    last_12, uses_12 = window_total("12", "Last 12 Months")
    last_90, uses_90 = window_total("90", "Last 90 Days")
    note = ""
    if as_of is not None:
        note = "Includes the starting total as of " + as_of.isoformat() + "."
    return {
        "turbine": turbine,
        "piston": piston,
        "rotorcraft": turbine + piston,
        "total_flight": total_flight,
        "total_flight_note": _total_flight_note(as_of, total_from_rotor, start_total is not None),
        "total_flight_from_rotor": total_from_rotor,
        "last_12_months": last_12,
        "last_90_days": last_90,
        "last_12_note": note if uses_12 else "",
        "last_90_note": note if uses_90 else "",
        "as_of": as_of,
    }


def flight_list_rows(records):
    """Date, aircraft, FAR part, and hours, oldest first."""
    rows = []
    for record in records or []:
        rows.append({
            "Date": str(record.get("Date") or "")[:10],
            "Aircraft": str(record.get("Aircraft") or "").strip(),
            "FAR Part": str(record.get("FAR Part") or "").strip(),
            "Hours": format_hours(record.get("Hours") or 0),
        })
    rows.sort(key=lambda row: (row["Date"], row["Aircraft"], row["FAR Part"]))
    return rows


def flight_list_csv(rows):
    """CSV of the flight list plus a total row."""
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Date", "Aircraft", "FAR Part", "Hours"])
    total = Decimal("0.0")
    for row in rows or []:
        writer.writerow([row["Date"], row["Aircraft"], row["FAR Part"], row["Hours"]])
        total += Decimal(row["Hours"])
    writer.writerow(["Total", "", "", format_hours(total)])
    return buffer.getvalue()


def flight_list_total(rows):
    total = Decimal("0.0")
    for row in rows or []:
        total += Decimal(row["Hours"])
    return total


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
    """One Sheets write for every flight in this clock-out."""
    if hasattr(ws, "append_rows"):
        ws.append_rows(rows, value_input_option="RAW")
        return
    for row in rows:
        ws.append_row(row, value_input_option="RAW")


def ensure_flight_worksheet(spreadsheet):
    ws = _worksheet(spreadsheet, FLIGHT_SHEET)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=FLIGHT_SHEET, rows=500, cols=max(len(FLIGHT_COLUMNS), 8))
        ws.append_row(list(FLIGHT_COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        ws.append_row(list(FLIGHT_COLUMNS), value_input_option="RAW")
        return ws
    missing = [name for name in FLIGHT_COLUMNS if name not in header]
    if missing:
        updated = list(header) + missing
        rows = getattr(ws, "rows", None)
        if isinstance(rows, list) and not hasattr(ws, "update"):
            rows[0] = updated
        elif hasattr(ws, "update"):
            ws.update("A1", [updated], value_input_option="RAW")
    return ws


def save_flight_rows(records, spreadsheet):
    if not records:
        return []
    ws = ensure_flight_worksheet(spreadsheet)
    header = _header_cells(ws) or list(FLIGHT_COLUMNS)
    _append_rows(ws, [[record.get(column, "") for column in header] for record in records])
    return list(records)


def _records_from_sheet(ws, columns):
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
        record = {column: "" for column in columns}
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return records


def load_flight_records(spreadsheet):
    return _records_from_sheet(_worksheet(spreadsheet, FLIGHT_SHEET), FLIGHT_COLUMNS)


def ensure_totals_worksheet(spreadsheet):
    ws = _worksheet(spreadsheet, FLIGHT_TOTALS_SHEET)
    if ws is None:
        ws = spreadsheet.add_worksheet(
            title=FLIGHT_TOTALS_SHEET, rows=200, cols=max(len(FLIGHT_TOTALS_COLUMNS), 8),
        )
        ws.append_row(list(FLIGHT_TOTALS_COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        ws.append_row(list(FLIGHT_TOTALS_COLUMNS), value_input_option="RAW")
        return ws
    missing = [name for name in FLIGHT_TOTALS_COLUMNS if name not in header]
    if missing:
        updated = list(header) + missing
        rows = getattr(ws, "rows", None)
        if isinstance(rows, list) and not hasattr(ws, "update"):
            rows[0] = updated
        elif hasattr(ws, "update"):
            ws.update("A1", [updated], value_input_option="RAW")
    return ws


def save_totals_row(record, spreadsheet):
    """Append one starting-totals row. Older rows stay on the sheet."""
    if not record:
        return None
    ws = ensure_totals_worksheet(spreadsheet)
    header = _header_cells(ws) or list(FLIGHT_TOTALS_COLUMNS)
    _append_rows(ws, [[record.get(column, "") for column in header]])
    return record


def load_totals_records(spreadsheet):
    return _records_from_sheet(_worksheet(spreadsheet, FLIGHT_TOTALS_SHEET), FLIGHT_TOTALS_COLUMNS)


def _row_count_key(key_prefix):
    return key_prefix + "flight_rows"


def render_added_flights(employee, entry_date, drafts, key_prefix, clock_out):
    """Fields for flights added on this day. Returns add, save, or None.

    Values are copied into each draft on every run, so a day that is not
    on screen still has what was typed.
    """
    import streamlit as st

    for draft in drafts or []:
        local_id = str(draft.get("local_id") or "")
        ac_key = key_prefix + local_id + "_ac"
        hrs_key = key_prefix + local_id + "_hrs"
        part_key = key_prefix + local_id + "_part"
        if ac_key not in st.session_state:
            st.session_state[ac_key] = draft.get("aircraft") or None
        if hrs_key not in st.session_state:
            try:
                st.session_state[hrs_key] = float(draft.get("hours") or 0)
            except (TypeError, ValueError):
                st.session_state[hrs_key] = 0.0
        if part_key not in st.session_state:
            st.session_state[part_key] = draft.get("part") or None
        st.markdown("**New flight**")
        aircraft = st.segmented_control(
            "Aircraft",
            aircraft_choices(draft.get("aircraft")),
            key=ac_key,
            required=False,
            wrap=True,
        )
        hours = st.number_input(
            "Flight hours", min_value=0.0, step=0.1, key=hrs_key,
        )
        part = st.segmented_control(
            "FAR part", list(FAR_PARTS), key=part_key, required=False, wrap=True,
        )
        remember_flight_draft(draft, aircraft, hours, part, True)
        if st.button("Save flight", key=key_prefix + local_id + "_save", use_container_width=True):
            try:
                record = draft_to_record(employee, entry_date, draft, clock_out)
            except ValueError as exc:
                st.error(str(exc))
            else:
                return ("save", record, draft)
    if st.button("Add flight", key=key_prefix + "add", use_container_width=True):
        return ("add", None, None)
    return None


def render_clock_out_step(employee, entry_date, key_prefix):
    """Draw the flight-time step. Returns 'saved' entries, 'skipped', or None while waiting.

    'saved' is a list of form rows. The caller writes them and finishes clock-out.
    """
    import streamlit as st

    st.markdown("**Flight time**")
    st.caption(
        "Add each aircraft you flew, the hours to a tenth (1.3), and the FAR part. "
        "The flight date is the day you flew. Change it if you are entering this on a later day. "
        "Or tap No flight time today."
    )
    date_key = key_prefix + "flight_date"
    if date_key not in st.session_state:
        st.session_state[date_key] = _parse_date(entry_date) or datetime.now(PACIFIC).date()
    chosen_date = st.date_input("Flight date", key=date_key)
    count = int(st.session_state.get(_row_count_key(key_prefix)) or 1)
    entries = []
    for index in range(count):
        st.markdown("Flight " + str(index + 1))
        aircraft = st.segmented_control(
            "Aircraft",
            aircraft_choices(),
            key=key_prefix + "flight_ac_" + str(index),
            required=False,
            wrap=True,
        )
        hours = st.number_input(
            "Hours",
            min_value=0.0,
            step=0.1,
            key=key_prefix + "flight_hrs_" + str(index),
        )
        part = st.segmented_control(
            "FAR part",
            list(FAR_PARTS),
            key=key_prefix + "flight_part_" + str(index),
            required=False,
            wrap=True,
        )
        entries.append({"aircraft": aircraft, "hours": hours, "part": part})
    if st.button("Add another flight", key=key_prefix + "flight_add", use_container_width=True):
        st.session_state[_row_count_key(key_prefix)] = count + 1
        st.rerun()
    if st.button("Save flight time", key=key_prefix + "flight_save", type="primary", use_container_width=True):
        when = datetime.now(PACIFIC)
        clock_out = format_timestamp(when)
        try:
            return flight_rows_from_entries(
                employee, chosen_date or entry_date, clock_out, entries, when=when,
            )
        except ValueError as exc:
            st.error(str(exc))
            return None
    if st.button("No flight time today", key=key_prefix + "flight_none", use_container_width=True):
        return "skipped"
    return None


def _pilot_key(pilot):
    return " ".join(str(pilot or "").split()).replace(" ", "_")


def _show_time_summary(summary):
    import streamlit as st

    st.markdown("**Total time**")
    st.markdown("**Total flight time — " + format_hours(summary["total_flight"]) + "**")
    if summary.get("total_flight_note"):
        st.caption(summary["total_flight_note"])
    lines = (
        ("TT turbine rotorcraft", summary["turbine"]),
        ("TT piston rotorcraft", summary["piston"]),
        ("TT rotorcraft", summary["rotorcraft"]),
        ("TT rotorcraft last 12 months", summary["last_12_months"]),
        ("TT last 90 days", summary["last_90_days"]),
    )
    for label, hours in lines:
        st.markdown(label + " — " + format_hours(hours))
        if label == "TT rotorcraft last 12 months" and summary.get("last_12_note"):
            st.caption(summary["last_12_note"])
        if label == "TT last 90 days" and summary.get("last_90_note"):
            st.caption(summary["last_90_note"])
    if summary.get("as_of"):
        st.caption(
            "Career totals start from " + summary["as_of"].isoformat()
            + " and add flights after that date."
        )
    else:
        st.caption("No starting totals saved. These numbers are logged flights only.")


def _starting_totals_form(pilot, latest, spreadsheet):
    """Boxes for one pilot's starting hours. A later save appends a new row."""
    import streamlit as st

    prefix = "flight_start_" + _pilot_key(pilot) + "_"
    saved_as_of = _parse_date((latest or {}).get("As Of")) if latest else None
    saved_total = _entered_hours((latest or {}).get("Total Flight Time")) if latest else None
    rotor_default = (
        _hours_value((latest or {}).get("Turbine TT")) + _hours_value((latest or {}).get("Piston TT"))
        if latest else Decimal("0.0")
    )
    defaults = {
        "turbine": float(_hours_value((latest or {}).get("Turbine TT"))) if latest else 0.0,
        "piston": float(_hours_value((latest or {}).get("Piston TT"))) if latest else 0.0,
        "last12": float(_hours_value((latest or {}).get("Last 12 Months"))) if latest else 0.0,
        "last90": float(_hours_value((latest or {}).get("Last 90 Days"))) if latest else 0.0,
        "total": float(saved_total) if saved_total is not None else float(rotor_default),
        "asof": saved_as_of or datetime.now(PACIFIC).date(),
    }
    for name, value in defaults.items():
        key = prefix + name
        if key not in st.session_state:
            st.session_state[key] = value
    with st.expander("Starting totals", expanded=latest is None):
        st.caption("Hours to a tenth, as of this date. Saving again keeps the old row and uses the new one.")
        as_of = st.date_input("As of", key=prefix + "asof")
        turbine = st.number_input(
            "TT turbine rotorcraft", min_value=0.0, step=0.1, format="%.1f", key=prefix + "turbine",
        )
        piston = st.number_input(
            "TT piston rotorcraft", min_value=0.0, step=0.1, format="%.1f", key=prefix + "piston",
        )
        st.caption(
            "TT rotorcraft — " + format_hours(_hours_value(turbine) + _hours_value(piston))
            + ". Turbine plus piston. Not typed in."
        )
        total = st.number_input(
            "Total flight time", min_value=0.0, step=0.1, format="%.1f", key=prefix + "total",
        )
        if latest and saved_total is None:
            st.caption(
                "No starting total flight time is saved yet. This box starts at TT rotorcraft ("
                + format_hours(rotor_default)
                + "). Add fixed-wing hours from before the as-of date if you have them. "
                + "Flights after that date are added on the page."
            )
        else:
            st.caption(
                "Fixed wing plus rotor wing, as of this date. "
                "At least the TT rotorcraft hours above. "
                "Flights after that date are added on the page."
            )
        last_12 = st.number_input(
            "TT rotorcraft last 12 months", min_value=0.0, step=0.1, format="%.1f", key=prefix + "last12",
        )
        last_90 = st.number_input(
            "TT last 90 days", min_value=0.0, step=0.1, format="%.1f", key=prefix + "last90",
        )
        if st.button("Save starting totals", key=prefix + "save", type="primary", use_container_width=True):
            if spreadsheet is None:
                st.error("Could not open flight time.")
                return
            try:
                record = build_totals_record(
                    pilot, as_of, turbine, piston, last_12, last_90, total=total,
                )
                save_totals_row(record, spreadsheet)
            except ValueError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error("Could not save starting totals. " + str(exc)[:200])
            else:
                st.session_state["flight_totals_saved"] = pilot
                st.rerun()


def _show_flight_list(pilot, rows, start, end):
    import streamlit as st

    st.markdown("**Flights**")
    if not rows:
        return
    for row in rows:
        st.markdown(
            row["Date"] + " · " + row["Aircraft"] + " · FAR " + row["FAR Part"]
            + " · " + row["Hours"]
        )
    st.markdown("**Flights total — " + format_hours(flight_list_total(rows)) + " hours**")
    start_text = start.isoformat() if hasattr(start, "isoformat") else "all"
    end_text = end.isoformat() if hasattr(end, "isoformat") else "all"
    safe_pilot = _pilot_key(pilot)
    st.download_button(
        "Download CSV",
        data=flight_list_csv(rows),
        file_name="Flight_time_" + safe_pilot + "_" + start_text + "_" + end_text + ".csv",
        mime="text/csv",
        key="flight_totals_csv_" + safe_pilot,
        use_container_width=True,
    )


def render_flight_totals(spreadsheet_fn):
    """One pilot's total time, then hours by aircraft and FAR part, then the duty print."""
    import streamlit as st
    import duty_log

    st.subheader("Flight Time")
    st.caption("Pick a pilot. Total time is at the top. The dates below filter the flight list.")
    if st.session_state.get("flight_totals_pilot") not in FLIGHT_PILOTS:
        st.session_state["flight_totals_pilot"] = FLIGHT_PILOTS[0]
    pilot = st.segmented_control(
        "Pilot",
        list(FLIGHT_PILOTS),
        key="flight_totals_pilot",
        required=True,
        wrap=True,
    )
    start_col, end_col = st.columns(2)
    with start_col:
        start = st.date_input("From", key="flight_totals_from")
    with end_col:
        end = st.date_input("Through", key="flight_totals_through")
    if not pilot:
        return
    if st.session_state.pop("flight_totals_saved", None) == pilot:
        st.success("Starting totals saved.")
    try:
        spreadsheet = spreadsheet_fn()
        records = load_flight_records(spreadsheet) if spreadsheet is not None else []
        starting_rows = load_totals_records(spreadsheet) if spreadsheet is not None else []
    except Exception as exc:
        st.error("Could not open flight time. " + str(exc)[:200])
        return
    summary = pilot_time_summary(
        filter_flights(records, pilot),
        latest_pilot_total(starting_rows, pilot),
        datetime.now(PACIFIC).date(),
    )
    _show_time_summary(summary)
    _starting_totals_form(pilot, latest_pilot_total(starting_rows, pilot), spreadsheet)
    chosen = filter_flights(records, pilot, start, end)
    if not chosen:
        st.info("No flight time in that range.")
    else:
        totals = summarize_flights(chosen)
        st.markdown("**By aircraft**")
        for aircraft, hours in totals["by_aircraft"].items():
            if hours:
                st.markdown(aircraft + " — " + format_hours(hours) + " hours")
        st.markdown("**By FAR part**")
        for part, hours in totals["by_part"].items():
            if hours:
                st.markdown("FAR " + part + " — " + format_hours(hours) + " hours")
        _show_flight_list(pilot, flight_list_rows(chosen), start, end)
    if duty_log.is_part135_pilot(pilot):
        import inspection_reports
        inspection_reports.render_flight_duty_print(spreadsheet_fn, pilot)
