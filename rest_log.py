"""Rest periods logged from the time sheet.

A rest period is time off, not duty. Rows live on the Rest tab. An edit or a
removal is a new row that points at the one it replaces. Older rows stay.
"""

from __future__ import annotations

import uuid
from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

REST_SHEET = "Rest"
REST_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Date",
    "Employee",
    "Start",
    "End",
    "Note",
    "Corrects",
    "Record Kind",
)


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


def _clock_parts(value):
    if isinstance(value, time):
        return value.hour, value.minute
    text = str(value or "").strip()
    if not text or ":" not in text:
        return None
    hour, minute = text.split(":", 1)
    try:
        return int(hour), int(minute[:2])
    except ValueError:
        return None


def _combine(day, clock):
    parts = _clock_parts(clock)
    if day is None or parts is None:
        return None
    hour, minute = parts
    if hour > 23 or minute > 59:
        return None
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=PACIFIC)


def _parse_stamp(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            parsed = datetime.strptime(text, "%Y-%m-%d %H:%M")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PACIFIC)
    return parsed


def rest_bounds(record):
    """Start and end of one saved rest. End is the next day when it was stored that way."""
    start = _parse_stamp((record or {}).get("Start"))
    end = _parse_stamp((record or {}).get("End"))
    if start is None or end is None or end <= start:
        return None
    return start, end


def build_rest_record(employee, entry_date, start, end, note="", when=None):
    """One rest row. An end clock at or before the start clock finishes the next day."""
    employee = " ".join(str(employee or "").split())
    if isinstance(entry_date, datetime):
        entry_date = entry_date.date()
    elif not isinstance(entry_date, date):
        entry_date = _parse_date(entry_date)
    if not employee:
        raise ValueError("Employee is missing.")
    if entry_date is None:
        raise ValueError("Rest date is missing.")
    start_dt = _combine(entry_date, start)
    end_dt = _combine(entry_date, end)
    if start_dt is None or end_dt is None:
        raise ValueError("Enter a start and an end time.")
    if end_dt <= start_dt:
        end_dt += timedelta(days=1)
    when = when or datetime.now(PACIFIC)
    return {
        "Entry ID": "RST-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": entry_date.isoformat(),
        "Employee": employee,
        "Start": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "End": end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "Note": " ".join(str(note or "").split()),
        "Corrects": "",
        "Record Kind": "Original",
    }


def current_rests(records):
    """Latest row in each chain. A removal drops that rest. Older rows stay on the sheet."""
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
        latest = group[-1]
        if str(latest.get("Record Kind") or "").strip() == "Removed":
            continue
        chosen.append(latest)
    return chosen


def intervals_for(records, employee=""):
    """Rest intervals for one person. Blank employee means every saved rest."""
    wanted = " ".join(str(employee or "").split())
    intervals = []
    for record in current_rests(records):
        name = " ".join(str(record.get("Employee") or "").split())
        if wanted and name != wanted:
            continue
        bounds = rest_bounds(record)
        if bounds is None:
            continue
        intervals.append(bounds)
    intervals.sort(key=lambda item: item[0])
    return intervals


def rests_touching_day(records, employee, day):
    """Saved rests that cover any part of this calendar day."""
    if isinstance(day, datetime):
        day = day.date()
    start = datetime(day.year, day.month, day.day, tzinfo=PACIFIC)
    end = start + timedelta(days=1)
    found = []
    wanted = " ".join(str(employee or "").split())
    for record in current_rests(records):
        if " ".join(str(record.get("Employee") or "").split()) != wanted:
            continue
        bounds = rest_bounds(record)
        if bounds is None:
            continue
        if bounds[1] > start and bounds[0] < end:
            found.append(record)
    return found


def rest_edit_if_changed(original, start, end, note, when=None):
    """A correction row when the times or the note differ. None when unchanged."""
    try:
        updated = build_rest_record(
            original.get("Employee"), original.get("Date"), start, end, note, when=when,
        )
    except ValueError:
        raise
    same_times = updated["Start"] == str(original.get("Start") or "") and updated["End"] == str(original.get("End") or "")
    same_note = updated["Note"] == " ".join(str(original.get("Note") or "").split())
    if same_times and same_note:
        return None
    updated["Corrects"] = str(original.get("Entry ID") or "")
    updated["Record Kind"] = "Edit"
    return updated


def rest_removal(original, when=None):
    """A row that drops this rest. The earlier row stays on the sheet."""
    when = when or datetime.now(PACIFIC)
    return {
        "Entry ID": "RST-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": str(original.get("Date") or ""),
        "Employee": str(original.get("Employee") or ""),
        "Start": str(original.get("Start") or ""),
        "End": str(original.get("End") or ""),
        "Note": str(original.get("Note") or ""),
        "Corrects": str(original.get("Entry ID") or ""),
        "Record Kind": "Removed",
    }


def rest_draft_key(employee):
    return "rest_drafts_" + " ".join(str(employee or "").split())


def new_rest_draft():
    return {"local_id": uuid.uuid4().hex[:8], "start": "", "end": "", "note": ""}


def rest_drafts(store, employee, day):
    bucket = store.setdefault(rest_draft_key(employee), {})
    if isinstance(day, datetime):
        day = day.date()
    iso = day.isoformat() if hasattr(day, "isoformat") else str(day or "")[:10]
    return bucket.setdefault(iso, [])


