"""Squawk sheets for the helicopters on the Aircraft page.

Rows are append-only. A later row with the same Squawk ID replaces the
earlier one, so a risk change or a close does not rewrite history.
"""

from __future__ import annotations

import html
import uuid
from datetime import datetime, date
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

# N480MT is not on the Annual/100 Hr list. It still gets a squawk sheet.
AIRCRAFT = ("N480MT", "N480ML", "N893PC")

RISKS = ("Green", "Yellow", "Red")
RISK_RANK = {"Green": 1, "Yellow": 2, "Red": 3}
RISK_COLORS = {
    "Green": "#15803d",
    "Yellow": "#FFC107",
    "Red": "#dc2626",
}
YELLOW_TEXT = "#111111"
LIGHT_TEXT = "#ffffff"

STATUS_OPEN = "Open"
STATUS_RESOLVED = "Resolved"

SHEET_TITLE = "Aircraft Squawks"
COLUMNS = (
    "Squawk ID",
    "Timestamp",
    "Aircraft",
    "Date",
    "Reported By",
    "Description",
    "Risk",
    "Status",
    "Resolved Date",
    "Resolved By",
    "Resolve Note",
    "Action",
)

HOME_BUTTON_KEY = "nav_dom"


def _cell(value):
    return " ".join(str(value or "").split())


def format_timestamp(when=None):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def _as_date(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=PACIFIC)
        else:
            value = value.astimezone(PACIFIC)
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


def _blank_row():
    return {column: "" for column in COLUMNS}


def current_squawks(records):
    """Newest row for each Squawk ID. Sheet order of first appearance is kept."""
    groups = {}
    order = []
    for index, record in enumerate(records or []):
        squawk_id = _cell(record.get("Squawk ID"))
        if not squawk_id:
            continue
        if squawk_id not in groups:
            order.append(squawk_id)
            groups[squawk_id] = []
        groups[squawk_id].append((index, record))
    chosen = []
    for squawk_id in order:
        items = groups[squawk_id]
        items.sort(key=lambda pair: (_cell(pair[1].get("Timestamp")), pair[0]))
        chosen.append(items[-1][1])
    return chosen


def is_open(record):
    status = _cell(record.get("Status")) or STATUS_OPEN
    return status.lower() == STATUS_OPEN.lower()


def open_squawks(records, aircraft=""):
    wanted = _cell(aircraft)
    chosen = []
    for record in current_squawks(records):
        if not is_open(record):
            continue
        if wanted and _cell(record.get("Aircraft")) != wanted:
            continue
        chosen.append(record)
    return chosen


def squawk_level(records, aircraft=""):
    """Highest open risk: Red, else Yellow, else Green. Blank when nothing is open."""
    best = ""
    best_rank = 0
    for record in open_squawks(records, aircraft):
        risk = _cell(record.get("Risk"))
        rank = RISK_RANK.get(risk, 0)
        if rank > best_rank:
            best = risk
            best_rank = rank
    return best


def risk_color(level):
    return RISK_COLORS.get(_cell(level), "")


def risk_text_color(level):
    if _cell(level) == "Yellow":
        return YELLOW_TEXT
    return LIGHT_TEXT


def _require_aircraft(aircraft):
    aircraft = _cell(aircraft)
    if aircraft not in AIRCRAFT:
        raise ValueError("Pick an aircraft.")
    return aircraft


def _require_risk(risk):
    risk = _cell(risk)
    if risk not in RISKS:
        raise ValueError("Pick a risk level: Green, Yellow, or Red.")
    return risk


def _require_person(name, label):
    name = _cell(name)
    if not name:
        raise ValueError(label + " is required.")
    return name


def _require_description(description):
    description = _cell(description)
    if not description:
        raise ValueError("A description is required.")
    return description


def build_squawk(aircraft, reported_by, squawk_date, description, risk, when=None):
    """A new open squawk. Risk is one of Green, Yellow, or Red."""
    aircraft = _require_aircraft(aircraft)
    reported_by = _require_person(reported_by, "Reported by")
    description = _require_description(description)
    risk = _require_risk(risk)
    day = _as_date(squawk_date)
    if day is None:
        raise ValueError("Enter the date.")
    when = when or datetime.now(PACIFIC)
    return {
        "Squawk ID": "ASQ-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Aircraft": aircraft,
        "Date": day.isoformat(),
        "Reported By": reported_by,
        "Description": description,
        "Risk": risk,
        "Status": STATUS_OPEN,
        "Resolved Date": "",
        "Resolved By": "",
        "Resolve Note": "",
        "Action": "Report",
    }


