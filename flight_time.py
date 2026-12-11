"""Flight time asked when a pilot clocks out.

Hours are stored to a tenth (1.3). The pilot list and aircraft list are the
only places to edit who is asked and which tails they can pick.
"""

from __future__ import annotations

import uuid
from datetime import datetime, date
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
    "N911WF",
)

FAR_PARTS = ("91", "133", "135", "137")

FLIGHT_SHEET = "Flight Time"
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


def load_flight_records(spreadsheet):
    ws = _worksheet(spreadsheet, FLIGHT_SHEET)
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
        record = {column: "" for column in FLIGHT_COLUMNS}
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return records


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


def render_flight_totals(spreadsheet_fn):
    """One pilot's hours, then the monthly Flight and Duty print for Ron and Anthony."""
    import streamlit as st
    import duty_log

    st.subheader("Flight Time")
    st.caption("Pick a pilot. Hours are by aircraft and by FAR part.")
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
    try:
        spreadsheet = spreadsheet_fn()
        records = load_flight_records(spreadsheet) if spreadsheet is not None else []
    except Exception as exc:
        st.error("Could not open flight time. " + str(exc)[:200])
        return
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
    if duty_log.is_part135_pilot(pilot):
        import inspection_reports
        inspection_reports.render_flight_duty_print(spreadsheet_fn, pilot)
