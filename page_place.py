"""Remember the open page in the address so a new phone session can come back.

iOS Safari can discard the page while someone is typing or using the camera.
The Streamlit websocket then reconnects as a new session. A new session has no
current_mode, and the app would otherwise open the Pilot calculator. The
address bar survives that reload, so the page, the employee, and the typed
receipt fields are stored there.

A visit with no page in the address still opens the calculator. Pilots use
that screen for weight and balance.
"""
from datetime import date, datetime

# Slug in ?page=  ->  current_mode
PAGES = {
    "pilot": "Pilot",
    "driver": "Driver",
    "emergency": "Emergency",
    "monthly-safety": "Monthly Safety Meeting",
    "yearly": "Yearly Items",
    "equipment": "Equipment",
    "aircraft": "DOM",
    "employees": "EMPLOYEES",
    "inventory": "Inventory",
    "sms": "SMS",
    "saved-batch-sheets": "Saved Batch Sheets",
    "checklists": "Checklists",
}
MODE_TO_PAGE = {mode: slug for slug, mode in PAGES.items()}

# Query keys this module owns. Other parameters (mail tickets, clock-out
# links) are left alone.
PLACE_KEYS = (
    "page", "who", "section", "rc", "rid",
    "da", "dc", "dd", "dn", "dv", "dvo", "dp", "dg", "dm", "dr", "ds",
    "doc", "dfuel", "djob", "dbuild", "dbo", "deqp", "difta", "dgal", "deq",
)

# Draft widget suffix -> query key. Date, credit, and equipment shares are
# handled beside this map.
DRAFT_FIELDS = (
    ("amount", "da", 24),
    ("number", "dn", 40),
    ("vendor_choice", "dv", 80),
    ("vendor_other", "dvo", 80),
    ("purpose", "dp", 160),
    ("category", "dg", 40),
    ("memo", "dm", 240),
    ("no_copy_reason", "dr", 240),
    ("source", "ds", 40),
    ("other_comment", "doc", 240),
    ("fuel_type", "dfuel", 40),
    ("job_sub", "djob", 40),
    ("building", "dbuild", 40),
    ("building_other", "dbo", 80),
    ("eq_purpose", "deqp", 40),
    ("ifta_state", "difta", 80),
    ("ifta_gallons", "dgal", 24),
)
QUERY_TO_FIELD = {query: (field, limit) for field, query, limit in DRAFT_FIELDS}
PHOTO_SOURCES = ("Take a photo", "Upload a photo or PDF", "No receipt copy")
URL_BUDGET = 1500
_DROP_IF_LONG = ("dm", "dr", "dp", "dvo", "deq", "doc")


def employee_button_key(name):
    """Same key app.employee_button_key builds for an Employees button."""
    parts = []
    text = "" if name is None else str(name).strip()
    for ch in text:
        if ch.isalnum():
            parts.append(ch)
        elif not parts or parts[-1] != "_":
            parts.append("_")
    return "employee_btn_" + "".join(parts).strip("_")


def receipt_prefix(employee):
    return "rc_" + employee_button_key(employee) + "_"


def _one(params, key):
    if params is None:
        return ""
    try:
        present = key in params
    except Exception:
        return ""
    if not present:
        return ""
    try:
        value = params.get(key) if hasattr(params, "get") else params[key]
    except Exception:
        return ""
    if isinstance(value, (list, tuple)):
        value = value[-1] if value else ""
    if value is None:
        return ""
    return str(value)


def _clean(value, limit):
    if value is None:
        return ""
    text = str(value).replace("\x00", " ")
    text = "".join(ch if ch in "\n\t" or ord(ch) >= 32 else " " for ch in text)
    text = " ".join(text.split())
    return text[:limit]


def _date_text(value):
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    text = _clean(value, 10)
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        return text
    return ""


def _parse_date(text):
    text = _date_text(text)
    if not text:
        return None
    try:
        year, month, day = (int(part) for part in text.split("-"))
        return date(year, month, day)
    except ValueError:
        return None


def mode_from_params(params):
    """current_mode for ?page=, or None when the address has no known page."""
    return PAGES.get(_one(params, "page").strip().lower())


def _put_new(state, key, value):
    """Keep a value the live form already has. A reload has an empty session."""
    if value in ("", None, False):
        return
    if key not in state or state.get(key) in ("", None):
        state[key] = value


def _parse_shares(text):
    out = []
    for chunk in _clean(text, 400).split(";"):
        if "=" not in chunk:
            continue
        name, amount = chunk.split("=", 1)
        name = _clean(name, 40)
        amount = _clean(amount, 24)
        if name and amount:
            out.append((name, amount))
        if len(out) >= 8:
            break
    return out


def _widget_prefix(state, employee):
    prefix = receipt_prefix(employee)
    try:
        gen = int(state.get(prefix + "gen") or 0)
    except (TypeError, ValueError):
        gen = 0
    return prefix, prefix + str(gen) + "_"


def receipt_draft_started(state, widget_prefix):
    """True when the form already has something the employee typed."""
    if state.get(widget_prefix + "credit"):
        return True
    for name in ("amount", "purpose", "number", "vendor_choice", "vendor_other", "memo", "category"):
        if _clean(state.get(widget_prefix + name), 8):
            return True
    return False


