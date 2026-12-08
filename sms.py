"""Safety Management System: incident reporting and hazard events.

Hazard events are a new tab on the same spreadsheet the app already opens
for FRAT. Existing tabs are not changed.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

SMS_SHEET = "SMS Hazard Events"
SMS_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Date",
    "Category",
    "Employee",
    "Description of Event",
    "Damage",
    "Cost to Repair",
    "Root Cause",
    "Mitigation",
)
AIR = "Air"
NON_AIR = "Non-Air"
NON_AIR_LABEL = "Non - Air"
CATEGORIES = (AIR, NON_AIR)


def reporting_employee(pin_employee="", selected_employee="", signed_in_name=""):
    """The name already known to the app. Blank when nobody is signed in."""
    for value in (pin_employee, selected_employee, signed_in_name):
        text = " ".join(str(value or "").split())
        if text:
            return text
    return ""


def format_timestamp(when=None):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def format_cost(value):
    """Dollars and cents. Blank stays blank."""
    if value in (None, ""):
        return ""
    number = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"${number:,.2f}"


def build_hazard_record(category, description, damage="", cost="", root_cause="", mitigation="", employee="", when=None):
    """One hazard event. Category is Air or Non-Air. Timestamp is Pacific."""
    if category not in CATEGORIES:
        raise ValueError("Category must be Air or Non-Air.")
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return {
        "Entry ID": "HAZ-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": when.date().isoformat(),
        "Category": category,
        "Employee": " ".join(str(employee or "").split()),
        "Description of Event": " ".join(str(description or "").split()),
        "Damage": str(damage or "").strip(),
        "Cost to Repair": format_cost(cost),
        "Root Cause": str(root_cause or "").strip(),
        "Mitigation": str(mitigation or "").strip(),
    }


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


def _write_header(ws, header):
    """Replace the header row in one write. Existing names stay in place."""
    if isinstance(getattr(ws, "rows", None), list) and not hasattr(ws, "update"):
        rows = ws.rows
        if not rows:
            rows.append(list(header))
        else:
            rows[0] = list(header)
        return
    if hasattr(ws, "update"):
        ws.update("A1", [list(header)], value_input_option="RAW")
        return
    if hasattr(ws, "batch_update"):
        end = chr(ord("A") + len(header) - 1) if len(header) <= 26 else "Z"
        ws.batch_update([{"range": "A1:" + end + "1", "values": [list(header)]}], raw=True)
        return
    ws.append_row(list(header), value_input_option="RAW")


def ensure_hazard_worksheet(spreadsheet):
    """Create SMS Hazard Events the first time. Do not touch other tabs."""
    ws = _worksheet(spreadsheet, SMS_SHEET)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=SMS_SHEET, rows=500, cols=max(len(SMS_COLUMNS), 8))
        ws.append_row(list(SMS_COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        ws.append_row(list(SMS_COLUMNS), value_input_option="RAW")
        return ws
    missing = [name for name in SMS_COLUMNS if name not in header]
    if missing:
        _write_header(ws, header + missing)
    return ws


def save_hazard_event(record, spreadsheet):
    """Append one hazard event. One data write after the tab exists."""
    ws = ensure_hazard_worksheet(spreadsheet)
    header = _header_cells(ws) or list(SMS_COLUMNS)
    ws.append_row([record.get(column, "") for column in header], value_input_option="RAW")
    return record


def _claim(state, token):
    token = str(token or "").strip()
    if not token:
        return False
    written = list(state.get("sms_hazard_written") or [])
    if token in written or state.get("sms_hazard_claim") == token:
        return False
    state["sms_hazard_claim"] = token
    return True


def _finish(state, token):
    written = list(state.get("sms_hazard_written") or [])
    if token and token not in written:
        written.append(token)
    state["sms_hazard_written"] = written[-30:]
    state["sms_hazard_claim"] = token


def _release(state, token):
    if state.get("sms_hazard_claim") == token and token not in list(state.get("sms_hazard_written") or []):
        state["sms_hazard_claim"] = ""


def render_sms(spreadsheet_fn, employee_name=""):
    """SMS, then Incident Reporting, then Air or Non - Air. Each level has Back."""
    import streamlit as st

    employee = reporting_employee(employee_name)
    if st.session_state.pop("sms_clear_form", False):
        for key in ("sms_desc", "sms_damage", "sms_root", "sms_mitigation"):
            st.session_state.pop(key, None)
        st.session_state["sms_cost"] = 0.0
    if st.session_state.pop("sms_rotate_token", False):
        st.session_state["sms_submit_token"] = uuid.uuid4().hex
        st.session_state["sms_hazard_claim"] = ""
    if not st.session_state.get("sms_submit_token"):
        st.session_state["sms_submit_token"] = uuid.uuid4().hex

    screen = st.session_state.get("sms_screen") or "menu"
    if st.session_state.get("sms_saved"):
        message = st.session_state.pop("sms_saved")
        st.success(message)
        st.toast(message)

    if screen == "menu":
        if st.button("Back to Home", key="sms_back_home", use_container_width=True):
            st.session_state.current_mode = "Pilot"
            st.session_state.selected_heli = None
            st.rerun()
        st.subheader("SMS")
        st.caption("Safety Management System.")
        if st.button("Incident Reporting", key="sms_incident", use_container_width=True):
            st.session_state.sms_screen = "incident"
            st.rerun()
        return

    if screen == "incident":
        if st.button("Back", key="sms_back_menu", use_container_width=True):
            st.session_state.sms_screen = "menu"
            st.session_state.sms_hazard_open = ""
            st.rerun()
        st.subheader("Incident Reporting")
        if st.button("Air", key="sms_air", use_container_width=True):
            st.session_state.sms_screen = "air"
            st.session_state.sms_hazard_open = ""
            st.rerun()
        if st.button(NON_AIR_LABEL, key="sms_non_air", use_container_width=True):
            st.session_state.sms_screen = "nonair"
            st.session_state.sms_hazard_open = ""
            st.rerun()
        return

    if screen not in ("air", "nonair"):
        st.session_state.sms_screen = "menu"
        st.rerun()
        return
    category = AIR if screen == "air" else NON_AIR
    title = AIR if screen == "air" else NON_AIR_LABEL
    if st.button("Back", key="sms_back_incident", use_container_width=True):
        st.session_state.sms_screen = "incident"
        st.session_state.sms_hazard_open = ""
        st.rerun()
    st.subheader(title)
    st.caption("Other incident report forms are coming. Hazard Event is ready to file.")
    if employee:
        st.caption("Employee: " + employee)
    else:
        st.caption("No employee is signed in on this phone. The report can still be saved.")
    if st.button("Hazard Event", key="sms_hazard_open_btn", use_container_width=True):
        st.session_state.sms_hazard_open = category
        st.rerun()
    if st.session_state.get("sms_hazard_open") != category:
        return
    with st.expander("Hazard Event", expanded=True):
        description = st.text_area("Description of Event", key="sms_desc")
        damage = st.text_area("Damage", key="sms_damage")
        cost = st.number_input("Cost to Repair", min_value=0.0, step=0.01, key="sms_cost")
        root_cause = st.text_area("Root Cause", key="sms_root")
        mitigation = st.text_area("Mitigation", key="sms_mitigation")
        if st.button("Submit", key="sms_hazard_submit", type="primary", use_container_width=True):
            _submit_hazard(category, description, damage, cost, root_cause, mitigation, employee, spreadsheet_fn)


def _submit_hazard(category, description, damage, cost, root_cause, mitigation, employee, spreadsheet_fn):
    import streamlit as st

    if not " ".join(str(description or "").split()):
        st.error("Enter a description of the event.")
        return
    token = str(st.session_state.get("sms_submit_token") or "")
    if not _claim(st.session_state, token):
        st.session_state["sms_saved"] = "Hazard event saved."
        st.session_state["sms_rotate_token"] = True
        st.rerun()
        return
    try:
        spreadsheet = spreadsheet_fn()
    except Exception as exc:
        _release(st.session_state, token)
        st.error(_sheet_message(exc))
        return
    if spreadsheet is None:
        _release(st.session_state, token)
        st.error(_sheet_message(None))
        return
    record = build_hazard_record(
        category, description, damage, cost, root_cause, mitigation, employee=employee,
    )
    try:
        save_hazard_event(record, spreadsheet)
    except Exception as exc:
        _release(st.session_state, token)
        st.error(_sheet_message(exc))
        return
    _finish(st.session_state, token)
    st.session_state["sms_saved"] = "Hazard event saved."
    st.session_state["sms_clear_form"] = True
    st.session_state["sms_rotate_token"] = True
    st.session_state["sms_hazard_open"] = category
    st.rerun()


def _sheet_message(exc):
    if exc is None:
        return "Could not open the spreadsheet. The hazard event was not saved."
    text = str(exc).strip()
    if "private_key" in text or "token" in text.casefold():
        text = ""
    if text:
        return "Could not save the hazard event. " + text[:200]
    return "Could not save the hazard event."