def remember_rest_draft(draft, start, end, note, widgets_present):
    if not widgets_present:
        return draft
    draft["start"] = "" if start is None else str(start)
    draft["end"] = "" if end is None else str(end)
    draft["note"] = "" if note is None else str(note)
    return draft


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


def ensure_rest_worksheet(spreadsheet):
    ws = _worksheet(spreadsheet, REST_SHEET)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=REST_SHEET, rows=500, cols=max(len(REST_COLUMNS), 8))
        ws.append_row(list(REST_COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        ws.append_row(list(REST_COLUMNS), value_input_option="RAW")
        return ws
    missing = [name for name in REST_COLUMNS if name not in header]
    if missing:
        updated = list(header) + missing
        rows = getattr(ws, "rows", None)
        if isinstance(rows, list) and not hasattr(ws, "update"):
            rows[0] = updated
        elif hasattr(ws, "update"):
            ws.update("A1", [updated], value_input_option="RAW")
    return ws


def save_rest_rows(records, spreadsheet):
    if not records:
        return []
    ws = ensure_rest_worksheet(spreadsheet)
    header = _header_cells(ws) or list(REST_COLUMNS)
    _append_rows(ws, [[record.get(column, "") for column in header] for record in records])
    return list(records)


def load_rest_records(spreadsheet):
    """Read the Rest tab. Does not create it."""
    if spreadsheet is None:
        return []
    ws = _worksheet(spreadsheet, REST_SHEET)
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
        record = {column: "" for column in REST_COLUMNS}
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return records


def _face(stamp):
    parsed = _parse_stamp(stamp)
    if parsed is None:
        return ""
    return parsed.strftime("%H:%M")


def render_day_rests(employee, day, records, drafts, key_prefix):
    """Rest fields for this day. Returns add, save, edit, remove, or None."""
    import streamlit as st

    st.markdown("**Rest**")
    st.caption("Rest is time off, not duty. An end time at or before the start finishes the next day.")
    day_start = datetime(day.year, day.month, day.day, tzinfo=PACIFIC)
    for record in rests_touching_day(records or [], employee, day):
        bounds = rest_bounds(record)
        if bounds is None:
            continue
        start_dt, end_dt = bounds
        if start_dt.date() != day:
            st.caption(
                "Rest until " + end_dt.strftime("%H:%M")
                + " continued from " + start_dt.strftime("%Y-%m-%d") + "."
            )
            continue
        entry_id = str(record.get("Entry ID") or "")
        st.caption("Rest " + entry_id)
        start_key = key_prefix + "rst_" + entry_id + "_start"
        end_key = key_prefix + "rst_" + entry_id + "_end"
        note_key = key_prefix + "rst_" + entry_id + "_note"
        if start_key not in st.session_state:
            st.session_state[start_key] = start_dt.time().replace(second=0, microsecond=0)
        if end_key not in st.session_state:
            st.session_state[end_key] = end_dt.time().replace(second=0, microsecond=0)
        if note_key not in st.session_state:
            st.session_state[note_key] = record.get("Note") or ""
        st.time_input("Rest start", key=start_key, step=timedelta(minutes=1))
        st.time_input("Rest end", key=end_key, step=timedelta(minutes=1))
        st.text_input("Rest note (optional)", key=note_key)
        save_col, remove_col = st.columns(2)
        with save_col:
            if st.button("Save rest", key=key_prefix + "rst_" + entry_id + "_save", use_container_width=True):
                try:
                    changed = rest_edit_if_changed(
                        record,
                        st.session_state.get(start_key),
                        st.session_state.get(end_key),
                        st.session_state.get(note_key),
                    )
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    if changed is None:
                        st.caption("No change to save.")
                    else:
                        return ("edit", changed, None)
        with remove_col:
            if st.button("Remove rest", key=key_prefix + "rst_" + entry_id + "_remove", use_container_width=True):
                return ("remove", rest_removal(record), None)
    for draft in drafts or []:
        local_id = str(draft.get("local_id") or "")
        start_key = key_prefix + "newrst_" + local_id + "_start"
        end_key = key_prefix + "newrst_" + local_id + "_end"
        note_key = key_prefix + "newrst_" + local_id + "_note"
        if start_key not in st.session_state and draft.get("start"):
            st.session_state[start_key] = _clock_parts_to_time(draft.get("start"))
        if end_key not in st.session_state and draft.get("end"):
            st.session_state[end_key] = _clock_parts_to_time(draft.get("end"))
        if note_key not in st.session_state:
            st.session_state[note_key] = draft.get("note") or ""
        st.markdown("**New rest**")
        start = st.time_input("Rest start", key=start_key, step=timedelta(minutes=1))
        end = st.time_input("Rest end", key=end_key, step=timedelta(minutes=1))
        note = st.text_input("Rest note (optional)", key=note_key)
        remember_rest_draft(draft, _face_time(start), _face_time(end), note, True)
        if st.button("Save rest", key=key_prefix + "newrst_" + local_id + "_save", use_container_width=True):
            try:
                record = build_rest_record(employee, day, start, end, note)
            except ValueError as exc:
                st.error(str(exc))
            else:
                return ("save", record, draft)
    if st.button("Add rest", key=key_prefix + "add_rest", use_container_width=True):
        return ("add", None, None)
    return None


def _face_time(value):
    parts = _clock_parts(value)
    if parts is None:
        return ""
    return "%02d:%02d" % parts


def _clock_parts_to_time(value):
    parts = _clock_parts(value)
    if parts is None:
        return None
    return time(parts[0], parts[1])