def form_needs_photo_first(has_photo, editing, no_copy, draft_started):
    """Hide the fields only for a brand-new receipt that has no photo yet.

    After a reload the photo widget is empty, but typed fields should stay
    on screen so the employee can pick the photo again and finish.
    """
    return not has_photo and not editing and not no_copy and not draft_started


def apply_employee_place(state, params, employees):
    """Open the employee page, section, and receipt draft stored in the address."""
    allowed = set(employees or [])
    who = _clean(_one(params, "who"), 80)
    if who not in allowed:
        who = ""
    section = _one(params, "section").strip().lower()
    state["employees_show_calendar"] = False
    state["employees_show_receipts_summary"] = False
    state["employees_show_flight_time"] = False
    state["employees_show_duty"] = False
    if section == "calendar":
        state["employees_selected"] = None
        state["employees_show_calendar"] = True
        return
    if section == "summary":
        state["employees_selected"] = None
        state["employees_show_receipts_summary"] = True
        return
    if section == "flight":
        state["employees_selected"] = None
        state["employees_show_flight_time"] = True
        return
    if not who:
        return
    state["employees_selected"] = who
    state["employees_section"] = "Receipts" if section == "receipts" else "Time Sheet"
    if section != "receipts":
        return
    prefix, widget = _widget_prefix(state, who)
    kind = _one(params, "rc").strip().lower()
    if kind == "saved":
        state[prefix + "saved_list"] = True
        return
    if kind == "edit":
        entry_id = _clean(_one(params, "rid"), 80)
        if entry_id:
            state[prefix + "edit_id"] = entry_id
        return
    if kind != "entry":
        return
    state[prefix + "step"] = state.get(prefix + "step") or "photo"
    for field, query, limit in DRAFT_FIELDS:
        text = _clean(_one(params, query), limit)
        if field == "source" and text not in PHOTO_SOURCES:
            continue
        _put_new(state, widget + field, text)
    if _one(params, "dc").strip().lower() in {"1", "true", "yes"}:
        _put_new(state, widget + "credit", True)
    drafted = _parse_date(_one(params, "dd"))
    if drafted is not None:
        _put_new(state, widget + "date", drafted)
    for name, amount in _parse_shares(_one(params, "deq")):
        _put_new(state, widget + "eq_" + name, True)
        _put_new(state, widget + "eqshare_" + name, amount)


def _share_param(state, widget):
    shares = []
    prefix = widget + "eq_"
    skip = widget + "eqshare_"
    purpose = widget + "eq_purpose"
    for key in list(state.keys()) if hasattr(state, "keys") else []:
        if not isinstance(key, str) or not key.startswith(prefix):
            continue
        if key.startswith(skip) or key == purpose:
            continue
        if not state.get(key):
            continue
        name = key[len(prefix):]
        amount = _clean(state.get(widget + "eqshare_" + name), 24)
        if name and amount:
            shares.append((name, amount))
    shares.sort()
    return "; ".join(name + "=" + amount for name, amount in shares[:8])


def params_for_state(state, employees):
    """Address parameters for the page that is open now."""
    mode = state.get("current_mode") or "Pilot"
    out = {"page": MODE_TO_PAGE.get(mode, "pilot")}
    if mode != "EMPLOYEES":
        return out
    if state.get("employees_show_calendar"):
        out["section"] = "calendar"
        return out
    if state.get("employees_show_receipts_summary"):
        out["section"] = "summary"
        return out
    if state.get("employees_show_flight_time"):
        out["section"] = "flight"
        return out
    allowed = set(employees or [])
    who = _clean(state.get("employees_selected"), 80)
    if who not in allowed:
        return out
    out["who"] = who
    section = state.get("employees_section") or "Time Sheet"
    out["section"] = "receipts" if section == "Receipts" else "timesheet"
    if out["section"] != "receipts":
        return out
    prefix, widget = _widget_prefix(state, who)
    edit_id = _clean(state.get(prefix + "edit_id"), 80)
    if edit_id:
        out["rc"] = "edit"
        out["rid"] = edit_id
        return out
    if state.get(prefix + "saved_list"):
        out["rc"] = "saved"
        return out
    if not state.get(prefix + "step"):
        return out
    out["rc"] = "entry"
    for field, query, limit in DRAFT_FIELDS:
        text = _clean(state.get(widget + field), limit)
        if field == "source" and text not in PHOTO_SOURCES:
            text = ""
        if text:
            out[query] = text
    if state.get(widget + "credit"):
        out["dc"] = "1"
    drafted = _date_text(state.get(widget + "date"))
    if drafted:
        out["dd"] = drafted
    shares = _share_param(state, widget)
    if shares:
        out["deq"] = shares
    blob = "&".join(key + "=" + out[key] for key in PLACE_KEYS if key in out)
    for drop in _DROP_IF_LONG:
        if len(blob) <= URL_BUDGET:
            break
        if drop in out:
            out.pop(drop, None)
            blob = "&".join(key + "=" + out[key] for key in PLACE_KEYS if key in out)
    return out


def write_params(params, desired):
    """Update only this module's parameters. Returns True when something changed."""
    wanted = {}
    for key, value in (desired or {}).items():
        if key not in PLACE_KEYS:
            continue
        text = "" if value is None else str(value)
        if text:
            wanted[key] = text
    changed = False
    for key in PLACE_KEYS:
        current = _one(params, key)
        want = wanted.get(key, "")
        if want:
            if current != want:
                params[key] = want
                changed = True
        elif current:
            try:
                del params[key]
            except Exception:
                continue
            changed = True
    return changed