def _copy(current, when, action):
    if not current or not _cell(current.get("Squawk ID")):
        raise ValueError("That squawk could not be found.")
    if not is_open(current):
        raise ValueError("That squawk is already closed.")
    row = _blank_row()
    for column in COLUMNS:
        row[column] = _cell(current.get(column))
    row["Timestamp"] = format_timestamp(when or datetime.now(PACIFIC))
    row["Action"] = action
    row["Status"] = STATUS_OPEN
    row["Resolved Date"] = ""
    row["Resolved By"] = ""
    row["Resolve Note"] = ""
    return row


def build_risk_change(current, risk, when=None):
    """A new row with a different risk. The older row stays on the sheet."""
    row = _copy(current, when, "Risk")
    row["Risk"] = _require_risk(risk)
    return row


def build_resolve(current, resolved_by, resolved_date, note, when=None):
    """A new row that closes the squawk."""
    row = _copy(current, when, "Resolve")
    who = _require_person(resolved_by, "Closed by")
    day = _as_date(resolved_date)
    if day is None:
        raise ValueError("Enter the date closed.")
    row["Status"] = STATUS_RESOLVED
    row["Resolved By"] = who
    row["Resolved Date"] = day.isoformat()
    row["Resolve Note"] = _cell(note)
    return row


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


def _ensure_width(ws, columns_needed):
    """Widen the grid before a write past columnCount. Sheets rejects that with APIError 400."""
    columns_needed = int(columns_needed or 0)
    if columns_needed <= 0 or ws is None:
        return
    current = getattr(ws, "col_count", None)
    if not isinstance(current, int) or current <= 0:
        try:
            current = len(ws.row_values(1) or [])
        except Exception:
            current = 0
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


def ensure_worksheet(spreadsheet):
    """Create the tab with a header when it is missing. Do not rewrite an existing header."""
    ws = _worksheet(spreadsheet, SHEET_TITLE)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=SHEET_TITLE, rows=500, cols=max(len(COLUMNS), 8))
        ws.append_row(list(COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        _ensure_width(ws, len(COLUMNS))
        ws.append_row(list(COLUMNS), value_input_option="RAW")
    return ws


def save_row(record, spreadsheet):
    """Append one row. Older rows for this squawk stay on the sheet."""
    if not record:
        return None
    ws = ensure_worksheet(spreadsheet)
    header = _header_cells(ws) or list(COLUMNS)
    row = [record.get(column, "") for column in header]
    _ensure_width(ws, len(row))
    if hasattr(ws, "append_rows"):
        ws.append_rows([row], value_input_option="RAW")
    else:
        ws.append_row(row, value_input_option="RAW")
    return record


def load_rows(spreadsheet):
    ws = _worksheet(spreadsheet, SHEET_TITLE)
    if ws is None:
        return []
    values = ws.get_all_values() if hasattr(ws, "get_all_values") else []
    if not values:
        return []
    header = [str(cell).strip() for cell in values[0]]
    records = []
    for raw in values[1:]:
        if not any(str(cell).strip() for cell in raw):
            continue
        record = _blank_row()
        for index, name in enumerate(header):
            if name:
                record[name] = str(raw[index]).strip() if index < len(raw) else ""
        records.append(record)
    return records


def _css_class(key):
    sanitized = "".join(ch if (ch.isalnum() or ch in "_-") else "-" for ch in str(key or ""))
    return "st-key-" + sanitized


def button_css(key, background):
    """Color one keyed button. Empty when there is no color to apply."""
    if not background:
        return ""
    text = YELLOW_TEXT if background.lower() == RISK_COLORS["Yellow"].lower() else LIGHT_TEXT
    prefix = "." + _css_class(key) + " button"
    selectors = [
        prefix,
        prefix + "[kind='primary']",
        prefix + "[kind='secondary']",
        prefix + "[data-testid='stBaseButton-primary']",
        prefix + "[data-testid='stBaseButton-secondary']",
        prefix + "[data-baseweb='button']",
    ]
    return (
        "<style>"
        + ",".join(selectors) + "{"
        + "background-color:" + background + " !important;"
        + "color:" + text + " !important;"
        + "border-color:" + background + " !important;}"
        + prefix + " *{color:" + text + " !important;}"
        + "</style>"
    )


def home_button_css(records):
    """CSS for the home Aircraft button. Empty when no squawk is open, so it stays blue."""
    return button_css(HOME_BUTTON_KEY, risk_color(squawk_level(records)))


def ship_badge(aircraft, records):
    """A colored bar naming the ship and its open risk. Empty when nothing is open."""
    level = squawk_level(records, aircraft)
    color = risk_color(level)
    if not color:
        return ""
    text = risk_text_color(level)
    safe = html.escape(_cell(aircraft))
    return (
        "<div style='background:" + color + ";color:" + text + ";font-weight:700;"
        "padding:0.45rem 0.7rem;border-radius:0.5rem;margin:0.15rem 0 0.45rem'>"
        + safe + " · " + html.escape(level) + "</div>"
    )


def _risk_buttons(prefix, selected):
    import streamlit as st

    st.caption("Risk" + (" — " + selected if selected else " — pick Green, Yellow, or Red"))
    css = []
    for risk in RISKS:
        css.append(button_css(prefix + risk, RISK_COLORS[risk]))
    st.markdown("".join(css), unsafe_allow_html=True)
    for risk in RISKS:
        label = ("● " + risk) if selected == risk else risk
        if st.button(label, key=prefix + risk, use_container_width=True):
            st.session_state[prefix + "value"] = risk
            st.rerun()
    return _cell(st.session_state.get(prefix + "value"))


def _person(label, key, reporters):
    import streamlit as st

    options = list(reporters or [])
    if "Other" not in options:
        options = options + ["Other"]
    who = st.selectbox(label, options, index=None, placeholder="Select name", key=key)
    other = st.text_input("Name if Other", key=key + "_other")
    if who == "Other":
        return _cell(other)
    return _cell(who)


def render_ship(aircraft, records, spreadsheet, reporters=None, save=None):
    """Open squawks, a new squawk, and closed ones for one tail. Phone layout."""
    import streamlit as st

    save = save or save_row
    aircraft = _cell(aircraft)
    badge = ship_badge(aircraft, records)
    if badge:
        st.markdown(badge, unsafe_allow_html=True)
    current = [row for row in current_squawks(records) if _cell(row.get("Aircraft")) == aircraft]
    open_items = [row for row in current if is_open(row)]
    closed = [row for row in current if not is_open(row)]
    open_items.sort(key=lambda row: (_cell(row.get("Date")), _cell(row.get("Timestamp"))), reverse=True)

    if not open_items:
        st.caption("No open squawks.")
    for item in open_items:
        squawk_id = _cell(item.get("Squawk ID"))
        title = _cell(item.get("Risk")) + " · " + _cell(item.get("Date")) + " · " + _cell(item.get("Description"))
        with st.expander(title, expanded=False):
            st.markdown("**Reported by:** " + (_cell(item.get("Reported By")) or "—"))
            st.markdown("**Description:** " + (_cell(item.get("Description")) or "—"))
            st.markdown("**Change risk**")
            for risk in RISKS:
                st.markdown(button_css(squawk_id + "_risk_" + risk, RISK_COLORS[risk]), unsafe_allow_html=True)
                if st.button(risk, key=squawk_id + "_risk_" + risk, use_container_width=True):
                    try:
                        saved = build_risk_change(item, risk)
                        save(saved, spreadsheet)
                    except Exception as exc:
                        st.error(str(exc))
                    else:
                        st.session_state["aircraft_squawk_saved"] = "Risk updated for " + aircraft + "."
                        st.rerun()
            st.markdown("**Close squawk**")
            who = _person("Closed by", squawk_id + "_by", reporters)
            close_date = st.date_input("Date closed", key=squawk_id + "_date")
            note = st.text_area("Note", key=squawk_id + "_note")
            if st.button("Close squawk", key=squawk_id + "_close", use_container_width=True):
                try:
                    saved = build_resolve(item, who, close_date, note)
                    save(saved, spreadsheet)
                except Exception as exc:
                    st.error(str(exc))
                else:
                    st.session_state["aircraft_squawk_saved"] = "Closed squawk for " + aircraft + "."
                    st.rerun()

    with st.expander("New squawk", expanded=not open_items):
        prefix = "asq_new_" + aircraft + "_"
        squawk_date = st.date_input("Date", key=prefix + "date")
        who = _person("Who reported it", prefix + "who", reporters)
        description = st.text_area("Description", key=prefix + "desc")
        risk = _risk_buttons(prefix + "risk_", _cell(st.session_state.get(prefix + "risk_value")))
        if st.button("Save squawk", key=prefix + "save", type="primary", use_container_width=True):
            try:
                saved = build_squawk(aircraft, who, squawk_date, description, risk)
                save(saved, spreadsheet)
            except Exception as exc:
                st.error(str(exc))
            else:
                st.session_state.pop(prefix + "risk_value", None)
                st.session_state["aircraft_squawk_saved"] = "Saved squawk for " + aircraft + "."
                st.rerun()

    if closed:
        with st.expander("Closed squawks", expanded=False):
            closed.sort(key=lambda row: _cell(row.get("Resolved Date")), reverse=True)
            for item in closed:
                st.markdown(
                    "**" + (_cell(item.get("Date")) or "—") + "** · "
                    + (_cell(item.get("Risk")) or "—") + " · "
                    + (_cell(item.get("Description")) or "—")
                )
                st.caption(
                    "Closed " + (_cell(item.get("Resolved Date")) or "—")
                    + " by " + (_cell(item.get("Resolved By")) or "—")
                    + ((" · " + _cell(item.get("Resolve Note"))) if _cell(item.get("Resolve Note")) else "")
                )
