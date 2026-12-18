from PIL import Image
import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
import requests
from datetime import datetime, date, time as dt_time, timedelta
import time as time_module
import uuid
import base64
from pathlib import Path
import timesheet_mail
import timesheet_company_mail
import timesheet_pin
import employee_receipts
import page_place
import bnsf_weather
import bnsf_daily_report
import bnsf_notice
import driver_checklists
import fpo_client
import loading_sheet_pdf
import inventory
import batch_sheet
import sms
import aircraft_squawks
import squawk_status
import flight_time
import duty_log
import inspection_reports
import rest_log
import vacation_balance
from zoneinfo import ZoneInfo

# Helper modules Streamlit can keep stale in sys.modules after a git deploy.
# app.py is re-executed; these imports are no-ops if the module is already loaded.
_LOCAL_HELPER_MODULES = (
    "timesheet_mail",
    "timesheet_company_mail",
    "timesheet_pin",
    "employee_receipts",
    "page_place",
    "bnsf_weather",
    "bnsf_daily_report",
    "bnsf_notice",
    "driver_checklists",
    "fpo_client",
    "loading_sheet_pdf",
    "inventory",
    "batch_sheet",
    "photo_count",
    "sms",
    "squawk_status",
    "aircraft_squawks",
    "flight_time",
    "duty_log",
    "inspection_reports",
    "rest_log",
    "vacation_balance",
)
_LOCAL_MODULE_SIGNATURE_CACHE = "_cvhapp_local_module_signatures"


def _local_module_signature_cache():
    """Process-wide file signatures that survive app.py being re-executed."""
    import sys
    import types
    cache = sys.modules.get(_LOCAL_MODULE_SIGNATURE_CACHE)
    if cache is None:
        cache = types.ModuleType(_LOCAL_MODULE_SIGNATURE_CACHE)
        cache.signatures = {}
        sys.modules[_LOCAL_MODULE_SIGNATURE_CACHE] = cache
    signatures = getattr(cache, "signatures", None)
    if not isinstance(signatures, dict):
        cache.signatures = {}
        signatures = cache.signatures
    return signatures


def _local_module_path(module):
    """Source path for a loaded helper, even if __file__ points at a .pyc."""
    from pathlib import Path
    raw = getattr(module, "__file__", None)
    if not raw:
        return None
    path = Path(raw)
    if path.suffix == ".pyc":
        source = path.parent.parent / (path.stem.split(".")[0] + ".py")
        if source.is_file():
            path = source
    return path if path.is_file() else None


def _local_module_mtime_size(path):
    stat = path.stat()
    mtime_ns = getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1_000_000_000))
    return mtime_ns, stat.st_size


def _local_module_hash(path):
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _record_local_module_signature(name, path, signatures=None):
    """Store mtime, size, and content hash for a helper file."""
    mtime_ns, size = _local_module_mtime_size(path)
    signature = (mtime_ns, size, _local_module_hash(path))
    cache = signatures if signatures is not None else _local_module_signature_cache()
    cache[name] = signature
    return signature


def _reload_local_modules_if_changed(module_names=None):
    """Reload repo helper modules when their files changed on disk.

    Streamlit re-runs app.py after a deploy but can keep already-imported
    helper modules in memory. New app.py then calls attributes the old
    helper does not have yet, which crashed Receipts with AttributeError
    on employee_receipts.vendor_choice_from_text. Compare each helper's
    file mtime and size (cheap) and, only when those change, a content
    hash. Reload only when the file contents are actually new. Signatures
    live in sys.modules so they survive app.py being re-executed. A no-op
    when the helpers are already current, and on first sight in a process
    (the import just loaded the file).
    """
    import importlib
    import sys

    names = tuple(module_names) if module_names is not None else _LOCAL_HELPER_MODULES
    signatures = _local_module_signature_cache()
    reloaded = []
    for name in names:
        module = sys.modules.get(name)
        if module is None:
            continue
        path = _local_module_path(module)
        if path is None:
            continue
        try:
            mtime_ns, size = _local_module_mtime_size(path)
        except OSError:
            continue
        previous = signatures.get(name)
        if previous is not None and previous[0] == mtime_ns and previous[1] == size:
            continue
        try:
            content_hash = _local_module_hash(path)
        except OSError:
            continue
        if previous is None or previous[2] == content_hash:
            signatures[name] = (mtime_ns, size, content_hash)
            continue
        module = importlib.reload(module)
        signatures[name] = (mtime_ns, size, content_hash)
        reloaded.append(name)
    return reloaded


def _ensure_current_mail_modules():
    """Reload stale helpers after a deploy, and return the company-mail module.

    File mtime/hash decides whether any local helper, including
    employee_receipts, is reloaded. The earlier timesheet-page attribute
    check remains as a fallback if company-mail attributes are missing
    even though the file looks unchanged.
    """
    import importlib
    import sys
    _reload_local_modules_if_changed()
    company = sys.modules.get("timesheet_company_mail")
    needed = ("sent_count", "resend_too_soon", "RESEND_COOLDOWN_SECONDS", "RESEND_BLOCKED_MESSAGE")
    if company is not None and all(hasattr(company, name) for name in needed):
        return company
    mail = sys.modules.get("timesheet_mail")
    if mail is not None:
        importlib.reload(mail)
        path = _local_module_path(mail)
        if path is not None:
            try:
                _record_local_module_signature("timesheet_mail", path)
            except OSError:
                pass
    if company is not None:
        company = importlib.reload(company)
        path = _local_module_path(company)
        if path is not None:
            try:
                _record_local_module_signature("timesheet_company_mail", path)
            except OSError:
                pass
    return company


_reload_local_modules_if_changed()

# ────────────────────────────────────────────────
# Page Config & CVH Logo
# ────────────────────────────────────────────────
def _bundled_file_path(filename):
    """Locate a file shipped next to app.py, even when tests run from a temp copy."""
    roots = []
    file_global = globals().get("__file__")
    if file_global:
        roots.append(Path(file_global).resolve().parent)
    here = Path.cwd().resolve()
    for _ in range(6):
        roots.append(here)
        if here.parent == here:
            break
        here = here.parent
    seen = set()
    for root in roots:
        try:
            root = root.resolve()
        except OSError:
            continue
        if root in seen:
            continue
        seen.add(root)
        path = root / filename
        if path.is_file():
            return path
    return None


def _init_helicopter_icon():
    path = _bundled_file_path("helicopter.png")
    if path is None:
        return None, None, "🚁"
    try:
        data = path.read_bytes()
        with Image.open(path) as preview:
            preview.load()
    except Exception:
        return None, None, "🚁"
    uri = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
    return path, uri, str(path)


HELICOPTER_ICON_PATH, HELICOPTER_DATA_URI, HELICOPTER_PAGE_ICON = _init_helicopter_icon()


def helicopter_inline_img(height="1.2em"):
    """Inline helicopter image for markdown/HTML; falls back to an emoji."""
    if not HELICOPTER_DATA_URI:
        return "🚁"
    return (
        f'<img src="{HELICOPTER_DATA_URI}" alt="" '
        f'style="height:{height};width:auto;vertical-align:-0.15em;" />'
    )


st.set_page_config(
    page_title="CVH Employee Tool",
    page_icon=HELICOPTER_PAGE_ICON,
    layout="wide",
    initial_sidebar_state="auto"
)
_favicon_href = HELICOPTER_DATA_URI or "https://img.icons8.com/color/48/000000/helicopter.png"
st.markdown(f"""
    <meta name="theme-color" content="#4CAF50">
    <link rel="icon" href="{_favicon_href}" type="image/png">
""", unsafe_allow_html=True)

# CVH Logo and header navigation (logo left, all main buttons right)
LOGO_URL = "flaglogo.png"
HEADER_PAGES = ["Monthly Safety Meeting", "Yearly Items", "Equipment", "Aircraft", "EMPLOYEES"]
BLT_LABEL = "Bulletins Live Two"
BLT_URL = "https://www.epa.gov/endangered-species/bulletins-live-two-view-bulletins"
BLT_HELP = "EPA Bulletins Live! Two – check pesticide use limitations"
# Same documented Maps URL as the employee share button. Opens the Maps app
# on Android and iOS when it is installed. No location is read here.
MAPS_LOCATION_SHARE_URL = "https://www.google.com/maps/@?api=1&map_action=map"
MAPS_CREW_MAP_LABEL = "Crew map"
MAPS_CREW_MAP_CAPTION = (
    "People sharing with the Google account on this phone. "
    "Your own share shows for clineair891@gmail.com, not as a pin on your phone."
)
BLT_COLOR = "#1d4ed8"
BLT_CHECKS_SHEET_TITLE = "BLT Checks"
BLT_CHECKS_COLUMNS = [
    "Timestamp",
    "Pilot/User",
    "Job or Field",
    "County",
    "Chemical/Product",
    "EPA Reg No",
    "Application Month",
    "Result",
    "Notes",
    "Bulletin PDF",
]
BLT_CHECK_RESULTS = ["No PULAs", "PULA limits apply"]
BLT_CHECK_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
BLT_CHECK_PDF_NOTE = (
    "If a bulletin PDF is attached and Apps Script upload is configured, "
    "the file is saved to Drive under clineair891 and the link is stored "
    "in the Bulletin PDF column."
)
BLT_CHECK_PDF_FALLBACK_NOTE = (
    "No Apps Script upload is configured, so only the PDF filename is stored. "
    "Add [blt_checks] apps_script_url and upload_token in Streamlit secrets "
    "to store the file in Drive."
)
BLT_CHECK_PDF_UPLOAD_FAILED_NOTE = (
    "The PDF could not be uploaded to Google Drive, so only the filename was stored."
)
BLT_CHECK_PDF_MAX_BYTES = 15 * 1024 * 1024
BLT_CHECKS_CACHE_TTL_SECONDS = 60
BLT_CHECK_TABLE_COLUMNS = [
    "Date/time",
    "Pilot",
    "Job/field",
    "County",
    "Chemical",
    "EPA Reg No",
    "Month",
    "Result",
    "Notes",
    "Bulletin PDF",
]

# Button Colors and compact wrapping header buttons for phones
st.markdown("""
<style>
    /* Hide Streamlit chrome so the company logo is the first thing at the top left. */
    header[data-testid="stHeader"] {
        display: none !important;
        height: 0 !important;
        min-height: 0 !important;
    }
    div[data-testid="stToolbar"],
    div[data-testid="stDecoration"],
    div[data-testid="stStatusWidget"],
    .stAppDeployButton,
    .stDeployButton {
        display: none !important;
    }
    [data-testid="stMainBlockContainer"],
    .block-container {
        padding-top: 0.45rem !important;
    }
    .stButton button[kind="primary"],
    .stButton button[data-testid="stBaseButton-primary"],
    .stButton button[data-baseweb="button"][kind="primary"] { background-color: #007BFF !important; color: white !important; } /* Blue - Pilot / active header */
    .stButton button[kind="secondary"],
    .stButton button[data-testid="stBaseButton-secondary"],
    .stButton button[data-baseweb="button"][kind="secondary"] { background-color: #FFC107 !important; color: black !important; } /* Yellow - Driver */
    .stButton button[kind="tertiary"],
    .stButton button[data-testid="stBaseButton-tertiary"],
    .stButton button[data-baseweb="button"][kind="tertiary"] { background-color: #DC3545 !important; color: white !important; } /* Red - Emergency */
    .stButton button, .stButton button * { white-space: normal !important; line-height: 1.15; height: auto; min-height: 2.4rem; overflow: visible !important; text-overflow: clip !important; word-break: normal !important; overflow-wrap: normal !important; hyphens: none !important; }
    /* Green fill on the BL2 link only. Do not recolor other buttons or link buttons. */
    .st-key-nav_blt a,
    .st-key-nav_blt button,
    .st-key-nav_blt a[data-baseweb="button"],
    .st-key-nav_blt button[data-baseweb="button"],
    .st-key-nav_blt a[data-testid="stBaseLinkButton-primary"] {
        background-color: #15803d !important;
        color: #ffffff !important;
        border-color: #15803d !important;
        white-space: normal !important;
        line-height: 1.15;
        height: auto;
        min-height: 2.4rem;
        overflow: visible !important;
        text-overflow: clip !important;
        word-break: normal !important;
        overflow-wrap: normal !important;
        hyphens: none !important;
    }
    .st-key-nav_blt a *, .st-key-nav_blt button * {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        word-break: normal !important;
        overflow-wrap: normal !important;
        hyphens: none !important;
    }
    /* Same green and size as the other home buttons. */
    .st-key-nav_crew_map a,
    .st-key-nav_crew_map button,
    .st-key-nav_crew_map a[data-baseweb="button"],
    .st-key-nav_crew_map button[data-baseweb="button"],
    .st-key-nav_crew_map a[data-testid="stBaseLinkButton-primary"] {
        background-color: #15803d !important;
        color: #ffffff !important;
        border-color: #15803d !important;
        white-space: normal !important;
        line-height: 1.15;
        height: auto;
        min-height: 2.4rem;
        overflow: visible !important;
        text-overflow: clip !important;
        word-break: normal !important;
        overflow-wrap: normal !important;
        hyphens: none !important;
    }
    /* Logo top-left, buttons to its right. Do not wrap the logo below the buttons. */
    [data-testid="stVerticalBlock"]:has(#cvh-app-header) > [data-testid="stHorizontalBlock"]:has(img),
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) {
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: flex-start !important;
        gap: 0.35rem !important;
    }
    [data-testid="stVerticalBlock"]:has(#cvh-app-header) > [data-testid="stHorizontalBlock"]:has(img) [data-testid="stHorizontalBlock"],
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) [data-testid="stHorizontalBlock"] {
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: stretch !important;
        gap: 0.3rem !important;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) div {
        min-width: 0 !important;
    }
    [data-testid="stVerticalBlock"]:has(#cvh-app-header) > [data-testid="stHorizontalBlock"]:has(img) > div:first-child {
        flex: 0 0 auto !important;
        max-width: 6.2rem !important;
    }
    [data-testid="stVerticalBlock"]:has(#cvh-app-header) > [data-testid="stHorizontalBlock"]:has(img) > div:last-child {
        flex: 1 1 auto !important;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) [data-testid="stHorizontalBlock"] > div {
        flex: 1 1 0 !important;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) {
        overflow: hidden;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .stButton button,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .stButton button *,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_blt a,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_blt a *,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_blt button,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_crew_map a,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_crew_map a *,
    [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_crew_map button {
        font-size: 0.68rem;
        min-height: 2.15rem;
        padding: 0.2rem 0.16rem;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        word-break: normal !important;
        overflow-wrap: normal !important;
        hyphens: none !important;
    }
    [data-testid="stVerticalBlock"]:has(#cvh-app-header) img {
        max-width: 90px;
        height: auto;
    }
    @media (max-width: 430px) {
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .stButton button,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .stButton button *,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_blt a,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_blt a *,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_blt button,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_crew_map a,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_crew_map a *,
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]:has(img) .st-key-nav_crew_map button {
            font-size: 0.6rem;
            min-height: 2.05rem;
            padding: 0.16rem 0.1rem;
        }
        [data-testid="stVerticalBlock"]:has(#cvh-app-header) img {
            max-width: 72px;
        }
    }
</style>
""", unsafe_allow_html=True)
st.markdown(squawk_status.home_nav_button_css(), unsafe_allow_html=True)

# A new session (phone reload, keyboard, or camera) has no current_mode and
# would open the Pilot calculator. The address still has the page from the
# last run, so come back to that page. A visit with no ?page= stays on the
# calculator, which is the weight-and-balance start screen.
if not st.session_state.get("_cvh_place_restored"):
    st.session_state["_cvh_place_restored"] = True
    try:
        _restored_mode = page_place.mode_from_params(st.query_params)
    except Exception:
        _restored_mode = None
    if _restored_mode:
        st.session_state.current_mode = _restored_mode

if "current_mode" not in st.session_state:
    st.session_state.current_mode = "Pilot"

st.markdown('<div id="cvh-app-header"></div>', unsafe_allow_html=True)
header_left, header_right = st.columns([0.8, 2.4], vertical_alignment="top")
with header_left:
    try:
        st.image(LOGO_URL, width=90)
        st.logo(LOGO_URL, size="medium")
    except Exception:
        st.markdown("### CVH Employee Tool " + helicopter_inline_img(), unsafe_allow_html=True)
with header_right:
    def _header_btn(label, page, key):
        active = st.session_state.current_mode == page
        # type="primary" (blue) for section buttons so inactive ones are not Driver-yellow.
        shown = ("● " + label) if active else label
        if st.button(shown, key=key, use_container_width=True, type="primary"):
            st.session_state.current_mode = page
            if page == "EMPLOYEES":
                st.session_state.employees_selected = None
                st.session_state.employees_show_calendar = False
                st.session_state.employees_show_receipts_summary = False
            st.rerun()
    # Wrapping rows so the header fits a phone-width screen.
    # Order: Pilot, Driver, Emergency, Bulletins Live Two, then the section buttons,
    # with BL2 between Emergency and EMPLOYEES. Crew map is the same size as
    # those buttons. Log a BL2 check sits in the same header, under that grid.
    r1c1, r1c2, r1c3 = st.columns(3)
    with r1c1:
        if st.button("🚁 Pilot", key="nav_pilot", use_container_width=True, type="primary"):
            st.session_state.current_mode = "Pilot"
            st.session_state.selected_heli = None
    with r1c2:
        if st.button("🚚 Driver", key="nav_driver", use_container_width=True, type="secondary"):
            st.session_state.current_mode = "Driver"
    with r1c3:
        if st.button("🚨 Emergency", key="nav_emergency", use_container_width=True, type="tertiary"):
            st.session_state.current_mode = "Emergency"
    r2c1, r2c2, r2c3 = st.columns(3)
    with r2c1:
        st.link_button(
            BLT_LABEL,
            BLT_URL,
            key="nav_blt",
            help=BLT_HELP,
            type="primary",
            width="stretch",
        )
    with r2c2:
        _header_btn("Monthly Safety Meeting", "Monthly Safety Meeting", "nav_monthly_safety")
    with r2c3:
        _header_btn("Yearly Items", "Yearly Items", "nav_yearly_items")
    r3c1, r3c2, r3c3 = st.columns(3)
    with r3c1:
        _header_btn("Equipment", "Equipment", "nav_equipment")
    with r3c2:
        _header_btn("Aircraft", "DOM", "nav_dom")
    with r3c3:
        _header_btn("EMPLOYEES", "EMPLOYEES", "nav_employees")
    r4c1, r4c2, r4c3 = st.columns(3)
    with r4c1:
        st.link_button(
            MAPS_CREW_MAP_LABEL,
            MAPS_LOCATION_SHARE_URL,
            key="nav_crew_map",
            type="primary",
            width="stretch",
        )
        st.caption(MAPS_CREW_MAP_CAPTION)
    with r4c2:
        _header_btn("Inventory", "Inventory", "nav_inventory")
    with r4c3:
        _header_btn("SMS", "SMS", "nav_sms")
    opened_blt_log = bool(st.session_state.get("blt_check_show_form"))
    blt_log_toggle = "Close check log" if opened_blt_log else "Log a BL2 check"
    if st.button(blt_log_toggle, key="blt_check_toggle", use_container_width=True):
        st.session_state.blt_check_show_form = not opened_blt_log
        st.rerun()

# ────────────────────────────────────────────────
# Session State
# ────────────────────────────────────────────────
if 'current_mode' not in st.session_state:
    st.session_state.current_mode = "Pilot"
if 'selected_heli' not in st.session_state:
    st.session_state.selected_heli = None
if 'last_selected' not in st.session_state:
    st.session_state.last_selected = None
if 'last_max_water_gal' not in st.session_state:
    st.session_state.last_max_water_gal = 0
if 'last_current_weight' not in st.session_state:
    st.session_state.last_current_weight = 0
if 'show_risk' not in st.session_state:
    st.session_state.show_risk = False
if 'completed_checklists' not in st.session_state:
    st.session_state.completed_checklists = []

# ────────────────────────────────────────────────
# FRAT Record Storage (Google Sheets via service account; Appendix C paper backup on outage)
# ────────────────────────────────────────────────
import pandas as pd

FRAT_SHEET_NAME = "CVH FRAT Log"

def frat_sheet_url():
    """Public edit link for the live FRAT log (from secrets or default id)."""
    sid = None
    try:
        sid = st.secrets.get("frat_sheet_id")
    except Exception:
        sid = None
    sid = sid or "1lLDnTMbyZ0JPs8m9I41MX6KsTMCZX8Gl7mVGN92M4E4"
    return f"https://docs.google.com/spreadsheets/d/{sid}/edit"

PILOTS = ["Ronald A Cline", "Anthony Root"]
ACCOUNTABLE_EXEC = "Ronald A Cline"
DIRECTOR_MAINTENANCE = "Carl Mulvaney"
APPROVERS = [ACCOUNTABLE_EXEC, DIRECTOR_MAINTENANCE]
PAPER_BACKUP = (
    "Google Sheets save could not be confirmed. Use the Appendix C paper Hazard Log "
    "backup (Manual Sec 3.8): complete the paper assessment, mitigations, pilot sign-off "
    "and any required Medium-risk acceptance BEFORE departure. The Safety Manager "
    "transfers the paper record to Sheets later, checking for duplicates. "
    "No local CSV backup was saved. A NO-GO remains NO-GO."
)
FRAT_AIRCRAFT = ["N893PC – Robinson R44 Raven II (SN 14940)", "N480ML – Enstrom 480 Turbine (SN 5032)"]
PARTS = ["Part 91", "Part 135", "Part 137", "Part 133"]
# Max passengers by aircraft for Part 135 – CONFIRM WITH RON
MAX_PAX = {"Robinson R44 Raven II": 3, "Enstrom 480": 4}

# (key, section, label, default)
CORE_FACTORS = [
    ("pilot_exp", "Daily Pilot Factors", "Recent experience/currency (hours last 30 days – per flight log)", 0),
    ("pilot_fatigue", "Daily Pilot Factors", "Fatigue/sleep last 24 hours", 0),
    ("pilot_health", "Daily Pilot Factors", "Physical/mental health today", 0),
    ("ac_maintenance", "Aircraft Factors", "Maintenance status/known squawks", 0),
    ("ac_fuel", "Aircraft Factors", "Fuel planning/reserves", 0),
    ("ac_weight", "Aircraft Factors", "Weight & balance/CG within limits", 0),
    ("da_performance", "Aircraft Factors", "Density altitude / performance margin (hover OGE/IGE)", 0),
    ("weather_ceiling", "Environment / Weather", "Ceiling/visibility (VFR/IFR conditions)", 0),
    ("weather_turb", "Environment / Weather", "Turbulence/icing/wind forecast", 0),
    ("weather_notams", "Environment / Weather", "NOTAMs/TFRs/airspace restrictions", 0),
    ("terrain", "Environment / Weather", "Terrain / unfamiliar area", 0),
    ("flight_complexity", "Operations / Flight Plan", "Flight complexity (obstructions/towers/wires/slacklines/birds)", 0),
    ("alternate_plan", "Operations / Flight Plan", "Alternate/emergency options planned", 0),
    ("night_ops", "Operations / Flight Plan", "Night or low-light operations", 0),
    ("get_there_itis", "External Pressures", "Get-there-itis/schedule pressure", 0),
    ("customer_pressure", "External Pressures", "Customer/family/operational pressure", 0),
]
PART_FACTORS = {
    "Part 91": [],
    "Part 135": [
        ("landing_zone", "Part 135 Factors", "Landing zone (unimproved / unfamiliar / confined)", 0),
        ("passengers", "Part 135 Factors", "Passengers (number, weights, special needs)", 0),
    ],
    "Part 137": [
        ("ag_wires_field", "Part 137 Factors", "Wires/slacklines/towers in and around the field", 0),
        ("ag_drift_wind", "Part 137 Factors", "Drift / wind / temperature inversion", 0),
        ("ag_chemical", "Part 137 Factors", "Chemical hazard / label restrictions", 0),
        ("ag_sensitive", "Part 137 Factors", "Sensitive areas / buffers (homes, schools, water, organic crops, bees)", 0),
        ("ag_ferry", "Part 137 Factors", "Ferry distance to field", 0),
    ],
    "Part 133": [
        ("ext_load_char", "Part 133 Factors", "Load characteristics (shape / oscillation risk)", 0),
        ("ext_site", "Part 133 Factors", "Pickup/setdown site (confined, rotor-wash debris)", 0),
        ("ext_ground_crew", "Part 133 Factors", "Ground crew experience and communications", 0),
        ("ext_wires_path", "Part 133 Factors", "Wires along load path", 0),
        ("ext_populated", "Part 133 Factors", "Populated area along route", 0),
    ],
}
PART_STOPS = {
    "Part 91": [
        ("stop_airworthy", "Aircraft airworthy with no open grounding squawks"),
        ("stop_vfr_wx", "Weather within VFR minimums (§91.155) for the route"),
        ("stop_wb", "Weight & balance within limits"),
        ("stop_pilot_fit", "Pilot fit to fly (IMSAFE)"),
    ],
    "Part 135": [
        ("stop_duty", "Within duty and rest limits from today's clock times (§135.267)"),
        ("stop_wx", "Weather at or above company minimums for the route (§135.203/§135.205)"),
        ("stop_airworthy", "Aircraft airworthy with no open grounding squawks"),
        ("stop_wb_perf", "Weight & balance and performance within limits for the landing zones"),
        ("stop_pax_brief", "Passengers will receive the required briefing (§135.117)"),
    ],
    "Part 137": [
        ("stop_label", "Product label and application rates verified"),
        ("stop_mix_ppe", "Mixing/loading procedures and PPE in place"),
        ("stop_area_clear", "No unauthorized persons in treatment area; required notifications done"),
        ("stop_ag_wx", "Weather/wind within label and company limits"),
        ("stop_airworthy", "Aircraft airworthy with no open grounding squawks"),
    ],
    "Part 133": [
        ("stop_hook_limit", "Load within hook / RFM limits"),
        ("stop_hook_test", "Cargo hook and release (electrical and manual) tested"),
        ("stop_crew_brief", "Ground crew briefed – hand signals / radio"),
        ("stop_route", "Route avoids congested areas or is approved"),
        ("stop_airworthy", "Aircraft airworthy with no open grounding squawks"),
    ],
}
# Raw-total cutoffs per part: Low <= low_max, Medium <= med_max, else High
# Nov 23, 2026: Low 0–44, Medium 45–60, High 61+ (was Low 0–30, Medium 31–60)
RISK_CUTOFFS = {p: {"low_max": 44, "med_max": 60} for p in PARTS}

CONFIG_FIELDS = ["pilot_weight", "fuel_gal", "pax_count", "pax_weight", "baggage_weight",
                 "hopper_gal", "product_density", "ext_load_weight", "longline_ft", "hook_equip_weight",
                 "hook_limit", "density_altitude", "internal_weight", "max_gross"]

def _unique(seq):
    out = []
    for s in seq:
        if s not in out:
            out.append(s)
    return out

ALL_FACTOR_KEYS = _unique([f[0] for f in CORE_FACTORS] + [f[0] for p in PARTS for f in PART_FACTORS[p]])
ALL_STOP_KEYS = _unique([s[0] for p in PARTS for s in PART_STOPS[p]])
FRAT_COLUMNS = (["timestamp", "date", "part", "pilot", "aircraft", "route_job"] + CONFIG_FIELDS
                + ALL_FACTOR_KEYS + ALL_STOP_KEYS
                + ["total", "max_total", "percent", "risk_level", "mitigations", "approver",
                   "approved", "pilot_signature", "decision", "ron_unreachable", "pilot_attests"])


SHEETS_DATA_TTL_SECONDS = 60
SHEETS_RETRY_ATTEMPTS = 4
SHEETS_RETRY_DELAYS = (2, 4, 8)
SHEETS_BUSY_MESSAGE = "Google Sheets is busy, please try again in a minute"
FRAT_CACHE_KEY = "FRAT"


def is_sheets_quota_error(exc):
    """True when Google Sheets rejected a call because the read quota was hit."""
    if exc is None:
        return False
    status = None
    response = getattr(exc, "response", None)
    if response is not None:
        status = getattr(response, "status_code", None)
        if status is None:
            status = getattr(response, "status", None)
    code = getattr(exc, "code", None)
    if status == 429 or code == 429:
        return True
    text = str(exc)
    lowered = text.lower()
    if "429" in text and ("quota" in lowered or "rate limit" in lowered or "too many requests" in lowered):
        return True
    return "quota exceeded" in lowered


def friendly_sheets_error_message(exc):
    """User-facing Sheets error; quota failures stay short and do not show the raw API text."""
    if is_sheets_quota_error(exc):
        return SHEETS_BUSY_MESSAGE
    return str(exc)


def sheets_retry(func, *, attempts=None, delays=None, sleep=None, jitter=None):
    """Retry a Sheets call on HTTP 429 with exponential backoff and jitter."""
    import random
    import time
    attempts = SHEETS_RETRY_ATTEMPTS if attempts is None else int(attempts)
    delays = SHEETS_RETRY_DELAYS if delays is None else tuple(delays)
    if sleep is None:
        sleep = time.sleep
    if attempts < 1:
        attempts = 1
    last_exc = None
    for index in range(attempts):
        try:
            return func()
        except Exception as exc:
            last_exc = exc
            if not is_sheets_quota_error(exc) or index >= attempts - 1:
                raise
            delay = delays[min(index, len(delays) - 1)]
            if jitter is None:
                delay = delay + random.random()
            elif callable(jitter):
                delay = delay + float(jitter())
            else:
                delay = delay + float(jitter)
            if delay > 0:
                sleep(delay)
    raise last_exc


def _open_gsheets_spreadsheet():
    """Open the production spreadsheet; does not select or modify a worksheet."""
    if "gcp_service_account" not in st.secrets:
        raise RuntimeError("Google Sheets service account is not configured")
    import gspread
    gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    sheet_id = st.secrets.get("frat_sheet_id")

    def _open():
        return (gc.open_by_key(sheet_id) if sheet_id else
                gc.open(st.secrets.get("frat_sheet_name") or FRAT_SHEET_NAME))

    spreadsheet = sheets_retry(_open)
    try:
        spreadsheet._cvh_cacheable = True
    except Exception:
        pass
    return spreadsheet


def _cached_sheet_values_uncached(spreadsheet_id, title):
    """Raw values for one tab; used by st.cache_data in production."""
    spreadsheet = _gsheets_spreadsheet()
    ws = _worksheet_or_none(spreadsheet, title)
    if ws is None:
        return []
    return sheet_all_values(ws)


try:
    _cached_gsheets_spreadsheet = st.cache_resource(_open_gsheets_spreadsheet)
except Exception:
    _cached_gsheets_spreadsheet = _open_gsheets_spreadsheet

try:
    _st_cached_sheet_values = st.cache_data(
        ttl=SHEETS_DATA_TTL_SECONDS, show_spinner=False
    )(_cached_sheet_values_uncached)
except Exception:
    _st_cached_sheet_values = None


def _gsheets_spreadsheet():
    """Open the production spreadsheet; reused across reruns via st.cache_resource."""
    try:
        cached = getattr(_gsheets_spreadsheet, "_cached", None)
        if cached is None:
            cache_resource = getattr(st, "cache_resource", None)
            if callable(cache_resource):
                cached = cache_resource(_open_gsheets_spreadsheet)
            else:
                cached = _cached_gsheets_spreadsheet
            _gsheets_spreadsheet._cached = cached
        spreadsheet = sheets_retry(cached)
    except Exception:
        spreadsheet = _open_gsheets_spreadsheet()
    try:
        spreadsheet._cvh_cacheable = True
    except Exception:
        pass
    return spreadsheet


def _records_cache_store():
    """Shared TTL cache for sheet rows. Lives in st.cache_resource when available."""
    try:
        cache_resource = getattr(st, "cache_resource", None)
        if callable(cache_resource):
            cached = getattr(_records_cache_store, "_cached_fn", None)
            if cached is None:
                def _shared_sheet_records_store():
                    return {}
                cached = cache_resource(_shared_sheet_records_store)
                _records_cache_store._cached_fn = cached
            return cached()
    except Exception:
        pass
    return globals().setdefault("_SHEETS_RECORDS_CACHE", {})


def read_sheet_records_cache(cache, key, loader, now=None, ttl=None, force=False):
    """Short-lived read-through cache keyed by worksheet title.

    A save bumps _gen. A read that started before that bump does not write
    its old rows back into the cache.
    """
    import time
    ttl = SHEETS_DATA_TTL_SECONDS if ttl is None else ttl
    now_ts = time.time() if now is None else now
    cache = cache if cache is not None else {}
    generation = cache.get("_gen", 0)
    if force:
        cache.pop(key, None)
    entry = cache.get(key)
    if entry and entry.get("records") is not None and now_ts < (entry.get("expires") or 0):
        return list(entry["records"])
    records = list(loader() or [])
    if cache.get("_gen", 0) != generation:
        return list(records)
    cache[key] = {"records": list(records), "expires": now_ts + ttl}
    return list(records)


def spreadsheet_is_cacheable(spreadsheet):
    """Cache only the live production spreadsheet, never a test double."""
    return bool(spreadsheet is not None and getattr(spreadsheet, "_cvh_cacheable", False))


def clear_sheet_records_cache(title=None, spreadsheet=None):
    """Drop cached rows so a save shows up immediately for this user."""
    store = _records_cache_store()
    generation = int(store.get("_gen") or 0) + 1
    if title is None:
        store.clear()
    else:
        store.pop(title, None)
    store["_gen"] = generation
    if spreadsheet is not None:
        ws_map = getattr(spreadsheet, "_cvh_ws_map", None) or {}
        ws = ws_map.get(title) if title else None
        if ws is not None and hasattr(ws, "_cvh_values"):
            try:
                ws._cvh_values = None
            except Exception:
                pass
        if title is None:
            try:
                spreadsheet._cvh_ws_map = None
                spreadsheet._cvh_ws_map_expires = 0
            except Exception:
                pass
    cached_values = globals().get("_st_cached_sheet_values")
    if cached_values is not None and hasattr(cached_values, "clear"):
        try:
            cached_values.clear()
        except Exception:
            pass
    if title in (None, BLT_CHECKS_SHEET_TITLE):
        try:
            clear_blt_checks_cache()
        except NameError:
            pass
    if title in (None, "Receipts", "Receipts Deleted", "Receipts Mail"):
        try:
            clear_receipts_cache()
        except NameError:
            pass


def load_cached_sheet_records(title, loader, spreadsheet=None, force=False, now=None):
    """Cache loader() results for a short TTL on the live spreadsheet only."""
    if not spreadsheet_is_cacheable(spreadsheet):
        return loader()
    return read_sheet_records_cache(
        _records_cache_store(),
        title,
        loader,
        now=now,
        ttl=SHEETS_DATA_TTL_SECONDS,
        force=force,
    )


def load_records_with_ensure(title, columns, ensure_fn, spreadsheet=None):
    ss = spreadsheet if spreadsheet is not None else _gsheets_spreadsheet()
    def _load():
        cols = columns() if callable(columns) else columns
        ws, _created = ensure_fn(ss)
        return records_from_worksheet(ws, cols)
    return load_cached_sheet_records(title, _load, spreadsheet=ss)


def load_records_readonly(title, columns, spreadsheet=None, attempts=None):
    ss = spreadsheet if spreadsheet is not None else _gsheets_spreadsheet()
    def _load():
        cols = columns() if callable(columns) else columns
        ws = _worksheet_or_none(ss, title)
        if ws is None:
            return []
        values = sheet_all_values(ws, attempts=attempts)
        if not values or not any(_cell(c) for c in values[0]):
            return []
        return records_from_values(values, cols)
    return load_cached_sheet_records(title, _load, spreadsheet=ss)


def worksheet_map(spreadsheet, force=False):
    """One worksheets() call per TTL, cached on the spreadsheet object."""
    import time
    if spreadsheet is None or not hasattr(spreadsheet, "worksheets"):
        return None
    cache = getattr(spreadsheet, "_cvh_ws_map", None)
    expires = getattr(spreadsheet, "_cvh_ws_map_expires", 0) or 0
    now = time.time()
    if not force and cache is not None and now < expires:
        return cache
    sheets = sheets_retry(lambda: spreadsheet.worksheets())
    mapping = {ws.title: ws for ws in (sheets or [])}
    try:
        spreadsheet._cvh_ws_map = mapping
        spreadsheet._cvh_ws_map_expires = now + SHEETS_DATA_TTL_SECONDS
    except Exception:
        pass
    return mapping


def remember_worksheet(spreadsheet, ws):
    if spreadsheet is None or ws is None:
        return
    mapping = getattr(spreadsheet, "_cvh_ws_map", None)
    title = getattr(ws, "title", None)
    if mapping is None or not title:
        return
    mapping[title] = ws


def begin_ensure_worksheet(spreadsheet, title):
    """If this spreadsheet already ran ensure for title, return the cached tab."""
    done = getattr(spreadsheet, "_cvh_ensured", None) or set()
    if title in done:
        ws = _worksheet_or_none(spreadsheet, title)
        if ws is not None:
            return ws, False, True
        try:
            done.discard(title)
        except Exception:
            pass
    return None, False, False


def finish_ensure_worksheet(spreadsheet, title, ws):
    done = getattr(spreadsheet, "_cvh_ensured", None)
    if done is None:
        done = set()
        try:
            spreadsheet._cvh_ensured = done
        except Exception:
            pass
    done.add(title)
    remember_worksheet(spreadsheet, ws)
    return ws


def sheet_all_values(ws, attempts=None):
    return sheets_retry(lambda: ws.get_all_values(), attempts=attempts)


def sheet_row_values(ws, row=1, attempts=None):
    return sheets_retry(lambda: ws.row_values(row), attempts=attempts)


def records_from_values(values, expected_columns):
    """Turn a header-plus-rows table into dicts keyed by the first-row header."""
    if not values:
        return []
    header = [_cell(c) for c in values[0]]
    records = []
    for row in values[1:]:
        if not any(_cell(c) for c in row):
            continue
        record = {col: "" for col in expected_columns}
        for idx, col in enumerate(header):
            if col:
                record[col] = _cell(row[idx]) if idx < len(row) else ""
        records.append(record)
    return records


def values_batch_get_sheets(spreadsheet, titles):
    """Read several tabs in one Sheets call when the client supports it."""
    if spreadsheet is None or not titles or not hasattr(spreadsheet, "values_batch_get"):
        return None
    ranges = ["'" + str(title).replace("'", "''") + "'" for title in titles]
    response = sheets_retry(lambda: spreadsheet.values_batch_get(ranges))
    if isinstance(response, dict):
        value_ranges = response.get("valueRanges") or []
        return [list(item.get("values") or []) for item in value_ranges]
    if isinstance(response, list):
        out = []
        for item in response:
            if isinstance(item, dict):
                out.append(list(item.get("values") or []))
            else:
                out.append(list(item or []))
        return out
    return None


def load_equipment_and_squawk_records(spreadsheet=None):
    """Load Equipment and Squawks together, using one batch read when possible."""
    ss = spreadsheet or _gsheets_spreadsheet()

    def _load():
        ews, _created_e = ensure_equipment_worksheet(ss)
        sws, _created_s = ensure_squawks_worksheet(ss)
        batched = values_batch_get_sheets(ss, [EQUIPMENT_SHEET_TITLE, SQUAWKS_SHEET_TITLE])
        if batched is not None and len(batched) >= 2:
            return (
                records_from_values(batched[0], EQUIPMENT_COLUMNS),
                records_from_values(batched[1], SQUAWK_COLUMNS),
            )
        return (
            records_from_worksheet(ews, EQUIPMENT_COLUMNS),
            records_from_worksheet(sws, SQUAWK_COLUMNS),
        )

    if not spreadsheet_is_cacheable(ss):
        return _load()
    store = _records_cache_store()
    equipment = store.get(EQUIPMENT_SHEET_TITLE)
    squawks = store.get(SQUAWKS_SHEET_TITLE)
    import time
    now = time.time()
    if (equipment and squawks
            and equipment.get("records") is not None
            and squawks.get("records") is not None
            and now < (equipment.get("expires") or 0)
            and now < (squawks.get("expires") or 0)):
        return list(equipment["records"]), list(squawks["records"])
    units, items = _load()
    expires = now + SHEETS_DATA_TTL_SECONDS
    store[EQUIPMENT_SHEET_TITLE] = {"records": list(units), "expires": expires}
    store[SQUAWKS_SHEET_TITLE] = {"records": list(items), "expires": expires}
    return list(units), list(items)



def _gsheets_worksheet():
    """Open the production FRAT worksheet (sheet1); configuration and network failures propagate."""
    return _gsheets_spreadsheet().sheet1


def save_frat_record(record):
    """Append only to Google Sheets. Never silently fall back to a local file."""
    ws = _gsheets_worksheet()
    header = sheet_row_values(ws, 1)
    if not header:
        ws.append_row(FRAT_COLUMNS, value_input_option="RAW")
    elif header != FRAT_COLUMNS:
        raise RuntimeError("FRAT worksheet headers do not match this app; check the live sheet")
    ws.append_row([str(record.get(c, "")) for c in FRAT_COLUMNS], value_input_option="RAW")
    clear_sheet_records_cache(FRAT_CACHE_KEY)
    return "Google Sheets (live FRAT log)"


def load_frat_records():
    """Read Sheets only; the history UI reports unavailable configuration or service."""
    def _load():
        ws = _gsheets_worksheet()
        values = sheet_all_values(ws)
        if not values:
            return []
        header = [_cell(c) for c in values[0]]
        rows = []
        for row in values[1:]:
            if not any(_cell(c) for c in row):
                continue
            padded = list(row) + [""] * (len(header) - len(row))
            rows.append(dict(zip(header, padded[:len(header)])))
        return rows

    return pd.DataFrame(load_cached_sheet_records(FRAT_CACHE_KEY, _load, spreadsheet=_gsheets_spreadsheet()))

# ────────────────────────────────────────────────
# Equipment squawks (same spreadsheet, separate tabs; never writes the FRAT sheet)
# ────────────────────────────────────────────────
EQUIPMENT_SHEET_TITLE = "Equipment"
SQUAWKS_SHEET_TITLE = "Squawks"
SAFETY_MEETINGS_SHEET_TITLE = "Safety Meetings"
# Add a string here to show another checklist item on the Monthly Safety Meeting form.
SAFETY_MEETING_ITEMS = [
    "Aircraft Fire Extinguishers",
    "Review Equipment",
    "Review Employee Licenses / Certificates",
    "First Aid Kits",
    "PPE",
]
# Add a name here to show another attendee checkbox on the Monthly Safety Meeting form.
SAFETY_MEETING_ATTENDEES = [
    "Ron Cline",
    "Anthony Root",
    "Carl Mulvaney",
    "Barry Markham",
    "Gary Grant",
    "Robert Rackley",
    "Skylar Fingerle",
]
AIRCRAFT_MAINT_SHEET_TITLE = "Aircraft Maint"
AIRCRAFT_MAINT_COLUMNS = [
    "Timestamp", "Aircraft", "Entry Date", "Hobbs",
    "Last 100 Hr", "Next 100 Hr", "Annual Due Date",
    "Last Oil Change", "Next Oil Change", "Entered By",
]
# Add a profile here to enable the Annual/100 Hr form for another aircraft.
# grease_offsets uses a separate N480ML Maint tab so Aircraft Maint headers stay unchanged.
# Ron wrote 25, 50, 25, 100 — the second 25 is treated as 75.
GREASE_CHECKPOINT_OFFSETS = (25, 50, 75, 100)
GREASE_AMBER_HOURS = 2
N480ML_MAINT_SHEET_TITLE = "N480ML Maint"
SYSTEM_MAINT_SHEET_TITLE = "System Maint"
SYSTEM_MAINT_COLUMNS = [
    "Timestamp", "Aircraft", "Date", "Hobbs", "System", "Work Done", "Initials",
]
AIRCRAFT_MAINT_PROFILES = {
    "N893PC": {
        "id": "N893PC",
        "hundred_hr_interval": 100,
        "oil_interval": 50,
        "amber_hours": 10,
        "sheet_title": "Aircraft Maint",
    },
    "N480ML": {
        "id": "N480ML",
        "hundred_hr_interval": 100,
        "amber_hours": 10,
        "grease_amber_hours": GREASE_AMBER_HOURS,
        "grease_offsets": GREASE_CHECKPOINT_OFFSETS,
        "sheet_title": "N480ML Maint",
    },
}
REGISTRATION_EXPIRE_COL = "Registration Expire Date"
ANNUAL_MAINT_COL = "Annual Maint Date"
TONNAGE_APPLIES_COL = "Tonnage Applies"
TONNAGE_EXPIRE_COL = "Tonnage Wt Expire Date"
# Seeded Yes for these six; Ron can change the Tonnage Applies column later.
TONNAGE_DEFAULT_UNITS = ("Heli2", "Heli3", "Heli4", "S1", "C8000", "Boomer")
EQUIPMENT_INFO_COLUMNS = [
    "Year", "Make/Model", "VIN/Serial", "Plate/N-number", "Notes",
    "Registration Expire Date", "Annual Maint Date",
    "Tonnage Applies", "Tonnage Wt Expire Date",
]
# Tonnage Applies is pre-filled Yes/No for some units, so it does not count as an info entry.
EQUIPMENT_INFO_ENTRY_COLUMNS = [col for col in EQUIPMENT_INFO_COLUMNS if col != TONNAGE_APPLIES_COL]
EQUIPMENT_COLUMNS = ["Unit ID", "Name", "Type", "Active"] + EQUIPMENT_INFO_COLUMNS
EQUIPMENT_EDIT_COLUMNS = [
    "Type", "Active", "Year", "Make/Model", "VIN/Serial", "Plate/N-number", "Notes",
    "Registration Expire Date", "Annual Maint Date",
    "Tonnage Applies", "Tonnage Wt Expire Date",
]
SQUAWK_COLUMNS = [
    "Timestamp", "Unit ID", "Equipment Name", "Type", "Reported By", "Category",
    "Severity", "Description", "Odometer/Hours", "Status", "Resolved Date",
    "Resolved By", "Notes", "Squawk ID", "Date", "Risk", "Action",
]
SQUAWK_RISKS = squawk_status.LEVELS
# Older rows stored Low / Medium / Grounded, or Risk "Green". Those still color the button.
SQUAWK_SEVERITY_RISK = {
    "Low": "Blue",
    "Medium": "Yellow",
    "Grounded-Do not use": "Red",
}
SQUAWK_RISK_SEVERITY = {risk: severity for severity, risk in SQUAWK_SEVERITY_RISK.items()}
EQUIPMENT_TYPES = ["Truck", "Trailer", "Vehicle", "Other"]
SQUAWK_CATEGORIES = ["Mechanical", "Electrical", "Tires", "Body", "Safety", "Other"]
SQUAWK_SEVERITIES = ["Low", "Medium", "Grounded-Do not use"]
SEVERITY_GROUNDED = "Grounded-Do not use"
STATUS_OPEN = "Open"
STATUS_RESOLVED = "Resolved"
REPORTERS = _unique(PILOTS + APPROVERS)
ACTIVE_VALUES = {"", "yes", "y", "true", "1", "active"}


# Ron's equipment list, in this exact order. Type is set only when the name is clearly a trailer.
OFFICIAL_EQUIPMENT_NAMES = [
    "Heli1", "Heli2", "Heli3", "Heli4", "F250", "F350", "PW", "Ram", "FS Truck",
    "C8000", "S1", "Boomer", "Inter Fueler", "Bounder", "Bus", "Equinox", "Tesla", "Mercedes", "Sienna",
    "R44 Trailer", "Enstrom Heli Trailer", "Heli Hauler", "Pod", "Dump Trailer",
    "Fuel Trailer", "Bobcat", "Forklift", "Lift", "JD Tractor", "Grasshopper",
]



# Add a unit ID here to show an IFTA button on the Equipment page, between INFO and Squawk.
IFTA_UNITS = ("Heli2",)
# Drivers for the IFTA Trips form, in Ron's listed order.
# Do not add names here unless Ron authorizes them as drivers.
DRIVERS = [
    "Robert Rackley",
    "Barry Markham",
    "Anthony Root",
    "Carl Mulvaney",
    "Ron Cline",
    "Gary Grant",
]
# Employees page roster, in Ron's listed order. Separate from DRIVERS;
# Skylar Fingerle is not an authorized addition to the driver dropdown.
EMPLOYEES = [
    "Ron Cline",
    "Carl Mulvaney",
    "Anthony Root",
    "Barry Markham",
    "Robert Rackley",
    "Gary Grant",
    "Skylar Fingerle",
]
# Location sharing stays in Google Maps. These links only open Maps.
# CVHAPP does not track anyone. The share URL is defined with the header
# buttons. Google does not publish a URL for the Location sharing screen.
# The captions below are the taps inside Maps.
MAPS_SHARE_MY_LOCATION_LABEL = "Share my location"
MAPS_SHARE_MY_LOCATION_CAPTION = (
    "Opens Google Maps. Tap your profile picture → Location sharing → "
    "New share → Until you turn this off → share with clineair891@gmail.com. "
    "You will not see yourself on Crew map. The office account sees you."
)
MAPS_START_SHARING_PROMPT = "Start sharing your location"
MAPS_STOP_SHARING_PROMPT = "Stop sharing your location"
MAPS_STOP_SHARING_LABEL = "Open location sharing"
MAPS_STOP_SHARING_CAPTION = "Tap your share with clineair891@gmail.com → Stop."
# One reading at clock-in and one at clock-out. Stored on that day's time-sheet
# columns. Not part of the initialed hours, and never a continuous watch.
TIMESHEET_LOCATION_UNAVAILABLE = "not available"
TIMESHEET_LOCATION_KINDS = (
    ("in", "Clock In", "Clock-in location"),
    ("out", "Clock Out", "Clock-out location"),
)
# Weekly time sheet is only for these employees, in the Employees page order.
# Official weekly form for these six employees.
# Anthony Root uses a separate official form (see ANTHONY_TIMESHEET_*) and does
# not get vacation or sick hours on that form.
TIMESHEET_EMPLOYEES = [
    "Ron Cline",
    "Carl Mulvaney",
    "Barry Markham",
    "Robert Rackley",
    "Gary Grant",
    "Skylar Fingerle",
]
TIMESHEET_SHEET_TITLE = "Time Sheets"
ANTHONY_TIMESHEET_EMPLOYEE = "Anthony Root"
ANTHONY_TIMESHEET_SHEET_TITLE = "Anthony Time Sheets"
ANTHONY_TIMESHEET_TEMPLATE = "anthony_timesheet_template.xlsx"
ANTHONY_TIMESHEET_DAYS = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
# Field keys match the official header labels, including the typo "Survery Hrs".
ANTHONY_TIMESHEET_DAY_FIELDS = (
    ("L&I Ground Hours", "L&I Ground Hours"),
    ("L&I Flight Hours", "L&I Flight Hours"),
    ("Spraying App Acres", "Spraying App Acres"),
    ("Forestry App Acres", "Forestry App Acres"),
    ("BNSF App Acres", "BNSF App Acres"),
    ("Seeding Acres", "Seeding Acres"),
    ("Survery Hrs", "Survery Hrs"),
    ("Standby Hrs", "Standby Hrs"),
    ("Per Diem", "Per Diem"),
    ("Notes", "Notes"),
)
ANTHONY_TIMESHEET_GRID_ROWS = 22  # official template input rows 9-30
ANTHONY_TIMESHEET_WEEK_ROWS = 7
ANTHONY_TIMESHEET_NUMERIC_FIELDS = {
    "L&I Ground Hours", "L&I Flight Hours", "Spraying App Acres",
    "Forestry App Acres", "BNSF App Acres", "Seeding Acres",
    "Survery Hrs", "Standby Hrs",
}
# Screen, PDF, and generated workbook headers only. Sheet column names stay the official labels.
ANTHONY_TIMESHEET_DISPLAY_LABELS = {
    "Date": "Date",
    "L&I Ground Hours": "Gnd",
    "L&I Flight Hours": "Flt",
    "Spraying App Acres": "Spray",
    "Forestry App Acres": "ForAc",
    "BNSF App Acres": "BNSF",
    "Seeding Acres": "Seed",
    "Survery Hrs": "Surv",
    "Standby Hrs": "Stby",
    "Per Diem": "Diem",
    "Notes": "Notes",
}
# PDF headers were 6.5pt Helvetica-Bold and wrapped onto several lines. Values were 7pt.
ANTHONY_TIMESHEET_PDF_HEADER_FONT = 14
ANTHONY_TIMESHEET_PDF_VALUE_FONT = 13
ANTHONY_TIMESHEET_PDF_LEGEND_FONT = 11
ANTHONY_TIMESHEET_PDF_INITIALS_FONT = 12
# Generated workbook headers were 11pt Calibri bold with wrap. Day values used the template's 11pt.
ANTHONY_TIMESHEET_XLSX_HEADER_FONT = 14
ANTHONY_TIMESHEET_XLSX_VALUE_FONT = 12
ANTHONY_TIMESHEET_SCREEN_LABEL_PX = 18
TIMESHEET_DAYS = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
# Vacation and Sick sit with the worked-hour rows on the official weekly form only.
TIMESHEET_WORKED_HOUR_FIELDS = ("CVH Hours", "Forestry Hours", "BNSF Hours")
TIMESHEET_LEAVE_FIELDS = ("Vacation Hours", "Sick Hours", "CVH Paid Holiday")
TIMESHEET_LEAVE_HOURS_MAX = 24
TIMESHEET_DAY_FIELDS = (
    ("Location", "Location"),
    ("CVH Hours", "CVH # work hours"),
    ("Forestry Hours", "Forestry #  work hours"),
    ("BNSF Hours", "BNSF # work hours"),
    ("Vacation Hours", "Vacation Hours"),
    ("Sick Hours", "Sick Hours"),
    ("CVH Paid Holiday", "CVH Paid Holiday"),
    ("Perdiem Rate", "Perdiem Rate"),
    ("Other", "Other"),
)
# Official IRS business standard mileage rates (dollars per mile).
# Source: https://www.irs.gov/tax-professionals/standard-mileage-rates
# Periods and IR notices are copied from that table. Do not invent later rates.
TIMESHEET_IRS_MILEAGE_SOURCE_URL = "https://www.irs.gov/tax-professionals/standard-mileage-rates"
TIMESHEET_IRS_BUSINESS_MILEAGE_RATES = (
    (date(2011, 1, 1), date(2011, 6, 30), 0.51, "IR-2010-119"),
    (date(2011, 7, 1), date(2011, 12, 31), 0.555, "IR-2011-69"),
    (date(2012, 1, 1), date(2012, 12, 31), 0.555, "IRB-2012-02"),
    (date(2013, 1, 1), date(2013, 12, 31), 0.565, "IR-2012-95"),
    (date(2014, 1, 1), date(2014, 12, 31), 0.56, "IR-2013-95"),
    (date(2015, 1, 1), date(2015, 12, 31), 0.575, "IR-2014-114"),
    (date(2016, 1, 1), date(2016, 12, 31), 0.54, "IR-2015-137"),
    (date(2017, 1, 1), date(2017, 12, 31), 0.535, "IR-2016-169"),
    (date(2018, 1, 1), date(2018, 12, 31), 0.545, "IR-2017-204"),
    (date(2019, 1, 1), date(2019, 12, 31), 0.58, "IR-2018-251"),
    (date(2020, 1, 1), date(2020, 12, 31), 0.575, "IR-2019-215"),
    (date(2021, 1, 1), date(2021, 12, 31), 0.56, "IR-2020-279"),
    (date(2022, 1, 1), date(2022, 6, 30), 0.585, "IR-2021-251"),
    (date(2022, 7, 1), date(2022, 12, 31), 0.625, "IR-2022-124"),
    (date(2023, 1, 1), date(2023, 12, 31), 0.655, "IR-2022-234"),
    (date(2024, 1, 1), date(2024, 12, 31), 0.67, "IR-2023-239"),
    (date(2025, 1, 1), date(2025, 12, 31), 0.70, "IR-2024-312"),
    (date(2026, 1, 1), date(2026, 6, 30), 0.725, "IR-2025-128"),
    (date(2026, 7, 1), date(2026, 12, 31), 0.76, "IR-2026-29"),
)
TIMESHEET_IRS_MILEAGE_RATES_START = TIMESHEET_IRS_BUSINESS_MILEAGE_RATES[0][0]
TIMESHEET_IRS_MILEAGE_RATES_END = TIMESHEET_IRS_BUSINESS_MILEAGE_RATES[-1][1]
TIMESHEET_MILEAGE_SHEET_TITLE = "Time Sheet Mileage"
TIMESHEET_MILEAGE_COLUMNS = [
    "Timestamp", "Entry ID", "Action", "Employee", "Week Of",
    "Trip Number", "Travel Date", "Start Location", "End Location",
    "Miles", "Rate", "Amount", "Rate Source", "Status",
]
TIMESHEET_MILEAGE_SOURCE_IRS = "IRS"
TIMESHEET_MILEAGE_SOURCE_COMPANY = "Company override"
TIMESHEET_MILEAGE_SOURCE_SAVED = "Previously saved"
TIMESHEET_EMAIL_TO = "patti@centralvalleyheli.com"
TIMESHEET_AUTH_SHARED_KEYS = ("redirect_uri", "cookie_secret")
TIMESHEET_AUTH_PROVIDER_KEYS = ("client_id", "client_secret", "server_metadata_url")
TIMESHEET_AUTH_REQUIRED_KEYS = TIMESHEET_AUTH_SHARED_KEYS + TIMESHEET_AUTH_PROVIDER_KEYS
TIMESHEET_GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
TIMESHEET_MICROSOFT_ISSUER_PREFIXES = (
    "https://login.microsoftonline.com/",
    "https://sts.windows.net/",
)
TIMESHEET_EMPLOYEE_EMAILS_SECTION = "timesheet_employees"
TIMESHEET_MAIL_SHEET_TITLE = "Time Sheet Mail"
TIMESHEET_MAIL_COLUMNS = [
    "Timestamp", "Entry ID", "Action", "Employee", "Week Of",
    "Recipient", "Subject", "Content Hash", "Initials", "Signed-in Email", "Status",
    "Idempotency Key", "Provider", "Result Detail",
]
TIMESHEET_MAIL_ACTION_COMPOSER = "Composer opened"
TIME_OFF_SHEET_TITLE = "Time Off"
TIME_OFF_COLUMNS = [
    "Timestamp", "Entry ID", "Action", "Employee", "Type",
    "Start Date", "End Date", "Start Time", "End Time", "Notes", "Status",
    "Project",
    "Holiday Name",
]
TIME_OFF_TYPES = ("Full day off", "Partial day", "Vacation", "Project", "Company Holiday")
TIME_OFF_TYPE_FULL = "Full day off"
TIME_OFF_TYPE_PARTIAL = "Partial day"
TIME_OFF_TYPE_VACATION = "Vacation"
TIME_OFF_TYPE_PROJECT = "Project"
TIME_OFF_TYPE_HOLIDAY = "Company Holiday"
TIME_OFF_ALL_EMPLOYEES = "All employees"
TIME_OFF_PROJECTS = ("BNSF", "Forestry", "WSFW", "West", "Basin", "Other")
# Work-project notes (including Other and WSFW) are the reason someone is
# listed, so every calendar viewer sees them. Full day, partial day, vacation,
# and company-holiday notes stay off the month grid.
TIME_OFF_SHARED_NOTE_TYPES = (TIME_OFF_TYPE_PROJECT,)
TIME_OFF_STATUS_ACTIVE = "Active"
TIME_OFF_STATUS_CANCELLED = "Cancelled"
TIME_OFF_ACTION_CREATE = "Create"
TIME_OFF_ACTION_CANCEL = "Cancel"
TIME_OFF_ACTION_EDIT = "Edit"
TIME_OFF_MAX_PAST_DAYS = 730
TIME_OFF_MAX_FUTURE_DAYS = 730
TIME_OFF_MAX_SPAN_DAYS = 180
IFTA_TRIPS_SHEET_TITLE = "IFTA Trips"
IFTA_FUEL_SHEET_TITLE = "IFTA Fuel"
IFTA_TRIPS_COLUMNS = [
    "Timestamp", "Date", "Unit", "Driver", "Jurisdiction",
    "Start Odometer", "End Odometer", "Miles", "Notes",
]
# Live IFTA Fuel already exists with "Receipt #"; keep that header and store Yes/No in it.
IFTA_RECEIPT_COLUMN = "Receipt #"
IFTA_FUEL_COLUMNS = [
    "Timestamp", "Date", "Unit", "Jurisdiction", "Gallons",
    "Price/Gal", "Total Cost", "Vendor/Location", IFTA_RECEIPT_COLUMN, "Notes",
]
IFTA_DEFAULT_JURISDICTION = "WA"
# IFTA member jurisdictions: 48 contiguous US states and 10 Canadian provinces.
IFTA_JURISDICTIONS = [
    ("AL", "Alabama"), ("AZ", "Arizona"), ("AR", "Arkansas"), ("CA", "California"),
    ("CO", "Colorado"), ("CT", "Connecticut"), ("DE", "Delaware"), ("FL", "Florida"),
    ("GA", "Georgia"), ("ID", "Idaho"), ("IL", "Illinois"), ("IN", "Indiana"),
    ("IA", "Iowa"), ("KS", "Kansas"), ("KY", "Kentucky"), ("LA", "Louisiana"),
    ("ME", "Maine"), ("MD", "Maryland"), ("MA", "Massachusetts"), ("MI", "Michigan"),
    ("MN", "Minnesota"), ("MS", "Mississippi"), ("MO", "Missouri"), ("MT", "Montana"),
    ("NE", "Nebraska"), ("NV", "Nevada"), ("NH", "New Hampshire"), ("NJ", "New Jersey"),
    ("NM", "New Mexico"), ("NY", "New York"), ("NC", "North Carolina"), ("ND", "North Dakota"),
    ("OH", "Ohio"), ("OK", "Oklahoma"), ("OR", "Oregon"), ("PA", "Pennsylvania"),
    ("RI", "Rhode Island"), ("SC", "South Carolina"), ("SD", "South Dakota"), ("TN", "Tennessee"),
    ("TX", "Texas"), ("UT", "Utah"), ("VT", "Vermont"), ("VA", "Virginia"),
    ("WA", "Washington"), ("WV", "West Virginia"), ("WI", "Wisconsin"), ("WY", "Wyoming"),
    ("AB", "Alberta"), ("BC", "British Columbia"), ("MB", "Manitoba"),
    ("NB", "New Brunswick"), ("NL", "Newfoundland and Labrador"), ("NS", "Nova Scotia"),
    ("ON", "Ontario"), ("PE", "Prince Edward Island"), ("QC", "Quebec"), ("SK", "Saskatchewan"),
]
IFTA_VIEW_TRIPS = "Trip / Mileage log"
IFTA_VIEW_FUEL = "Fuel purchase log"
IFTA_VIEW_SUMMARY = "Quarterly summary"

def official_equipment_rows():
    """Unit ID and Name are the official names; Type is Trailer only when obvious.

    Info and date columns are left blank — do not invent Year, Make/Model, VIN, plate, notes, or dates.
    Tonnage Applies is Yes only for the six units Ron named; Tonnage Wt Expire Date stays blank.
    """
    rows = []
    for name in OFFICIAL_EQUIPMENT_NAMES:
        record = {col: "" for col in EQUIPMENT_COLUMNS}
        record["Unit ID"] = name
        record["Name"] = name
        record["Type"] = "Trailer" if "Trailer" in name else ""
        record["Active"] = "Yes"
        if name in TONNAGE_DEFAULT_UNITS:
            record[TONNAGE_APPLIES_COL] = "Yes"
        rows.append([record[col] for col in EQUIPMENT_COLUMNS])
    return rows


def is_placeholder_equipment_seed(records):
    """True when the tab still has the temporary placeholder seed, so it can be replaced."""
    if not records:
        return False
    for record in records:
        unit_id = _cell(record.get("Unit ID"))
        name = _cell(record.get("Name"))
        if "(placeholder)" in name or unit_id.startswith(("TRK-", "TRL-", "CAR-", "OTH-")):
            continue
        return False
    return True


def _cell(value):
    return str(value or "").strip()


def parse_equipment_date(value):
    """Parse a date entered on the Equipment tab. Blank stays blank; unparseable is ignored."""
    text_value = _cell(value)
    if not text_value:
        return None
    from datetime import date, datetime, timedelta  # local import safe if already imported
    text_value = text_value.replace(".", "/").replace("-", "/")
    for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(text_value, fmt).date()
        except ValueError:
            continue
    # ISO dates that used hyphen (already swapped to /) are covered; try original hyphen ISO too.
    try:
        return date.fromisoformat(_cell(value)[:10])
    except ValueError:
        return None


def format_equipment_date(value):
    """Store dates as YYYY-MM-DD; blank stays blank."""
    if value is None:
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    parsed = parse_equipment_date(value)
    if parsed is not None:
        return parsed.strftime("%Y-%m-%d")
    return _cell(value)


def registration_due_date(unit):
    return parse_equipment_date(unit.get(REGISTRATION_EXPIRE_COL))


def tonnage_applies(unit):
    """Sheet flag controls whether Tonnage Wt Expire Date is shown. Default seed is Yes for six units."""
    flag = _cell(unit.get(TONNAGE_APPLIES_COL)).lower()
    return flag in {"yes", "y", "true", "1"}


def tonnage_due_date(unit):
    if not tonnage_applies(unit):
        return None
    return parse_equipment_date(unit.get(TONNAGE_EXPIRE_COL))


def annual_maint_due_date(unit):
    """Due date is one year after the Annual Maint Date."""
    performed = parse_equipment_date(unit.get(ANNUAL_MAINT_COL))
    if performed is None:
        return None
    try:
        return performed.replace(year=performed.year + 1)
    except ValueError:
        # Feb 29 -> Feb 28 the following year
        return performed.replace(year=performed.year + 1, day=28)


DATE_STATUS_COLORS = {
    "expired": "#b91c1c",
    "soon": "#b45309",
    "ok": "#15803d",
    None: "#6b7280",
}
# Equipment INFO/Squawk button fills. Dark text stays readable on yellow.
EQUIPMENT_BUTTON_YELLOW = "#FFC107"
EQUIPMENT_BUTTON_DARK_TEXT = "#111111"
EQUIPMENT_BUTTON_LIGHT_TEXT = "#ffffff"


def date_flag(due, today=None):
    """'expired' if past, 'soon' if within 30 days, 'ok' if later; None when the date is blank."""
    if due is None:
        return None
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if due < today:
        return "expired"
    if (due - today).days <= 30:
        return "soon"
    return "ok"


def date_flag_label(kind, due, label):
    if kind == "expired":
        return label + " expired " + due.strftime("%Y-%m-%d")
    if kind == "soon":
        return label + " due " + due.strftime("%Y-%m-%d")
    if kind == "ok" and due is not None:
        return label + " " + due.strftime("%Y-%m-%d")
    return None


def date_status_markup(label, raw_value, due, today=None, due_note=False):
    """Colored date text: red expired, amber within 30 days, green otherwise, gray 'Not set' if blank."""
    kind = date_flag(due, today)
    if kind is None:
        body = "Not set"
    else:
        shown = due.strftime("%Y-%m-%d")
        raw = _cell(raw_value)
        if due_note:
            body = ((raw + " (due " + shown + ")") if raw else ("due " + shown))
        else:
            body = raw or shown
        if kind == "expired":
            body += " — expired"
        elif kind == "soon":
            body += " — expires within 30 days"
    color = DATE_STATUS_COLORS[kind]
    safe = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return kind, "**" + label + ":** <span style='color:" + color + "; font-weight:600'>" + safe + "</span>"


def is_active_equipment(record):
    return _cell(record.get("Active")).lower() in ACTIVE_VALUES


def is_open_squawk(record):
    status = _cell(record.get("Status")) or STATUS_OPEN
    return status.lower() == STATUS_OPEN.lower()


def equipment_squawk_risk(record):
    """Blue, Yellow, or Red. Saved Green and old Low / Medium / Grounded still map."""
    risk = squawk_status.canonical_level((record or {}).get("Risk"))
    if risk:
        return risk
    return squawk_status.canonical_level((record or {}).get("Severity"))


def squawk_identity(record, index=None):
    """Stable id. Older rows have none, so timestamp plus unit stands in.

    A row with neither an id nor a timestamp is its own squawk. Several of
    those must not collapse into one just because the unit matches.
    """
    sid = _cell((record or {}).get("Squawk ID"))
    if sid:
        return sid
    stamp = _cell((record or {}).get("Timestamp"))
    unit = _cell((record or {}).get("Unit ID"))
    if stamp:
        return "legacy|" + stamp + "|" + unit
    return "row|" + str(index)


def current_equipment_squawks(records):
    """Newest row for each squawk. Older rows stay on the sheet."""
    groups = {}
    order = []
    for index, record in enumerate(records or []):
        ident = squawk_identity(record, index)
        if ident in ("legacy|", "legacy||"):
            continue
        if ident not in groups:
            order.append(ident)
            groups[ident] = []
        groups[ident].append((index, record))
    chosen = []
    for ident in order:
        items = groups[ident]
        items.sort(key=lambda pair: (_cell(pair[1].get("Timestamp")), pair[0]))
        chosen.append(items[-1][1])
    return chosen


def equipment_open_squawk_level(records, unit_id=""):
    """Worst open level. Blank when nothing is open, so the button is green."""
    wanted = _cell(unit_id)
    levels = []
    for record in current_equipment_squawks(records):
        if not is_open_squawk(record):
            continue
        if wanted and _cell(record.get("Unit ID")) != wanted:
            continue
        levels.append(equipment_squawk_risk(record))
    return squawk_status.worst_level(levels)


def equipment_home_button_css(records):
    """CSS for nav_equipment. No open squawk is green."""
    return squawk_status.status_button_css("nav_equipment", equipment_open_squawk_level(records))


def equipment_squawk_badge(label, level):
    level = squawk_status.canonical_level(level)
    color = squawk_status.level_color(level)
    if not color:
        return ""
    text = squawk_status.text_color(color)
    safe = str(label or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        "<div style='background:" + color + ";color:" + text + ";font-weight:700;"
        "padding:0.45rem 0.7rem;border-radius:0.5rem;margin:0.15rem 0 0.35rem'>"
        + safe + " · " + level + "</div>"
    )


def is_grounded_squawk(record):
    if equipment_squawk_risk(record) == "Red":
        return True
    return _cell(record.get("Severity")) == SEVERITY_GROUNDED


def squawks_for(unit_id, squawks):
    """All squawk history for one unit, in sheet order (oldest first)."""
    unit_id = _cell(unit_id)
    return [s for s in squawks if _cell(s.get("Unit ID")) == unit_id]


def open_squawks_for(unit_id, squawks):
    """Open squawks for one unit, using the newest row when a squawk was updated."""
    unit_id = _cell(unit_id)
    return [
        s for s in current_equipment_squawks(squawks)
        if _cell(s.get("Unit ID")) == unit_id and is_open_squawk(s)
    ]


def equipment_has_grounding(unit_id, squawks):
    return any(is_grounded_squawk(s) for s in open_squawks_for(unit_id, squawks))


def equipment_has_info(unit):
    """True when any info column other than Tonnage Applies has a non-blank value.

    Tonnage Applies is pre-filled Yes or No for some units and does not count as an entry.
    """
    unit = unit or {}
    return any(_cell(unit.get(col)) for col in EQUIPMENT_INFO_ENTRY_COLUMNS)


def equipment_info_button_color(unit):
    """Green when the unit has info entered, yellow when it does not."""
    return DATE_STATUS_COLORS["ok"] if equipment_has_info(unit) else EQUIPMENT_BUTTON_YELLOW


def equipment_squawk_button_color(unit_id="", squawks=None):
    """Fill for one unit's Squawk button. No open squawk on that unit is green."""
    return squawk_status.button_fill(equipment_open_squawk_level(squawks or [], unit_id))


def equipment_button_text_color(background):
    """Dark text on yellow; white text on green and other dark fills."""
    if (background or "").lower() == EQUIPMENT_BUTTON_YELLOW.lower():
        return EQUIPMENT_BUTTON_DARK_TEXT
    return EQUIPMENT_BUTTON_LIGHT_TEXT


def streamlit_widget_key_css_class(key):
    """CSS class Streamlit assigns to a widget key (st-key- plus non [A-Za-z0-9_-] as '-')."""
    sanitized = "".join(ch if (ch.isalnum() or ch in "_-") else "-" for ch in _cell(key))
    return "st-key-" + sanitized


def streamlit_button_color_rule(css_class, background, text=None):
    """Color one keyed Streamlit button with selectors that match current and older builds."""
    text = text or equipment_button_text_color(background)
    prefix = "." + css_class + " button"
    button_sels = [
        prefix,
        prefix + "[kind='primary']",
        prefix + "[kind='secondary']",
        prefix + "[data-testid='stBaseButton-primary']",
        prefix + "[data-testid='stBaseButton-secondary']",
        prefix + "[data-baseweb='button']",
        prefix + "[data-baseweb='button'][kind='primary']",
        prefix + "[data-baseweb='button'][kind='secondary']",
    ]
    return (
        ",".join(button_sels) + "{"
        "background-color:" + background + " !important;"
        "color:" + text + " !important;"
        "border-color:" + background + " !important;"
        "}"
        + prefix + " *{color:" + text + " !important;}"
    )


def equipment_info_button_styles_css(units, squawks=None):
    """CSS that colors each Equipment INFO and Squawk button without touching other buttons."""
    css = ["<style>"]
    squawk_blocks = []
    for unit in units or []:
        unit_id = _cell(unit.get("Unit ID"))
        if not unit_id:
            continue
        color = equipment_info_button_color(unit)
        info_cls = streamlit_widget_key_css_class("info_btn_" + unit_id)
        css.append(streamlit_button_color_rule(info_cls, color))
        squawk_blocks.append(squawk_status.button_css(
            "squawk_btn_" + unit_id,
            equipment_squawk_button_color(unit_id, squawks),
        ))
    css.append("</style>")
    return "".join(css) + "".join(squawk_blocks)


def apply_equipment_info_button_styles(units, squawks=None):
    """Color each INFO button from its info, and each Squawk button from that unit's open squawks."""
    st.markdown(equipment_info_button_styles_css(units, squawks), unsafe_allow_html=True)
    return units


def records_from_worksheet(ws, expected_columns):
    """Read rows as dicts keyed by the first-row header; missing columns stay empty."""
    return records_from_values(sheet_all_values(ws), expected_columns)


def _worksheet_or_none(spreadsheet, title):
    mapping = worksheet_map(spreadsheet)
    if mapping is not None:
        return mapping.get(title)
    try:
        return sheets_retry(lambda: spreadsheet.worksheet(title))
    except Exception as exc:
        name = type(exc).__name__
        message = str(exc).lower()
        if name in {"WorksheetNotFound", "NotFound"} or ("worksheet" in message and "not found" in message):
            return None
        raise


def blt_check_user_names():
    """Pilots first, then other employees, with no duplicate names."""
    names = []
    seen = set()
    for name in list(PILOTS) + list(EMPLOYEES):
        cell = _cell(name)
        if cell and cell not in seen:
            names.append(cell)
            seen.add(cell)
    return names


def blt_check_application_month(month, year):
    """Store the bulletin month as 'November 2026'."""
    return (_cell(month) + " " + _cell(year)).strip()


def format_blt_check_timestamp(when):
    """Pacific Time, same clock the rest of the app uses for timestamps."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=ZoneInfo("America/Los_Angeles"))
    else:
        when = when.astimezone(ZoneInfo("America/Los_Angeles"))
    return when.strftime("%Y-%m-%d %H:%M:%S")


def blt_check_pdf_filename(uploaded):
    """Original uploaded filename, used when Drive upload is not available."""
    if uploaded is None:
        return ""
    return _cell(getattr(uploaded, "name", ""))


def blt_check_pdf_token(value, fallback):
    """Safe filename piece: letters, numbers, and hyphens only."""
    text = "".join(ch if (ch.isalnum() or ch in "-") else "-" for ch in _cell(value))
    while "--" in text:
        text = text.replace("--", "-")
    return text.strip("-") or fallback


def blt_check_pdf_drive_filename(when, county, chemical, job):
    """YYYY-MM-DD_County_Chemical_Job.pdf in Pacific Time."""
    if when is None:
        when = datetime.now(ZoneInfo("America/Los_Angeles"))
    elif when.tzinfo is None:
        when = when.replace(tzinfo=ZoneInfo("America/Los_Angeles"))
    else:
        when = when.astimezone(ZoneInfo("America/Los_Angeles"))
    return "_".join((
        when.strftime("%Y-%m-%d"),
        blt_check_pdf_token(county, "County"),
        blt_check_pdf_token(chemical, "Chemical"),
        blt_check_pdf_token(job, "Job"),
    )) + ".pdf"


def blt_check_pdf_bytes(uploaded):
    if uploaded is None:
        return b""
    if hasattr(uploaded, "getvalue"):
        data = uploaded.getvalue()
    elif hasattr(uploaded, "read"):
        data = uploaded.read()
    else:
        return b""
    return bytes(data) if isinstance(data, (bytes, bytearray)) else b""


def blt_checks_apps_script_config(secrets=None):
    """Return (apps_script_url, upload_token), or ("", ""). Never logs the values."""
    try:
        source = secrets if secrets is not None else st.secrets
        section = source.get("blt_checks") if hasattr(source, "get") else None
    except Exception:
        return "", ""
    if not section or not hasattr(section, "get"):
        return "", ""
    try:
        url = _cell(section.get("apps_script_url"))
        token = _cell(section.get("upload_token"))
    except Exception:
        return "", ""
    if not url or not token:
        return "", ""
    return url, token


def _blt_check_response_looks_like_json(resp):
    try:
        content_type = _cell((getattr(resp, "headers", None) or {}).get("Content-Type")).lower()
    except Exception:
        content_type = ""
    if "json" in content_type:
        return True
    text = _cell(getattr(resp, "text", ""))
    return text.startswith("{")


def _blt_check_apps_script_link(resp):
    """Read {ok, fileId, url} from an Apps Script JSON response. Never logs secrets."""
    try:
        payload = resp.json() if hasattr(resp, "json") else None
    except Exception:
        payload = None
    if not isinstance(payload, dict) or not payload.get("ok"):
        raise RuntimeError("Apps Script upload was not accepted")
    link = _cell(payload.get("url"))
    file_id = _cell(payload.get("fileId"))
    if link:
        return link
    if file_id:
        return "https://drive.google.com/file/d/" + file_id + "/view"
    raise RuntimeError("Apps Script upload did not return a file link")


def upload_blt_check_pdf_via_apps_script(pdf_bytes, filename, url, token, session=None):
    """POST the PDF to the Apps Script web app and follow a 302 result redirect.

    Apps Script often replies 302 to script.googleusercontent.com after it has
    already run doPost. requests would convert that 302 into a GET and drop
    the body if allow_redirects=True on the first POST, so the first call
    does not follow redirects. A 302/303 is then fetched with GET; 307/308
    are retried as POST.
    """
    import base64
    import requests as requests_lib
    from urllib.parse import urljoin

    url = _cell(url)
    token = _cell(token)
    filename = _cell(filename)
    if not url or not token or not filename or not pdf_bytes:
        raise ValueError("A PDF, filename, Apps Script URL, and token are required")
    if len(bytes(pdf_bytes)) > BLT_CHECK_PDF_MAX_BYTES:
        raise ValueError("PDF is larger than 15 MB")
    payload = {
        "token": token,
        "filename": filename,
        "base64": base64.b64encode(bytes(pdf_bytes)).decode("ascii"),
    }
    client = session or requests_lib
    resp = client.post(url, json=payload, timeout=30, allow_redirects=False)
    if _blt_check_response_looks_like_json(resp):
        if hasattr(resp, "raise_for_status"):
            resp.raise_for_status()
        return _blt_check_apps_script_link(resp)
    if getattr(resp, "status_code", None) in (301, 302, 303, 307, 308):
        headers = getattr(resp, "headers", None) or {}
        location = headers.get("Location") or headers.get("location")
        if not location:
            raise RuntimeError("Apps Script upload redirected without a Location")
        location = urljoin(url, location)
        if resp.status_code in (307, 308):
            resp = client.post(location, json=payload, timeout=30, allow_redirects=True)
        else:
            resp = client.get(location, timeout=30, allow_redirects=True)
    if hasattr(resp, "raise_for_status"):
        resp.raise_for_status()
    return _blt_check_apps_script_link(resp)


def store_blt_check_pdf(
    uploaded,
    when,
    county,
    chemical,
    job,
    uploader=None,
    secrets=None,
    session=None,
):
    """Return (Bulletin PDF column value, user notice).

    Prefers a Drive link when the Apps Script URL and token are set and the
    upload works. If those secrets are missing or the call fails, stores the
    filename only and does not raise.
    """
    if uploaded is None:
        return "", ""
    original = blt_check_pdf_filename(uploaded)
    stored_name = blt_check_pdf_drive_filename(when, county, chemical, job)
    fallback = original or stored_name
    url, token = blt_checks_apps_script_config(secrets)
    if not url or not token:
        return fallback, BLT_CHECK_PDF_FALLBACK_NOTE
    try:
        data = blt_check_pdf_bytes(uploaded)
        if not data:
            return fallback, BLT_CHECK_PDF_UPLOAD_FAILED_NOTE
        upload = uploader or upload_blt_check_pdf_via_apps_script
        link = _cell(upload(data, stored_name, url, token, session=session))
        if not link:
            return fallback, BLT_CHECK_PDF_UPLOAD_FAILED_NOTE
        return link, ""
    except Exception:
        return fallback, BLT_CHECK_PDF_UPLOAD_FAILED_NOTE


def build_blt_check_record(
    user,
    job,
    county,
    chemical,
    epa_reg,
    application_month,
    result,
    notes="",
    pdf_name="",
    when=None,
):
    """Build one BLT Checks row. Timestamp is always Pacific Time at save."""
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return {
        "Timestamp": format_blt_check_timestamp(when),
        "Pilot/User": _cell(user),
        "Job or Field": _cell(job),
        "County": _cell(county),
        "Chemical/Product": _cell(chemical),
        "EPA Reg No": _cell(epa_reg),
        "Application Month": _cell(application_month),
        "Result": _cell(result),
        "Notes": _cell(notes),
        "Bulletin PDF": _cell(pdf_name),
    }


def ensure_blt_checks_worksheet(spreadsheet):
    """Create the BLT Checks tab with a header when it is missing.

    Existing BLT Checks headers are left in place. Never writes the FRAT
    worksheet or any other tab.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, BLT_CHECKS_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(BLT_CHECKS_COLUMNS)
    ws = _worksheet_or_none(spreadsheet, BLT_CHECKS_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=BLT_CHECKS_SHEET_TITLE, rows=200, cols=max(len(cols), 10))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, BLT_CHECKS_SHEET_TITLE, ws)
    return ws, created


def save_blt_check_record(record, spreadsheet=None):
    """Append one check to the BLT Checks tab only. Never touches other tabs."""
    ws, _created = ensure_blt_checks_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("BLT Checks worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(BLT_CHECKS_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (BLT Checks)"


def load_blt_check_records_readonly(spreadsheet=None):
    """Read the BLT Checks tab without creating or changing it."""
    return load_records_readonly(BLT_CHECKS_SHEET_TITLE, BLT_CHECKS_COLUMNS, spreadsheet=spreadsheet)


def _blt_check_sort_key(record):
    ts = _cell((record or {}).get("Timestamp"))
    return (1 if ts else 0, ts)


def sort_blt_check_records(records):
    """Newest Timestamp first. Rows with no timestamp stay at the end."""
    def newest_first(record):
        ts = _cell((record or {}).get("Timestamp"))
        return (1 if ts else 0, ts)
    return sorted(list(records or []), key=newest_first, reverse=True)


def filter_blt_check_records(records, query):
    """Case-insensitive match on job/field or chemical. Blank query keeps all rows."""
    text = _cell(query).lower()
    if not text:
        return list(records or [])
    out = []
    for record in records or []:
        job = _cell(record.get("Job or Field")).lower()
        chemical = _cell(record.get("Chemical/Product")).lower()
        if text in job or text in chemical:
            out.append(record)
    return out


def blt_check_pdf_is_link(value):
    text = _cell(value).lower()
    return text.startswith("http://") or text.startswith("https://")


def blt_check_record_display_row(record):
    record = record or {}
    return {
        "Date/time": _cell(record.get("Timestamp")),
        "Pilot": _cell(record.get("Pilot/User")),
        "Job/field": _cell(record.get("Job or Field")),
        "County": _cell(record.get("County")),
        "Chemical": _cell(record.get("Chemical/Product")),
        "EPA Reg No": _cell(record.get("EPA Reg No")),
        "Month": _cell(record.get("Application Month")),
        "Result": _cell(record.get("Result")),
        "Notes": _cell(record.get("Notes")),
        "Bulletin PDF": _cell(record.get("Bulletin PDF")),
    }


def blt_checks_table_rows(records):
    return [blt_check_record_display_row(record) for record in (records or [])]


def read_blt_checks_cache(cache, loader, now=None, ttl=None, force=False):
    """Short-lived read-through cache. cache is a mutable dict; loader() runs on miss."""
    import time
    ttl = BLT_CHECKS_CACHE_TTL_SECONDS if ttl is None else ttl
    now_ts = time.time() if now is None else now
    if force and cache is not None:
        cache.clear()
    cache = cache if cache is not None else {}
    records = cache.get("records")
    expires = cache.get("expires") or 0
    if records is not None and now_ts < expires:
        return list(records)
    records = list(loader() or [])
    cache["records"] = list(records)
    cache["expires"] = now_ts + ttl
    return list(records)


def clear_blt_checks_cache():
    """Drop the in-app BLT Checks cache so a new save shows up immediately."""
    try:
        st.session_state.pop("_blt_checks_cache", None)
    except Exception:
        pass


def cached_blt_check_records(spreadsheet=None, now=None, force=False):
    """Read BLT Checks with a brief cache. Pass a spreadsheet to bypass the cache."""
    if spreadsheet is not None:
        return load_blt_check_records_readonly(spreadsheet)
    try:
        cache = st.session_state.setdefault("_blt_checks_cache", {})
    except Exception:
        cache = {}
    return read_blt_checks_cache(
        cache,
        load_blt_check_records_readonly,
        now=now,
        ttl=BLT_CHECKS_CACHE_TTL_SECONDS,
        force=force,
    )


def extract_blt_bulletin_text(pdf_bytes):
    """Best-effort text from a Bulletins Live! Two printable bulletin PDF."""
    from io import BytesIO
    try:
        from pypdf import PdfReader
        data = bytes(pdf_bytes or b"")
        if not data:
            return ""
        reader = PdfReader(BytesIO(data))
        pages = []
        for page in reader.pages:
            text = ""
            try:
                text = page.extract_text(extraction_mode="layout") or ""
            except Exception:
                text = ""
            if not str(text).strip():
                try:
                    text = page.extract_text() or ""
                except Exception:
                    text = ""
            if str(text).strip():
                pages.append(str(text))
        return "\n".join(pages)
    except Exception:
        return ""


def _blt_bulletin_canonical_month(word):
    text = _cell(word)
    for name in BLT_CHECK_MONTHS:
        if name.lower() == text.lower():
            return name
    return ""


def _blt_bulletin_header_block(text):
    import re
    cut = re.search(
        r"Pesticide Use Limitation Summary Table|"
        r"Codes and Limitations Table|"
        r"Areas where pesticide use must be limited",
        text or "",
        re.I,
    )
    if cut:
        return (text or "")[:cut.start()]
    return (text or "")[:2500]


def parse_blt_bulletin_text(text):
    """Parse extracted bulletin text into log fields. Best-effort; blanks if unknown.

    Layout was checked against real EPA printable bulletins (modern
    "Application Month:" / "Product:" header, older "Valid For:" header,
    and the official no-limitations sentence). County/location is often
    only on the map and may be absent from the text.
    """
    import re
    empty = {
        "county": "",
        "chemical": "",
        "epa_reg": "",
        "month": "",
        "year": None,
        "result": "",
        "notes": "",
    }
    text = text or ""
    if not text.strip():
        return empty

    months = "|".join(BLT_CHECK_MONTHS)
    month = ""
    year = None
    month_patterns = [
        rf"Application\s+Month\s*:\s*({months})\s+(\d{{4}})",
        rf"Valid\s+For\s*:\s*({months})\s+(\d{{4}})",
        rf"Valid\s+for\s*:\s*({months})\s+(\d{{4}})",
        rf"({months})\s+(\d{{4}})\s+Application\s+Month",
    ]
    for pat in month_patterns:
        match = re.search(pat, text, re.I)
        if match:
            month = _blt_bulletin_canonical_month(match.group(1))
            try:
                year = int(match.group(2))
            except (TypeError, ValueError):
                year = None
            if month:
                break
            month = ""
            year = None

    header = _blt_bulletin_header_block(text)
    header_lines = [re.sub(r"\s+", " ", ln).strip() for ln in header.splitlines()]
    header_lines = [ln for ln in header_lines if ln]
    if not month:
        for index, line in enumerate(header_lines):
            label = re.match(r"(?i)^(?:Application\s+Month|Valid\s+For)\s*:\s*(.*)$", line)
            if not label:
                continue
            candidates = [label.group(1).strip()] + header_lines[index + 1:index + 6]
            for cand in candidates:
                found = re.search(rf"^({months})\s+(\d{{4}})$", cand, re.I)
                if found:
                    month = _blt_bulletin_canonical_month(found.group(1))
                    try:
                        year = int(found.group(2))
                    except (TypeError, ValueError):
                        year = None
                    break
            if month:
                break

    product_line = ""
    for index, line in enumerate(header_lines):
        label = re.match(r"(?i)^Product\s*:\s*(.*)$", line)
        if not label:
            continue
        candidates = [label.group(1).strip()] + header_lines[index + 1:index + 6]
        for cand in candidates:
            if not cand:
                continue
            if re.match(r"(?i)^(?:Application\s+Month|Valid\s+For|Date Printed|County|Location|Bulletin)\s*:", cand):
                continue
            if re.match(rf"(?i)^({months})\s+\d{{4}}$", cand):
                continue
            if re.match(r"(?i)all products with limitations", cand):
                product_line = ""
                break
            product_line = cand.strip().strip("\"'").strip()
            if product_line:
                break
        break

    chemical = ""
    epa_reg = ""
    if product_line:
        chemical = product_line
        epa_match = re.search(
            r"[\(\[](\d{1,6}-\d{1,6}(?:-\d{1,6})?)[\)\]]",
            product_line,
        )
        if epa_match:
            epa_reg = epa_match.group(1)
            chemical = (product_line[:epa_match.start()] + product_line[epa_match.end():]).strip()
        chemical = re.sub(r"\s*[•·]\s*$", "", chemical).strip().strip("\"'").strip()
        chemical = re.sub(r"\s+", " ", chemical).strip()
    if not epa_reg:
        header_regs = re.findall(
            r"[\(\[](\d{1,6}-\d{1,6}(?:-\d{1,6})?)[\)\]]",
            header,
        )
        unique_regs = list(dict.fromkeys(header_regs))
        if len(unique_regs) == 1:
            epa_reg = unique_regs[0]

    county = ""
    for pat in (
        r"(?im)^\s*County\s*/\s*Location\s*:\s*(.+)$",
        r"(?im)^\s*County\s*:\s*(.+)$",
        r"(?im)^\s*Location\s*:\s*(.+)$",
        r"(?im)^\s*Application\s+(?:Area|Location)\s*:\s*(.+)$",
    ):
        match = re.search(pat, text)
        if match:
            value = re.sub(r"\s+", " ", match.group(1)).strip().strip("\"'")
            if value and len(value) <= 80 and not re.search(r"pesticide use limitation", value, re.I):
                county = value
                break

    result = ""
    if re.search(r"no pesticide use limitations exist", text, re.I):
        result = "No PULAs"
    elif re.search(
        r"Pesticide Use Limitation Summary Table|Codes and Limitations Table",
        text,
        re.I,
    ):
        result = "PULA limits apply"

    notes_parts = []
    bulletin_id = ""
    id_match = re.search(
        r"(?im)^\s*Bulletin\s+(?:ID|No\.?|Number|#)\s*:\s*(.+)$",
        text,
    )
    if id_match:
        bulletin_id = re.sub(r"\s+", " ", id_match.group(1)).strip()
        if bulletin_id:
            notes_parts.append("Bulletin ID: " + bulletin_id)
    if month and year:
        notes_parts.append("Valid for " + month + " " + str(year) + ".")
    printed_match = re.search(r"(?im)^\s*Date Printed:\s*(.+)$", text)
    if printed_match:
        printed = re.sub(r"\s+", " ", printed_match.group(1)).strip()
        if printed:
            notes_parts.append("Date printed: " + printed)
    if result == "No PULAs":
        sentence = re.search(
            r"Currently, no pesticide use limitations exist[^\n.]*\.?(?:\s*Follow the use instructions on your label\.)?",
            text,
            re.I,
        )
        if sentence:
            notes_parts.append(re.sub(r"\s+", " ", sentence.group(0)).strip())
        else:
            notes_parts.append(
                "No pesticide use limitations found in this bulletin beyond the product label."
            )
    limits_match = None
    for found in re.finditer(r"(?im)^\s*Codes and Limitations Table\s*$", text):
        limits_match = found
    if limits_match:
        body = text[limits_match.end():]
        body = re.split(r"This document contains legal requirements", body, maxsplit=1, flags=re.I)[0]
        body = re.split(r"ESPP Contact:", body, maxsplit=1, flags=re.I)[0]
        body = re.split(r"Date Printed:", body, maxsplit=1, flags=re.I)[0]
        lines = []
        for raw in body.splitlines():
            line = re.sub(r"[ \t]+", " ", raw).strip()
            if not line:
                continue
            if re.match(r"(?i)^code(?:s)?(?:\s+limitation)?$", line):
                continue
            if re.match(r"(?i)^limitation$", line):
                continue
            lines.append(line)
        if lines:
            notes_parts.append("Limitations:\n" + "\n".join(lines))

    notes = "\n".join(notes_parts).strip()
    if len(notes) > 8000:
        notes = notes[:7997].rstrip() + "..."

    return {
        "county": county,
        "chemical": chemical,
        "epa_reg": epa_reg,
        "month": month,
        "year": year,
        "result": result,
        "notes": notes,
    }


def parse_blt_bulletin_pdf(uploaded):
    """Return (fields, user_note). Never raises; fields stay blank on failure."""
    empty = {
        "county": "",
        "chemical": "",
        "epa_reg": "",
        "month": "",
        "year": None,
        "result": "",
        "notes": "",
    }
    try:
        data = blt_check_pdf_bytes(uploaded) if not isinstance(uploaded, (bytes, bytearray)) else bytes(uploaded)
        if not data:
            return empty, (
                "The bulletin PDF could not be read, so the form was left blank. "
                "You can fill it in by hand."
            )
        text = extract_blt_bulletin_text(data)
        if not text.strip():
            return empty, (
                "The bulletin PDF could not be read, so the form was left blank. "
                "You can fill it in by hand."
            )
        fields = parse_blt_bulletin_text(text)
        found = any((
            fields.get("county"),
            fields.get("chemical"),
            fields.get("epa_reg"),
            fields.get("month"),
            fields.get("year"),
            fields.get("result"),
            fields.get("notes"),
        ))
        if not found:
            return fields, (
                "Nothing in this PDF could be matched to the log fields. "
                "You can fill them in by hand."
            )
        return fields, (
            "Filled in from the attached bulletin PDF. "
            "Please check the fields before you save."
        )
    except Exception:
        return empty, (
            "The bulletin PDF could not be read, so the form was left blank. "
            "You can fill it in by hand."
        )


def blt_check_pdf_fingerprint(uploaded):
    """Identify an attached PDF so a new file can refill the form once."""
    import hashlib
    if uploaded is None:
        return ""
    name = _cell(getattr(uploaded, "name", ""))
    data = blt_check_pdf_bytes(uploaded)
    if not data:
        return name
    digest = hashlib.sha256(data).hexdigest()[:16]
    return name + ":" + str(len(data)) + ":" + digest


def apply_blt_bulletin_fields_to_session(session, fields):
    """Write parsed fields into the log widget keys. Does not save the check."""
    if session is None or not fields:
        return
    if fields.get("county"):
        session["blt_check_county"] = fields["county"]
    if fields.get("chemical"):
        session["blt_check_chemical"] = fields["chemical"]
    if fields.get("epa_reg"):
        session["blt_check_epa_reg"] = fields["epa_reg"]
    month = fields.get("month")
    if month and month in BLT_CHECK_MONTHS:
        session["blt_check_month"] = month
    year = fields.get("year")
    try:
        year = int(year) if year is not None and year != "" else None
    except (TypeError, ValueError):
        year = None
    if year is not None and 2020 <= year <= 2100:
        session["blt_check_year"] = year
    result = fields.get("result")
    if result in BLT_CHECK_RESULTS:
        session["blt_check_result"] = result
    notes = _cell(fields.get("notes"))
    if notes:
        current = _cell(session.get("blt_check_notes"))
        previous = _cell(session.get("blt_check_notes_autofill"))
        if not current or current == previous:
            session["blt_check_notes"] = notes
        session["blt_check_notes_autofill"] = notes


def show_saved_blt_checks(spreadsheet=None):
    """Read-only list of saved BLT Checks rows, newest first."""
    st.markdown("**Saved BLT checks**")
    st.caption("Newest first. This list is read-only.")
    query = st.text_input("Search by job or chemical", key="blt_checks_search")
    try:
        records = cached_blt_check_records(spreadsheet=spreadsheet)
    except Exception as exc:
        st.error("Could not load saved BLT checks from Google Sheets.")
        st.caption("Load error: " + type(exc).__name__ + ": " + str(exc))
        return
    records = filter_blt_check_records(sort_blt_check_records(records), query)
    if not records:
        if _cell(query):
            st.info("No checks match that search.")
        else:
            st.info("No checks logged yet.")
        return
    rows = blt_checks_table_rows(records)
    import pandas as pd
    df = pd.DataFrame(rows, columns=BLT_CHECK_TABLE_COLUMNS)
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Bulletin PDF": st.column_config.LinkColumn("Bulletin PDF"),
        },
    )


def show_blt_check_log():
    """Check-log form under the header toggle.

    The toggle button lives in the top header. The form stays hidden until
    opened so these widgets do not appear on every page.
    """
    if not st.session_state.get("blt_check_show_form"):
        return
    st.markdown("**Bulletins Live Two check log**")
    st.caption("Date and time are recorded automatically in Pacific Time when you save.")
    url, token = blt_checks_apps_script_config()
    if url and token:
        st.caption(BLT_CHECK_PDF_NOTE)
    else:
        st.caption(BLT_CHECK_PDF_FALLBACK_NOTE)
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    if "blt_check_month" not in st.session_state:
        st.session_state["blt_check_month"] = BLT_CHECK_MONTHS[max(0, now.month - 1)]
    if "blt_check_year" not in st.session_state:
        st.session_state["blt_check_year"] = now.year
    # Keep the uploader above the other fields so a new PDF can fill them
    # on this run. The form is not auto-saved.
    st.file_uploader("Bulletin PDF (optional)", type=["pdf"], key="blt_check_pdf")
    uploaded = st.session_state.get("blt_check_pdf")
    fingerprint = blt_check_pdf_fingerprint(uploaded)
    if uploaded and fingerprint and st.session_state.get("blt_check_pdf_parsed_fp") != fingerprint:
        fields, parse_note = parse_blt_bulletin_pdf(uploaded)
        apply_blt_bulletin_fields_to_session(st.session_state, fields)
        st.session_state["blt_check_pdf_parsed_fp"] = fingerprint
        st.session_state["blt_check_pdf_parse_note"] = parse_note
    elif not uploaded:
        st.session_state.pop("blt_check_pdf_parsed_fp", None)
        st.session_state.pop("blt_check_pdf_parse_note", None)
    parse_note = st.session_state.get("blt_check_pdf_parse_note")
    if parse_note:
        st.info(parse_note)
    names = blt_check_user_names()
    st.selectbox("Pilot/user name", names, key="blt_check_user")
    st.text_input("Job or field", key="blt_check_job")
    st.text_input("County", key="blt_check_county")
    st.text_input("Chemical/product", key="blt_check_chemical")
    st.text_input("EPA registration number (optional)", key="blt_check_epa_reg")
    month_col, year_col = st.columns(2)
    with month_col:
        st.selectbox(
            "Application month",
            BLT_CHECK_MONTHS,
            key="blt_check_month",
        )
    with year_col:
        st.number_input(
            "Application year",
            min_value=2020,
            max_value=2100,
            step=1,
            key="blt_check_year",
        )
    st.radio("Result", BLT_CHECK_RESULTS, key="blt_check_result")
    st.text_area("Result notes (optional)", key="blt_check_notes")
    if st.button("Save BLT check", key="blt_check_save", use_container_width=True, type="primary"):
        user = _cell(st.session_state.get("blt_check_user"))
        if not user:
            st.error("Choose a pilot or user name.")
        else:
            when = datetime.now(ZoneInfo("America/Los_Angeles"))
            pdf_value, pdf_notice = store_blt_check_pdf(
                st.session_state.get("blt_check_pdf"),
                when,
                st.session_state.get("blt_check_county"),
                st.session_state.get("blt_check_chemical"),
                st.session_state.get("blt_check_job"),
            )
            record = build_blt_check_record(
                user=user,
                job=st.session_state.get("blt_check_job"),
                county=st.session_state.get("blt_check_county"),
                chemical=st.session_state.get("blt_check_chemical"),
                epa_reg=st.session_state.get("blt_check_epa_reg"),
                application_month=blt_check_application_month(
                    st.session_state.get("blt_check_month"),
                    st.session_state.get("blt_check_year"),
                ),
                result=st.session_state.get("blt_check_result"),
                notes=st.session_state.get("blt_check_notes"),
                pdf_name=pdf_value,
                when=when,
            )
            try:
                where = save_blt_check_record(record)
                clear_blt_checks_cache()
                st.success("Saved to " + where + ".")
                if pdf_notice:
                    st.warning(pdf_notice)
                elif pdf_value.startswith("http"):
                    st.caption("Drive file: " + pdf_value)
                elif pdf_value:
                    st.caption("Recorded PDF filename: " + pdf_value)
            except Exception as exc:
                st.error("Could not save this BLT check to Google Sheets.")
                st.caption("Save error: " + type(exc).__name__ + ": " + str(exc))
    show_saved_blt_checks()


def _write_equipment_rows(ws, rows):
    """Replace this tab's values only (never other worksheets)."""
    values = [EQUIPMENT_COLUMNS] + [list(r) for r in rows]
    if hasattr(ws, "clear"):
        ws.clear()
    if hasattr(ws, "update"):
        ws.update("A1", values, value_input_option="RAW")
        return
    # Test doubles that only implement append_row / a rows list.
    if hasattr(ws, "rows"):
        ws.rows = values
        if hasattr(ws, "writes"):
            ws.writes.append(("replace", values))
        return
    for row in values:
        ws.append_row(row, value_input_option="RAW")


def ensure_equipment_worksheet(spreadsheet):
    """Create the Equipment tab, or replace a leftover placeholder seed, with Ron's list."""
    ws, created, skip = begin_ensure_worksheet(spreadsheet, EQUIPMENT_SHEET_TITLE)
    if skip:
        return ws, created

    ws = _worksheet_or_none(spreadsheet, EQUIPMENT_SHEET_TITLE)
    created = False
    official = official_equipment_rows()
    if ws is None:
        ws = spreadsheet.add_worksheet(title=EQUIPMENT_SHEET_TITLE, rows=50, cols=len(EQUIPMENT_COLUMNS))
        _write_equipment_rows(ws, official)
        created = True
    else:
        records = records_from_worksheet(ws, EQUIPMENT_COLUMNS)
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header or not records or is_placeholder_equipment_seed(records):
            _write_equipment_rows(ws, official)
            created = not records
        else:
            ensure_equipment_info_columns(ws)
    finish_ensure_worksheet(spreadsheet, EQUIPMENT_SHEET_TITLE, ws)
    return ws, created


def _worksheet_column_count(ws):
    """Grid width in columns. Falls back to the header length when col_count is absent."""
    count = getattr(ws, "col_count", None)
    if isinstance(count, int) and count > 0:
        return count
    try:
        header = sheet_row_values(ws, 1)
    except Exception:
        return 0
    return len(header or [])


def _ensure_worksheet_width(ws, columns_needed):
    """Grow the tab before a header write past its columnCount.

    Google Sheets answers update_cell past the grid with
    APIError 400 'exceeds grid limits'. The live Squawks tab was created
    13 columns wide, so the new Risk header in column N has to widen it first.
    """
    columns_needed = int(columns_needed or 0)
    if columns_needed <= 0 or ws is None:
        return
    current = _worksheet_column_count(ws)
    if current >= columns_needed:
        return
    grow = columns_needed - current
    if hasattr(ws, "add_cols"):
        ws.add_cols(grow)
        if not isinstance(getattr(ws, "col_count", None), int) or ws.col_count < columns_needed:
            try:
                ws.col_count = columns_needed
            except Exception:
                pass
        return
    if hasattr(ws, "resize"):
        rows = getattr(ws, "row_count", None)
        if isinstance(rows, int) and rows > 0:
            ws.resize(rows=rows, cols=columns_needed)
        else:
            ws.resize(cols=columns_needed)


def ensure_equipment_info_columns(ws):
    """Add any missing info-column headers on the right; do not invent or overwrite values."""
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        return False
    missing = [col for col in EQUIPMENT_COLUMNS if col not in header]
    if not missing:
        return False
    start = len(header) + 1
    _ensure_worksheet_width(ws, start + len(missing) - 1)
    for offset, col in enumerate(missing):
        ws.update_cell(1, start + offset, col)
    return True


def ensure_squawks_worksheet(spreadsheet):
    """Create the Squawks tab with a header only when the tab is missing or has no header."""
    ws, created, skip = begin_ensure_worksheet(spreadsheet, SQUAWKS_SHEET_TITLE)
    if skip:
        return ws, created

    ws = _worksheet_or_none(spreadsheet, SQUAWKS_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=SQUAWKS_SHEET_TITLE, rows=200, cols=len(SQUAWK_COLUMNS))
        ws.append_row(SQUAWK_COLUMNS, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(SQUAWK_COLUMNS, value_input_option="RAW")
            created = True
        else:
            missing = [col for col in SQUAWK_COLUMNS if col not in header]
            legacy = [col for col in SQUAWK_COLUMNS if col not in ("Squawk ID", "Date", "Risk", "Action")]
            if missing and all(col in header for col in legacy):
                start = len(header) + 1
                _ensure_worksheet_width(ws, start + len(missing) - 1)
                for offset, col in enumerate(missing):
                    ws.update_cell(1, start + offset, col)
            elif header != SQUAWK_COLUMNS:
                raise RuntimeError("Squawks worksheet headers do not match this app; check the live sheet")
    finish_ensure_worksheet(spreadsheet, SQUAWKS_SHEET_TITLE, ws)
    return ws, created


def load_equipment_records(spreadsheet=None):
    return load_records_with_ensure(EQUIPMENT_SHEET_TITLE, EQUIPMENT_COLUMNS, ensure_equipment_worksheet, spreadsheet)


def load_equipment_records_readonly(spreadsheet=None):
    """Read the Equipment tab without creating it or adding columns."""
    return load_records_readonly(EQUIPMENT_SHEET_TITLE, EQUIPMENT_COLUMNS, spreadsheet=spreadsheet)


def receipts_equipment_choices():
    """Active equipment names in Equipment-page order, for the receipts Equipment list."""
    try:
        records = load_equipment_records_readonly()
    except Exception:
        records = []
    return employee_receipts.equipment_names_from_records(
        records, is_active=is_active_equipment, fallback=list(OFFICIAL_EQUIPMENT_NAMES),
    )


def receipts_aircraft_choices():
    """Tails a receipt can be charged to.

    flight_time.FLIGHT_AIRCRAFT is the list of tails a pilot can pick.
    Weight-and-balance registrations are added when they are not already
    there. A tail removed from both lists, such as N911WF, is not offered.
    """
    names = list(flight_time.FLIGHT_AIRCRAFT)
    for data in AIRCRAFT_DATA.values():
        names.append(data.get("registration"))
    return employee_receipts.receipt_aircraft_names(names)


def load_squawk_records(spreadsheet=None):
    return load_records_with_ensure(SQUAWKS_SHEET_TITLE, SQUAWK_COLUMNS, ensure_squawks_worksheet, spreadsheet)


def build_squawk_record(unit, reported_by, when, category, severity, description, odometer="", risk=""):
    description = _cell(description)
    reported_by = _cell(reported_by)
    if not description:
        raise ValueError("A squawk description is required")
    if not reported_by:
        raise ValueError("Reported By is required")
    if category and category not in SQUAWK_CATEGORIES:
        raise ValueError("Select a squawk category")
    risk = _cell(risk)
    severity = _cell(severity)
    if risk:
        risk = squawk_status.canonical_level(risk)
        if risk not in SQUAWK_RISKS:
            raise ValueError("Pick a risk level: Blue, Yellow, or Red.")
        severity = SQUAWK_RISK_SEVERITY[risk]
    elif severity not in SQUAWK_SEVERITIES:
        raise ValueError("Select a squawk severity")
    else:
        risk = SQUAWK_SEVERITY_RISK[severity]
    stamp = when.strftime("%Y-%m-%d %H:%M:%S")
    day = stamp[:10]
    return {
        "Timestamp": stamp,
        "Unit ID": _cell(unit.get("Unit ID")),
        "Equipment Name": _cell(unit.get("Name")),
        "Type": _cell(unit.get("Type")),
        "Reported By": reported_by,
        "Category": _cell(category),
        "Severity": severity,
        "Description": description,
        "Odometer/Hours": _cell(odometer),
        "Status": STATUS_OPEN,
        "Resolved Date": "",
        "Resolved By": "",
        "Notes": "",
        "Squawk ID": "ESQ-" + uuid.uuid4().hex[:12],
        "Date": day,
        "Risk": risk,
        "Action": "Report",
    }


def save_squawk_record(record, spreadsheet=None):
    """Append one squawk to the Squawks tab only. Never writes the FRAT worksheet."""
    ws, _created = ensure_squawks_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)] or list(SQUAWK_COLUMNS)
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(SQUAWKS_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Squawks)"


def _follow_up_squawk(current, when, action):
    """Copy the current row onto a new timestamp. The older row is left as it was."""
    row = {col: _cell((current or {}).get(col)) for col in SQUAWK_COLUMNS}
    row["Squawk ID"] = squawk_identity(current)
    row["Timestamp"] = when.strftime("%Y-%m-%d %H:%M:%S")
    row["Action"] = action
    stored = equipment_squawk_risk(current)
    if stored:
        row["Risk"] = stored
        row["Severity"] = SQUAWK_RISK_SEVERITY.get(stored, row.get("Severity", ""))
    return row


def change_equipment_squawk_risk(current, risk, when=None, spreadsheet=None):
    """Append a row with a new risk. Newest row wins."""
    if not is_open_squawk(current):
        raise ValueError("That squawk is already closed.")
    risk = squawk_status.canonical_level(risk)
    if risk not in SQUAWK_RISKS:
        raise ValueError("Pick a risk level: Blue, Yellow, or Red.")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    row = _follow_up_squawk(current, when, "Risk")
    row["Risk"] = risk
    row["Severity"] = SQUAWK_RISK_SEVERITY[risk]
    row["Status"] = STATUS_OPEN
    row["Resolved Date"] = ""
    row["Resolved By"] = ""
    row["Notes"] = ""
    save_squawk_record(row, spreadsheet)
    return row


def resolve_squawk(timestamp, unit_id, resolved_by, notes="", when=None, spreadsheet=None, resolved_date=None):
    """Append a row that closes the matching open squawk. The older row stays."""
    resolved_by = _cell(resolved_by)
    if not resolved_by:
        raise ValueError("Resolved By is required")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    spreadsheet = spreadsheet or _gsheets_spreadsheet()
    ws, _created = ensure_squawks_worksheet(spreadsheet)
    values = sheet_all_values(ws)
    if not values:
        raise RuntimeError("Squawks worksheet has no header")
    records = records_from_values(values, SQUAWK_COLUMNS)
    stamp = _cell(timestamp)
    unit_id = _cell(unit_id)
    match = None
    for record in current_equipment_squawks(records):
        if not is_open_squawk(record):
            continue
        if _cell(record.get("Unit ID")) != unit_id:
            continue
        if _cell(record.get("Timestamp")) == stamp or squawk_identity(record) == stamp:
            match = record
            break
    if match is None:
        raise RuntimeError("Could not find that open squawk on the Squawks tab")
    row = _follow_up_squawk(match, when, "Resolve")
    day = resolved_date or when
    if hasattr(day, "strftime"):
        row["Resolved Date"] = day.strftime("%Y-%m-%d") if not hasattr(day, "hour") else day.strftime("%Y-%m-%d %H:%M:%S")
    else:
        row["Resolved Date"] = _cell(day)
    row["Status"] = STATUS_RESOLVED
    row["Resolved By"] = resolved_by
    row["Notes"] = _cell(notes)
    row["Risk"] = equipment_squawk_risk(match)
    save_squawk_record(row, spreadsheet)
    return True


def update_equipment_record(unit_id, fields, spreadsheet=None):
    """Update only this unit's data row on the Equipment tab.

    Finds the row by Unit ID and writes values to matching columns by header
    name. Never writes the FRAT (Sheet1) or Squawks tabs, never changes the
    header row, and never changes Unit ID or Name.
    """
    unit_id = _cell(unit_id)
    if not unit_id:
        raise ValueError("Unit ID is required")
    allowed = set(EQUIPMENT_EDIT_COLUMNS)
    incoming = fields or {}
    updates = {}
    for col, value in incoming.items():
        if col in ("Unit ID", "Name"):
            continue
        if col not in allowed:
            continue
        if col in (REGISTRATION_EXPIRE_COL, ANNUAL_MAINT_COL, TONNAGE_EXPIRE_COL):
            updates[col] = format_equipment_date(value)
        else:
            updates[col] = _cell(value)
    if not updates:
        raise ValueError("No editable equipment fields to save")
    spreadsheet = spreadsheet or _gsheets_spreadsheet()
    ws = _worksheet_or_none(spreadsheet, EQUIPMENT_SHEET_TITLE)
    if ws is None:
        raise RuntimeError("Equipment worksheet not found")
    values = sheet_all_values(ws)
    if not values:
        raise RuntimeError("Equipment worksheet has no header")
    header = [_cell(c) for c in values[0]]
    try:
        unit_idx = header.index("Unit ID")
    except ValueError as exc:
        raise RuntimeError("Equipment worksheet is missing the Unit ID column") from exc
    for row_number, row in enumerate(values[1:], start=2):
        row_id = _cell(row[unit_idx]) if unit_idx < len(row) else ""
        if row_id != unit_id:
            continue
        for col_name, value in updates.items():
            if col_name not in header:
                # Do not invent columns or touch the header row.
                continue
            col_number = header.index(col_name) + 1
            ws.update_cell(row_number, col_number, value)
        clear_sheet_records_cache(EQUIPMENT_SHEET_TITLE, spreadsheet=spreadsheet)
        return True
    raise RuntimeError("Could not find that unit on the Equipment tab")


def safety_meeting_columns():
    """Header for the Safety Meetings tab. New checklist items append as Done/Note pairs."""
    cols = ["Timestamp", "Meeting Date", "Recorded By", "Attendees"]
    for item in SAFETY_MEETING_ITEMS:
        cols.append(item + " Done")
        cols.append(item + " Note")
    cols.append("Discussion Notes")
    return cols


def _safety_item_key(item):
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in item).strip("_")


def ensure_safety_meetings_worksheet(spreadsheet):
    """Create the Safety Meetings tab with a header when it is missing.

    Existing headers are left in place; any newly added item columns are
    appended on the right. Never writes FRAT, Squawks, or Equipment.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, SAFETY_MEETINGS_SHEET_TITLE)
    if skip:
        return ws, created

    cols = safety_meeting_columns()
    ws = _worksheet_or_none(spreadsheet, SAFETY_MEETINGS_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=SAFETY_MEETINGS_SHEET_TITLE, rows=200, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
        else:
            missing = [col for col in cols if col not in header]
            if missing:
                start = len(header) + 1
                _ensure_worksheet_width(ws, start + len(missing) - 1)
                for offset, col in enumerate(missing):
                    ws.update_cell(1, start + offset, col)
    finish_ensure_worksheet(spreadsheet, SAFETY_MEETINGS_SHEET_TITLE, ws)
    return ws, created


def load_safety_meeting_records(spreadsheet=None):
    return load_records_with_ensure(SAFETY_MEETINGS_SHEET_TITLE, safety_meeting_columns, ensure_safety_meetings_worksheet, spreadsheet)


def format_safety_meeting_attendees(selected, other=""):
    """Checked names in list order, then any Other attendees, as a comma-separated string."""
    selected_set = {_cell(name) for name in (selected or [])}
    names = [name for name in SAFETY_MEETING_ATTENDEES if name in selected_set]
    other_text = _cell(other)
    if other_text:
        names.append(other_text)
    return ", ".join(names)


def build_safety_meeting_record(meeting_date, recorded_by, attendees, item_states, discussion, when=None):
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    record = {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Meeting Date": format_equipment_date(meeting_date),
        "Recorded By": _cell(recorded_by),
        "Attendees": _cell(attendees),
        "Discussion Notes": _cell(discussion),
    }
    states = item_states or {}
    for item in SAFETY_MEETING_ITEMS:
        state = states.get(item) or {}
        done = state.get("done")
        if done in (True, "Yes", "yes", "Y", "y", "1", "true", "True"):
            record[item + " Done"] = "Yes"
        else:
            record[item + " Done"] = ""
        record[item + " Note"] = _cell(state.get("note"))
    return record


def save_safety_meeting_record(record, spreadsheet=None):
    """Append one meeting to the Safety Meetings tab only."""
    ws, _created = ensure_safety_meetings_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Safety Meetings worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(SAFETY_MEETINGS_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Safety Meetings)"


def update_safety_meeting_discussion(timestamp, notes, spreadsheet=None, meeting_date=None):
    """Replace Discussion Notes on the matching meeting row only. Never other tabs."""
    timestamp = _cell(timestamp)
    meeting_date = _cell(meeting_date)
    if not timestamp:
        raise ValueError("Timestamp is required")
    ws, _created = ensure_safety_meetings_worksheet(spreadsheet or _gsheets_spreadsheet())
    values = sheet_all_values(ws)
    if not values:
        raise RuntimeError("Safety Meetings worksheet has no header")
    header = [_cell(c) for c in values[0]]
    try:
        ts_idx = header.index("Timestamp")
        notes_col = header.index("Discussion Notes") + 1
    except ValueError as exc:
        raise RuntimeError("Safety Meetings worksheet is missing required columns") from exc
    date_idx = header.index("Meeting Date") if "Meeting Date" in header else None
    matches = []
    for row_number, row in enumerate(values[1:], start=2):
        row_ts = _cell(row[ts_idx]) if ts_idx < len(row) else ""
        if row_ts != timestamp:
            continue
        if meeting_date and date_idx is not None:
            row_date = _cell(row[date_idx]) if date_idx < len(row) else ""
            if row_date != meeting_date:
                continue
        matches.append(row_number)
    if not matches:
        raise RuntimeError("Could not find that meeting on the Safety Meetings tab")
    ws.update_cell(matches[-1], notes_col, _cell(notes))
    clear_sheet_records_cache(SAFETY_MEETINGS_SHEET_TITLE, spreadsheet=spreadsheet)
    return True


def safety_meeting_identity(record):
    """Stable widget/id key for one saved meeting row."""
    parts = [
        _cell((record or {}).get("Timestamp")),
        _cell((record or {}).get("Meeting Date")),
        _cell((record or {}).get("Recorded By")),
        _cell((record or {}).get("Attendees")),
    ]
    return _safety_item_key("|".join(parts)) or "meeting"


def _safety_meeting_sort_key(record):
    """Sort by timestamp, then Meeting Date, so two saves in the same second stay ordered."""
    text_value = _cell(record.get("Timestamp"))
    stamp_dt = datetime.min
    if text_value:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
            try:
                stamp_dt = datetime.strptime(text_value, fmt)
                break
            except ValueError:
                continue
        else:
            stamp = parse_equipment_date(text_value[:10])
            if stamp is not None:
                stamp_dt = datetime(stamp.year, stamp.month, stamp.day)
    meeting = parse_equipment_date(record.get("Meeting Date"))
    if meeting is not None:
        meeting_dt = datetime(meeting.year, meeting.month, meeting.day)
    else:
        meeting_dt = datetime.min
    return (stamp_dt, meeting_dt)



SAFETY_MEETING_VIEW = "View meetings"
SAFETY_MEETING_RECORD = "Record a meeting"


def safety_meeting_entry_date(record):
    """Meeting Date as a date, or None if it is blank or unparseable."""
    return parse_equipment_date((record or {}).get("Meeting Date"))


def load_safety_meeting_records_readonly(spreadsheet=None, retry=True):
    """Read the Safety Meetings tab without creating or changing it."""
    attempts = SHEETS_RETRY_ATTEMPTS if retry else 1
    return load_records_readonly(
        SAFETY_MEETINGS_SHEET_TITLE,
        safety_meeting_columns,
        spreadsheet=spreadsheet,
        attempts=attempts,
    )


def safety_meeting_months_with_entries(meetings, year):
    months = set()
    for record in meetings or []:
        entry = safety_meeting_entry_date(record)
        if entry is not None and entry.year == int(year):
            months.add(entry.month)
    return months


def safety_meeting_month_status(year, month, meetings, today=None):
    """'ok' if that month has a saved meeting, 'expired' if a past or current month does not, None if future."""
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    year = int(year)
    month = int(month)
    if month in safety_meeting_months_with_entries(meetings, year):
        return "ok"
    if year > today.year or (year == today.year and month > today.month):
        return None
    return "expired"


def current_month_has_safety_meeting(meetings, today=None):
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    return safety_meeting_month_status(today.year, today.month, meetings, today=today) == "ok"


def safety_meeting_header_color(meetings, today=None):
    """Green if this Pacific month has a meeting, red if not."""
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    status = safety_meeting_month_status(today.year, today.month, meetings, today=today)
    return DATE_STATUS_COLORS[status]


def safety_meeting_month_strip_markup(year, meetings, today=None):
    """Phone-friendly Jan–Dec status strip: green has a meeting, red missing, gray future."""
    import calendar
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    parts = [
        '<div class="safety-month-strip" style="display:flex;flex-wrap:wrap;gap:0.35rem;'
        'margin:0.4rem 0 0.7rem 0;">'
    ]
    for month in range(1, 13):
        status = safety_meeting_month_status(year, month, meetings, today=today)
        color = DATE_STATUS_COLORS[status]
        label = calendar.month_abbr[month]
        parts.append(
            '<span style="background:' + color + ';color:#fff;padding:0.3rem 0.5rem;'
            'border-radius:6px;font-weight:600;font-size:0.85rem;line-height:1.2;">'
            + label + "</span>"
        )
    parts.append("</div>")
    return "".join(parts)


def apply_monthly_safety_header_style(spreadsheet=None, today=None):
    """Color the Monthly Safety Meeting header button from the current Pacific month."""
    try:
        meetings = load_safety_meeting_records_readonly(spreadsheet, retry=False)
        color = safety_meeting_header_color(meetings, today=today)
    except Exception:
        return None
    css = (
        "<style>"
        ".st-key-nav_monthly_safety button,"
        ".st-key-nav_monthly_safety button[data-baseweb='button'][kind='primary'],"
        "[data-testid='stMainBlockContainer'] [data-testid='stHorizontalBlock']:has(img) "
        ".st-key-nav_monthly_safety button{"
        "background-color:" + color + " !important;"
        "color:#ffffff !important;"
        "border-color:" + color + " !important;"
        "}"
        "</style>"
    )
    st.markdown(css, unsafe_allow_html=True)
    return color



def parse_safety_meeting_attendees(attendees):
    """Split the stored Attendees string into checked names and Other attendees."""
    parts = [p.strip() for p in _cell(attendees).split(",") if p.strip()]
    known = set(SAFETY_MEETING_ATTENDEES)
    checked = [name for name in SAFETY_MEETING_ATTENDEES if name in parts]
    other = ", ".join(part for part in parts if part not in known)
    return checked, other


def safety_meeting_item_done(record, item):
    return _cell((record or {}).get(item + " Done")).lower() in {"yes", "y", "true", "1"}


def filter_safety_meetings(meetings, year=None, month=None):
    """Meetings for an optional year and month, newest first."""
    rows = []
    for record in meetings or []:
        entry = safety_meeting_entry_date(record)
        if year is not None and (entry is None or entry.year != int(year)):
            continue
        if month is not None and (entry is None or entry.month != int(month)):
            continue
        rows.append(record)
    return sorted(rows, key=_safety_meeting_sort_key, reverse=True)


def safety_meeting_years(meetings):
    years = {entry.year for entry in (safety_meeting_entry_date(m) for m in meetings or []) if entry}
    return sorted(years, reverse=True)


def safety_meeting_months_for_year(meetings, year):
    months = {
        entry.month
        for entry in (safety_meeting_entry_date(m) for m in meetings or [])
        if entry and year is not None and entry.year == int(year)
    }
    return sorted(months)


def safety_meeting_option_label(record, include_time=False):
    date_text = _cell((record or {}).get("Meeting Date")) or "Meeting"
    recorded = _cell((record or {}).get("Recorded By"))
    label = date_text
    if recorded:
        label += " — " + recorded
    if include_time:
        stamp = _cell((record or {}).get("Timestamp"))
        if stamp:
            label += " (" + stamp + ")"
    return label


def safety_meeting_pdf_filename(record):
    date_text = _cell((record or {}).get("Meeting Date")) or "meeting"
    return "CVH_Monthly_Safety_Meeting_" + date_text + ".pdf"


def safety_meeting_report_logo_path():
    """Prefer Ron's invoice flag logo, then the copy bundled with the app."""
    from pathlib import Path
    here = Path(__file__).resolve().parent if "__file__" in globals() else Path(".")
    candidates = [
        Path("/workspace/invoices/logo/flaglogo.png"),
        here / "flaglogo_report.png",
        Path("flaglogo_report.png"),
        here / "flaglogo.png",
        Path("flaglogo.png"),
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def build_safety_meeting_pdf(record, logo_path=None):
    """One-page letter PDF of a saved meeting, in the flag-logo report style."""
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    def _esc(value, newlines=False):
        text = _cell(value)
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if newlines:
            text = text.replace('\n', "<br/>")
        return text

    logo_path = logo_path if logo_path is not None else safety_meeting_report_logo_path()
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter,
        leftMargin=0.7 * inch, rightMargin=0.7 * inch,
        topMargin=0.55 * inch, bottomMargin=0.55 * inch,
        title="Monthly Safety Meeting",
        author="Central Valley Helicopters",
    )
    ss = getSampleStyleSheet()
    company = ParagraphStyle(
        "co", parent=ss["Normal"], fontSize=9, leading=11, alignment=TA_LEFT,
        textColor=colors.HexColor("#222222"),
    )
    company_sm = ParagraphStyle("cosm", parent=company, fontSize=8, leading=10, textColor=colors.HexColor("#333333"))
    title_style = ParagraphStyle(
        "t", parent=ss["Title"], fontSize=15, leading=18, spaceAfter=2, spaceBefore=4, alignment=TA_LEFT,
    )
    heading = ParagraphStyle("h", parent=ss["Heading2"], fontSize=11, leading=14, spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("n", parent=ss["Normal"], fontSize=9, leading=12)
    small = ParagraphStyle("c", parent=body, fontSize=8.5, leading=11)
    story = []

    logo_flow = None
    if logo_path:
        try:
            logo_flow = Image(logo_path, width=1.25 * inch, height=1.25 * inch * 214 / 320)
        except Exception:
            logo_flow = None
    company_lines = [
        Paragraph("<b>Cline Air Services LLC dba Central Valley Helicopters</b>", company),
        Paragraph("891 Prater Rd, Ellensburg, WA 98926", company_sm),
        Paragraph("Phone: (509) 968-9300", company_sm),
        Paragraph("Email: cvh@centralvalleyheli.com", company_sm),
    ]
    company_block = Table([[line] for line in company_lines], colWidths=[5.8 * inch])
    company_block.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    if logo_flow is not None:
        head = Table([[logo_flow, company_block]], colWidths=[1.4 * inch, 5.8 * inch])
        head.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(head)
    else:
        for line in company_lines:
            story.append(line)
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"), spaceBefore=2, spaceAfter=8))
    story.append(Paragraph("Monthly Safety Meeting", title_style))

    date_text = _cell(record.get("Meeting Date")) or "—"
    recorded = _cell(record.get("Recorded By")) or "—"
    story.append(Paragraph("<b>Meeting Date:</b> " + _esc(date_text), body))
    story.append(Paragraph("<b>Recorded By:</b> " + _esc(recorded), body))

    story.append(Paragraph("Checklist", heading))
    rows = [[
        Paragraph("<b>Item</b>", small),
        Paragraph("<b>Status</b>", small),
        Paragraph("<b>Note</b>", small),
    ]]
    for item in SAFETY_MEETING_ITEMS:
        done = safety_meeting_item_done(record, item)
        status = "Done / Reviewed" if done else "Not reviewed"
        note = _cell(record.get(item + " Note")) or "—"
        rows.append([
            Paragraph(_esc(item), small),
            Paragraph(_esc(status), small),
            Paragraph(_esc(note, newlines=True), small),
        ])
    table = Table(rows, colWidths=[2.7 * inch, 1.5 * inch, 3.0 * inch])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    story.append(Paragraph("Attendees", heading))
    checked, other = parse_safety_meeting_attendees(record.get("Attendees"))
    if checked:
        story.append(Paragraph(_esc(", ".join(checked)), body))
    else:
        story.append(Paragraph("None of the listed names were checked.", body))
    story.append(Paragraph("<b>Other attendees:</b> " + (_esc(other) if other else "—"), body))

    story.append(Paragraph("Meeting Discussion", heading))
    discussion = _cell(record.get("Discussion Notes"))
    story.append(Paragraph(_esc(discussion, newlines=True) if discussion else "—", body))

    doc.build(story)
    return buf.getvalue()


def show_safety_meetings_page():
    """Monthly Safety Meeting form and a phone-friendly viewer of saved meetings."""
    st.title("Monthly Safety Meeting")
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        spreadsheet = _gsheets_spreadsheet()
        meetings = load_safety_meeting_records(spreadsheet)
    except Exception as exc:
        st.error("Could not load safety meetings: " + friendly_sheets_error_message(exc))
        return

    if st.session_state.get("safety_meeting_saved"):
        st.success(st.session_state.pop("safety_meeting_saved"))
    if st.session_state.get("safety_meeting_notes_saved"):
        st.success(st.session_state.pop("safety_meeting_notes_saved"))

    if st.session_state.pop("safety_go_to_view", False):
        st.session_state.safety_mode = SAFETY_MEETING_VIEW
        st.session_state.safety_view_reset_to_newest = True
    if "safety_mode" not in st.session_state:
        st.session_state.safety_mode = SAFETY_MEETING_VIEW if meetings else SAFETY_MEETING_RECORD
    st.radio(
        "Page",
        [SAFETY_MEETING_VIEW, SAFETY_MEETING_RECORD],
        horizontal=True,
        key="safety_mode",
    )

    if st.session_state.safety_mode == SAFETY_MEETING_VIEW:
        _show_safety_meeting_viewer(meetings, spreadsheet)
        return

    gen = int(st.session_state.get("safety_form_gen") or 0)
    st.date_input("Meeting Date", value=today, format="YYYY-MM-DD", key=f"safety_date_{gen}")
    recorded_options = [""] + list(REPORTERS)
    st.selectbox("Recorded By (optional)", recorded_options, key=f"safety_recorded_by_{gen}")
    st.markdown("**Attendees**")
    for name in SAFETY_MEETING_ATTENDEES:
        st.checkbox(name, key=f"safety_attendee_{_safety_item_key(name)}_{gen}")
    st.text_input("Other attendees (optional)", key=f"safety_attendees_other_{gen}")

    st.subheader("Checklist")
    st.caption("Check Done / Reviewed and add a short note if needed.")
    for item in SAFETY_MEETING_ITEMS:
        slug = _safety_item_key(item)
        st.markdown("**" + item + "**")
        st.checkbox("Done / Reviewed", key=f"safety_done_{slug}_{gen}")
        st.text_input("Note (optional)", key=f"safety_note_{slug}_{gen}", label_visibility="visible")

    st.subheader("Meeting Discussion")
    st.text_area("Discussion notes for this meeting", key=f"safety_discussion_{gen}", height=180)

    if st.button("Save meeting", type="primary", key=f"safety_save_{gen}", use_container_width=True):
        item_states = {}
        for item in SAFETY_MEETING_ITEMS:
            slug = _safety_item_key(item)
            item_states[item] = {
                "done": bool(st.session_state.get(f"safety_done_{slug}_{gen}")),
                "note": st.session_state.get(f"safety_note_{slug}_{gen}", ""),
            }
        selected_attendees = [
            name for name in SAFETY_MEETING_ATTENDEES
            if st.session_state.get(f"safety_attendee_{_safety_item_key(name)}_{gen}")
        ]
        attendees = format_safety_meeting_attendees(
            selected_attendees,
            st.session_state.get(f"safety_attendees_other_{gen}", ""),
        )
        record = build_safety_meeting_record(
            st.session_state.get(f"safety_date_{gen}"),
            st.session_state.get(f"safety_recorded_by_{gen}", ""),
            attendees,
            item_states,
            st.session_state.get(f"safety_discussion_{gen}", ""),
        )
        try:
            save_safety_meeting_record(record, spreadsheet=spreadsheet)
        except Exception as exc:
            st.error(f"Could not save the safety meeting: {exc}")
        else:
            st.session_state.safety_meeting_saved = (
                "Saved safety meeting for " + (record.get("Meeting Date") or "today") + "."
            )
            st.session_state.safety_form_gen = gen + 1
            st.session_state.safety_go_to_view = True
            st.rerun()


def _show_safety_meeting_viewer(meetings, spreadsheet):
    """Read-only viewer of saved Safety Meetings rows, with optional discussion edit and PDF."""
    import calendar
    st.subheader("View saved meetings")
    st.caption("Read from the Safety Meetings tab. Newest meetings are listed first.")
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if not meetings:
        st.info("No meetings recorded yet.")
        st.caption("Green = meeting recorded. Red = no meeting yet. Gray = future month.")
        st.markdown(safety_meeting_month_strip_markup(today.year, meetings, today=today), unsafe_allow_html=True)
        return

    years = safety_meeting_years(meetings)
    newest = filter_safety_meetings(meetings)[0]
    newest_date = safety_meeting_entry_date(newest)
    if not years:
        st.info("No meetings recorded yet.")
        return
    view_gen = int(st.session_state.get("safety_view_gen") or 0)
    if st.session_state.pop("safety_view_reset_to_newest", False) and newest_date:
        view_gen += 1
        st.session_state.safety_view_gen = view_gen
        default_year = newest_date.year
        default_month = newest_date.month
    else:
        default_year = st.session_state.get("safety_view_year_" + str(view_gen), newest_date.year if newest_date else years[0])
        default_month = st.session_state.get("safety_view_month_" + str(view_gen))
    if default_year not in years:
        default_year = years[0]
    year = st.selectbox("Year", years, index=years.index(default_year), key="safety_view_year_" + str(view_gen))
    st.caption("Green = meeting recorded. Red = no meeting yet. Gray = future month.")
    st.markdown(safety_meeting_month_strip_markup(year, meetings, today=today), unsafe_allow_html=True)
    months = safety_meeting_months_for_year(meetings, year)
    if not months:
        st.info("No meetings recorded in " + str(year) + ".")
        return
    if default_month not in months:
        default_month = newest_date.month if newest_date and newest_date.year == year and newest_date.month in months else months[-1]
    month = st.selectbox(
        "Month", months,
        index=months.index(default_month),
        format_func=lambda value: calendar.month_name[value],
        key="safety_view_month_" + str(view_gen),
    )
    filtered = filter_safety_meetings(meetings, year=year, month=month)
    if not filtered:
        st.info("No meetings recorded in " + calendar.month_name[month] + " " + str(year) + ".")
        return
    date_counts = {}
    for record in filtered:
        date_text = _cell(record.get("Meeting Date"))
        date_counts[date_text] = date_counts.get(date_text, 0) + 1
    labels = [
        safety_meeting_option_label(record, include_time=date_counts.get(_cell(record.get("Meeting Date")), 0) > 1)
        for record in filtered
    ]
    pick_key = "safety_view_pick_" + str(view_gen) + "_" + str(year) + "_" + str(month)
    if st.session_state.get(pick_key) not in labels:
        st.session_state.pop(pick_key, None)
    chosen = st.selectbox("Meeting", labels, key=pick_key)
    selected = filtered[labels.index(chosen)]

    meeting_date = _cell(selected.get("Meeting Date")) or "—"
    st.markdown("**Meeting Date:** " + meeting_date)
    recorded = _cell(selected.get("Recorded By"))
    if recorded:
        st.markdown("**Recorded By:** " + recorded)

    st.markdown("**Checklist**")
    for item in SAFETY_MEETING_ITEMS:
        done = safety_meeting_item_done(selected, item)
        note = _cell(selected.get(item + " Note"))
        line = "**" + item + ":** " + ("Done / Reviewed" if done else "Not reviewed")
        if note:
            line = line + " — " + note
        st.markdown(line)

    st.markdown("**Attendees**")
    checked, other = parse_safety_meeting_attendees(selected.get("Attendees"))
    if checked:
        for name in checked:
            st.markdown("✓ " + name)
    else:
        st.caption("None of the listed names were checked.")
    st.markdown("**Other attendees:** " + (other if other else "—"))

    st.markdown("**Meeting Discussion**")
    stamp = _cell(selected.get("Timestamp"))
    identity = safety_meeting_identity(selected)
    disc_key = "safety_past_disc_" + identity
    if disc_key not in st.session_state:
        st.session_state[disc_key] = _cell(selected.get("Discussion Notes"))
    st.text_area("Discussion Notes", key=disc_key, height=140)
    if st.button("Save discussion notes", key="safety_past_save_" + identity, use_container_width=True):
        try:
            update_safety_meeting_discussion(
                stamp, st.session_state.get(disc_key, ""), spreadsheet=spreadsheet, meeting_date=meeting_date,
            )
        except Exception as exc:
            st.error(f"Could not update discussion notes: {exc}")
        else:
            st.session_state.safety_meeting_notes_saved = "Updated discussion notes for " + meeting_date + "."
            st.rerun()

    try:
        pdf_bytes = build_safety_meeting_pdf(selected)
    except Exception as exc:
        st.caption("PDF is unavailable right now.")
        st.warning("Could not build the meeting PDF: " + str(exc))
    else:
        import pdf_open
        pdf_open.show_pdf_download(pdf_bytes, safety_meeting_pdf_filename(selected), preview=False)



def yearly_item_group_names():
    return [name for name, _items in YEARLY_ITEM_GROUPS]


def yearly_item_sections(group):
    """Return [(heading or None, [item names...])] for display, in listed order."""
    wanted = _cell(group)
    sections = []
    for name, entries in YEARLY_ITEM_GROUPS:
        if name != wanted:
            continue
        current_heading = None
        current_items = []
        for entry in entries:
            if isinstance(entry, tuple) and len(entry) == 2 and isinstance(entry[1], (tuple, list)):
                if current_items:
                    sections.append((current_heading, current_items))
                    current_items = []
                sections.append((_cell(entry[0]) or None, [item for item in entry[1]]))
                current_heading = None
            else:
                current_items.append(entry)
        if current_items:
            sections.append((current_heading, current_items))
        return sections
    return []


def yearly_items_for_group(group):
    """Flat list of stored item names for a group, in listed order."""
    items = []
    for _heading, section_items in yearly_item_sections(group):
        items.extend(section_items)
    return items


def yearly_item_display_name(item, heading=None):
    """Under a subheading, show the short name when Item is 'Heading - Name'."""
    text = _cell(item)
    prefix = _cell(heading)
    if prefix and text.startswith(prefix + " - "):
        return text[len(prefix) + 3:]
    return text


def yearly_group_button_key(group):
    """Stable Streamlit/CSS key for a Yearly Items group button."""
    parts = []
    for ch in _cell(group):
        if ch.isalnum():
            parts.append(ch)
        elif not parts or parts[-1] != "_":
            parts.append("_")
    return "yearly_group_" + "".join(parts).strip("_")


def _yearly_item_widget_slug(group, item):
    def _slug(text):
        parts = []
        for ch in _cell(text):
            if ch.isalnum():
                parts.append(ch)
            elif not parts or parts[-1] != "_":
                parts.append("_")
        return "".join(parts).strip("_")
    return _slug(group) + "__" + _slug(item)


def ensure_yearly_items_worksheet(spreadsheet):
    """Create the Yearly Items tab with a header when it is missing.

    Never alters an existing header, and never writes FRAT or other tabs.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, YEARLY_ITEMS_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(YEARLY_ITEMS_COLUMNS)
    ws = _worksheet_or_none(spreadsheet, YEARLY_ITEMS_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=YEARLY_ITEMS_SHEET_TITLE, rows=200, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, YEARLY_ITEMS_SHEET_TITLE, ws)
    return ws, created


def load_yearly_item_records(spreadsheet=None):
    return load_records_with_ensure(YEARLY_ITEMS_SHEET_TITLE, YEARLY_ITEMS_COLUMNS, ensure_yearly_items_worksheet, spreadsheet)


def load_yearly_item_records_readonly(spreadsheet=None):
    """Read the Yearly Items tab without creating or changing it."""
    return load_records_readonly(YEARLY_ITEMS_SHEET_TITLE, YEARLY_ITEMS_COLUMNS, spreadsheet=spreadsheet)


def yearly_item_year_value(record):
    raw = _cell((record or {}).get("Year"))
    try:
        return int(raw)
    except (TypeError, ValueError):
        entry = parse_equipment_date((record or {}).get("Date Done"))
        return entry.year if entry is not None else None


def _yearly_item_sort_key(record):
    stamp = _cell((record or {}).get("Timestamp"))
    stamp_dt = datetime.min
    if stamp:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
            try:
                stamp_dt = datetime.strptime(stamp, fmt)
                break
            except ValueError:
                continue
    done = parse_equipment_date((record or {}).get("Date Done"))
    done_dt = datetime(done.year, done.month, done.day) if done is not None else datetime.min
    return (stamp_dt, done_dt)


def build_yearly_item_record(year, group, item, date_done, done_by, notes, when=None):
    try:
        year_n = int(year)
    except (TypeError, ValueError) as exc:
        raise ValueError("Year is required") from exc
    group = _cell(group)
    item = _cell(item)
    done_by = _cell(done_by)
    if not group or not item:
        raise ValueError("Group and Item are required")
    if not done_by:
        raise ValueError("Done By is required")
    date_text = format_equipment_date(date_done)
    if not date_text:
        raise ValueError("Date Done is required")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Year": str(year_n),
        "Group": group,
        "Item": item,
        "Date Done": date_text,
        "Done By": done_by,
        "Notes": _cell(notes),
    }


def save_yearly_item_record(record, spreadsheet=None):
    return save_yearly_item_records([record], spreadsheet=spreadsheet)


def save_yearly_item_records(records, spreadsheet=None):
    """Append Yearly Items rows in order. One ensure and one cache clear."""
    rows = list(records or [])
    if not rows:
        return "Google Sheets (Yearly Items)"
    ws, _created = ensure_yearly_items_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Yearly Items worksheet has no header")
    for record in rows:
        ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(YEARLY_ITEMS_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Yearly Items)"


def filter_yearly_items(records, year=None, group=None, item=None):
    rows = list(records or [])
    if year is not None:
        year_n = int(year)
        rows = [r for r in rows if yearly_item_year_value(r) == year_n]
    if group is not None:
        wanted = _cell(group)
        rows = [r for r in rows if _cell(r.get("Group")) == wanted]
    if item is not None:
        wanted = _cell(item)
        rows = [r for r in rows if _cell(r.get("Item")) == wanted]
    return rows


def latest_yearly_item_record(records, year, group, item):
    """Newest row for that year, group, and item. A same-second re-save wins."""
    rows = filter_yearly_items(records, year=year, group=group, item=item)
    if not rows:
        return None
    best = None
    best_key = None
    for row in rows:
        key = _yearly_item_sort_key(row)
        if best is None or key >= best_key:
            best = row
            best_key = key
    return best


def yearly_item_is_done(records, year, group, item):
    record = latest_yearly_item_record(records, year, group, item)
    if record is None:
        return False
    if _cell(group) == WSDA_INSPECTION_GROUP:
        return wsda_item_is_checked(record)
    return True


def yearly_item_status(records, year, group, item):
    """'ok' if the item was recorded for that year, 'expired' if not."""
    return "ok" if yearly_item_is_done(records, year, group, item) else "expired"


def yearly_group_status(records, year, group):
    """'ok' if every item in the group is done for that year, otherwise 'expired'."""
    items = yearly_items_for_group(group)
    if not items:
        return "expired"
    if all(yearly_item_is_done(records, year, group, item) for item in items):
        return "ok"
    return "expired"


def yearly_group_statuses(records, year):
    return {name: yearly_group_status(records, year, name) for name, _items in YEARLY_ITEM_GROUPS}


def yearly_item_years(records, today=None):
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    years = {yearly_item_year_value(r) for r in records or []}
    years.discard(None)
    years.add(today.year)
    return sorted(years, reverse=True)


def yearly_item_status_markup(item, record):
    """Colored item status: green with date and who when done, red if not done yet."""
    if record:
        kind = "ok"
        date_text = _cell(record.get("Date Done"))
        who = _cell(record.get("Done By"))
        bits = ["Done"]
        if date_text:
            bits.append(date_text)
        if who:
            bits.append("— " + who)
        body = " ".join(bits)
    else:
        kind = "expired"
        body = "Not done yet"
    color = DATE_STATUS_COLORS[kind]
    safe = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    label = _cell(item).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return kind, "**" + label + ":** <span style='color:" + color + "; font-weight:600'>" + safe + "</span>"


def apply_yearly_group_button_styles(statuses):
    """Color each Yearly Items group button from its status for the selected year."""
    css = ["<style>"]
    for group, status in (statuses or {}).items():
        color = DATE_STATUS_COLORS[status]
        key = yearly_group_button_key(group)
        css.append(
            ".st-key-" + key + " button,"
            ".st-key-" + key + " button[data-baseweb='button'][kind='primary']{"
            "background-color:" + color + " !important;"
            "color:#ffffff !important;"
            "border-color:" + color + " !important;"
            "}"
        )
    css.append("</style>")
    st.markdown("".join(css), unsafe_allow_html=True)
    return statuses


def _press_yearly_group_button(name):
    """One Yearly Items group button. Same style for every group."""
    if st.button(name, key=yearly_group_button_key(name), use_container_width=True, type="primary"):
        st.session_state.yearly_items_group = name
        st.rerun()


def ensure_wps_training_worksheet(spreadsheet):
    """Create the WPS Handler Training tab with a header when it is missing.

    Never alters an existing header, and never writes Yearly Items or other tabs.
    """
    import wps_training
    title = wps_training.SHEET_TITLE
    ws, created, skip = begin_ensure_worksheet(spreadsheet, title)
    if skip:
        return ws, created
    cols = list(wps_training.COLUMNS)
    ws = _worksheet_or_none(spreadsheet, title)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=title, rows=500, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, title, ws)
    return ws, created


def load_wps_training_records_readonly(spreadsheet=None):
    """Read WPS rows without creating the tab."""
    import wps_training
    return load_records_readonly(
        wps_training.SHEET_TITLE, wps_training.COLUMNS, spreadsheet=spreadsheet,
    )


def save_wps_training_rows(rows, spreadsheet=None):
    """Append attendee rows. Does not delete or rewrite existing rows."""
    import wps_training
    pending = list(rows or [])
    if not pending:
        return "Google Sheets (WPS Handler Training)"
    book = spreadsheet or _gsheets_spreadsheet()
    ws, _created = ensure_wps_training_worksheet(book)
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("WPS Handler Training worksheet has no header")
    for record in pending:
        ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(wps_training.SHEET_TITLE, spreadsheet=book)
    return "Google Sheets (WPS Handler Training)"


def save_wps_signoff(session_id, employee, printed_name, signature, when=None, spreadsheet=None):
    """Write one attendee's printed name, signature, and timestamp on that row only."""
    import wps_training
    book = spreadsheet or _gsheets_spreadsheet()
    ws, _created = ensure_wps_training_worksheet(book)
    values = sheet_all_values(ws)
    if not values:
        raise RuntimeError("WPS Handler Training worksheet has no header")
    header = [_cell(c) for c in values[0]]
    try:
        id_idx = header.index("Session Id")
        emp_idx = header.index("Employee")
    except ValueError as exc:
        raise RuntimeError("WPS Handler Training worksheet is missing required columns") from exc
    wanted_id = _cell(session_id)
    wanted_emp = _cell(employee)
    for row_number, raw in enumerate(values[1:], start=2):
        padded = list(raw) + [""] * (len(header) - len(raw))
        if _cell(padded[id_idx]) != wanted_id or _cell(padded[emp_idx]) != wanted_emp:
            continue
        current = {header[i]: padded[i] if i < len(padded) else "" for i in range(len(header))}
        updated = wps_training.apply_signoff(current, wanted_emp, printed_name, signature, when)
        _replace_sheet_row(ws, row_number, header, [str(updated.get(c, "")) for c in header])
        clear_sheet_records_cache(wps_training.SHEET_TITLE, spreadsheet=book)
        return updated
    raise ValueError("That employee is not on this session")


def _show_wps_due_reminder():
    """Short Yearly Items note when someone is due soon or not current."""
    import wps_training
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        rows = load_wps_training_records_readonly()
    except Exception:
        return
    counts = wps_training.due_counts(rows, EMPLOYEES, today)
    due = counts.get(wps_training.STATUS_DUE_SOON, 0)
    overdue = counts.get(wps_training.STATUS_OVERDUE, 0)
    if not due and not overdue:
        return
    bits = []
    if overdue:
        bits.append(str(overdue) + " overdue or never trained")
    if due:
        bits.append(str(due) + " due within 30 days")
    st.markdown(
        "<span style='color:" + wps_training.STATUS_COLORS[wps_training.STATUS_OVERDUE]
        + ";font-weight:700'>WPS Handler Training:</span> " + "; ".join(bits) + ".",
        unsafe_allow_html=True,
    )


def show_wps_handler_training(spreadsheet):
    """Materials, Ron's session form, phone sign-off, and the employee roster."""
    import wps_training
    st.markdown(timesheet_screen_font_markup("cvh-wps-page"), unsafe_allow_html=True)
    st.markdown("**WPS Handler Training**")
    st.caption(
        "EPA-approved PERC materials for pesticide handlers. "
        + wps_training.TRAINER_PRESENT_NOTE
    )
    st.link_button(
        "Video — WPS for Pesticide Handlers (English, about 38 min)",
        wps_training.VIDEO_URL,
        use_container_width=True,
        key="wps_video_link",
    )
    st.caption(
        "Official PERC page: " + wps_training.VIDEO_PAGE_URL
        + "  \nApproval " + wps_training.VIDEO_APPROVAL + "."
    )
    st.link_button(
        "Slides — WPS Pesticide Handler Safety Training (English)",
        wps_training.SLIDES_URL,
        use_container_width=True,
        key="wps_slides_link",
    )
    st.caption(
        "Official PERC page: " + wps_training.SLIDES_PAGE_URL
        + "  \nApproval " + wps_training.SLIDES_APPROVAL + "."
    )
    st.caption("Employer: " + wps_training.EMPLOYER)
    st.caption(wps_training.RETENTION_NOTE)

    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        rows = load_wps_training_records_readonly(spreadsheet)
        load_ok = True
    except Exception as exc:
        rows = []
        load_ok = False
        st.error("Could not load WPS training records: " + friendly_sheets_error_message(exc))

    identity = ""
    try:
        identity = _cell(timesheet_verified_pin_employee())
    except Exception:
        identity = ""

    with st.expander("New training session", expanded=identity == wps_training.ADMIN_NAME):
        st.caption("Ron Cline creates the session. People sign on their own phones afterward.")
        if show_timesheet_pin_gate(wps_training.ADMIN_NAME, "wps_admin"):
            gen = int(st.session_state.get("wps_session_gen") or 0)
            prefix = "wps_new_" + str(gen) + "_"
            _wsda_set_default(prefix + "date", today)
            _wsda_set_default(prefix + "trainer", wps_training.DEFAULT_TRAINER)
            _wsda_set_default(prefix + "qual", wps_training.DEFAULT_QUALIFICATION)
            _wsda_set_default(prefix + "materials", wps_training.default_materials())
            _wsda_set_default(prefix + "approvals", wps_training.default_approvals())
            _wsda_set_default(prefix + "language", wps_training.DEFAULT_LANGUAGE)
            st.date_input("Session date", format="YYYY-MM-DD", key=prefix + "date")
            st.text_input("Location", key=prefix + "location")
            st.selectbox("Trainer", list(EMPLOYEES), key=prefix + "trainer")
            st.text_input("Trainer qualification", key=prefix + "qual")
            st.text_area("EPA-approved materials used", key=prefix + "materials")
            st.text_input("EPA approval numbers", key=prefix + "approvals")
            st.selectbox("Language", list(wps_training.LANGUAGES), key=prefix + "language")
            st.multiselect("Attendees", list(EMPLOYEES), key=prefix + "attendees")
            if st.button("Save session", type="primary", key=prefix + "save", use_container_width=True):
                try:
                    when = datetime.now(ZoneInfo("America/Los_Angeles"))
                    built = wps_training.build_session_rows(
                        st.session_state.get(prefix + "date"),
                        st.session_state.get(prefix + "location", ""),
                        st.session_state.get(prefix + "attendees") or [],
                        EMPLOYEES,
                        trainer=st.session_state.get(prefix + "trainer", ""),
                        qualification=st.session_state.get(prefix + "qual", ""),
                        materials=st.session_state.get(prefix + "materials", ""),
                        approvals=st.session_state.get(prefix + "approvals", ""),
                        language=st.session_state.get(prefix + "language", ""),
                        created_by=identity,
                        when=when,
                    )
                    save_wps_training_rows(built, spreadsheet=spreadsheet)
                    sample = built[0]
                    note = (
                        sample["Session Id"] + " at " + sample["Location"]
                        + ". " + str(len(built)) + " attendees."
                    )
                    yearly = build_yearly_item_record(
                        sample["Session Date"][:4],
                        wps_training.GROUP_NAME,
                        wps_training.ITEM_NAME,
                        sample["Session Date"],
                        sample["Trainer"],
                        note,
                        when=when,
                    )
                    save_yearly_item_record(yearly, spreadsheet=spreadsheet)
                except Exception as exc:
                    st.error("Could not save the training session: " + str(exc))
                else:
                    st.session_state.yearly_item_saved = (
                        "Saved WPS Handler Training session " + built[0]["Session Id"] + "."
                    )
                    st.session_state["wps_session_gen"] = gen + 1
                    st.rerun()

    st.markdown("**Sign your name**")
    if not identity or not timesheet_pin.employee_allowed(identity):
        st.caption("Sign in with your employee PIN on this phone, then sign only your own row.")
        who = st.selectbox("Who is signing?", [""] + list(EMPLOYEES), key="wps_sign_who")
        if who and show_timesheet_pin_gate(who, "wps_sign_" + employee_button_key(who)):
            identity = who
    unsigned = []
    if identity and timesheet_pin.employee_allowed(identity) and load_ok:
        for row in rows:
            if _cell(row.get("Employee")) == identity and not wps_training.row_is_signed(row):
                unsigned.append(row)
    if identity and timesheet_pin.employee_allowed(identity):
        if not unsigned:
            st.caption("No open sign-off for " + identity + ".")
        for row in unsigned:
            sid = _cell(row.get("Session Id"))
            slug = employee_button_key(sid + "_" + identity)
            st.markdown(
                "**" + _cell(row.get("Session Date")) + "** — " + _cell(row.get("Location"))
                + " (" + sid + ")"
            )
            st.text_input("Printed name", key="wps_print_" + slug)
            st.text_input("Signature", key="wps_sig_" + slug)
            st.caption("Typed signature, same as the time sheet. The time is saved with it.")
            if st.button("Sign", type="primary", key="wps_do_" + slug, use_container_width=True):
                try:
                    save_wps_signoff(
                        sid,
                        identity,
                        st.session_state.get("wps_print_" + slug, ""),
                        st.session_state.get("wps_sig_" + slug, ""),
                        when=datetime.now(ZoneInfo("America/Los_Angeles")),
                        spreadsheet=spreadsheet,
                    )
                except Exception as exc:
                    st.error("Could not save the sign-off: " + str(exc))
                else:
                    st.session_state.yearly_item_saved = "Signed WPS training for " + identity + "."
                    st.rerun()

    st.markdown("**Roster**")
    roster = wps_training.roster_rows(rows, EMPLOYEES, today) if load_ok else []
    if roster:
        st.markdown(wps_training.roster_html(roster), unsafe_allow_html=True)
    else:
        st.caption("Roster is not available until the training records load.")
    if load_ok:
        import pdf_open
        roster_pdf = wps_training.build_roster_pdf(roster, today)
        pdf_open.show_pdf_download(
            roster_pdf,
            wps_training.roster_pdf_filename(today),
            label="Open roster PDF",
            preview=False,
        )
        for sid, session_rows in wps_training.sessions_from_rows(rows):
            try:
                session_pdf = wps_training.build_session_pdf(session_rows)
            except Exception as exc:
                st.error("Could not build the session PDF: " + str(exc)[:200])
                continue
            st.caption("Session " + sid)
            pdf_open.show_pdf_download(
                session_pdf,
                wps_training.session_pdf_filename(sid),
                label="Open session PDF",
                preview=False,
            )


def show_yearly_items_page():
    """Phone-friendly Yearly Items groups, checklists, and a short history."""
    selected = _cell(st.session_state.get("yearly_items_group"))
    if selected:
        show_yearly_group_page(selected)
        return

    st.title("Yearly Items")
    st.caption("Mark each item done for the selected year. Green is done; red is not done yet.")
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        records = load_yearly_item_records_readonly()
        load_ok = True
    except Exception as exc:
        records = []
        load_ok = False
        st.error("Could not load yearly items: " + friendly_sheets_error_message(exc))

    years = yearly_item_years(records, today=today)
    if st.session_state.get("yearly_items_year") not in years:
        st.session_state.yearly_items_year = today.year
    year = st.selectbox("Year", years, key="yearly_items_year")

    statuses = yearly_group_statuses(records, year) if load_ok else None
    group_names = [name for name, _items in YEARLY_ITEM_GROUPS]
    index = 0
    while index < len(group_names):
        name = group_names[index]
        nxt = group_names[index + 1] if index + 1 < len(group_names) else None
        # WSDA Inspection sits on the same row as Training.
        if name == "Training" and nxt == WSDA_INSPECTION_GROUP:
            left, right = st.columns(2)
            with left:
                _press_yearly_group_button(name)
            with right:
                _press_yearly_group_button(nxt)
            index += 2
            continue
        _press_yearly_group_button(name)
        index += 1
    if statuses is not None:
        apply_yearly_group_button_styles(statuses)
    _show_wps_due_reminder()

    st.markdown("---")
    st.subheader("History")
    st.caption("What was recorded for the selected year.")
    if not load_ok:
        return
    _show_yearly_items_history(records, year)


def _show_yearly_items_history(records, year):
    any_done = False
    for group_name, _entries in YEARLY_ITEM_GROUPS:
        lines = []
        for heading, section_items in yearly_item_sections(group_name):
            heading_written = False
            for item in section_items:
                record = latest_yearly_item_record(records, year, group_name, item)
                if not record:
                    continue
                if _cell(group_name) == WSDA_INSPECTION_GROUP and not wsda_item_is_checked(record):
                    continue
                if heading and not heading_written:
                    lines.append(("heading", heading))
                    heading_written = True
                line = yearly_item_display_name(item, heading) + " — " + (_cell(record.get("Date Done")) or "—")
                if _cell(record.get("Done By")):
                    line += " — " + _cell(record.get("Done By"))
                if _cell(record.get("Notes")):
                    line += " — " + _cell(record.get("Notes"))
                lines.append(("item", line))
        if lines:
            any_done = True
            st.markdown("**" + group_name + "**")
            for kind, text in lines:
                safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                if kind == "heading":
                    st.markdown("*" + safe + "*")
                else:
                    st.markdown(safe)
    if not any_done:
        st.info("No yearly items recorded for " + str(year) + ".")


def show_yearly_group_page(group):
    """Checklist for one Yearly Items group in the selected year."""
    st.title("Yearly Items")
    st.subheader(group)
    if st.button("Back", key="yearly_items_back", use_container_width=True):
        st.session_state.yearly_items_group = None
        st.rerun()

    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        records = load_yearly_item_records_readonly()
    except Exception as exc:
        st.error("Could not load yearly items: " + friendly_sheets_error_message(exc))
        # The WSDA checklist and its PDF still open when the sheet is unreachable.
        if _cell(group) != WSDA_INSPECTION_GROUP:
            return
        records = []

    years = yearly_item_years(records, today=today)
    if st.session_state.get("yearly_items_year") not in years:
        st.session_state.yearly_items_year = today.year
    year = st.selectbox("Year", years, key="yearly_items_year")

    if st.session_state.get("yearly_item_saved"):
        st.success(st.session_state.pop("yearly_item_saved"))

    if _cell(group) == WSDA_INSPECTION_GROUP:
        show_wsda_inspection_checklist(records, year)
        return

    items = yearly_items_for_group(group)
    if not items:
        st.info("No items have been listed for this group yet.")
        return

    spreadsheet = _gsheets_spreadsheet()
    for heading, section_items in yearly_item_sections(group):
        if heading:
            st.markdown("**" + heading + "**")
        for item in section_items:
            if _cell(item) == "WPS Handler Training":
                show_wps_handler_training(spreadsheet)
                continue
            latest = latest_yearly_item_record(records, year, group, item)
            shown = yearly_item_display_name(item, heading)
            _kind, markup = yearly_item_status_markup(shown, latest)
            st.markdown(markup, unsafe_allow_html=True)
            if latest and _cell(latest.get("Notes")):
                st.caption(_cell(latest.get("Notes")))
            slug = _yearly_item_widget_slug(group, item)
            gen = int(st.session_state.get("yearly_item_gen_" + slug) or 0)
            prefix = "yi_" + slug + "_" + str(year) + "_" + str(gen) + "_"
            with st.expander("Record " + shown, expanded=latest is None):
                st.date_input("Date Done", value=today, format="YYYY-MM-DD", key=prefix + "date")
                st.selectbox("Done By", [""] + list(DRIVERS), key=prefix + "by")
                st.text_input("Notes (optional)", key=prefix + "notes")
                if st.button("Save", type="primary", key=prefix + "save", use_container_width=True):
                    try:
                        record = build_yearly_item_record(
                            year,
                            group,
                            item,
                            st.session_state.get(prefix + "date"),
                            st.session_state.get(prefix + "by", ""),
                            st.session_state.get(prefix + "notes", ""),
                        )
                        save_yearly_item_record(record, spreadsheet=spreadsheet)
                    except Exception as exc:
                        st.error("Could not save " + item + ": " + str(exc))
                    else:
                        st.session_state.yearly_item_saved = (
                            "Saved " + item + " for " + str(year) + "."
                        )
                        st.session_state["yearly_item_gen_" + slug] = gen + 1
                        st.rerun()


def _wsda_set_default(key, value):
    """Set a widget's first value before Streamlit creates it."""
    if key not in st.session_state:
        st.session_state[key] = value


def show_wsda_inspection_pdf():
    """Download and on-page view of the bundled one-page checklist."""
    path = _bundled_file_path(WSDA_INSPECTION_PDF_NAME)
    if path is None:
        st.caption("Checklist PDF is not in this copy of the app.")
        return
    data = path.read_bytes()
    import pdf_open
    pdf_open.show_pdf_download(data, "WSDA_Aerial_Inspection_Checklist.pdf", preview=False)
    with st.expander("View PDF"):
        shown = False
        viewer = getattr(st, "pdf", None)
        if callable(viewer):
            try:
                viewer(data, height=720)
                shown = True
            except Exception:
                shown = False
        if not shown:
            encoded = base64.b64encode(data).decode("ascii")
            st.markdown(
                '<iframe src="data:application/pdf;base64,' + encoded
                + '" width="100%" height="720" style="border:1px solid #999;"></iframe>',
                unsafe_allow_html=True,
            )


def show_wsda_inspection_checklist(records, year):
    """One self-inspection for the selected year: date, inspector, aircraft, and the six groups."""
    st.markdown(WSDA_INSPECTION_TITLE)
    show_wsda_inspection_pdf()
    saved = wsda_saved_fields(records, year)
    items = yearly_items_for_group(WSDA_INSPECTION_GROUP)
    checked_count = sum(1 for item in items if saved["checked"].get(item))
    total = len(items)
    kind = "ok" if total and checked_count == total else "expired"
    color = DATE_STATUS_COLORS[kind]
    st.markdown(
        "<span style='color:" + color + ";font-weight:600'>"
        + str(checked_count) + " of " + str(total) + " checked for " + str(year)
        + "</span>",
        unsafe_allow_html=True,
    )
    if saved.get("saved"):
        sections = []
        for heading, citation, items in WSDA_INSPECTION_SECTIONS:
            sections.append({
                "heading": heading,
                "citation": citation,
                "items": [
                    {"text": item, "checked": bool(saved["checked"].get(item))}
                    for item in items
                ],
            })
        done = saved["date"].isoformat() if saved.get("date") else ""
        import pdf_open
        try:
            with st.spinner("Preparing the saved checklist..."):
                wsda_pdf = inspection_reports.build_wsda_pdf({
                    "year": year,
                    "date": done,
                    "inspected_by": saved.get("inspected_by") or "",
                    "aircraft": list(saved.get("aircraft") or []),
                    "sections": sections,
                    "footer": WSDA_INSPECTION_FOOTER,
                })
        except Exception as exc:
            st.error("Could not build the saved checklist: " + str(exc)[:300])
        else:
            pdf_open.show_pdf_file_button(
                wsda_pdf,
                "CVH_WSDA_Inspection_" + str(year) + ".pdf",
                "Print saved checklist",
                key="wsda_saved_pdf_" + str(year),
            )
    gen = int(st.session_state.get("wsda_form_gen_" + str(year)) or 0)
    prefix = "wsda_" + str(year) + "_" + str(gen) + "_"
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    date_key = prefix + "date"
    by_key = prefix + "by"
    _wsda_set_default(date_key, saved["date"] or today)
    st.date_input("Date", format="YYYY-MM-DD", key=date_key)
    options = [""] + list(DRIVERS)
    if saved["inspected_by"] and saved["inspected_by"] not in options:
        options.append(saved["inspected_by"])
    _wsda_set_default(by_key, saved["inspected_by"] if saved["inspected_by"] in options else "")
    st.selectbox("Inspected by", options, key=by_key)
    st.markdown("**Aircraft**")
    craft_cols = st.columns(len(WSDA_AIRCRAFT))
    for col, craft in zip(craft_cols, WSDA_AIRCRAFT):
        with col:
            craft_key = prefix + "ac_" + craft
            _wsda_set_default(craft_key, craft in saved["aircraft"])
            st.checkbox(craft, key=craft_key)
    number = 0
    for heading, citation, section_items in WSDA_INSPECTION_SECTIONS:
        st.markdown("**" + heading + "**  \n" + citation)
        for item in section_items:
            item_key = prefix + "item_" + str(number)
            _wsda_set_default(item_key, bool(saved["checked"].get(item)))
            st.checkbox(item, key=item_key)
            number += 1
    st.caption(WSDA_INSPECTION_FOOTER)
    if st.button("Save", type="primary", key=prefix + "save", use_container_width=True):
        inspected_by = _cell(st.session_state.get(by_key))
        if not inspected_by:
            st.error("Inspected by is required.")
        else:
            checked_items = []
            idx = 0
            for _heading, _citation, section_items in WSDA_INSPECTION_SECTIONS:
                for item in section_items:
                    if st.session_state.get(prefix + "item_" + str(idx)):
                        checked_items.append(item)
                    idx += 1
            aircraft = [
                craft for craft in WSDA_AIRCRAFT
                if st.session_state.get(prefix + "ac_" + craft)
            ]
            try:
                built = build_wsda_inspection_records(
                    year,
                    st.session_state.get(date_key),
                    inspected_by,
                    aircraft,
                    checked_items,
                )
                save_yearly_item_records(built, spreadsheet=_gsheets_spreadsheet())
            except Exception as exc:
                st.error("Could not save WSDA Inspection: " + str(exc))
            else:
                st.session_state.yearly_item_saved = (
                    "Saved WSDA Inspection for " + str(year) + "."
                )
                st.session_state["wsda_form_gen_" + str(year)] = gen + 1
                st.rerun()


def show_placeholder_page(title):
    st.title(title)
    st.info("Coming soon - Ron to define contents")


def employee_button_key(name):
    """Stable Streamlit key for an Employees page person button."""
    parts = []
    for ch in _cell(name):
        if ch.isalnum():
            parts.append(ch)
        elif not parts or parts[-1] != "_":
            parts.append("_")
    return "employee_btn_" + "".join(parts).strip("_")


def new_time_off_entry_id(when=None):
    """Readable unique id for an append-only time-off request."""
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return "TO-" + when.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


def parse_time_off_time(value):
    """Parse a Pacific clock time. Blank stays blank; unparseable is ignored."""
    if value is None or value == "":
        return None
    if isinstance(value, dt_time):
        return value.replace(second=0, microsecond=0)
    if hasattr(value, "hour") and hasattr(value, "minute") and not hasattr(value, "year"):
        return dt_time(int(value.hour), int(value.minute))
    if hasattr(value, "hour") and hasattr(value, "minute") and hasattr(value, "year"):
        return dt_time(value.hour, value.minute)
    text = _cell(value).strip().upper().replace(".", "")
    text = text.replace("PT", "").strip()
    if not text:
        return None
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p"):
        try:
            return datetime.strptime(text, fmt).time().replace(second=0, microsecond=0)
        except ValueError:
            continue
    return None


def format_time_off_time(value):
    """Store times as HH:MM (24-hour Pacific)."""
    parsed = parse_time_off_time(value)
    if parsed is None:
        return ""
    return parsed.strftime("%H:%M")


def format_time_off_time_display(value):
    """Display a stored time as h:mm AM/PM PT."""
    parsed = parse_time_off_time(value)
    if parsed is None:
        return ""
    hour = parsed.hour % 12 or 12
    suffix = "AM" if parsed.hour < 12 else "PM"
    return str(hour) + ":" + parsed.strftime("%M") + " " + suffix + " PT"


def time_off_date_bounds(today=None):
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    return today - timedelta(days=TIME_OFF_MAX_PAST_DAYS), today + timedelta(days=TIME_OFF_MAX_FUTURE_DAYS)


def time_off_shift_month(year, month, delta):
    total = int(year) * 12 + (int(month) - 1) + int(delta)
    return total // 12, total % 12 + 1


def time_off_calendar_weeks(year, month):
    """Sunday-start weeks that cover the given month."""
    first = date(int(year), int(month), 1)
    if int(month) == 12:
        last = date(int(year), 12, 31)
    else:
        last = date(int(year), int(month) + 1, 1) - timedelta(days=1)
    start = first - timedelta(days=(first.weekday() + 1) % 7)
    weeks = []
    day = start
    while day <= last:
        weeks.append([day + timedelta(days=i) for i in range(7)])
        day += timedelta(days=7)
    return weeks


def time_off_short_name(name):
    parts = _cell(name).split()
    if len(parts) >= 2:
        return parts[0] + " " + parts[-1][0] + "."
    return _cell(name)


def time_off_type_label(value, project=None, holiday_name=None):
    kind = _cell(value)
    if kind == TIME_OFF_TYPE_PROJECT:
        name = _cell(project)
        if name:
            return "Project \u2013 " + name
        return "Project"
    if kind == TIME_OFF_TYPE_HOLIDAY:
        name = _cell(holiday_name)
        if name:
            return "\U0001f389 CVH Holiday \u2013 " + name
        return "\U0001f389 CVH Holiday"
    if kind == TIME_OFF_TYPE_FULL:
        return "Full day"
    if kind == TIME_OFF_TYPE_PARTIAL:
        return "Partial"
    if kind == TIME_OFF_TYPE_VACATION:
        return "Vacation"
    return kind


def time_off_start_date(record):
    return parse_equipment_date((record or {}).get("Start Date"))


def time_off_end_date(record):
    end = parse_equipment_date((record or {}).get("End Date"))
    return end or time_off_start_date(record)


def time_off_span_days(start, end):
    if start is None or end is None:
        return 0
    return (end - start).days + 1


def time_off_covers_date(record, day):
    start = time_off_start_date(record)
    end = time_off_end_date(record)
    if start is None or end is None or day is None:
        return False
    return start <= day <= end


def _time_off_sort_key(record):
    stamp = _cell((record or {}).get("Timestamp"))
    stamp_dt = datetime.min
    if stamp:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
            try:
                stamp_dt = datetime.strptime(stamp, fmt)
                break
            except ValueError:
                continue
    start = time_off_start_date(record)
    start_dt = datetime(start.year, start.month, start.day) if start is not None else datetime.min
    return (stamp_dt, start_dt, _cell((record or {}).get("Entry ID")))


def time_off_entry_id(record):
    return _cell((record or {}).get("Entry ID"))


def time_off_is_active(record):
    status = _cell((record or {}).get("Status"))
    if status:
        return status == TIME_OFF_STATUS_ACTIVE
    return _cell((record or {}).get("Action")) != TIME_OFF_ACTION_CANCEL


def latest_time_off_record(records, entry_id):
    wanted = _cell(entry_id)
    rows = [r for r in (records or []) if time_off_entry_id(r) == wanted]
    if not rows:
        return None
    return max(rows, key=_time_off_sort_key)


def current_time_off_records(records):
    """Latest row per Entry ID, in start-date order."""
    latest = {}
    for record in records or []:
        entry_id = time_off_entry_id(record)
        if not entry_id:
            continue
        prev = latest.get(entry_id)
        if prev is None or _time_off_sort_key(record) >= _time_off_sort_key(prev):
            latest[entry_id] = record
    rows = list(latest.values())
    rows.sort(key=lambda r: (
        time_off_start_date(r) or date.min,
        time_off_end_date(r) or date.min,
        _cell(r.get("Employee")),
        time_off_entry_id(r),
    ))
    return rows


def active_time_off_records(records):
    return [r for r in current_time_off_records(records) if time_off_is_active(r)]


def time_off_applies_to_filter(record, employee=None):
    """True when this row belongs in the selected employee view.

    A blank filter shows every row. A company holiday stored once as All
    employees stays on every person's calendar. Other rows match that person.
    """
    wanted = _cell(employee)
    if not wanted:
        return True
    who = _cell((record or {}).get("Employee"))
    if who == wanted:
        return True
    return (
        _cell((record or {}).get("Type")) == TIME_OFF_TYPE_HOLIDAY
        and who == TIME_OFF_ALL_EMPLOYEES
    )


def time_off_for_date(records, day, employee=None):
    rows = []
    for record in active_time_off_records(records):
        if not time_off_applies_to_filter(record, employee):
            continue
        if time_off_covers_date(record, day):
            rows.append(record)
    return rows


def time_off_for_month(records, year, month, employee=None, include_cancelled=False):
    first = date(int(year), int(month), 1)
    if int(month) == 12:
        last = date(int(year), 12, 31)
    else:
        last = date(int(year), int(month) + 1, 1) - timedelta(days=1)
    source = current_time_off_records(records) if include_cancelled else active_time_off_records(records)
    rows = []
    for record in source:
        if not time_off_applies_to_filter(record, employee):
            continue
        start = time_off_start_date(record)
        end = time_off_end_date(record)
        if start is None:
            continue
        if end is None:
            end = start
        if end < first or start > last:
            continue
        if not include_cancelled and not time_off_is_active(record):
            continue
        rows.append(record)
    return rows


def format_time_off_date_display(value):
    """Show a calendar date as MM/DD/YYYY. Sheet cells stay YYYY-MM-DD."""
    if hasattr(value, "strftime") and hasattr(value, "year"):
        return value.strftime("%m/%d/%Y")
    parsed = parse_equipment_date(value)
    if parsed is None:
        return ""
    return parsed.strftime("%m/%d/%Y")


def time_off_identity(record):
    return (
        _cell((record or {}).get("Employee")),
        _cell((record or {}).get("Type")),
        format_equipment_date((record or {}).get("Start Date")),
        format_equipment_date((record or {}).get("End Date")),
        format_time_off_time((record or {}).get("Start Time")),
        format_time_off_time((record or {}).get("End Time")),
        _cell((record or {}).get("Project")),
        _cell((record or {}).get("Holiday Name")),
    )


def time_off_duplicate_active(records, record, ignore_entry_id=None):
    identity = time_off_identity(record)
    skip = _cell(ignore_entry_id)
    for existing in active_time_off_records(records):
        if skip and time_off_entry_id(existing) == skip:
            continue
        if time_off_identity(existing) == identity:
            return True
    return False


def time_off_note_is_shared(record):
    """True when this note is work context the whole team should see.

    Project notes are shared for every project, including BNSF, Forestry,
    WSFW, West, Basin, and Other. Full day off, partial day, vacation, and
    company holiday notes are not printed on the month grid. The month agenda
    still shows whatever note was saved. There is no admin-only or
    creator-only note.
    """
    return _cell((record or {}).get("Type")) in TIME_OFF_SHARED_NOTE_TYPES


def time_off_shared_note(record):
    """Project note for the shared calendar, or blank when the note stays off the grid."""
    if not time_off_note_is_shared(record):
        return ""
    return " ".join(_cell((record or {}).get("Notes")).split())


def time_off_summary_text(record, include_employee=True):
    employee = _cell((record or {}).get("Employee"))
    kind = _cell((record or {}).get("Type"))
    start = format_time_off_date_display((record or {}).get("Start Date"))
    end = format_time_off_date_display((record or {}).get("End Date"))
    bits = []
    if include_employee and employee:
        bits.append(employee)
    if kind == TIME_OFF_TYPE_PARTIAL:
        start_t = format_time_off_time_display((record or {}).get("Start Time"))
        end_t = format_time_off_time_display((record or {}).get("End Time"))
        when = start or "—"
        if start_t and end_t:
            when += ", " + start_t.replace(" PT", "") + "–" + end_t
        elif start_t or end_t:
            when += ", " + (start_t or end_t)
        bits.append(kind)
        bits.append(when)
    elif kind == TIME_OFF_TYPE_VACATION and start and end and start != end:
        bits.append(kind)
        bits.append(start + " to " + end)
    elif kind == TIME_OFF_TYPE_PROJECT and start and end and start != end:
        bits.append(time_off_type_label(kind, (record or {}).get("Project")))
        bits.append(start + " to " + end)
    elif kind == TIME_OFF_TYPE_HOLIDAY and start and end and start != end:
        bits.append(time_off_type_label(kind, holiday_name=(record or {}).get("Holiday Name")))
        bits.append(start + " to " + end)
    else:
        shown = kind or "Time off"
        if kind == TIME_OFF_TYPE_PROJECT:
            shown = time_off_type_label(kind, (record or {}).get("Project"))
        elif kind == TIME_OFF_TYPE_HOLIDAY:
            shown = time_off_type_label(kind, holiday_name=(record or {}).get("Holiday Name"))
        bits.append(shown)
        bits.append(start or "—")
    notes = _cell((record or {}).get("Notes"))
    text = " — ".join(bits)
    if notes:
        text += " — " + notes
    return text


def time_off_month_grid_markup(year, month, records, today=None, employee=None):
    """HTML month grid with names, types, and shared project notes.

    Multi-day entries appear on each day. A project note (Other, WSFW, and
    the other work projects) is shown to every viewer. Personal time-off
    notes are left off this grid. The employee argument filters which rows
    appear; it does not hide a note on a row that is shown.
    """
    def _grid_text(value):
        return (
            _cell(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )

    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    weeks = time_off_calendar_weeks(year, month)
    css = (
        "<style>"
        ".toff-cal{width:100%;border-collapse:collapse;table-layout:fixed;font-size:0.72rem;}"
        ".toff-cal th{text-align:center;padding:0.2rem 0;color:#4b5563;font-weight:600;}"
        ".toff-cal td{border:1px solid #e5e7eb;vertical-align:top;padding:0.15rem;height:4.4rem;}"
        ".toff-cal .muted{color:#9ca3af;background:#f9fafb;}"
        ".toff-cal .today{border:2px solid #007BFF;}"
        ".toff-cal .daynum{font-weight:700;display:block;}"
        ".toff-cal .ev{margin-top:0.12rem;line-height:1.15;}"
        ".toff-cal .toff-note{display:block;margin-top:0.06rem;font-weight:700;color:#14532d;font-size:clamp(8px,1.5vw,11px);line-height:1.15;overflow-wrap:break-word;}"
        ".toff-full{background:#fef3c7;}"
        ".toff-part{background:#e0f2fe;}"
        ".toff-vac{background:#ede9fe;}"
        ".toff-proj{background:#dcfce7;}"
        ".toff-hol{background:#ffe4e6;font-weight:600;}"
        "@media (max-width:640px){"
        ".toff-cal{font-size:0.62rem;}"
        ".toff-cal td{padding:0.08rem;}"
        ".toff-cal .ev{line-height:1.12;}"
        ".toff-cal .toff-note{margin-top:0.04rem;}"
        "}"
        "</style>"
    )
    rows = ["<table class='toff-cal'><thead><tr>"]
    for label in ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"):
        rows.append("<th>" + label + "</th>")
    rows.append("</tr></thead><tbody>")
    for week in weeks:
        rows.append("<tr>")
        for day in week:
            classes = []
            if day.month != int(month):
                classes.append("muted")
            if day == today:
                classes.append("today")
            attr = " class='" + " ".join(classes) + "'" if classes else ""
            cell = ["<td" + attr + "><span class='daynum'>" + str(day.day) + "</span>"]
            if day.month == int(month):
                for record in time_off_for_date(records, day, employee=employee):
                    kind = _cell(record.get("Type"))
                    ev_class = "ev"
                    if kind == TIME_OFF_TYPE_FULL:
                        ev_class += " toff-full"
                    elif kind == TIME_OFF_TYPE_PARTIAL:
                        ev_class += " toff-part"
                    elif kind == TIME_OFF_TYPE_VACATION:
                        ev_class += " toff-vac"
                    elif kind == TIME_OFF_TYPE_PROJECT:
                        ev_class += " toff-proj"
                    elif kind == TIME_OFF_TYPE_HOLIDAY:
                        ev_class += " toff-hol"
                    if (
                        kind == TIME_OFF_TYPE_HOLIDAY
                        and _cell(record.get("Employee")) == TIME_OFF_ALL_EMPLOYEES
                    ):
                        who = "All employees"
                    else:
                        who = time_off_short_name(record.get("Employee"))
                    kind_label = time_off_type_label(
                        kind, record.get("Project"), record.get("Holiday Name")
                    )
                    # Project cells use the short project name (Other, WSFW, BNSF)
                    # so the note fits on a phone. The full "Project – …" label
                    # stays in the tooltip and in the agenda.
                    if kind == TIME_OFF_TYPE_PROJECT:
                        shown = _cell(record.get("Project")) or "Project"
                    else:
                        shown = kind_label
                    label = who + " — " + shown
                    detail = who + " — " + kind_label
                    if kind == TIME_OFF_TYPE_PARTIAL:
                        start_t = format_time_off_time_display(record.get("Start Time"))
                        end_t = format_time_off_time_display(record.get("End Time"))
                        if start_t and end_t:
                            hours = " " + start_t.replace(" PT", "") + "–" + end_t.replace(" PT", "")
                            label += hours
                            detail += hours
                    safe = _grid_text(label)
                    note = time_off_shared_note(record)
                    title = ""
                    note_html = ""
                    if note:
                        safe_note = _grid_text(note)
                        title = " title='" + _grid_text(detail) + " — " + safe_note + "'"
                        note_html = "<span class='toff-note'>" + safe_note + "</span>"
                    cell.append("<div class='" + ev_class + "'" + title + ">" + safe + note_html + "</div>")
            cell.append("</td>")
            rows.append("".join(cell))
        rows.append("</tr>")
    rows.append("</tbody></table>")
    return css + "".join(rows)


def _append_time_off_header_column(ws, column):
    """Append one header cell without moving columns already on the sheet."""
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header or column in header:
        return False
    _ensure_worksheet_width(ws, len(header) + 1)
    ws.update_cell(1, len(header) + 1, column)
    return True


def ensure_time_off_project_column(ws):
    """Append a Project column when an older Time Off header does not have one.

    Existing header cells stay in place. Rows saved before the column still
    load with a blank project.
    """
    return _append_time_off_header_column(ws, "Project")


def ensure_time_off_holiday_name_column(ws):
    """Append a Holiday Name column when an older Time Off header does not have one.

    Existing header cells stay in place. Rows saved before the column still
    load with a blank holiday name.
    """
    return _append_time_off_header_column(ws, "Holiday Name")


def ensure_time_off_worksheet(spreadsheet):
    """Create the Time Off tab with a header when it is missing.

    An existing header is not reordered or rewritten. Missing Project and
    Holiday Name columns are appended, in that order, so a chosen project or
    company holiday can be stored. Older rows that have no project or holiday
    name cell still load with those fields blank. Never writes FRAT or other
    tabs.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, TIME_OFF_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(TIME_OFF_COLUMNS)
    ws = _worksheet_or_none(spreadsheet, TIME_OFF_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=TIME_OFF_SHEET_TITLE, rows=400, cols=max(len(cols), 12))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
        else:
            ensure_time_off_project_column(ws)
            ensure_time_off_holiday_name_column(ws)
    finish_ensure_worksheet(spreadsheet, TIME_OFF_SHEET_TITLE, ws)
    return ws, created


def load_time_off_records(spreadsheet=None):
    return load_records_with_ensure(TIME_OFF_SHEET_TITLE, TIME_OFF_COLUMNS, ensure_time_off_worksheet, spreadsheet)


def load_time_off_records_readonly(spreadsheet=None):
    """Read the Time Off tab without creating or changing it."""
    return load_records_readonly(TIME_OFF_SHEET_TITLE, TIME_OFF_COLUMNS, spreadsheet=spreadsheet)


def build_time_off_record(
    employee,
    kind,
    start_date,
    end_date=None,
    start_time=None,
    end_time=None,
    notes="",
    project=None,
    holiday_name=None,
    when=None,
    entry_id=None,
    today=None,
    existing=None,
):
    employee = _cell(employee)
    kind = _cell(kind)
    if employee not in list(EMPLOYEES) and not (
        kind == TIME_OFF_TYPE_HOLIDAY and employee == TIME_OFF_ALL_EMPLOYEES
    ):
        raise ValueError("Employee is required")
    if kind not in TIME_OFF_TYPES:
        raise ValueError("Type is required")
    project_name = ""
    if kind == TIME_OFF_TYPE_PROJECT:
        project_name = _cell(project)
        if project_name not in TIME_OFF_PROJECTS:
            raise ValueError("Project is required")
    holiday = ""
    if kind == TIME_OFF_TYPE_HOLIDAY:
        holiday = _cell(holiday_name)
        if not holiday:
            raise ValueError("Holiday name is required")
    start = parse_equipment_date(start_date)
    end = parse_equipment_date(end_date) if end_date not in (None, "") else None
    if start is None:
        raise ValueError("Date is required")
    if kind in (TIME_OFF_TYPE_VACATION, TIME_OFF_TYPE_HOLIDAY, TIME_OFF_TYPE_PROJECT):
        # A one-day project can omit the end date; the form sends the same day for both.
        if end is None and kind == TIME_OFF_TYPE_PROJECT:
            end = start
        if end is None:
            raise ValueError("End date is required")
        if end < start:
            raise ValueError("End date must be on or after the start date")
        if time_off_span_days(start, end) > TIME_OFF_MAX_SPAN_DAYS:
            if kind == TIME_OFF_TYPE_HOLIDAY:
                raise ValueError(
                    "Company holiday can be at most " + str(TIME_OFF_MAX_SPAN_DAYS) + " days"
                )
            if kind == TIME_OFF_TYPE_PROJECT:
                raise ValueError(
                    "Project can be at most " + str(TIME_OFF_MAX_SPAN_DAYS) + " days"
                )
            raise ValueError("Vacation can be at most " + str(TIME_OFF_MAX_SPAN_DAYS) + " days")
    else:
        if end is not None and end != start:
            raise ValueError("Full day and partial day entries use a single date")
        end = start
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    low, high = time_off_date_bounds(today=today)
    if start < low or end > high:
        raise ValueError("Dates must be within about two years of today")
    start_t = ""
    end_t = ""
    if kind == TIME_OFF_TYPE_PARTIAL:
        start_parsed = parse_time_off_time(start_time)
        end_parsed = parse_time_off_time(end_time)
        if start_parsed is None or end_parsed is None:
            raise ValueError("Start and end times are required for a partial day")
        if end_parsed <= start_parsed:
            raise ValueError("End time must be after start time")
        start_t = format_time_off_time(start_parsed)
        end_t = format_time_off_time(end_parsed)
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    record = {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Entry ID": _cell(entry_id) or new_time_off_entry_id(when=when),
        "Action": TIME_OFF_ACTION_CREATE,
        "Employee": employee,
        "Type": kind,
        "Start Date": format_equipment_date(start),
        "End Date": format_equipment_date(end),
        "Start Time": start_t,
        "End Time": end_t,
        "Notes": _cell(notes),
        "Status": TIME_OFF_STATUS_ACTIVE,
        "Project": project_name,
        "Holiday Name": holiday,
    }
    if existing is not None and time_off_duplicate_active(existing, record):
        raise ValueError("This time off is already listed")
    return record


def build_time_off_cancel_record(record, when=None):
    if not record or not time_off_entry_id(record):
        raise ValueError("Nothing to cancel")
    if not time_off_is_active(record):
        raise ValueError("This time off is already cancelled")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    cancelled = dict(record)
    cancelled["Timestamp"] = when.strftime("%Y-%m-%d %H:%M:%S")
    cancelled["Action"] = TIME_OFF_ACTION_CANCEL
    cancelled["Status"] = TIME_OFF_STATUS_CANCELLED
    cancelled["Entry ID"] = time_off_entry_id(record)
    return cancelled


def build_time_off_edit_record(
    original,
    employee,
    kind,
    start_date,
    end_date=None,
    start_time=None,
    end_time=None,
    notes="",
    project=None,
    holiday_name=None,
    when=None,
    today=None,
    existing=None,
):
    """Append-only update for one active Entry ID.

    The new row keeps that Entry ID, stays Active, and uses Action Edit.
    Duplicate checks skip this Entry ID, so the entry can keep its own
    identity or change any field. Another active entry with the same
    identity still blocks the save. A cancelled entry cannot be edited.
    """
    if not original or not time_off_entry_id(original):
        raise ValueError("Nothing to edit")
    entry_id = time_off_entry_id(original)
    source = original
    if existing is not None:
        latest = latest_time_off_record(existing, entry_id)
        if latest is not None:
            source = latest
    if not time_off_is_active(source):
        raise ValueError("This time off is already cancelled")
    record = build_time_off_record(
        employee,
        kind,
        start_date,
        end_date=end_date,
        start_time=start_time,
        end_time=end_time,
        notes=notes,
        project=project,
        holiday_name=holiday_name,
        when=when,
        entry_id=entry_id,
        today=today,
        existing=None,
    )
    record["Action"] = TIME_OFF_ACTION_EDIT
    if existing is not None and time_off_duplicate_active(
        existing, record, ignore_entry_id=entry_id
    ):
        raise ValueError("This time off is already listed")
    return record


def save_time_off_record(record, spreadsheet=None):
    ws, _created = ensure_time_off_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Time Off worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(TIME_OFF_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Time Off)"


def save_listed_time_off(record, spreadsheet=None):
    """Save one calendar row. The first Vacation write seeds Vacation Balances.

    Viewing the calendar stays read-only. A missing balances tab keeps using
    the built-in allowances until a Vacation request is saved.
    """
    if _cell((record or {}).get("Type")) == TIME_OFF_TYPE_VACATION:
        try:
            ensure_vacation_balances_worksheet(
                spreadsheet if spreadsheet is not None else _gsheets_spreadsheet()
            )
        except Exception:
            pass
    return save_time_off_record(record, spreadsheet=spreadsheet)


def time_off_edit_form_prefix(entry_id):
    return "to_edit_" + _cell(entry_id) + "_"


def ensure_vacation_balances_worksheet(spreadsheet):
    """Create and seed Vacation Balances when the tab is missing.

    An existing Employee header is left alone, so a number Ron or Patti
    already edited is not replaced. Notes may sit above that header.
    """
    title = vacation_balance.SHEET_TITLE
    ws, created, skip = begin_ensure_worksheet(spreadsheet, title)
    if skip:
        return ws, created
    ws = _worksheet_or_none(spreadsheet, title)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=title, rows=40, cols=6)
        for row in vacation_balance.seed_rows():
            ws.append_row(row, value_input_option="RAW")
        created = True
    else:
        try:
            values = sheet_all_values(ws)
        except Exception:
            values = None
        # A failed read must not append a second copy of the defaults.
        if values is not None:
            for row in vacation_balance.seed_rows_if_needed(values):
                ws.append_row(row, value_input_option="RAW")
                created = True
    finish_ensure_worksheet(spreadsheet, title, ws)
    return ws, created


def load_vacation_balance_allowances_readonly(spreadsheet=None):
    """Read Vacation Balances. A missing or unreadable tab uses the built-in defaults."""
    try:
        ss = spreadsheet if spreadsheet is not None else _gsheets_spreadsheet()
        ws = _worksheet_or_none(ss, vacation_balance.SHEET_TITLE)
        if ws is None:
            return vacation_balance.default_allowances()
        return vacation_balance.allowances_from_sheet_values(sheet_all_values(ws))
    except Exception:
        return vacation_balance.default_allowances()


def show_vacation_balance_banner(employee, today=None):
    """Compact remaining-days callout at the top of one employee's time sheet."""
    employee = _cell(employee)
    if employee not in list(EMPLOYEES):
        return
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        records = load_time_off_records_readonly()
        allowances = load_vacation_balance_allowances_readonly()
        banner = vacation_balance.timesheet_banner(employee, allowances, records, today)
    except Exception:
        st.caption("Vacation balance could not be loaded.")
        return
    if banner["over"]:
        st.warning(banner["text"])
    else:
        st.info(banner["text"])


def _show_vacation_day_balance_preview(employee, start, end, records, ignore_entry_id=None):
    """Remaining days, days this range uses, and the balance after saving.

    Shown on the Add and Edit forms when the type is Vacation. The shared
    month grid does not show balances. A request past the allowance warns
    and the Save button stays available.
    """
    employee = _cell(employee)
    if employee not in list(EMPLOYEES):
        return
    try:
        allowances = load_vacation_balance_allowances_readonly()
        preview = vacation_balance.form_preview(
            employee,
            allowances,
            records or [],
            start,
            end,
            ignore_entry_id=ignore_entry_id,
        )
    except Exception:
        st.caption("Vacation balance could not be calculated.")
        return
    if preview["lines"]:
        st.info("\n".join(preview["lines"]))
    if preview["warning"]:
        st.warning(preview["warning"])


def _show_time_off_note_input(prefix, kind):
    """Note field shared by the create form and the inline edit form.

    Project notes, including Other and WSFW, are shown to the whole team.
    Every other type keeps the private-note label.
    """
    if kind == TIME_OFF_TYPE_PROJECT:
        note_kwargs = {}
        if _cell(st.session_state.get(prefix + "project")) == "Other":
            note_kwargs["placeholder"] = "VERTICON"
        st.text_input(
            "Note (shown on the calendar for the whole team)",
            key=prefix + "notes",
            **note_kwargs,
        )
        st.caption("Everyone who opens the calendar can see this note.")
    else:
        st.text_input(
            "Note (optional — do not include medical or other sensitive details)",
            key=prefix + "notes",
        )


def seed_time_off_edit_form(record, today=None):
    """Prefill the inline editor from the latest active row for this Entry ID."""
    prefix = time_off_edit_form_prefix(time_off_entry_id(record))
    kind = _cell((record or {}).get("Type")) or TIME_OFF_TYPE_FULL
    if kind not in TIME_OFF_TYPES:
        kind = TIME_OFF_TYPE_FULL
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    start = time_off_start_date(record) or today
    end = time_off_end_date(record) or start
    project = _cell((record or {}).get("Project"))
    if project not in TIME_OFF_PROJECTS:
        project = TIME_OFF_PROJECTS[0]
    start_t = parse_time_off_time((record or {}).get("Start Time")) or dt_time(8, 0)
    end_t = parse_time_off_time((record or {}).get("End Time")) or dt_time(12, 0)
    st.session_state[prefix + "employee"] = _cell((record or {}).get("Employee"))
    st.session_state[prefix + "type"] = kind
    st.session_state[prefix + "type_applied"] = kind
    st.session_state[prefix + "project"] = project
    st.session_state[prefix + "holiday_name"] = _cell((record or {}).get("Holiday Name"))
    st.session_state[prefix + "notes"] = _cell((record or {}).get("Notes"))
    st.session_state[prefix + "start"] = start
    st.session_state[prefix + "end"] = end
    st.session_state[prefix + "start_time"] = start_t
    st.session_state[prefix + "end_time"] = end_t


def _show_time_off_edit_fields(prefix):
    """Entry fields for an open edit. Session state is seeded before this runs."""
    kind = _cell(st.session_state.get(prefix + "type")) or TIME_OFF_TYPE_FULL
    applied_key = prefix + "type_applied"
    applied = st.session_state.get(applied_key)
    employee_key = prefix + "employee"
    if kind == TIME_OFF_TYPE_HOLIDAY and applied != TIME_OFF_TYPE_HOLIDAY:
        st.session_state[employee_key] = TIME_OFF_ALL_EMPLOYEES
    elif kind != TIME_OFF_TYPE_HOLIDAY and applied == TIME_OFF_TYPE_HOLIDAY:
        if st.session_state.get(employee_key) == TIME_OFF_ALL_EMPLOYEES:
            st.session_state[employee_key] = ""
    ranged_types = (TIME_OFF_TYPE_VACATION, TIME_OFF_TYPE_HOLIDAY, TIME_OFF_TYPE_PROJECT)
    if kind in ranged_types and applied not in ranged_types and applied not in (None, ""):
        st.session_state[prefix + "end"] = st.session_state.get(prefix + "start")
    st.session_state[applied_key] = kind
    if kind == TIME_OFF_TYPE_HOLIDAY:
        employee_options = [TIME_OFF_ALL_EMPLOYEES] + list(EMPLOYEES)
    else:
        employee_options = [""] + list(EMPLOYEES)
    if st.session_state.get(employee_key) not in employee_options:
        st.session_state[employee_key] = employee_options[0]
    st.selectbox("Employee", employee_options, key=employee_key)
    st.selectbox("Type", list(TIME_OFF_TYPES), key=prefix + "type")
    kind = _cell(st.session_state.get(prefix + "type")) or TIME_OFF_TYPE_FULL
    if kind == TIME_OFF_TYPE_PROJECT:
        project_key = prefix + "project"
        if st.session_state.get(project_key) not in TIME_OFF_PROJECTS:
            st.session_state[project_key] = TIME_OFF_PROJECTS[0]
        st.selectbox("Project", list(TIME_OFF_PROJECTS), key=project_key)
    if kind == TIME_OFF_TYPE_HOLIDAY:
        if prefix + "holiday_name" not in st.session_state:
            st.session_state[prefix + "holiday_name"] = ""
        st.text_input("Holiday name", placeholder="Thanksgiving", key=prefix + "holiday_name")
        st.caption(
            "Choose All employees to list one company-wide day off. "
            "A single day uses the same start and end date."
        )
    ranged = kind in ranged_types
    if prefix + "start" not in st.session_state:
        st.session_state[prefix + "start"] = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if prefix + "end" not in st.session_state:
        st.session_state[prefix + "end"] = st.session_state.get(prefix + "start")
    if ranged:
        st.date_input("Start Date", format="MM/DD/YYYY", key=prefix + "start")
        st.date_input("End Date", format="MM/DD/YYYY", key=prefix + "end")
    else:
        st.date_input("Date", format="MM/DD/YYYY", key=prefix + "start")
    if kind == TIME_OFF_TYPE_PARTIAL:
        if prefix + "start_time" not in st.session_state:
            st.session_state[prefix + "start_time"] = dt_time(8, 0)
        if prefix + "end_time" not in st.session_state:
            st.session_state[prefix + "end_time"] = dt_time(12, 0)
        st.time_input("Start Time (Pacific)", key=prefix + "start_time")
        st.time_input("End Time (Pacific)", key=prefix + "end_time")
        st.caption("Partial-day times are Pacific Time and must be on the same date, with the end after the start.")
    _show_time_off_note_input(prefix, kind)
    return kind, ranged


def _show_time_off_edit_form(record, today, records=None):
    """Inline editor under one agenda row. Save appends; Cancel leaves the sheet alone."""
    entry_id = time_off_entry_id(record)
    prefix = time_off_edit_form_prefix(entry_id)
    with st.container(border=True):
        st.caption("Edit this entry. Saving adds a new history row and keeps the earlier one.")
        kind, ranged = _show_time_off_edit_fields(prefix)
        if kind == TIME_OFF_TYPE_VACATION:
            _show_vacation_day_balance_preview(
                st.session_state.get(prefix + "employee", ""),
                st.session_state.get(prefix + "start"),
                st.session_state.get(prefix + "end"),
                records,
                ignore_entry_id=entry_id,
            )
        save_col, discard_col = st.columns(2)
        with save_col:
            save_clicked = st.button(
                "Save changes",
                type="primary",
                key=prefix + "save",
                use_container_width=True,
            )
        with discard_col:
            discard_clicked = st.button(
                "Cancel",
                key=prefix + "discard",
                use_container_width=True,
            )
        if discard_clicked:
            st.session_state.time_off_editing = None
            st.rerun()
        if save_clicked:
            try:
                latest = load_time_off_records_readonly()
                current = latest_time_off_record(latest, entry_id) or record
                edited = build_time_off_edit_record(
                    current,
                    st.session_state.get(prefix + "employee", ""),
                    st.session_state.get(prefix + "type", ""),
                    st.session_state.get(prefix + "start"),
                    end_date=st.session_state.get(prefix + "end") if ranged else None,
                    start_time=st.session_state.get(prefix + "start_time") if kind == TIME_OFF_TYPE_PARTIAL else None,
                    end_time=st.session_state.get(prefix + "end_time") if kind == TIME_OFF_TYPE_PARTIAL else None,
                    notes=st.session_state.get(prefix + "notes", ""),
                    project=st.session_state.get(prefix + "project") if kind == TIME_OFF_TYPE_PROJECT else "",
                    holiday_name=st.session_state.get(prefix + "holiday_name") if kind == TIME_OFF_TYPE_HOLIDAY else "",
                    existing=latest,
                    today=today,
                )
                save_listed_time_off(edited)
            except Exception as exc:
                st.error("Could not save time off: " + str(exc))
            else:
                st.session_state.time_off_editing = None
                st.session_state.time_off_saved = "Saved the calendar changes."
                st.rerun()


def show_time_off_calendar_page():
    """Shared in-app time-off calendar with a month grid, agenda, and list form."""
    st.title("Calendar")
    st.caption(
        "Shared time-off list so everyone can keep track. These are listed time-off "
        "requests, not automatically approved leave. A project note, including Other "
        "and WSFW, shows on the calendar for the whole team. Do not include medical "
        "or other sensitive details in the note."
    )
    if st.button("Back", key="employees_calendar_back", use_container_width=True):
        st.session_state.employees_show_calendar = False
        st.rerun()

    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        records = load_time_off_records_readonly()
        load_ok = True
    except Exception as exc:
        records = []
        load_ok = False
        st.error("Could not load time off: " + friendly_sheets_error_message(exc))

    if st.session_state.get("time_off_year") is None or st.session_state.get("time_off_month") is None:
        st.session_state.time_off_year = today.year
        st.session_state.time_off_month = today.month
    year = int(st.session_state.time_off_year)
    month = int(st.session_state.time_off_month)

    nav1, nav2, nav3 = st.columns(3)
    with nav1:
        if st.button("Previous", key="time_off_prev", use_container_width=True):
            y, m = time_off_shift_month(year, month, -1)
            st.session_state.time_off_year = y
            st.session_state.time_off_month = m
            st.rerun()
    with nav2:
        if st.button("Today", key="time_off_today", use_container_width=True):
            st.session_state.time_off_year = today.year
            st.session_state.time_off_month = today.month
            st.rerun()
    with nav3:
        if st.button("Next", key="time_off_next", use_container_width=True):
            y, m = time_off_shift_month(year, month, 1)
            st.session_state.time_off_year = y
            st.session_state.time_off_month = m
            st.rerun()
    st.subheader(date(year, month, 1).strftime("%B %Y"))

    filter_options = ["All employees"] + list(EMPLOYEES)
    if st.session_state.get("time_off_filter") not in filter_options:
        st.session_state.time_off_filter = "All employees"
    filt_col, ref_col = st.columns([3, 1])
    with filt_col:
        shown = st.selectbox("Show", filter_options, key="time_off_filter")
    with ref_col:
        st.markdown("<div style='height:1.55rem'></div>", unsafe_allow_html=True)
        if st.button("Refresh", key="time_off_refresh", use_container_width=True):
            st.session_state.time_off_refreshed = "Refreshed from the shared list."
            st.rerun()
    if st.session_state.get("time_off_refreshed"):
        st.success(st.session_state.pop("time_off_refreshed"))
    if st.session_state.get("time_off_saved"):
        st.success(st.session_state.pop("time_off_saved"))

    employee_filter = None if shown == "All employees" else shown
    if load_ok:
        st.markdown(
            time_off_month_grid_markup(year, month, records, today=today, employee=employee_filter),
            unsafe_allow_html=True,
        )
    else:
        st.info("Calendar grid is unavailable until the list can be loaded.")

    st.markdown("---")
    st.subheader("Agenda")
    st.caption(
        "Time off that falls in this month. Edit and cancel keep a history row "
        "instead of rewriting or deleting the old one."
    )
    month_rows = time_off_for_month(records, year, month, employee=employee_filter) if load_ok else []
    if not load_ok:
        pass
    elif not month_rows:
        st.info("No listed time off in " + date(year, month, 1).strftime("%B %Y") + ".")
    else:
        for record in month_rows:
            entry_id = time_off_entry_id(record)
            st.markdown("**" + time_off_summary_text(record) + "**")
            pending = _cell(st.session_state.get("time_off_confirm_cancel"))
            editing = _cell(st.session_state.get("time_off_editing"))
            if pending == entry_id:
                st.warning(
                    "Cancel this listed request? It will be marked cancelled and kept in history, not deleted."
                )
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("Confirm cancel", key="time_off_confirm_" + entry_id, use_container_width=True):
                        try:
                            save_listed_time_off(build_time_off_cancel_record(record))
                        except Exception as exc:
                            st.error("Could not cancel: " + str(exc))
                        else:
                            st.session_state.time_off_confirm_cancel = None
                            if editing == entry_id:
                                st.session_state.time_off_editing = None
                            st.session_state.time_off_saved = "Cancelled the listed request."
                            st.rerun()
                with c2:
                    if st.button("Never mind", key="time_off_never_" + entry_id, use_container_width=True):
                        st.session_state.time_off_confirm_cancel = None
                        st.rerun()
            elif editing == entry_id:
                _show_time_off_edit_form(record, today, records=records)
            else:
                # Side by side on a desktop. Streamlit stacks these columns on a phone.
                edit_col, cancel_col = st.columns(2)
                with edit_col:
                    if st.button("Edit", key="time_off_edit_" + entry_id, use_container_width=True):
                        st.session_state.time_off_editing = entry_id
                        st.session_state.time_off_confirm_cancel = None
                        seed_time_off_edit_form(record, today=today)
                        st.rerun()
                with cancel_col:
                    if st.button("Cancel request", key="time_off_cancel_" + entry_id, use_container_width=True):
                        st.session_state.time_off_confirm_cancel = entry_id
                        st.rerun()

    if load_ok:
        cancelled = [
            r for r in time_off_for_month(
                records, year, month, employee=employee_filter, include_cancelled=True
            )
            if not time_off_is_active(r)
        ]
        if cancelled:
            with st.expander("Cancelled requests this month"):
                for record in cancelled:
                    st.markdown(time_off_summary_text(record) + " — Cancelled")

    st.markdown("---")
    gen = int(st.session_state.get("time_off_form_gen") or 0)
    prefix = "to_form_" + str(gen) + "_"
    with st.expander("List time off", expanded=True):
        st.caption("This lists a request on the shared calendar. It is not an approval.")
        kind = _cell(st.session_state.get(prefix + "type")) or TIME_OFF_TYPE_FULL
        applied_key = prefix + "type_applied"
        applied = st.session_state.get(applied_key)
        employee_key = prefix + "employee"
        if kind == TIME_OFF_TYPE_HOLIDAY and applied != TIME_OFF_TYPE_HOLIDAY:
            st.session_state[employee_key] = TIME_OFF_ALL_EMPLOYEES
        elif kind != TIME_OFF_TYPE_HOLIDAY and applied == TIME_OFF_TYPE_HOLIDAY:
            if st.session_state.get(employee_key) == TIME_OFF_ALL_EMPLOYEES:
                st.session_state[employee_key] = ""
        st.session_state[applied_key] = kind
        if kind == TIME_OFF_TYPE_HOLIDAY:
            employee_options = [TIME_OFF_ALL_EMPLOYEES] + list(EMPLOYEES)
        else:
            employee_options = [""] + list(EMPLOYEES)
        st.selectbox("Employee", employee_options, key=employee_key)
        st.selectbox("Type", list(TIME_OFF_TYPES), key=prefix + "type")
        kind = _cell(st.session_state.get(prefix + "type")) or TIME_OFF_TYPE_FULL
        if kind == TIME_OFF_TYPE_PROJECT:
            st.selectbox("Project", list(TIME_OFF_PROJECTS), key=prefix + "project")
        if kind == TIME_OFF_TYPE_HOLIDAY:
            st.text_input("Holiday name", placeholder="Thanksgiving", key=prefix + "holiday_name")
            st.caption(
                "Choose All employees to list one company-wide day off. "
                "A single day uses the same start and end date."
            )
        default_day = today
        if date(year, month, 1) <= today <= (
            date(year, 12, 31) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
        ):
            default_day = today
        else:
            default_day = date(year, month, 1)
        ranged = kind in (TIME_OFF_TYPE_VACATION, TIME_OFF_TYPE_HOLIDAY, TIME_OFF_TYPE_PROJECT)
        if ranged:
            st.date_input("Start Date", value=default_day, format="MM/DD/YYYY", key=prefix + "start")
            st.date_input("End Date", value=default_day, format="MM/DD/YYYY", key=prefix + "end")
        else:
            st.date_input("Date", value=default_day, format="MM/DD/YYYY", key=prefix + "start")
        if kind == TIME_OFF_TYPE_PARTIAL:
            st.time_input("Start Time (Pacific)", value=dt_time(8, 0), key=prefix + "start_time")
            st.time_input("End Time (Pacific)", value=dt_time(12, 0), key=prefix + "end_time")
            st.caption("Partial-day times are Pacific Time and must be on the same date, with the end after the start.")
        _show_time_off_note_input(prefix, kind)
        if kind == TIME_OFF_TYPE_VACATION:
            if load_ok:
                _show_vacation_day_balance_preview(
                    st.session_state.get(employee_key, ""),
                    st.session_state.get(prefix + "start"),
                    st.session_state.get(prefix + "end"),
                    records,
                )
            else:
                st.caption("Vacation balance is unavailable until the calendar list can be loaded.")
        if st.button("Save request", type="primary", key=prefix + "save", use_container_width=True):
            try:
                latest = load_time_off_records_readonly()
                record = build_time_off_record(
                    st.session_state.get(prefix + "employee", ""),
                    st.session_state.get(prefix + "type", ""),
                    st.session_state.get(prefix + "start"),
                    end_date=st.session_state.get(prefix + "end") if ranged else None,
                    start_time=st.session_state.get(prefix + "start_time") if kind == TIME_OFF_TYPE_PARTIAL else None,
                    end_time=st.session_state.get(prefix + "end_time") if kind == TIME_OFF_TYPE_PARTIAL else None,
                    notes=st.session_state.get(prefix + "notes", ""),
                    project=st.session_state.get(prefix + "project") if kind == TIME_OFF_TYPE_PROJECT else "",
                    holiday_name=st.session_state.get(prefix + "holiday_name") if kind == TIME_OFF_TYPE_HOLIDAY else "",
                    existing=latest,
                    today=today,
                )
                save_listed_time_off(record)
            except Exception as exc:
                st.error("Could not save time off: " + str(exc))
            else:
                st.session_state.time_off_form_gen = gen + 1
                st.session_state.time_off_saved = "Saved the listed time-off request."
                st.rerun()


def employee_has_timesheet(name):
    """True when this employee gets a time sheet (official weekly form or Anthony's form)."""
    name = _cell(name)
    return name in list(TIMESHEET_EMPLOYEES) or name == ANTHONY_TIMESHEET_EMPLOYEE


def employee_has_official_weekly_timesheet(name):
    """True for the employees on the official Central Valley Helicopters weekly form."""
    return _cell(name) in list(TIMESHEET_EMPLOYEES)


def employee_has_anthony_timesheet(name):
    """True only for Anthony Root's separate official form."""
    return _cell(name) == ANTHONY_TIMESHEET_EMPLOYEE


def timesheet_week_start(value, today=None):
    """Sunday that starts the week containing value, matching the form's Week of (Sunday's Date)."""
    day = parse_equipment_date(value)
    if day is None:
        today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
        day = today
    return day - timedelta(days=(day.weekday() + 1) % 7)


def timesheet_day_dates(week_of, today=None):
    start = timesheet_week_start(week_of, today=today)
    return [start + timedelta(days=i) for i in range(7)]


def timesheet_day_column(day_label, field):
    return _cell(day_label) + " " + _cell(field)


def timesheet_location_columns():
    """Per-day clock-in and clock-out readings on the weekly time-sheet row."""
    cols = []
    for day in TIMESHEET_DAYS:
        for _kind, prefix, _label in TIMESHEET_LOCATION_KINDS:
            for suffix in ("Lat", "Lon", "Accuracy", "Time"):
                cols.append(timesheet_day_column(day, prefix + " " + suffix))
    return cols


def timesheet_late_columns():
    """Flag when a clock-out was entered after the shift, not at the time."""
    return [timesheet_day_column(day, "Clock Out Late") for day in TIMESHEET_DAYS]


def timesheet_location_column(day, kind, suffix):
    prefix = "Clock In" if kind == "in" else "Clock Out"
    return timesheet_day_column(day, prefix + " " + suffix)


def _timesheet_pacific(when=None):
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    if when.tzinfo is None:
        return when.replace(tzinfo=ZoneInfo("America/Los_Angeles"))
    return when.astimezone(ZoneInfo("America/Los_Angeles"))


def timesheet_location_stamp(lat=None, lon=None, accuracy=None, when=None, available=True):
    """One clock reading. Unavailable stores the words 'not available' and the Pacific time."""
    stamp_time = _timesheet_pacific(when).strftime("%Y-%m-%d %H:%M:%S")
    if not available:
        return {"lat": TIMESHEET_LOCATION_UNAVAILABLE, "lon": "", "accuracy": "", "time": stamp_time}
    try:
        lat_n = float(lat)
        lon_n = float(lon)
    except (TypeError, ValueError):
        return {"lat": TIMESHEET_LOCATION_UNAVAILABLE, "lon": "", "accuracy": "", "time": stamp_time}
    if not (-90 <= lat_n <= 90 and -180 <= lon_n <= 180):
        return {"lat": TIMESHEET_LOCATION_UNAVAILABLE, "lon": "", "accuracy": "", "time": stamp_time}
    acc = ""
    if accuracy is not None and _cell(accuracy):
        try:
            acc_n = float(accuracy)
        except (TypeError, ValueError):
            acc_n = None
        if acc_n is not None and acc_n >= 0:
            if abs(acc_n - round(acc_n)) < 1e-6:
                acc = str(int(round(acc_n)))
            else:
                acc = "%.1f" % acc_n
    return {
        "lat": "%.6f" % lat_n,
        "lon": "%.6f" % lon_n,
        "accuracy": acc,
        "time": stamp_time,
    }


def timesheet_stamp_from_geolocation(data, when=None):
    """Turn one browser geolocation payload into a stamp.

    None means the phone has not answered yet. An error, a denial, or an
    unusable payload is 'not available'. This is one reading, not a watch.
    """
    if data is None:
        return None
    if isinstance(data, dict) and data.get("error"):
        return timesheet_location_stamp(available=False, when=when)
    coords = data.get("coords") if isinstance(data, dict) and isinstance(data.get("coords"), dict) else data
    if not isinstance(coords, dict):
        return timesheet_location_stamp(available=False, when=when)
    return timesheet_location_stamp(
        coords.get("latitude", coords.get("lat")),
        coords.get("longitude", coords.get("lon") if coords.get("lon") is not None else coords.get("lng")),
        coords.get("accuracy"),
        when=when,
    )


def timesheet_apply_location_stamps(record, location_stamps=None):
    """Write stamp columns onto a time-sheet record. Missing readings stay blank."""
    record = record if isinstance(record, dict) else {}
    for day in TIMESHEET_DAYS:
        for kind, _prefix, _label in TIMESHEET_LOCATION_KINDS:
            for suffix in ("Lat", "Lon", "Accuracy", "Time"):
                record.setdefault(timesheet_location_column(day, kind, suffix), "")
    for day, kinds in (location_stamps or {}).items():
        if day not in TIMESHEET_DAYS or not isinstance(kinds, dict):
            continue
        for kind, _prefix, _label in TIMESHEET_LOCATION_KINDS:
            stamp = kinds.get(kind)
            if not isinstance(stamp, dict) or not _cell(stamp.get("lat")):
                continue
            record[timesheet_location_column(day, kind, "Lat")] = _cell(stamp.get("lat"))
            record[timesheet_location_column(day, kind, "Lon")] = _cell(stamp.get("lon"))
            record[timesheet_location_column(day, kind, "Accuracy")] = _cell(stamp.get("accuracy"))
            record[timesheet_location_column(day, kind, "Time")] = _cell(stamp.get("time"))
    return record


def timesheet_location_stamps_from_record(record):
    """Read stored clock readings back into {day: {in|out: stamp}}."""
    stamps = {}
    for day in TIMESHEET_DAYS:
        for kind, _prefix, _label in TIMESHEET_LOCATION_KINDS:
            lat = _cell((record or {}).get(timesheet_location_column(day, kind, "Lat")))
            clock_time = _cell((record or {}).get(timesheet_location_column(day, kind, "Time")))
            if not lat and not clock_time:
                continue
            if not lat:
                lat = TIMESHEET_LOCATION_UNAVAILABLE
            stamps.setdefault(day, {})[kind] = {
                "lat": lat,
                "lon": _cell((record or {}).get(timesheet_location_column(day, kind, "Lon"))),
                "accuracy": _cell((record or {}).get(timesheet_location_column(day, kind, "Accuracy"))),
                "time": _cell((record or {}).get(timesheet_location_column(day, kind, "Time"))),
            }
    return stamps


def timesheet_day_label_for_date(day, week_of, today=None):
    """Day name (Sun … Sat) when day falls in that time-sheet week, else ''."""
    target = parse_equipment_date(day)
    if target is None:
        return ""
    for label, current in zip(TIMESHEET_DAYS, timesheet_day_dates(week_of, today=today)):
        if current == target:
            return label
    return ""


def timesheet_columns():
    cols = ["Timestamp", "Entry ID", "Action", "Employee", "Week Of"]
    for day in TIMESHEET_DAYS:
        for field, _label in TIMESHEET_DAY_FIELDS:
            cols.append(timesheet_day_column(day, field))
    cols.extend([
        "Mileage Start", "Mileage End", "Mileage Miles", "Mileage Rate", "Mileage Amount",
        "Parts", "Fuel", "Other Reimb", "Reimb Total",
        "Comments", "Signature", "Signature Date", "Initials", "Content Hash", "Status",
    ])
    cols.extend(timesheet_location_columns())
    return cols


def timesheet_leave_columns():
    """Day columns for vacation and sick on the official weekly sheet."""
    cols = []
    for day in TIMESHEET_DAYS:
        for field in TIMESHEET_LEAVE_FIELDS:
            cols.append(timesheet_day_column(day, field))
    return cols


def timesheet_leave_hours(value):
    """Paid-leave hours. Blank or missing older cells load as 0."""
    number = timesheet_parse_number(value)
    if number is None:
        return 0.0
    return float(number)


def timesheet_weekly_hour_totals(record):
    """Worked hours stay CVH + Forestry + BNSF. Paid leave is separate.

    Total hours including paid leave is worked plus vacation, sick, and
    CVH Paid Holiday. Reimbursement dollars are not part of these hour totals.
    """
    record = record or {}
    worked = 0.0
    leave = {field: 0.0 for field in TIMESHEET_LEAVE_FIELDS}
    for day in TIMESHEET_DAYS:
        for field in TIMESHEET_WORKED_HOUR_FIELDS:
            number = timesheet_parse_number(record.get(timesheet_day_column(day, field)))
            if number is not None:
                worked += number
        for field in TIMESHEET_LEAVE_FIELDS:
            leave[field] += timesheet_leave_hours(record.get(timesheet_day_column(day, field)))
    worked = round(worked, 2)
    for field in leave:
        leave[field] = round(leave[field], 2)
    paid = round(sum(leave.values()), 2)
    totals = {"Worked Hours": worked}
    totals.update(leave)
    totals["Total Hours Including Paid Leave"] = round(worked + paid, 2)
    return totals


TIMESHEET_TOTAL_HOUR_ROWS = (
    "CVH Hours", "Forestry Hours", "BNSF Hours", "Vacation Hours", "Sick Hours",
    "CVH Paid Holiday",
)


def timesheet_grid_totals(record):
    """Totals for the grid on the printed weekly sheet (PDF and Excel).

    rows: weekly sum of each hour row (CVH, Forestry, BNSF, Vacation, Sick, CVH Paid Holiday).
    days: per-day sum of worked plus paid leave, in TIMESHEET_DAYS order.
    grand: the week's grand total, the same as Total Hours Including Paid Leave.
    Blank cells count as 0. Location, Perdiem Rate and Other are not hours.
    """
    record = record or {}
    rows = {}
    for field in TIMESHEET_TOTAL_HOUR_ROWS:
        total = 0.0
        for day in TIMESHEET_DAYS:
            raw = record.get(timesheet_day_column(day, field))
            if field in TIMESHEET_LEAVE_FIELDS:
                total += timesheet_leave_hours(raw)
            else:
                number = timesheet_parse_number(raw)
                if number is not None:
                    total += number
        rows[field] = round(total, 2)
    days = [timesheet_day_hour_breakdown(record, day)["Total"] for day in TIMESHEET_DAYS]
    grand = round(sum(days), 2)
    return {"rows": rows, "days": days, "grand": grand}


def timesheet_hour_total_lines(record):
    """Labeled hour totals. Worked hours do not include paid leave."""
    totals = timesheet_weekly_hour_totals(record)
    return [
        "Worked hours: " + timesheet_format_hours(totals["Worked Hours"]),
        "Vacation: " + timesheet_format_hours(totals["Vacation Hours"]),
        "Sick: " + timesheet_format_hours(totals["Sick Hours"]),
        "CVH Paid Holiday: " + timesheet_format_hours(totals["CVH Paid Holiday"]),
        "Total hours including paid leave: " + timesheet_format_hours(totals["Total Hours Including Paid Leave"]),
    ]


def timesheet_day_hour_breakdown(record, day):
    """Hours for one day on the official weekly sheet.

    Worked is CVH + Forestry + BNSF. Total is worked plus vacation, sick, and CVH Paid Holiday.
    Missing or blank worked-hour cells count as 0. Reimbursement dollars are
    not part of these hour totals.
    """
    record = record or {}
    parts = {}
    worked = 0.0
    for field, key in (
        ("CVH Hours", "CVH"),
        ("Forestry Hours", "Forestry"),
        ("BNSF Hours", "BNSF"),
    ):
        number = timesheet_parse_number(record.get(timesheet_day_column(day, field)))
        hours = round(number, 2) if number is not None else 0.0
        parts[key] = hours
        worked += hours
    vacation = round(timesheet_leave_hours(record.get(timesheet_day_column(day, "Vacation Hours"))), 2)
    sick = round(timesheet_leave_hours(record.get(timesheet_day_column(day, "Sick Hours"))), 2)
    paid_holiday = round(timesheet_leave_hours(record.get(timesheet_day_column(day, "CVH Paid Holiday"))), 2)
    worked = round(worked, 2)
    parts["Vacation"] = vacation
    parts["Sick"] = sick
    parts["CVH Paid Holiday"] = paid_holiday
    parts["Worked"] = worked
    parts["Total"] = round(worked + vacation + sick + paid_holiday, 2)
    return parts


def timesheet_hour_summary_rows(record, dates=None):
    """Per-day rows plus a Week Total row for the entry-screen summary table.

    dates is an optional 7-item sequence of date values aligned with
    TIMESHEET_DAYS. Each row has Day, Date, CVH, Forestry, BNSF, Vacation,
    Sick, CVH Paid Holiday, Worked, and Total. Week Total sums each hour column.
    """
    rows = []
    week = {key: 0.0 for key in (
        "CVH", "Forestry", "BNSF", "Vacation", "Sick", "CVH Paid Holiday", "Worked", "Total",
    )}
    for i, day in enumerate(TIMESHEET_DAYS):
        parts = timesheet_day_hour_breakdown(record, day)
        day_date = ""
        if dates is not None and i < len(dates) and dates[i] is not None:
            value = dates[i]
            day_date = value.isoformat() if hasattr(value, "isoformat") else _cell(value)
        row = {"Day": day, "Date": day_date}
        row.update(parts)
        rows.append(row)
        for key in week:
            week[key] = round(week[key] + parts[key], 2)
    total_row = {"Day": "Week Total", "Date": ""}
    total_row.update(week)
    rows.append(total_row)
    return rows


def timesheet_hour_summary_display_rows(rows):
    """Format summary rows for a display-only entry-screen table."""
    display = []
    for row in rows or []:
        day_label = _cell(row.get("Day"))
        day_date = _cell(row.get("Date"))
        if day_label != "Week Total" and day_date:
            day_label = day_label + " " + day_date
        display.append({
            "Day": day_label,
            "CVH": timesheet_format_hours(row.get("CVH")) or "0",
            "Forestry": timesheet_format_hours(row.get("Forestry")) or "0",
            "BNSF": timesheet_format_hours(row.get("BNSF")) or "0",
            "Vacation": timesheet_format_hours(row.get("Vacation")) or "0",
            "Sick": timesheet_format_hours(row.get("Sick")) or "0",
            "CVH Paid Holiday": timesheet_format_hours(row.get("CVH Paid Holiday")) or "0",
            "Worked": timesheet_format_hours(row.get("Worked")) or "0",
            "Total": timesheet_format_hours(row.get("Total")) or "0",
        })
    return display


def timesheet_hour_summary_short_date(value):
    """Turn an ISO date or 'Sun 2026-11-08' label into 'Sun 11/08'."""
    text = _cell(value)
    day_part = ""
    date_part = text
    if " " in text:
        day_part, date_part = text.split(" ", 1)
    parsed = parse_equipment_date(date_part)
    if parsed is None:
        parsed = parse_equipment_date(text)
    if parsed is None:
        return text
    stamp = "%02d/%02d" % (parsed.month, parsed.day)
    if day_part:
        return day_part + " " + stamp
    return stamp


def timesheet_hour_summary_html(rows):
    """Compact, display-only hour table that fits a ~380-400px phone width.

    Short headers and MM/DD dates are used on a narrow screen. Wider screens
    keep the full column names and the same one-line day labels.
    """
    headers = (
        ("Day", "Day"),
        ("CVH", "CVH"),
        ("For", "Forestry"),
        ("BNSF", "BNSF"),
        ("Vac", "Vacation"),
        ("Sick", "Sick"),
        ("Hol", "CVH Paid Holiday"),
        ("Wkd", "Worked"),
        ("Tot", "Total"),
    )
    keys = ("Day", "CVH", "Forestry", "BNSF", "Vacation", "Sick", "CVH Paid Holiday", "Worked", "Total")
    parts = [
        "<style>"
        ".cvh-hour-wrap{overflow-x:auto;margin:0.15rem 0 0.55rem 0;}"
        ".cvh-hour-summary{width:100%;max-width:100%;min-width:24rem;border-collapse:collapse;"
        "table-layout:fixed;font-size:16px;box-sizing:border-box;}"
        ".cvh-hour-summary th,.cvh-hour-summary td{padding:0.14rem 0.06rem;"
        "vertical-align:top;box-sizing:border-box;min-width:0;}"
        ".cvh-hour-summary td{overflow:hidden;}"
        ".cvh-hour-summary th{border-bottom:1px solid #bbb;white-space:normal;line-height:1.15;}"
        ".cvh-hour-summary td.num{text-align:right;white-space:nowrap;}"
        ".cvh-hour-summary th.num{text-align:center;white-space:normal;}"
        ".cvh-hour-summary .day{text-align:left;white-space:nowrap;}"
        ".cvh-hour-summary .full{display:none;}"
        ".cvh-hour-summary col.day{width:18%;}"
        ".cvh-hour-summary col.num{width:10.25%;}"
        "@media (min-width:560px){"
        ".cvh-hour-summary{font-size:20px;}"
        ".cvh-hour-summary th,.cvh-hour-summary td{padding:0.35rem 0.35rem;}"
        ".cvh-hour-summary .full{display:inline;}"
        ".cvh-hour-summary .short{display:none;}"
        "}"
        "</style>",
        "<div class='cvh-hour-wrap'>",
        "<table class='cvh-hour-summary'><colgroup>",
        "<col class='day'>",
        "<col class='num'><col class='num'><col class='num'><col class='num'>",
        "<col class='num'><col class='num'><col class='num'><col class='num'>",
        "</colgroup><thead><tr>",
    ]
    for i, (short, full) in enumerate(headers):
        cls = "day" if i == 0 else "num"
        if short == full:
            label = short
        else:
            label = (
                "<span class='short'>" + short + "</span>"
                "<span class='full'>" + full + "</span>"
            )
        parts.append("<th class='%s'>%s</th>" % (cls, label))
    parts.append("</tr></thead><tbody>")
    for row in timesheet_hour_summary_display_rows(rows):
        is_total = row.get("Day") == "Week Total"
        row_style = "font-weight:700;border-top:1px solid #bbb;background:#f6f6f6;" if is_total else ""
        parts.append("<tr>")
        for i, key in enumerate(keys):
            cls = "day" if i == 0 else "num"
            value = row.get(key, "0")
            if i == 0:
                if is_total:
                    value = (
                        "<span class='short'>Week</span>"
                        "<span class='full'>Week Total</span>"
                    )
                else:
                    value = timesheet_hour_summary_short_date(value)
            parts.append(
                "<td class='%s' style='%s'>%s</td>" % (cls, row_style, value)
            )
        parts.append("</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def timesheet_screen_font_markup(marker="cvh-timesheet-page"):
    """Larger type for the time-sheet screens, and for WPS training when asked.

    About 20px (18px on a phone) for labels, inputs, captions, tables, and
    buttons that follow the marker, including widgets inside columns. The
    header nav is earlier in the page and stays the normal size.
    """
    marker = marker or "cvh-timesheet-page"
    targets = (
        "[data-testid='stMarkdownContainer'] p",
        "[data-testid='stCaptionContainer'] p",
        "label p",
        "[data-testid='stWidgetLabel'] p",
        "input",
        "textarea",
        "[data-baseweb='select'] div",
        "button",
        "[data-testid='stDataFrame'] div",
    )
    prefix = "[data-testid='stElementContainer']:has(#" + marker + ") ~ * "
    rules = ",".join(prefix + target for target in targets)
    return (
        "<style>"
        + rules
        + "{font-size:20px !important;line-height:1.25 !important;}"
        "@media (max-width:480px){"
        + rules
        + "{font-size:18px !important;}"
        "}"
        "</style>"
        "<div id='" + marker + "'></div>"
    )


def timesheet_day_expander_title(day, day_date=None, total_hours=None, is_today=False):
    """Entry-screen expander label. Widget keys stay unchanged."""
    label = _cell(day)
    if day_date is not None and _cell(day_date):
        value = day_date
        label += "  " + (value.isoformat() if hasattr(value, "isoformat") else _cell(value))
    hours = timesheet_parse_number(total_hours)
    if hours:
        formatted = timesheet_format_hours(hours)
        if formatted:
            label += " — " + formatted + " hrs"
    if is_today:
        label = "📍 " + label + " — TODAY"
    return label


def timesheet_today_banner(today):
    """Heading above the day list. Empty when today is missing."""
    if today is None:
        return ""
    return "Today: " + today.strftime("%A, %B ") + str(today.day) + today.strftime(", %Y")


def timesheet_show_today_banner(today, dates):
    """Colored banner only when the week on screen includes the Pacific today."""
    if today is None or today not in (dates or []):
        return
    st.markdown(
        "<div style='background:#fef3c7;color:#78350f;border:1px solid #d97706;"
        "border-radius:8px;padding:0.45rem 0.7rem;font-weight:700;margin:0.2rem 0 0.5rem'>"
        + timesheet_today_banner(today)
        + "</div>",
        unsafe_allow_html=True,
    )


def timesheet_hours_from_clocks(clock_in, clock_out):
    """Hours from clock-in to clock-out. None when a time is missing or clock-out is earlier."""
    try:
        return duty_log.same_day_hours(clock_in, clock_out)
    except (TypeError, ValueError):
        return None


def apply_pending_clock_out(employee, dates, prefix):
    """Drop a clock-out chosen from the forgotten-clock warning onto that day."""
    pending = st.session_state.get("forgot_apply_" + employee)
    if not pending:
        return
    wanted = pending.get("date")
    match = None
    for day_date in dates or []:
        if day_date.isoformat() == wanted:
            match = day_date
            break
    if match is None:
        return
    day_name = TIMESHEET_DAYS[list(dates).index(match)]
    st.session_state[prefix + day_name + "_clock_out"] = pending.get("time")
    st.session_state[prefix + "day_pick"] = day_name
    st.session_state.pop("forgot_apply_" + employee, None)


def show_forgotten_clock_warnings(records, employee="", prefix="", on_time=None):
    """Prominent warning, and a clock-out box when this page can store that time."""
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    shifts = duty_log.forgotten_clock_outs(records, now=now)
    if employee:
        shifts = [item for item in shifts if item["employee"] == employee]
    for shift in shifts:
        st.error(shift["message"])
        if on_time is None:
            continue
        time_key = prefix + "forgot_out_" + shift["date"].isoformat()
        chosen = st.time_input("Clock out for " + shift["date"].isoformat(), key=time_key, step=timedelta(minutes=1))
        if st.button("Use this clock-out", key=prefix + "forgot_btn_" + shift["date"].isoformat(), use_container_width=True):
            on_time(shift, chosen)
            st.rerun()
    return shifts


FIX_CLOCKOUT_LINK = "?fix_clockout=1"


def take_fix_clockout_link():
    """Open the forgotten clock-out box from a reminder link, then drop the parameter."""
    try:
        params = st.query_params
        value = params.get("fix_clockout")
    except Exception:
        return False
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    if str(value or "") != "1":
        return False
    st.session_state["fix_clockout_open"] = True
    try:
        del params["fix_clockout"]
    except Exception:
        pass
    return True


def _open_clock_records(employee):
    """Clock rows from both weekly sheets. A missing tab is simply empty."""
    rows = []
    try:
        rows.extend(load_timesheet_records_readonly(employee=employee) or [])
    except Exception:
        pass
    try:
        rows.extend(load_anthony_timesheet_records_readonly(employee=employee) or [])
    except Exception:
        pass
    return rows


def save_entered_late_clock_out(employee, shift_date, clock_out_dt):
    """Write the clock-out time and a late flag. Does not change other cells."""
    week = timesheet_week_start(shift_date)
    day = TIMESHEET_DAYS[(shift_date - week).days]
    sheet_title = ANTHONY_TIMESHEET_SHEET_TITLE if employee_has_anthony_timesheet(employee) else TIMESHEET_SHEET_TITLE
    stamp = {
        "lat": TIMESHEET_LOCATION_UNAVAILABLE,
        "lon": "",
        "accuracy": "",
        "time": clock_out_dt.strftime("%Y-%m-%d %H:%M:%S"),
    }
    wrote = save_timesheet_location_stamp(
        employee, week, day, "out", stamp, sheet_title=sheet_title,
    )
    book = _gsheets_spreadsheet()
    if sheet_title == ANTHONY_TIMESHEET_SHEET_TITLE:
        ws, _created = ensure_anthony_timesheets_worksheet(book)
    else:
        ws, _created = ensure_timesheets_worksheet(book)
    ensure_timesheet_late_columns(ws)
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    column = timesheet_day_column(day, "Clock Out Late")
    if column in header and "Employee" in header and "Week Of" in header:
        existing = sheet_all_values(ws) if hasattr(ws, "get_all_values") else []
        emp_col = header.index("Employee")
        week_col = header.index("Week Of")
        week_text = format_equipment_date(week)
        for number, row in enumerate(existing[1:], start=2):
            row = list(row) + [""] * (len(header) - len(row))
            if _cell(row[emp_col]) == _cell(employee) and format_equipment_date(row[week_col]) == week_text:
                ws.update_cell(number, header.index(column) + 1, "Yes")
                break
    return wrote


def show_forgot_clockout_box(employee, records):
    """Ask for the time they stopped when a clock-in has been open 12 hours or more."""
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    shifts = [item for item in duty_log.forgotten_clock_outs(records, now=now) if item["employee"] == employee]
    forced = bool(st.session_state.get("fix_clockout_open"))
    pending = st.session_state.get("late_clockout_" + employee)
    if pending:
        st.markdown("**Forgot to clock out?**")
        st.caption("Flight time for " + str(pending.get("date")) + ", then the clock-out is saved.")
        outcome = flight_time.render_clock_out_step(employee, pending.get("date"), "late_flt_")
        if outcome is None:
            return shifts
        if outcome != "skipped":
            try:
                flight_time.save_flight_rows(outcome, _gsheets_spreadsheet())
            except Exception as exc:
                st.error("Could not save flight time. " + str(exc)[:200])
                return shifts
        stop = duty_log._parse_stamp(pending.get("stop"))
        shift_date = parse_equipment_date(pending.get("date"))
        if stop is not None and shift_date is not None:
            save_entered_late_clock_out(employee, shift_date, stop)
        st.session_state.pop("late_clockout_" + employee, None)
        st.session_state["fix_clockout_open"] = False
        st.success("Clock-out saved.")
        st.rerun()
    if not shifts:
        if forced:
            st.info("No clock-in has been open for 12 hours.")
            st.session_state["fix_clockout_open"] = False
        return shifts
    for shift in shifts:
        hide_key = "forgot_still_" + employee + "_" + shift["date"].isoformat()
        if st.session_state.get(hide_key) and not forced:
            continue
        st.markdown("**Forgot to clock out?**")
        st.error(shift["message"])
        out_date = shift["date"]
        if shift["date"] < now.date():
            out_date = st.date_input(
                "Date you stopped",
                value=shift["date"],
                max_value=now.date(),
                key="late_date_" + shift["date"].isoformat(),
            )
        chosen = st.time_input(
            "Clock out for " + shift["date"].isoformat(),
            key="late_time_" + shift["date"].isoformat(),
            step=timedelta(minutes=1),
        )
        clock_in = duty_log._parse_stamp(shift["date"].isoformat() + " " + shift["clock_in"] + ":00")
        stop = None
        if out_date is not None and chosen is not None:
            stop = datetime.combine(out_date, chosen).replace(tzinfo=ZoneInfo("America/Los_Angeles"))
        save_col, still_col = st.columns(2)
        with save_col:
            if st.button("Save clock-out", key="late_save_" + shift["date"].isoformat(), use_container_width=True):
                error = duty_log.late_clock_out_error(clock_in, stop, now)
                if error:
                    st.error(error)
                elif flight_time.is_flight_pilot(employee):
                    st.session_state["late_clockout_" + employee] = {
                        "date": shift["date"].isoformat(),
                        "stop": stop.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    st.rerun()
                else:
                    save_entered_late_clock_out(employee, shift["date"], stop)
                    st.session_state["fix_clockout_open"] = False
                    st.success("Clock-out saved.")
                    st.rerun()
        with still_col:
            if st.button("Still working", key="late_still_" + shift["date"].isoformat(), use_container_width=True):
                st.session_state[hide_key] = True
                st.session_state["fix_clockout_open"] = False
                st.rerun()
    return shifts


def timesheet_sync_cvh_to_clocks(prefix, day, saved_cvh):
    """CVH hours follow the clocks. A typed number stays only until a clock time changes.

    Missing clock times never wipe a saved CVH value. Recompute only when both
    times are present and one of them changed after the field was first shown.
    """
    clock_in = st.session_state.get(prefix + day + "_clock_in")
    clock_out = st.session_state.get(prefix + day + "_clock_out")
    duty_hours = timesheet_hours_from_clocks(clock_in, clock_out)
    sig = (duty_log.format_clock(clock_in) or "") + "|" + (duty_log.format_clock(clock_out) or "")
    seen_key = prefix + day + "_cvh_clocks"
    cvh_key = prefix + day + "_CVH"
    seen = st.session_state.get(seen_key)
    current = st.session_state.get(cvh_key, saved_cvh)
    if seen != sig and duty_hours is not None and seen is not None:
        st.session_state[cvh_key] = timesheet_format_hours(duty_hours)
    elif seen is None and duty_hours is not None and not str(current or "").strip():
        st.session_state[cvh_key] = timesheet_format_hours(duty_hours)
    if seen != sig:
        st.session_state[seen_key] = sig
    return duty_hours


def timesheet_seed_kept_days(prefix, saved, days, fields):
    """Copy saved day fields into session once. This is not a widget, so it survives a hidden day."""
    store = st.session_state.setdefault(prefix + "kept_days", {})
    if store.get("_seeded"):
        return store
    saved = saved or {}
    for day in days:
        bucket = store.setdefault(day, {})
        for field, _label in fields:
            bucket[field] = saved.get(timesheet_day_column(day, field), "")
    store["_seeded"] = True
    return store


def timesheet_kept_day_value(prefix, day, field, widget_key, saved_default=""):
    """Widget value when that day is on screen, otherwise the saved or last edited value."""
    store = st.session_state.setdefault(prefix + "kept_days", {})
    bucket = store.setdefault(day, {})
    if widget_key in st.session_state:
        bucket[field] = st.session_state.get(widget_key)
        return bucket[field]
    if field in bucket:
        return bucket[field]
    bucket[field] = saved_default
    return saved_default


def show_part135_clock_duty(employee, timesheet_records, flights, when=None, live_marks=None, rests=None, worked_hours=None):
    """Part 135 notes for Ron and Anthony. Other people see nothing. Does not write a sheet."""
    if not duty_log.is_part135_pilot(employee):
        return
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    marks = list(live_marks) if live_marks is not None else duty_log.clock_marks_from_rows(timesheet_records)
    marks = [mark for mark in marks if str(mark.get("employee") or "").strip() == employee]
    rows = duty_log.duty_rows_from_marks(marks, now=when)
    if rests is None:
        try:
            rests = rest_log.load_rest_records(_gsheets_spreadsheet())
        except Exception:
            rests = []
    if worked_hours is None:
        worked_hours = {
            day: hours for (who, day), hours in duty_log.worked_hours_from_rows(timesheet_records).items()
            if who == employee
        }
    notes = duty_log.part135_warnings(
        employee, when, rows, flights or [], rests=rests, worked_hours=worked_hours,
    )
    st.markdown("**Part 135 duty and rest**")
    st.caption("Duty time is that day's time-sheet time minus rest. Commercial flight time is Part 135 and Part 137.")
    if not notes:
        return
    for level, message in notes:
        if level == "warn":
            st.warning(message)
        else:
            st.caption(message)


def timesheet_live_clock_marks(employee, dates, days, prefix, saved_records):
    """Saved clock times, with any clock widgets already on screen laid over them."""
    marks = {
        mark["date"]: dict(mark)
        for mark in duty_log.clock_marks_from_rows(saved_records)
        if str(mark.get("employee") or "").strip() == employee
    }
    for day_name, day_date in zip(days, dates):
        in_key = prefix + day_name + "_clock_in"
        out_key = prefix + day_name + "_clock_out"
        if in_key not in st.session_state and out_key not in st.session_state:
            continue
        current = dict(marks.get(day_date) or {"employee": employee, "date": day_date, "clock_in": "", "clock_out": ""})

        def _stamp(value, day_date=day_date):
            text = duty_log.format_clock(value)
            if not text:
                return ""
            return day_date.isoformat() + " " + text + ":00"

        if in_key in st.session_state:
            current["clock_in"] = _stamp(st.session_state.get(in_key))
        if out_key in st.session_state:
            current["clock_out"] = _stamp(st.session_state.get(out_key))
        current["employee"] = employee
        current["date"] = day_date
        marks[day_date] = current
    return list(marks.values())


def timesheet_prepare_kept_widget(prefix, day, field, widget_key, saved_default=""):
    """Put the kept value into the widget key before the widget is created."""
    value = timesheet_kept_day_value(prefix, day, field, widget_key, saved_default)
    if widget_key not in st.session_state:
        st.session_state[widget_key] = "" if value is None else value
    return timesheet_kept_day_value(prefix, day, field, widget_key, saved_default)


def timesheet_text_input(label, key, value="", persist_state=None, autocomplete="off"):
    """Time-sheet text field. Pass a token browsers will not treat as an email or address."""
    if key not in st.session_state:
        return st.text_input(label, value=value, key=key, autocomplete=autocomplete, persist_state=persist_state)
    return st.text_input(label, key=key, autocomplete=autocomplete, persist_state=persist_state)


def timesheet_pick_day(days, dates, today, titles, key):
    """One day at a time. Today is the default when this week contains it."""
    days = list(days)
    if key not in st.session_state:
        if today in (dates or []):
            st.session_state[key] = days[(dates or []).index(today)]
        else:
            st.session_state[key] = days[0]
    labels = {day: title for day, title in zip(days, titles)}
    chosen = st.segmented_control(
        "Day",
        days,
        format_func=lambda day: labels.get(day, day),
        key=key,
        required=True,
        wrap=True,
    )
    if chosen not in days:
        chosen = st.session_state.get(key) if st.session_state.get(key) in days else days[0]
    return chosen


def timesheet_parse_number(value):
    """Parse a timesheet number. Numeric zero stays zero; blank stays missing."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) or type(value).__name__ == "Decimal":
        try:
            return float(value)
        except (TypeError, ValueError, ArithmeticError):
            return None
    text = _cell(value).replace(",", "").replace("$", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def timesheet_format_hours(value):
    number = timesheet_parse_number(value)
    if number is None:
        return ""
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return ("%.2f" % number).rstrip("0").rstrip(".")


def timesheet_format_money(value):
    number = timesheet_parse_number(value)
    if number is None:
        return ""
    return "%.2f" % number


def timesheet_format_rate(value):
    number = timesheet_parse_number(value)
    if number is None:
        return ""
    return ("%.4f" % number).rstrip("0").rstrip(".")


def timesheet_mileage_amount(miles, rate):
    miles_n = timesheet_parse_number(miles)
    rate_n = timesheet_parse_number(rate)
    if miles_n is None or rate_n is None:
        return None
    return round(miles_n * rate_n, 2)


def timesheet_format_mileage_rate(value):
    """Format a per-mile rate, keeping 2 or 3 decimals as published (0.76, 0.725, 0.70)."""
    number = timesheet_parse_number(value)
    if number is None:
        return ""
    text = ("%.3f" % number).rstrip("0")
    if text.endswith("."):
        text += "00"
    elif len(text.split(".")[-1]) == 1:
        text += "0"
    return text


def timesheet_irs_business_mileage_period(value):
    """Return the published IRS business-rate period for a travel date, or None."""
    day = parse_equipment_date(value)
    if day is None:
        return None
    for start, end, rate, notice in TIMESHEET_IRS_BUSINESS_MILEAGE_RATES:
        if start <= day <= end:
            return {
                "start": start,
                "end": end,
                "rate": rate,
                "notice": notice,
                "source": TIMESHEET_IRS_MILEAGE_SOURCE_URL,
            }
    return None


def timesheet_irs_business_mileage_rate(value):
    period = timesheet_irs_business_mileage_period(value)
    if not period:
        return None
    return period["rate"]


def timesheet_irs_mileage_supported_range_text():
    start = format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_START)
    end = format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_END)
    return (
        "IRS business standard mileage rates in this app follow the official table "
        "at IRS Standard mileage rates, from " + start + " through " + end + ". "
        "Later rates are not guessed and the last published rate is not carried forward."
    )


def timesheet_irs_mileage_unsupported_reason(value):
    day = parse_equipment_date(value)
    if day is None:
        return (
            "Enter the travel date to apply the IRS business mileage rate for that date, "
            "or enter a company mileage rate override. "
            + timesheet_irs_mileage_supported_range_text()
        )
    if day > TIMESHEET_IRS_MILEAGE_RATES_END:
        return (
            "No published IRS business mileage rate is available in this app for "
            + format_equipment_date(day) + ". Rates are included through "
            + format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_END)
            + " and later rates are not invented. Enter a company mileage rate override "
            "if the company has set a rate, or wait until the IRS publishes a new rate."
        )
    if day < TIMESHEET_IRS_MILEAGE_RATES_START:
        return (
            "No published IRS business mileage rate is available in this app for "
            + format_equipment_date(day) + ". Included rates start "
            + format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_START)
            + ". Enter a company mileage rate override if the company has set a rate."
        )
    return (
        "No published IRS business mileage rate is available in this app for "
        + format_equipment_date(day) + ". " + timesheet_irs_mileage_supported_range_text()
    )


def timesheet_mileage_trip_is_blank(trip):
    trip = trip or {}
    keys = ("Travel Date", "Start Location", "End Location", "Miles", "Rate", "Company Override")
    return not any(_cell(trip.get(key)) for key in keys)


def timesheet_structured_mileage_trips(record):
    """Dated or multi-trip mileage rows. Empty for historic single saved entries with no date."""
    raw = (record or {}).get("Mileage Trips")
    if not raw:
        return []
    trips = []
    for item in raw:
        if timesheet_mileage_trip_is_blank(item):
            continue
        trips.append(item)
    if not trips:
        return []
    if (
        len(trips) == 1
        and not _cell(trips[0].get("Travel Date"))
        and _cell(trips[0].get("Rate Source")) in ("", TIMESHEET_MILEAGE_SOURCE_SAVED)
    ):
        # A single undated saved trip is historic mileage; keep the old payload shape.
        return []
    return trips


def timesheet_resolve_mileage_trip(trip, today=None):
    """Validate one mileage trip and apply the IRS rate for its travel date unless overridden."""
    trip = dict(trip or {})
    start = _cell(trip.get("Start Location") or trip.get("start") or "")
    end = _cell(trip.get("End Location") or trip.get("end") or "")
    miles = trip.get("Miles") or trip.get("miles") or ""
    override = trip.get("Company Override")
    if override is None:
        override = trip.get("company_override") or ""
    # An explicit company override is only the Company Override field, never a bare Rate
    # copied from a previously saved IRS/default value.
    travel = parse_equipment_date(trip.get("Travel Date") or trip.get("travel_date"))
    source = _cell(trip.get("Rate Source"))
    if _cell(miles) and timesheet_parse_number(miles) is None:
        raise ValueError("# of miles must be a number")
    miles_n = timesheet_parse_number(miles)
    if miles_n is not None and miles_n < 0:
        raise ValueError("# of miles cannot be negative")
    if _cell(override) and timesheet_parse_number(override) is None:
        raise ValueError("Company mileage rate override must be a number")
    override_n = timesheet_parse_number(override)
    if override_n is not None and override_n < 0:
        raise ValueError("Company mileage rate override cannot be negative")
    rate = None
    rate_source = ""
    amount = None
    if override_n is not None:
        rate = override_n
        rate_source = TIMESHEET_MILEAGE_SOURCE_COMPANY
    elif travel is not None:
        irs_rate = timesheet_irs_business_mileage_rate(travel)
        if irs_rate is None:
            raise ValueError(timesheet_irs_mileage_unsupported_reason(travel))
        rate = irs_rate
        rate_source = TIMESHEET_MILEAGE_SOURCE_IRS
    elif _cell(miles):
        # Miles without a travel date or company override must not silently use
        # Sunday or a stale 2023 rate.
        raise ValueError(timesheet_irs_mileage_unsupported_reason(None))
    if miles_n is not None and rate is not None:
        amount = timesheet_mileage_amount(miles_n, rate)
    return {
        "Travel Date": format_equipment_date(travel),
        "Start Location": start,
        "End Location": end,
        "Miles": timesheet_format_hours(miles),
        "Rate": timesheet_format_mileage_rate(rate),
        "Amount": timesheet_format_money(amount),
        "Rate Source": rate_source,
        "Company Override": timesheet_format_mileage_rate(override) if override_n is not None else "",
    }


def timesheet_summarize_mileage_trips(trips):
    """Fold trips into the existing Time Sheets mileage columns without changing that header."""
    trips = [t for t in (trips or []) if not timesheet_mileage_trip_is_blank(t)]
    if not trips:
        return {
            "Mileage Start": "",
            "Mileage End": "",
            "Mileage Miles": "",
            "Mileage Rate": "",
            "Mileage Amount": "",
        }
    if len(trips) == 1:
        trip = trips[0]
        return {
            "Mileage Start": _cell(trip.get("Start Location")),
            "Mileage End": _cell(trip.get("End Location")),
            "Mileage Miles": _cell(trip.get("Miles")),
            "Mileage Rate": _cell(trip.get("Rate")),
            "Mileage Amount": _cell(trip.get("Amount")),
        }
    total_miles = 0.0
    total_amount = 0.0
    any_miles = False
    any_amount = False
    rates = set()
    for trip in trips:
        miles_n = timesheet_parse_number(trip.get("Miles"))
        if miles_n is not None:
            total_miles += miles_n
            any_miles = True
        amount_n = timesheet_parse_number(trip.get("Amount"))
        if amount_n is not None:
            total_amount += amount_n
            any_amount = True
        if _cell(trip.get("Rate")):
            rates.add(_cell(trip.get("Rate")))
    return {
        "Mileage Start": "",
        "Mileage End": "",
        "Mileage Miles": timesheet_format_hours(total_miles) if any_miles else "",
        "Mileage Rate": rates.pop() if len(rates) == 1 else "",
        "Mileage Amount": timesheet_format_money(total_amount) if any_amount else "",
    }


def timesheet_mileage_help_caption():
    return (
        "Use the date you drove, not automatically the week's Sunday. "
        "A week that crosses a rate change (for example June 30 and July 1, 2026) "
        "needs a separate mileage trip for each travel date. "
        + timesheet_irs_mileage_supported_range_text()
    )



def timesheet_reimb_total(parts, fuel, other):
    total = 0.0
    any_val = False
    for value in (parts, fuel, other):
        number = timesheet_parse_number(value)
        if number is not None:
            total += number
            any_val = True
    if not any_val:
        return None
    return round(total, 2)


def timesheet_content_payload(record):
    """Fields that initials lock; initials/signature metadata are excluded.

    Blank or zero vacation, sick, and CVH Paid Holiday are omitted so they hash
    the same as older rows that had no leave columns. A non-zero leave entry
    changes the hash.
    """
    days = {}
    for day in TIMESHEET_DAYS:
        fields = {}
        for field, _label in TIMESHEET_DAY_FIELDS:
            raw = (record or {}).get(timesheet_day_column(day, field))
            if field in TIMESHEET_LEAVE_FIELDS:
                number = timesheet_parse_number(raw)
                if number is None or abs(number) < 1e-9:
                    continue
                fields[field] = timesheet_format_hours(number)
            else:
                fields[field] = _cell(raw)
        days[day] = fields
    payload = {
        "Employee": _cell((record or {}).get("Employee")),
        "Week Of": format_equipment_date((record or {}).get("Week Of")),
        "Days": days,
        "Mileage Start": _cell((record or {}).get("Mileage Start")),
        "Mileage End": _cell((record or {}).get("Mileage End")),
        "Mileage Miles": timesheet_format_hours((record or {}).get("Mileage Miles")),
        "Mileage Rate": timesheet_format_rate((record or {}).get("Mileage Rate")),
        "Mileage Amount": timesheet_format_money((record or {}).get("Mileage Amount")),
        "Parts": timesheet_format_money((record or {}).get("Parts")),
        "Fuel": timesheet_format_money((record or {}).get("Fuel")),
        "Other Reimb": timesheet_format_money((record or {}).get("Other Reimb")),
        "Reimb Total": timesheet_format_money((record or {}).get("Reimb Total")),
        "Comments": _cell((record or {}).get("Comments")),
        "Signature": _cell((record or {}).get("Signature")),
        "Signature Date": format_equipment_date((record or {}).get("Signature Date")),
    }
    trips = timesheet_structured_mileage_trips(record)
    if trips:
        payload["Mileage Trips"] = [
            {
                "Travel Date": format_equipment_date(trip.get("Travel Date")),
                "Start Location": _cell(trip.get("Start Location")),
                "End Location": _cell(trip.get("End Location")),
                "Miles": timesheet_format_hours(trip.get("Miles")),
                "Rate": timesheet_format_mileage_rate(trip.get("Rate")) or timesheet_format_rate(trip.get("Rate")),
                "Amount": timesheet_format_money(trip.get("Amount")),
                "Rate Source": _cell(trip.get("Rate Source")),
                "Company Override": timesheet_format_mileage_rate(trip.get("Company Override")),
            }
            for trip in trips
        ]
    return payload


def timesheet_content_hash(record):
    import hashlib
    import json
    if _cell((record or {}).get("Form")) == "Anthony":
        payload = anthony_timesheet_content_payload(record)
    else:
        payload = timesheet_content_payload(record)
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def timesheet_initials_valid(record):
    if not _cell((record or {}).get("Initials")):
        return False
    stored = _cell((record or {}).get("Content Hash"))
    if not stored:
        return False
    return stored == timesheet_content_hash(record)


def timesheet_initials_match_current(saved, current):
    """True when saved initials still cover the current time-sheet content."""
    if not saved or not timesheet_initials_valid(saved) or current is None:
        return False
    return timesheet_content_hash(saved) == timesheet_content_hash(current)


def new_timesheet_entry_id(when=None):
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return "TS-" + when.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


def _timesheet_sort_key(record):
    stamp = _cell((record or {}).get("Timestamp"))
    stamp_dt = datetime.min
    if stamp:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
            try:
                stamp_dt = datetime.strptime(stamp, fmt)
                break
            except ValueError:
                continue
    return (stamp_dt, _cell((record or {}).get("Entry ID")))


TIMESHEET_SAVE_WEEK_REMINDER = (
    "After entering or changing anything, press Save week. "
    "Clock times and hours are not saved until you do."
)
TIMESHEET_WEEK_NOT_SAVED = "This week has not been saved yet."


def timesheet_save_week_notices(saved, load_ok=True):
    """Reminder text for the weekly sheet. The unsaved line only when this week has no row."""
    notices = [TIMESHEET_SAVE_WEEK_REMINDER]
    if load_ok and not saved:
        notices.append(TIMESHEET_WEEK_NOT_SAVED)
    return notices


def show_timesheet_save_reminder(saved, load_ok=True):
    """Yellow notices. Call near the top of the week and again beside Save week."""
    for text in timesheet_save_week_notices(saved, load_ok):
        st.warning(text)


def latest_timesheet_record(records, employee, week_of, today=None):
    employee = _cell(employee)
    week = format_equipment_date(timesheet_week_start(week_of, today=today))
    rows = [
        r for r in (records or [])
        if _cell(r.get("Employee")) == employee and format_equipment_date(r.get("Week Of")) == week
    ]
    if not rows:
        return None
    return max(rows, key=_timesheet_sort_key)


def build_timesheet_record(
    employee,
    week_of,
    day_values=None,
    mileage_start="",
    mileage_end="",
    mileage_miles="",
    mileage_rate="",
    mileage_trips=None,
    parts="",
    fuel="",
    other_reimb="",
    comments="",
    signature="",
    signature_date=None,
    initials="",
    when=None,
    entry_id=None,
    today=None,
    location_stamps=None,
):
    employee = _cell(employee)
    if employee not in list(TIMESHEET_EMPLOYEES):
        raise ValueError("This employee does not have a time sheet")
    week = timesheet_week_start(week_of, today=today)
    if parse_equipment_date(week_of) is None:
        raise ValueError("Week of (Sunday's Date) is required")
    day_values = day_values or {}
    cleaned_days = {}
    for day in TIMESHEET_DAYS:
        row = dict(day_values.get(day) or {})
        for field, _label in TIMESHEET_DAY_FIELDS:
            raw = row.get(field, "")
            if field in TIMESHEET_LEAVE_FIELDS:
                # Numeric zero is a real entry. _cell(0) is blank, so don't use it here.
                provided = (
                    isinstance(raw, (int, float)) and not isinstance(raw, bool)
                ) or bool(_cell(raw))
                number = timesheet_parse_number(raw)
                if provided and number is None:
                    raise ValueError(day + " " + field + " must be a number")
                if number is None:
                    number = 0.0
                if number < 0:
                    raise ValueError(day + " " + field + " cannot be negative")
                if number > TIMESHEET_LEAVE_HOURS_MAX:
                    raise ValueError(
                        day + " " + field + " cannot be more than "
                        + str(TIMESHEET_LEAVE_HOURS_MAX) + " hours"
                    )
                row[field] = timesheet_format_hours(number)
            elif field in {"CVH Hours", "Forestry Hours", "BNSF Hours", "Perdiem Rate"}:
                if _cell(raw) and timesheet_parse_number(raw) is None:
                    raise ValueError(day + " " + field + " must be a number")
                number = timesheet_parse_number(raw)
                if number is not None and number < 0:
                    raise ValueError(day + " " + field + " cannot be negative")
                row[field] = timesheet_format_hours(raw) if field != "Perdiem Rate" else timesheet_format_money(raw)
            else:
                row[field] = _cell(raw)
        cleaned_days[day] = row
    for label, value in (
        ("Parts", parts),
        ("Fuel", fuel),
        ("Other reimbursement", other_reimb),
    ):
        if _cell(value) and timesheet_parse_number(value) is None:
            raise ValueError(label + " must be a number")
        number = timesheet_parse_number(value)
        if number is not None and number < 0:
            raise ValueError(label + " cannot be negative")
    cleaned_trips = []
    if mileage_trips is not None:
        for trip in mileage_trips:
            if timesheet_mileage_trip_is_blank(trip):
                continue
            cleaned_trips.append(timesheet_resolve_mileage_trip(trip, today=today))
        summary = timesheet_summarize_mileage_trips(cleaned_trips)
        mileage_start = summary["Mileage Start"]
        mileage_end = summary["Mileage End"]
        mileage_miles = summary["Mileage Miles"]
        rate = summary["Mileage Rate"]
        amount = summary["Mileage Amount"]
    else:
        if _cell(mileage_miles) and timesheet_parse_number(mileage_miles) is None:
            raise ValueError("# of miles must be a number")
        miles_n = timesheet_parse_number(mileage_miles)
        if miles_n is not None and miles_n < 0:
            raise ValueError("# of miles cannot be negative")
        if _cell(mileage_rate) and timesheet_parse_number(mileage_rate) is None:
            raise ValueError("Mileage rate must be a number")
        rate_n = timesheet_parse_number(mileage_rate)
        if rate_n is not None and rate_n < 0:
            raise ValueError("Mileage rate cannot be negative")
        rate = timesheet_format_rate(mileage_rate) if _cell(mileage_rate) else ""
        amount = None
        if _cell(mileage_miles) and _cell(rate):
            amount = timesheet_mileage_amount(mileage_miles, rate)
        elif _cell(mileage_miles) and not _cell(rate):
            raise ValueError(timesheet_irs_mileage_unsupported_reason(None))
    reimb = timesheet_reimb_total(parts, fuel, other_reimb)
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    record = {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Entry ID": _cell(entry_id) or new_timesheet_entry_id(when=when),
        "Action": "Save",
        "Employee": employee,
        "Week Of": format_equipment_date(week),
        "Mileage Start": _cell(mileage_start),
        "Mileage End": _cell(mileage_end),
        "Mileage Miles": timesheet_format_hours(mileage_miles),
        "Mileage Rate": timesheet_format_mileage_rate(rate) or timesheet_format_rate(rate),
        "Mileage Amount": timesheet_format_money(amount),
        "Mileage Trips": cleaned_trips,
        "Parts": timesheet_format_money(parts),
        "Fuel": timesheet_format_money(fuel),
        "Other Reimb": timesheet_format_money(other_reimb),
        "Reimb Total": timesheet_format_money(reimb),
        "Comments": _cell(comments),
        "Signature": _cell(signature),
        "Signature Date": format_equipment_date(signature_date),
        "Initials": _cell(initials),
        "Status": "Saved",
    }
    for day in TIMESHEET_DAYS:
        for field, _label in TIMESHEET_DAY_FIELDS:
            record[timesheet_day_column(day, field)] = cleaned_days[day].get(field, "")
    timesheet_apply_location_stamps(record, location_stamps)
    if record["Initials"]:
        record["Content Hash"] = timesheet_content_hash(record)
        record["Status"] = "Initialed"
    else:
        record["Content Hash"] = ""
    return record


def ensure_timesheet_late_columns(ws):
    """Append Clock Out Late columns. Existing header cells stay put."""
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        return False
    missing = [col for col in timesheet_late_columns() if col not in header]
    if not missing:
        return False
    start = len(header) + 1
    _ensure_worksheet_width(ws, start + len(missing) - 1)
    for offset, col in enumerate(missing):
        ws.update_cell(1, start + offset, col)
    return True


def ensure_timesheet_location_columns(ws):
    """Append missing clock-in and clock-out columns. Existing header cells stay put."""
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        return False
    missing = [col for col in timesheet_location_columns() if col not in header]
    if not missing:
        return False
    start = len(header) + 1
    _ensure_worksheet_width(ws, start + len(missing) - 1)
    for offset, col in enumerate(missing):
        ws.update_cell(1, start + offset, col)
    return True


def ensure_timesheet_leave_columns(ws):
    """Append missing Vacation, Sick, and CVH Paid Holiday day columns.

    Older Time Sheets tabs keep every existing header cell. New leave columns
    are added on the right so saves can persist them. Rows that predate those
    columns still load as 0.
    """
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        return False
    missing = [col for col in timesheet_leave_columns() if col not in header]
    if not missing:
        return False
    start = len(header) + 1
    _ensure_worksheet_width(ws, start + len(missing) - 1)
    for offset, col in enumerate(missing):
        ws.update_cell(1, start + offset, col)
    return True


def ensure_timesheets_worksheet(spreadsheet):
    """Create the Time Sheets tab with a header when it is missing.

    An existing header is not reordered or rewritten. Missing Vacation, Sick,
    and CVH Paid Holiday columns are appended. Never writes FRAT or other tabs.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, TIMESHEET_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(timesheet_columns())
    ws = _worksheet_or_none(spreadsheet, TIMESHEET_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=TIMESHEET_SHEET_TITLE, rows=400, cols=max(len(cols), 16))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
        else:
            ensure_timesheet_leave_columns(ws)
            ensure_timesheet_location_columns(ws)
            ensure_timesheet_late_columns(ws)
    finish_ensure_worksheet(spreadsheet, TIMESHEET_SHEET_TITLE, ws)
    return ws, created


def load_timesheet_records(spreadsheet=None):
    return load_records_with_ensure(TIMESHEET_SHEET_TITLE, timesheet_columns, ensure_timesheets_worksheet, spreadsheet)


def load_timesheet_records_readonly(spreadsheet=None, employee=None):
    """Read the Time Sheets tab without creating or changing it.

    When employee is set, only that person's rows are returned so another
    employee's payroll is not loaded for display.
    """
    book = spreadsheet or _gsheets_spreadsheet()
    records = load_records_readonly(TIMESHEET_SHEET_TITLE, timesheet_columns, spreadsheet=book)
    records = attach_timesheet_mileage_trips(records, book)
    wanted = _cell(employee)
    if wanted:
        records = [row for row in records if _cell(row.get("Employee")) == wanted]
    return records


def ensure_timesheet_mileage_worksheet(spreadsheet):
    """Create the Time Sheet Mileage tab with a header when it is missing.

    Never alters an existing header, and never writes FRAT or Time Sheets headers.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, TIMESHEET_MILEAGE_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(TIMESHEET_MILEAGE_COLUMNS)
    ws = _worksheet_or_none(spreadsheet, TIMESHEET_MILEAGE_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=TIMESHEET_MILEAGE_SHEET_TITLE, rows=400, cols=max(len(cols), 16))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, TIMESHEET_MILEAGE_SHEET_TITLE, ws)
    return ws, created


def load_timesheet_mileage_records_readonly(spreadsheet=None):
    """Read dated mileage trips without creating or changing any tab."""
    return load_records_readonly(TIMESHEET_MILEAGE_SHEET_TITLE, TIMESHEET_MILEAGE_COLUMNS, spreadsheet=spreadsheet)


def attach_timesheet_mileage_trips(records, spreadsheet=None):
    """Attach dated trips to weekly records. Historic rows stay unchanged when none exist."""
    by_entry = {}
    for row in load_timesheet_mileage_records_readonly(spreadsheet):
        entry = _cell(row.get("Entry ID"))
        if not entry:
            continue
        by_entry.setdefault(entry, []).append({
            "Travel Date": _cell(row.get("Travel Date")),
            "Start Location": _cell(row.get("Start Location")),
            "End Location": _cell(row.get("End Location")),
            "Miles": _cell(row.get("Miles")),
            "Rate": _cell(row.get("Rate")),
            "Amount": _cell(row.get("Amount")),
            "Rate Source": _cell(row.get("Rate Source")),
            "Company Override": _cell(row.get("Company Override")) if "Company Override" in (row or {}) else (
                _cell(row.get("Rate")) if _cell(row.get("Rate Source")) == TIMESHEET_MILEAGE_SOURCE_COMPANY else ""
            ),
        })
    attached = []
    for record in records or []:
        item = dict(record)
        entry = _cell(item.get("Entry ID"))
        if entry in by_entry:
            item["Mileage Trips"] = by_entry[entry]
        attached.append(item)
    return attached


def save_timesheet_mileage_trips(record, spreadsheet=None):
    """Append dated trips to the mileage tab. Does nothing for historic undated records."""
    trips = timesheet_structured_mileage_trips(record)
    if not trips:
        return None
    book = spreadsheet or _gsheets_spreadsheet()
    ws, _created = ensure_timesheet_mileage_worksheet(book)
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Time Sheet Mileage worksheet has no header")
    for index, trip in enumerate(trips, start=1):
        row = {
            "Timestamp": _cell(record.get("Timestamp")),
            "Entry ID": _cell(record.get("Entry ID")),
            "Action": "Save",
            "Employee": _cell(record.get("Employee")),
            "Week Of": _cell(record.get("Week Of")),
            "Trip Number": str(index),
            "Travel Date": _cell(trip.get("Travel Date")),
            "Start Location": _cell(trip.get("Start Location")),
            "End Location": _cell(trip.get("End Location")),
            "Miles": _cell(trip.get("Miles")),
            "Rate": _cell(trip.get("Rate")),
            "Amount": _cell(trip.get("Amount")),
            "Rate Source": _cell(trip.get("Rate Source")),
            "Company Override": _cell(trip.get("Company Override")),
            "Status": _cell(record.get("Status")),
        }
        ws.append_row([str(row.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(TIMESHEET_MILEAGE_SHEET_TITLE, spreadsheet=book)
    return "Google Sheets (Time Sheet Mileage)"


def _timesheet_col_letter(number):
    letters = ""
    while number > 0:
        number, rem = divmod(number - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _replace_sheet_row(ws, row_number, header, values):
    """Overwrite one row of a tab in place. Touches only that row."""
    values = list(values) + [""] * (len(header) - len(values))
    if hasattr(ws, "update"):
        ws.update(
            values=[values],
            range_name="A" + str(row_number) + ":" + _timesheet_col_letter(len(header)) + str(row_number),
            value_input_option="RAW",
        )
        return
    for col_number, value in enumerate(values, start=1):
        ws.update_cell(row_number, col_number, value)


def _clock_flag_lists(state):
    """Days this session typed or cleared. A clock that was only displayed is not listed."""
    edited = []
    cleared = []
    manual = (state or {}).get("manual_time") or {}
    touched = (state or {}).get("clock_touched") or {}
    for day, kinds in manual.items():
        if not isinstance(kinds, dict):
            continue
        for kind, value in kinds.items():
            token = str(day) + "|" + str(kind)
            if value == "":
                cleared.append(token)
            else:
                edited.append(token)
    for day, kinds in touched.items():
        if not isinstance(kinds, dict):
            continue
        for kind, flag in kinds.items():
            if not flag:
                continue
            token = str(day) + "|" + str(kind)
            if token not in cleared and token not in edited:
                edited.append(token)
    return edited, cleared


def timesheet_apply_session_clock_flags(record):
    """Copy this session's clock edits onto the record about to be saved.

    Flags already on the record are kept. A caller that built the record
    outside the time-sheet page is not overwritten by a leftover session.
    """
    record = dict(record or {})
    if "_clock_edited" in record or "_clock_cleared" in record or "_clock_seed_token" in record:
        return record
    employee = _cell(record.get("Employee"))
    week = format_equipment_date(record.get("Week Of"))
    if not employee or not week:
        return record
    try:
        state = st.session_state.get(_timesheet_location_state_key(employee, week))
    except Exception:
        return record
    if not isinstance(state, dict):
        return record
    edited, cleared = _clock_flag_lists(state)
    record["_clock_edited"] = edited
    record["_clock_cleared"] = cleared
    record["_clock_seed_token"] = state.get("_seeded_token") or (datetime.min, "")
    return record


def _sheet_row_dict(header, row):
    padded = list(row) + [""] * (len(header) - len(row))
    return {
        column: _cell(padded[index]) if index < len(padded) else ""
        for index, column in enumerate(header)
        if column
    }


def timesheet_merge_untouched_clocks(record, sheet_row):
    """Keep clock cells on the week row unless this save edited or cleared them.

    A session that loaded an older copy of the week must not blank clocks that
    were saved later. Clocks this session changed still win.
    """
    record = dict(record or {})
    if (
        "_clock_seed_token" not in record
        and "_clock_edited" not in record
        and "_clock_cleared" not in record
    ):
        return record
    if not sheet_row:
        return record
    edited = set(record.get("_clock_edited") or [])
    cleared = set(record.get("_clock_cleared") or [])
    seed = record.get("_clock_seed_token") or (datetime.min, "")
    if not isinstance(seed, tuple):
        seed = (datetime.min, "")
    sheet_newer = _timesheet_sort_key(sheet_row) > seed
    for day in TIMESHEET_DAYS:
        for kind, _prefix, _label in TIMESHEET_LOCATION_KINDS:
            token = day + "|" + kind
            if token in cleared or token in edited:
                continue
            columns = [timesheet_location_column(day, kind, suffix) for suffix in ("Lat", "Lon", "Accuracy", "Time")]
            sheet_has_reading = any(_cell(sheet_row.get(column)) for column in columns)
            if sheet_has_reading or sheet_newer:
                for column in columns:
                    record[column] = _cell(sheet_row.get(column))
    return record


def _upsert_week_row(ws, header, values, record):
    """One row per employee per week on the Time Sheets tabs.

    A correction or re-save overwrites the newest existing row for that
    employee and week. If older duplicate rows already exist they are left
    alone (nothing is ever deleted); only the newest one is updated. A week
    with no row yet is appended. The header row is never written.
    """
    employee = _cell((record or {}).get("Employee"))
    week = format_equipment_date((record or {}).get("Week Of"))
    existing = sheet_all_values(ws) if hasattr(ws, "get_all_values") else []
    columns = [_cell(c) for c in (existing[0] if existing else header)]
    try:
        emp_col = columns.index("Employee")
        week_col = columns.index("Week Of")
        stamp_col = columns.index("Timestamp") if "Timestamp" in columns else None
        entry_col = columns.index("Entry ID") if "Entry ID" in columns else None
    except ValueError:
        emp_col = None
    best = None
    if emp_col is not None and employee and week:
        for number, row in enumerate(existing[1:], start=2):
            row = list(row) + [""] * (len(columns) - len(row))
            if _cell(row[emp_col]) != employee or format_equipment_date(row[week_col]) != week:
                continue
            key = (
                _timesheet_sort_key({
                    "Timestamp": row[stamp_col] if stamp_col is not None else "",
                    "Entry ID": row[entry_col] if entry_col is not None else "",
                }),
                number,
            )
            if best is None or key > best[0]:
                best = (key, number)
    if best is None:
        ws.append_row(values, value_input_option="RAW")
        return "appended"
    sheet_row = _sheet_row_dict(columns, existing[best[1] - 1])
    merged = timesheet_merge_untouched_clocks(timesheet_apply_session_clock_flags(record), sheet_row)
    merged_values = []
    for col in header:
        value = merged.get(col, "")
        if isinstance(value, (list, dict)):
            merged_values.append("")
        else:
            merged_values.append(str(value or ""))
    _replace_sheet_row(ws, best[1], header, merged_values)
    return "updated"


def save_timesheet_record(record, spreadsheet=None):
    book = spreadsheet or _gsheets_spreadsheet()
    ws, _created = ensure_timesheets_worksheet(book)
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Time Sheets worksheet has no header")
    values = []
    for col in header:
        value = record.get(col, "")
        if isinstance(value, (list, dict)):
            values.append("")
        else:
            values.append(str(value or ""))
    _upsert_week_row(ws, header, values, record)
    mileage_dest = save_timesheet_mileage_trips(record, book)
    clear_sheet_records_cache(TIMESHEET_SHEET_TITLE, spreadsheet=book)
    if mileage_dest:
        return "Google Sheets (Time Sheets, Time Sheet Mileage)"
    return "Google Sheets (Time Sheets)"


def save_timesheet_location_stamp(employee, week_of, day, kind, stamp, spreadsheet=None, sheet_title=None, today=None):
    """Write one clock reading onto an existing time-sheet row.

    Returns False when that week has no row yet. The reading stays with the
    form and is stored on the next Save week. Does not rewrite hours or mileage.
    """
    if not isinstance(stamp, dict) or not _cell(stamp.get("lat")):
        return False
    if kind not in ("in", "out") or day not in TIMESHEET_DAYS:
        return False
    sheet_title = sheet_title or TIMESHEET_SHEET_TITLE
    book = spreadsheet or _gsheets_spreadsheet()
    if sheet_title == ANTHONY_TIMESHEET_SHEET_TITLE:
        ws, _created = ensure_anthony_timesheets_worksheet(book)
    else:
        ws, _created = ensure_timesheets_worksheet(book)
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header or "Employee" not in header or "Week Of" not in header:
        return False
    week = format_equipment_date(timesheet_week_start(week_of, today=today))
    employee = _cell(employee)
    existing = sheet_all_values(ws) if hasattr(ws, "get_all_values") else []
    emp_col = header.index("Employee")
    week_col = header.index("Week Of")
    stamp_col = header.index("Timestamp") if "Timestamp" in header else None
    entry_col = header.index("Entry ID") if "Entry ID" in header else None
    best = None
    for number, row in enumerate(existing[1:], start=2):
        row = list(row) + [""] * (len(header) - len(row))
        if _cell(row[emp_col]) != employee or format_equipment_date(row[week_col]) != week:
            continue
        key = (
            _timesheet_sort_key({
                "Timestamp": row[stamp_col] if stamp_col is not None else "",
                "Entry ID": row[entry_col] if entry_col is not None else "",
            }),
            number,
        )
        if best is None or key > best[0]:
            best = (key, number)
    if best is None:
        return False
    values = {
        "Lat": _cell(stamp.get("lat")),
        "Lon": _cell(stamp.get("lon")),
        "Accuracy": _cell(stamp.get("accuracy")),
        "Time": _cell(stamp.get("time")),
    }
    for suffix, value in values.items():
        column = timesheet_location_column(day, kind, suffix)
        if column not in header:
            return False
        ws.update_cell(best[1], header.index(column) + 1, value)
    clear_sheet_records_cache(sheet_title, spreadsheet=book)
    return True


def timesheet_secret_section(secrets, name):
    """Return a secrets section if the key exists. Never copies values out for logging."""
    source = secrets
    if source is None:
        try:
            source = st.secrets
        except Exception:
            return None
    try:
        if name in source:
            return source[name]
    except Exception:
        return None
    return None


def timesheet_section_has_keys(section, required):
    if section is None:
        return False
    try:
        for key in required:
            if key not in section:
                return False
        return True
    except Exception:
        return False


def timesheet_auth_login_providers(secrets=None):
    """Named Streamlit providers with client keys, or ('default',) for a flat [auth] client.

    Never reads secret values, only key presence.
    """
    section = timesheet_secret_section(secrets, "auth")
    if section is None:
        return ()
    providers = []
    try:
        for name in ("google", "microsoft"):
            nested = section[name] if name in section else None
            if timesheet_section_has_keys(nested, TIMESHEET_AUTH_PROVIDER_KEYS):
                providers.append(name)
    except Exception:
        providers = []
    if providers:
        return tuple(providers)
    if timesheet_section_has_keys(section, TIMESHEET_AUTH_PROVIDER_KEYS):
        return ("default",)
    return ()


def timesheet_auth_configured(secrets=None):
    """True when Streamlit OIDC [auth] shared keys and at least one provider client are present.

    Supports a flat Google-only [auth] block, or official named [auth.google] /
    [auth.microsoft] providers. Never reads secret values.
    """
    section = timesheet_secret_section(secrets, "auth")
    if not timesheet_section_has_keys(section, TIMESHEET_AUTH_SHARED_KEYS):
        return False
    return bool(timesheet_auth_login_providers(secrets))


def timesheet_gmail_configured(secrets=None):
    """Deprecated shared-mailbox hook. In-app Gmail/SMTP send is not used."""
    return False


def timesheet_employee_email_map(secrets=None):
    """Exact employee name -> lowercase sign-in email from secrets. Empty if unconfigured.

    Does not invent addresses. Duplicate emails fail closed (both names dropped).
    """
    section = timesheet_secret_section(secrets, TIMESHEET_EMPLOYEE_EMAILS_SECTION)
    if section is None:
        return {}
    mapping = {}
    seen = {}
    names = list(TIMESHEET_EMPLOYEES)
    if ANTHONY_TIMESHEET_EMPLOYEE not in names:
        names.append(ANTHONY_TIMESHEET_EMPLOYEE)
    for name in names:
        raw = None
        try:
            if name in section:
                raw = section[name]
        except Exception:
            raw = None
        email = _cell(raw).strip().lower()
        if not email or "@" not in email or " " in email:
            continue
        mapping[name] = email
        seen.setdefault(email, []).append(name)
    for email, names in seen.items():
        if len(names) > 1:
            for name in names:
                mapping.pop(name, None)
    return mapping


def timesheet_user_info(user=None):
    """Safe identity snapshot from st.user or a test dict. Never includes tokens."""
    source = user
    if source is None:
        try:
            source = st.user
        except Exception:
            return {"is_logged_in": False, "email": "", "email_verified": False, "iss": ""}
    data = {}
    try:
        if isinstance(source, dict):
            items = source.items()
        elif hasattr(source, "keys"):
            items = ((key, source[key]) for key in source.keys() if key != "tokens")
        else:
            items = []
        for key, value in items:
            if key in ("is_logged_in", "email", "email_verified", "iss", "sub", "name"):
                data[key] = value
    except Exception:
        return {"is_logged_in": False, "email": "", "email_verified": False, "iss": ""}
    verified = data.get("email_verified")
    return {
        "is_logged_in": bool(data.get("is_logged_in")),
        "email": _cell(data.get("email")).strip(),
        "email_verified": verified is True or _cell(verified).lower() == "true",
        "iss": _cell(data.get("iss")).strip(),
    }


def timesheet_trusted_signin_issuer(issuer):
    """True for official Google or Microsoft identity issuers only."""
    issuer = _cell(issuer).strip().rstrip("/")
    if not issuer:
        return False
    if issuer in TIMESHEET_GOOGLE_ISSUERS:
        return True
    lowered = issuer.lower()
    return any(lowered.startswith(prefix) for prefix in TIMESHEET_MICROSOFT_ISSUER_PREFIXES)


def timesheet_verified_signin_email(user=None):
    """Return the lowercase verified Google or Microsoft email, or None if untrusted."""
    info = timesheet_user_info(user)
    if not info.get("is_logged_in"):
        return None
    if not info.get("email_verified"):
        return None
    email = _cell(info.get("email")).strip().lower()
    if not email or "@" not in email or " " in email:
        return None
    issuer = _cell(info.get("iss")).strip()
    # Tests and some identity snapshots may omit iss; require a trusted issuer when present.
    if issuer and not timesheet_trusted_signin_issuer(issuer):
        return None
    return email


def timesheet_employee_for_identity(user=None, mapping=None, secrets=None):
    """Map a verified Google or Microsoft sign-in email to exactly one configured employee, or None."""
    if mapping is None:
        mapping = timesheet_employee_email_map(secrets)
    email = timesheet_verified_signin_email(user)
    if not email or not mapping:
        return None
    matches = [name for name, mapped in mapping.items() if mapped == email]
    if len(matches) != 1:
        return None
    return matches[0]


def _timesheet_pin_failures():
    try:
        return int(st.session_state.get("timesheet_pin_failures") or 0)
    except Exception:
        return 0


def timesheet_access_state(employee, user=None, auth_configured=None, mapping=None, secrets=None, pin_employee=None, failures=None):
    """Who may open this employee's time sheet.

    A remembered device or a correct PIN is required. Google sign-in is not used.
    user, auth_configured, and mapping are accepted so older callers do not crash;
    they do not grant access. When secrets, pin_employee, and failures are all
    omitted, the current device cookie and session are used.
    """
    employee = _cell(employee)
    if not employee_has_timesheet(employee):
        return "no_timesheet"
    if secrets is None and pin_employee is None and failures is None:
        secrets = _mail_runtime_secrets()
        pin_employee = timesheet_verified_pin_employee(secrets)
        failures = _timesheet_pin_failures()
    else:
        if secrets is None:
            secrets = {}
        if pin_employee is None:
            pin_employee = ""
        if failures is None:
            failures = 0
    if not timesheet_pin.employee_pin_ready(secrets, employee):
        return "pins_not_configured"
    identity = _cell(pin_employee)
    if identity and timesheet_pin.employee_allowed(identity) and identity == employee:
        return "allowed"
    if int(failures or 0) >= timesheet_pin.MAX_ATTEMPTS and not identity:
        return "pin_locked"
    if identity and identity != employee:
        return "other_employee"
    return "pin_required"


def timesheet_can_view_or_edit(employee, user=None, auth_configured=None, mapping=None, secrets=None, pin_employee=None, failures=None):
    state = timesheet_access_state(
        employee, user=user, auth_configured=auth_configured, mapping=mapping, secrets=secrets,
        pin_employee=pin_employee, failures=failures,
    )
    return state == "allowed"


def timesheet_email_can_send(record=None, configured=None, user=None, secrets=None, **kwargs):
    """True only when the company mailbox, PIN identity, initials, and PDF are ready.

    Google sign-in and the Cloud Run callback are not consulted.
    Default configuration keeps this False.
    """
    import timesheet_company_mail
    identity = kwargs.get("user_employee")
    if identity is None:
        identity = kwargs.get("pin_employee")
    return timesheet_company_mail.can_send(
        record,
        user_employee=identity,
        secrets=secrets,
        initials_match=kwargs.get("initials_match"),
        access_allowed=kwargs.get("access_allowed"),
        pdf_bytes=kwargs.get("pdf_bytes"),
        filename=kwargs.get("filename"),
        audit_records=kwargs.get("audit_records"),
        acknowledge_uncertain=kwargs.get("acknowledge_uncertain", False),
        saved_content_hash=kwargs.get("saved_content_hash"),
        allow_resend=kwargs.get("allow_resend", False),
        now=kwargs.get("now"),
    )


def timesheet_email_subject(record, updated_copy=False):
    import timesheet_company_mail
    return timesheet_company_mail.email_subject(record, updated_copy)


def timesheet_email_body(record, updated_copy=False):
    import timesheet_company_mail
    return timesheet_company_mail.email_body(record, updated_copy)


def timesheet_email_compose(record, to=None):
    """Build a mailto: draft preaddressed to Patti only. Does not attach a file.

    RFC 6068 mailto URIs cannot include attachments. The user must attach the
    downloaded PDF in their own email app and press Send.
    """
    if not record:
        raise ValueError("A time sheet is required to compose email.")
    employee = _cell(record.get("Employee"))
    if not employee_has_timesheet(employee):
        raise ValueError(employee + " does not have a time sheet")
    if to is not None and _cell(to).strip().lower() != TIMESHEET_EMAIL_TO.lower():
        raise ValueError("Timesheet email can only be addressed to " + TIMESHEET_EMAIL_TO + ".")
    from urllib.parse import quote
    subject = timesheet_email_subject(record)
    body = timesheet_email_body(record)
    return (
        "mailto:" + TIMESHEET_EMAIL_TO
        + "?subject=" + quote(subject, safe="")
        + "&body=" + quote(body, safe="")
    )


def timesheet_composer_allowed(
    record,
    user=None,
    saved=None,
    current=None,
    auth_configured=None,
    mapping=None,
    secrets=None,
    to=None,
    pin_employee=None,
    failures=None,
):
    """True only when the PIN-verified employee may open a preaddressed composer.

    Still not in-app send. Recipient cannot be overridden. Initials must match
    the current week's content. A missing PIN setup fails closed.
    """
    if not record:
        return False
    if to is not None and _cell(to).strip().lower() != TIMESHEET_EMAIL_TO.lower():
        return False
    employee = _cell(record.get("Employee"))
    if timesheet_access_state(
        employee, user=user, auth_configured=auth_configured, mapping=mapping, secrets=secrets,
        pin_employee=pin_employee, failures=failures,
    ) != "allowed":
        return False
    check = current if current is not None else record
    source = saved if saved is not None else record
    return timesheet_initials_match_current(source, check)


def timesheet_email_block_reason(
    record=None,
    configured=None,
    user=None,
    saved=None,
    current=None,
    auth_configured=None,
    mapping=None,
    secrets=None,
    pin_employee=None,
    failures=None,
):
    import timesheet_company_mail
    if timesheet_email_can_send(
        record, configured=configured, user=user, secrets=secrets, pin_employee=pin_employee,
    ):
        return ""
    employee = _cell((record or {}).get("Employee")) if record else ""
    if employee and not timesheet_pin.employee_pin_ready(secrets, employee):
        return "PIN not set up yet - ask the office"
    if record is None:
        return timesheet_company_mail.NOT_READY_MESSAGE
    if not timesheet_composer_allowed(
        record, user=user, saved=saved, current=current,
        auth_configured=auth_configured, mapping=mapping, secrets=secrets,
        pin_employee=pin_employee, failures=failures,
    ):
        state = timesheet_access_state(
            employee,
            user=user, auth_configured=auth_configured, mapping=mapping, secrets=secrets,
            pin_employee=pin_employee, failures=failures,
        )
        if state != "allowed":
            return timesheet_access_message(state)
        if not timesheet_initials_match_current(saved if saved is not None else record, current if current is not None else record):
            return (
                "Initial and save this week's current time-sheet content before sending email "
                "to " + TIMESHEET_EMAIL_TO + ". This app does not send mail."
            )
        return timesheet_company_mail.NOT_READY_MESSAGE
    if not timesheet_company_mail.company_mail_ready(secrets):
        return timesheet_company_mail.NOT_READY_MESSAGE
    return timesheet_company_mail.block_reason(
        record,
        user_employee=pin_employee,
        secrets=secrets,
        initials_match=timesheet_initials_match_current(
            saved if saved is not None else record,
            current if current is not None else record,
        ),
        access_allowed=True,
    )


def timesheet_mail_columns():
    return list(TIMESHEET_MAIL_COLUMNS)


def ensure_timesheet_mail_worksheet(spreadsheet):
    """Create the Time Sheet Mail audit tab on first write only. Never alter an existing header."""
    ws, created, skip = begin_ensure_worksheet(spreadsheet, TIMESHEET_MAIL_SHEET_TITLE)
    if skip:
        return ws, created

    cols = timesheet_mail_columns()
    ws = _worksheet_or_none(spreadsheet, TIMESHEET_MAIL_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=TIMESHEET_MAIL_SHEET_TITLE, rows=400, cols=max(len(cols), 12))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, TIMESHEET_MAIL_SHEET_TITLE, ws)
    return ws, created


def load_timesheet_mail_records_readonly(spreadsheet=None):
    return load_records_readonly(TIMESHEET_MAIL_SHEET_TITLE, timesheet_mail_columns, spreadsheet=spreadsheet)


def build_timesheet_mail_audit_record(record, action=None, user=None, when=None, status=None, idempotency_key=None, provider=None, detail=None, recipient=None, pin_employee=None, updated_copy=False):
    action = _cell(action) or TIMESHEET_MAIL_ACTION_COMPOSER
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    if pin_employee:
        email = _cell(pin_employee)
    elif user is not None:
        email = timesheet_verified_signin_email(user) or ""
    else:
        email = ""
    return {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "Entry ID": _cell(record.get("Entry ID")),
        "Action": action,
        "Employee": _cell(record.get("Employee")),
        "Week Of": _cell(record.get("Week Of")),
        "Recipient": _cell(recipient) or TIMESHEET_EMAIL_TO,
        "Subject": timesheet_email_subject(record, updated_copy),
        "Content Hash": _cell(record.get("Content Hash")),
        "Initials": _cell(record.get("Initials")),
        "Signed-in Email": email,
        "Status": _cell(status) or "Opened",
        "Idempotency Key": _cell(idempotency_key),
        "Provider": _cell(provider),
        "Result Detail": timesheet_mail.scrub_audit_detail(detail or ""),
    }


def apply_timesheet_send_result(record, result, user=None, spreadsheet=None, when=None, pin_employee=None):
    """Write one send outcome. Does not retry the send if the sheet write fails."""
    result = result or {}
    audit = build_timesheet_mail_audit_record(
        record,
        action=timesheet_mail.TIMESHEET_MAIL_ACTION_SEND,
        user=user,
        pin_employee=pin_employee,
        when=when,
        status=result.get("status") or timesheet_mail.TIMESHEET_MAIL_STATUS_UNCERTAIN,
        idempotency_key=result.get("idempotency_key"),
        provider=result.get("provider"),
        detail=result.get("error") or "",
        recipient=result.get("to") or TIMESHEET_EMAIL_TO,
        updated_copy=bool(result.get("updated_copy")),
    )
    save_timesheet_mail_audit_record(audit, spreadsheet=spreadsheet)
    return audit


def save_timesheet_mail_audit_record(audit, spreadsheet=None):
    ws, _created = ensure_timesheet_mail_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Time Sheet Mail worksheet has no header")
    ws.append_row([str(audit.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(TIMESHEET_MAIL_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Time Sheet Mail)"


def timesheet_access_message(state):
    if state == "pins_not_configured":
        return "PIN not set up yet - ask the office"
    if state == "pin_required":
        return "Enter your time-sheet PIN once. This phone will remember you."
    if state == "pin_locked":
        return "Too many wrong PINs. Close this page and open the app again, or ask the office."
    if state == "other_employee":
        return "This phone is remembered for a different employee. You can only open that time sheet."
    return "This weekly time sheet is not available."


def timesheet_request_cookie(name):
    """Read one cookie from the request. st.context.cookies is read-only."""
    try:
        cookies = st.context.cookies
        if cookies is None:
            return ""
        try:
            value = cookies.get(name, "")
        except Exception:
            value = cookies[name] if name in cookies else ""
    except Exception:
        return ""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    return timesheet_pin.normalize_cookie_token(value)


def _timesheet_cookie_secure():
    try:
        url = _cell(getattr(st.context, "url", "") or "")
    except Exception:
        url = ""
    if url.startswith("http://"):
        return False
    return True


def _timesheet_cookie_controller():
    """Browser cookie writer. Seed session state so the component does not read all cookies."""
    from streamlit_cookies_controller import CookieController
    key = "cvh_timesheet_cookie_writer"
    if key not in st.session_state:
        st.session_state[key] = {}
    return CookieController(key=key)


def timesheet_flush_pending_cookie():
    """Set the signed device cookie once after a correct PIN. Does not store the PIN."""
    token = st.session_state.get("timesheet_pin_cookie_token")
    if not token or st.session_state.get("timesheet_pin_cookie_written"):
        return
    try:
        expires = datetime.now(ZoneInfo("UTC")) + timedelta(seconds=timesheet_pin.COOKIE_TTL_SEC)
        _timesheet_cookie_controller().set(
            timesheet_pin.COOKIE_NAME,
            token,
            path="/",
            expires=expires,
            max_age=timesheet_pin.COOKIE_TTL_SEC,
            secure=_timesheet_cookie_secure(),
            same_site="lax",
        )
    except Exception:
        st.caption("This visit will remember you, but the phone could not save it. Ask the office if it keeps asking for the PIN.")
        return
    st.session_state["timesheet_pin_cookie_written"] = True


def timesheet_forget_device():
    """Clear the remembered employee in this session and in the browser cookie."""
    st.session_state.pop("timesheet_pin_employee", None)
    st.session_state.pop("timesheet_pin_employee_iat", None)
    st.session_state.pop("timesheet_pin_cookie_token", None)
    st.session_state["timesheet_pin_cookie_written"] = True
    st.session_state["timesheet_pin_failures"] = 0
    try:
        _timesheet_cookie_controller().remove(
            timesheet_pin.COOKIE_NAME,
            path="/",
            secure=_timesheet_cookie_secure(),
            same_site="lax",
        )
    except Exception:
        st.caption("This visit is cleared. If the phone still opens the old time sheet, close the page and ask the office.")


def _timesheet_queue_cookie(employee, secret, now=None):
    st.session_state["timesheet_pin_cookie_token"] = timesheet_pin.sign_device_cookie(
        employee, secret, now=now,
    )
    st.session_state["timesheet_pin_cookie_written"] = False
    st.session_state["timesheet_pin_employee_iat"] = int(now if now is not None else __import__("time").time())


def timesheet_verified_pin_employee(secrets=None):
    """Employee remembered on this phone, or empty. Never reads st.user."""
    if secrets is None:
        secrets = _mail_runtime_secrets()
    cached = ""
    try:
        cached = _cell(st.session_state.get("timesheet_pin_employee"))
    except Exception:
        cached = ""
    secret = timesheet_pin.cookie_secret(secrets)
    if cached and timesheet_pin.identity_allowed(cached):
        _timesheet_refresh_cookie_if_stale(cached, secret)
        return cached
    if not secret:
        return ""
    claims = timesheet_pin.device_cookie_claims(timesheet_request_cookie(timesheet_pin.COOKIE_NAME), secret)
    if not claims:
        return ""
    employee = claims["employee"]
    try:
        st.session_state["timesheet_pin_employee"] = employee
        st.session_state["timesheet_pin_employee_iat"] = int(claims["iat"])
        st.session_state["timesheet_pin_failures"] = 0
    except Exception:
        return employee
    _timesheet_refresh_cookie_if_stale(employee, secret)
    return employee


def _timesheet_refresh_cookie_if_stale(employee, secret):
    """Re-issue the cookie on a later visit so a browser lifetime cap does not forget the phone."""
    if not secret or st.session_state.get("timesheet_pin_cookie_refreshed"):
        return
    try:
        issued = int(st.session_state.get("timesheet_pin_employee_iat") or 0)
    except Exception:
        return
    if issued <= 0:
        return
    age = __import__("time").time() - issued
    if age < timesheet_pin.COOKIE_REFRESH_AFTER_SEC:
        return
    try:
        _timesheet_queue_cookie(employee, secret)
        st.session_state["timesheet_pin_cookie_refreshed"] = True
    except Exception:
        return


def show_timesheet_switch_control(key_prefix="ts_pin"):
    """Offer a way off a remembered phone. Does not require a PIN to see the Employees page."""
    try:
        timesheet_flush_pending_cookie()
        remembered = _cell(st.session_state.get("timesheet_pin_employee"))
    except Exception:
        return
    if not remembered:
        return
    st.caption("This phone is remembered as " + remembered + ".")
    if st.button("Not you? Switch employee", key=key_prefix + "_switch"):
        timesheet_forget_device()
        st.rerun()


def show_timesheet_pin_gate(employee, key_prefix="ts_pin"):
    """Return True when this phone may see and send only this employee's time sheet."""
    access = timesheet_access_state(employee)
    if access == "allowed":
        show_timesheet_switch_control(key_prefix)
        return True
    if access == "pins_not_configured":
        st.info("PIN not set up yet - ask the office")
        show_timesheet_switch_control(key_prefix + "_unset")
        return False
    if access == "other_employee":
        remembered = ""
        try:
            remembered = _cell(st.session_state.get("timesheet_pin_employee"))
        except Exception:
            remembered = ""
        if remembered and not timesheet_pin.employee_allowed(remembered):
            st.info("This phone is remembered as " + remembered + " (office). Switch employee to open a time sheet or receipts.")
        elif remembered:
            st.info("This phone is remembered as " + remembered + ". You can only open that time sheet.")
        else:
            st.info(timesheet_access_message(access))
        show_timesheet_switch_control(key_prefix + "_other")
        return False
    if access == "pin_locked":
        st.error(timesheet_access_message(access))
        return False
    st.caption("Enter your time-sheet PIN once. This phone will remember you.")
    pin = st.text_input("PIN", type="password", key=key_prefix + "_pin")
    if st.button("Continue", key=key_prefix + "_continue", use_container_width=True):
        secrets = _mail_runtime_secrets()
        status, failures = timesheet_pin.attempt_pin(
            employee, pin, secrets, _timesheet_pin_failures(),
        )
        st.session_state["timesheet_pin_failures"] = failures
        if status == "ok":
            secret = timesheet_pin.cookie_secret(secrets)
            st.session_state["timesheet_pin_employee"] = _cell(employee)
            st.session_state.pop(key_prefix + "_pin", None)
            try:
                _timesheet_queue_cookie(employee, secret)
            except Exception:
                st.session_state["timesheet_pin_cookie_token"] = ""
            st.rerun()
        elif status == "locked":
            st.rerun()
        elif status == "not_configured":
            st.info("PIN not set up yet - ask the office")
        elif status == "empty":
            st.error("Enter your PIN.")
        else:
            left = timesheet_pin.MAX_ATTEMPTS - int(failures or 0)
            st.error("That PIN is not right. " + str(left) + " tries left on this visit.")
    return False


def timesheet_bundle_path(filename):
    """Find a bundled time-sheet template next to the app or in a parent folder."""
    import pathlib
    roots = []
    file_global = globals().get("__file__")
    if file_global:
        roots.append(pathlib.Path(file_global).resolve().parent)
    here = pathlib.Path.cwd().resolve()
    for _ in range(6):
        roots.append(here)
        if here.parent == here:
            break
        here = here.parent
    seen = set()
    for root in roots:
        root = root.resolve()
        if root in seen:
            continue
        seen.add(root)
        path = root / filename
        if path.is_file():
            return path
    return (roots[0] if roots else pathlib.Path(".")) / filename



def timesheet_mileage_trips_for_display(record):
    """Structured trips if present; otherwise one historic saved mileage entry."""
    trips = timesheet_structured_mileage_trips(record)
    if trips:
        return trips
    if not any(_cell((record or {}).get(key)) for key in (
        "Mileage Start", "Mileage End", "Mileage Miles", "Mileage Rate", "Mileage Amount",
    )):
        return []
    return [{
        "Travel Date": "",
        "Start Location": _cell((record or {}).get("Mileage Start")),
        "End Location": _cell((record or {}).get("Mileage End")),
        "Miles": _cell((record or {}).get("Mileage Miles")),
        "Rate": _cell((record or {}).get("Mileage Rate")),
        "Amount": _cell((record or {}).get("Mileage Amount")),
        "Rate Source": TIMESHEET_MILEAGE_SOURCE_SAVED,
        "Company Override": "",
    }]


def timesheet_mileage_rate_line(record):
    trips = timesheet_mileage_trips_for_display(record)
    rates = []
    sources = set()
    dates = []
    for trip in trips:
        if _cell(trip.get("Rate")):
            rates.append(_cell(trip.get("Rate")))
        if _cell(trip.get("Rate Source")):
            sources.add(_cell(trip.get("Rate Source")))
        if _cell(trip.get("Travel Date")):
            dates.append(_cell(trip.get("Travel Date")))
    unique_rates = list(dict.fromkeys(rates))
    if len(unique_rates) == 1 and TIMESHEET_MILEAGE_SOURCE_COMPANY in sources:
        phrase = "the company override rate of $" + unique_rates[0] + " per mile"
    elif len(unique_rates) == 1 and dates:
        phrase = (
            "the IRS business rate of $" + unique_rates[0] + " per mile for "
            + (", ".join(dates) if len(dates) == 1 else "the travel date")
        )
    elif len(unique_rates) == 1 and TIMESHEET_MILEAGE_SOURCE_SAVED in sources:
        phrase = "the previously saved rate of $" + unique_rates[0] + " per mile"
    elif len(unique_rates) == 1:
        phrase = "$" + unique_rates[0] + " per mile"
    elif unique_rates:
        phrase = "the IRS business rate for each travel date"
    else:
        phrase = "the IRS business rate for the travel date"
    return (
        "Personal vechicle usage will be reimbursed at " + phrase
        + " - no company credit card used for gas"
    )


def timesheet_mileage_source_note(record):
    trips = timesheet_mileage_trips_for_display(record)
    if not trips:
        return (
            "IRS business standard mileage rates are published through "
            + format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_END) + "."
        )
    notes = []
    for trip in trips:
        travel = _cell(trip.get("Travel Date"))
        rate = _cell(trip.get("Rate"))
        source = _cell(trip.get("Rate Source"))
        if source == TIMESHEET_MILEAGE_SOURCE_COMPANY:
            notes.append(
                "Company mileage rate override"
                + ((" for " + travel) if travel else "")
                + ((" $" + rate + "/mile") if rate else "")
                + " (not the IRS rate)."
            )
        elif source == TIMESHEET_MILEAGE_SOURCE_IRS and travel and rate:
            period = timesheet_irs_business_mileage_period(travel)
            notice = (" " + period["notice"]) if period else ""
            notes.append(
                "IRS business standard mileage rate for " + travel
                + ": $" + rate + "/mile" + (notice + ".")
            )
        elif source == TIMESHEET_MILEAGE_SOURCE_SAVED and rate:
            notes.append("Previously saved mileage rate: $" + rate + "/mile.")
    if not notes:
        notes.append(
            "IRS business standard mileage rates are published through "
            + format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_END) + "."
        )
    notes.append(
        "Included IRS rates end " + format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_END)
        + "; later rates are not invented."
    )
    return " ".join(notes)


def timesheet_template_labels(record=None):
    labels = [
        "Central Valley Helicopters",
        "Weekly Time Sheet",
        "Name:",
        "Week of :",
        "(Sunday's Date)",
        "Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat",
        "Location",
        "CVH # work hours",
        "Forestry #  work hours",
        "BNSF # work hours",
        "Vacation Hours",
        "Sick Hours",
        "CVH Paid Holiday",
        "Perdiem Rate",
        "Other",
        "Perdiem Rates -",
        "$60.00 per day with company paid hotel",
        "$100.00 per day without company paid hotel",
        "Mileage Reimbursement  (prior approval required)",
        "Personal vechicle usage will be reimbursed at",
        "Start Location;",
        "End Location:",
        "# of miles",
        "no company credit card used for gas",
        "Other Reimbursements",
        "Receipts must be attached for reimbursement with description on receipt",
        "Parts",
        "Fuel",
        "Total",
        "Comments:",
        "Employee Signature",
        "Date",
    ]
    if record is not None:
        labels.extend(timesheet_hour_total_lines(record))
        labels.append(timesheet_mileage_rate_line(record))
        labels.append(timesheet_mileage_source_note(record))
        for trip in timesheet_mileage_trips_for_display(record):
            if _cell(trip.get("Travel Date")):
                labels.append(_cell(trip.get("Travel Date")))
            if _cell(trip.get("Rate")):
                labels.append(_cell(trip.get("Rate")))
            if _cell(trip.get("Amount")):
                labels.append("$" + _cell(trip.get("Amount")))
            if _cell(trip.get("Miles")):
                labels.append(_cell(trip.get("Miles")))
        end = format_equipment_date(TIMESHEET_IRS_MILEAGE_RATES_END)
        labels.append(end)
        labels.append("later rates are not invented")
    return labels


def build_timesheet_xlsx(record):
    """Fill the official weekly time-sheet template workbook."""
    import io
    from copy import copy
    from openpyxl import load_workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    from openpyxl.worksheet.properties import PageSetupProperties

    path = timesheet_bundle_path("timesheet_template.xlsx")
    wb = load_workbook(path)
    ws = wb[wb.sheetnames[0]]
    employee = _cell(record.get("Employee"))
    week = format_equipment_date(record.get("Week Of"))
    ws["B4"] = "Name: " + employee
    ws["F4"] = "Week of : " + week
    days = list(TIMESHEET_DAYS)
    for i, day in enumerate(days):
        col = 3 + i  # C=3
        ws.cell(8, col, _cell(record.get(timesheet_day_column(day, "Location"))))
        ws.cell(9, col, _cell(record.get(timesheet_day_column(day, "CVH Hours"))))
        ws.cell(10, col, _cell(record.get(timesheet_day_column(day, "Forestry Hours"))))
        ws.cell(11, col, _cell(record.get(timesheet_day_column(day, "BNSF Hours"))))
        ws.cell(12, col, _cell(record.get(timesheet_day_column(day, "Perdiem Rate"))))
        ws.cell(13, col, _cell(record.get(timesheet_day_column(day, "Other"))))
    # Rows 14-15 are blank on the official template, between Other and Perdiem Rates.
    ws["B14"] = "Vacation Hours"
    ws["B15"] = "Sick Hours"
    ws.row_dimensions[14].height = 22
    ws.row_dimensions[15].height = 22
    for i, day in enumerate(days):
        col = 3 + i  # C=3
        ws.cell(14, col, _cell(record.get(timesheet_day_column(day, "Vacation Hours"))) or "0")
        ws.cell(15, col, _cell(record.get(timesheet_day_column(day, "Sick Hours"))) or "0")
    ws.row_dimensions[20].height = 18
    ws["B20"] = "    ".join(timesheet_hour_total_lines(record))
    trips = timesheet_mileage_trips_for_display(record)
    ws["B22"] = timesheet_mileage_rate_line(record)
    if len(trips) <= 1:
        trip = trips[0] if trips else {}
        start = _cell(trip.get("Start Location"))
        end = _cell(trip.get("End Location"))
        miles = _cell(trip.get("Miles"))
        rate = _cell(trip.get("Rate"))
        amount = _cell(trip.get("Amount"))
        travel = _cell(trip.get("Travel Date"))
        ws["B23"] = "Start Location; " + (start or "_________________________")
        end_line = "End Location: " + (end or "__________________________")
        if travel:
            end_line += "    Travel date: " + travel
        ws["B24"] = end_line
        if miles:
            ws["C25"] = miles
            ws["D25"] = "X " + (rate or "") + " ="
            ws["E25"] = "$" + amount if amount else "$______________"
        else:
            ws["D25"] = "X " + (rate or "") + " ="
            ws["E25"] = "$" + amount if amount else "$______________"
    else:
        lines = []
        for i, trip in enumerate(trips, start=1):
            lines.append(
                "Trip " + str(i) + " " + _cell(trip.get("Travel Date"))
                + " " + _cell(trip.get("Start Location")) + " to " + _cell(trip.get("End Location"))
                + "  " + _cell(trip.get("Miles")) + " mi X " + _cell(trip.get("Rate"))
                + " = $" + _cell(trip.get("Amount"))
                + ((" (" + _cell(trip.get("Rate Source")) + ")") if _cell(trip.get("Rate Source")) else "")
            )
        ws["B23"] = lines[0]
        ws["B24"] = lines[1] if len(lines) > 1 else ""
        extra = " | ".join(lines[2:]) if len(lines) > 2 else ""
        total = _cell(record.get("Mileage Amount"))
        miles = _cell(record.get("Mileage Miles"))
        ws["C25"] = miles
        ws["D25"] = "Total ="
        ws["E25"] = "$" + total if total else "$______________"
        if extra:
            ws["B25"] = "# of miles  " + extra
    ws["B26"] = timesheet_mileage_source_note(record)
    def _money_cell(coord, value):
        ws[coord] = "$" + value if _cell(value) else "$"
    _money_cell("C31", record.get("Parts"))
    _money_cell("C32", record.get("Fuel"))
    _money_cell("C33", record.get("Other Reimb"))
    _money_cell("C35", record.get("Reimb Total"))
    comments = _cell(record.get("Comments"))
    ws["B37"] = "Comments: " + (comments or "__________________________________________________________________________________")
    sig = _cell(record.get("Signature"))
    initials = _cell(record.get("Initials"))
    sig_line = "Employee Signature"
    if sig:
        sig_line += "  " + sig
    if initials:
        sig_line += "    Initials: " + initials
    ws["B42"] = sig_line
    date_text = format_equipment_date(record.get("Signature Date"))
    ws["F42"] = "Date" + (("  " + date_text) if date_text else "")
    # Totals: a Total column (J) for each hour row and a Daily Total row under
    # CVH Paid Holiday. Insert that row last so every fixed cell above keeps its address.
    grid_totals = timesheet_grid_totals(record)
    last_row = ws.max_row
    # Two new rows: CVH Paid Holiday, then Daily Total. Perdiem Rates stays below them.
    ws.insert_rows(16, 2)
    for r in range(last_row + 2, 15, -1):
        ws.row_dimensions[r + 2].height = ws.row_dimensions[r].height
    ws.row_dimensions[16].height = 22
    ws.row_dimensions[17].height = 22
    ws["B16"] = "CVH Paid Holiday"
    for i, day in enumerate(days):
        ws.cell(16, 3 + i, _cell(record.get(timesheet_day_column(day, "CVH Paid Holiday"))) or "0")
    thin = Side(style="thin")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    bold = Font(name="Arial", size=10, bold=True)
    center = Alignment(horizontal="center", vertical="center")
    for r in range(7, 18):
        ws.cell(r, 10).border = box
        if r >= 14:
            for col in range(2, 10):
                ws.cell(r, col).border = box
    ws.column_dimensions["J"].width = 11.43
    ws["J7"] = "Total"
    ws["J7"].font = bold
    ws["J7"].alignment = center
    for row_num, field in ((9, "CVH Hours"), (10, "Forestry Hours"), (11, "BNSF Hours"),
                           (14, "Vacation Hours"), (15, "Sick Hours"), (16, "CVH Paid Holiday")):
        ws.cell(row_num, 10, timesheet_format_hours(grid_totals["rows"][field]) or "0")
        ws.cell(row_num, 10).font = bold
        ws.cell(row_num, 10).alignment = center
    ws["B17"] = "Daily Total"
    ws["B17"].font = bold
    for i, value in enumerate(grid_totals["days"]):
        cell = ws.cell(17, 3 + i, timesheet_format_hours(value) or "0")
        cell.font = bold
        cell.alignment = center
    ws["J17"] = timesheet_format_hours(grid_totals["grand"]) or "0"
    ws["J17"].font = bold
    ws["J17"].alignment = center
    # keep the sheet on one printed page after the added row and column
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def timesheet_pdf_filename(record):
    employee = _cell(record.get("Employee")).replace(" ", "_") or "employee"
    week = format_equipment_date(record.get("Week Of")) or "week"
    return "CVH_Time_Sheet_" + employee + "_" + week + ".pdf"


def timesheet_xlsx_filename(record):
    employee = _cell(record.get("Employee")).replace(" ", "_") or "employee"
    week = format_equipment_date(record.get("Week Of")) or "week"
    return "CVH_Time_Sheet_" + employee + "_" + week + ".xlsx"


def build_timesheet_pdf(record, logo_path=None):
    """One-page letter PDF matching the official weekly time-sheet layout."""
    import io
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import black, HexColor

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    c.setTitle("Weekly Time Sheet — " + _cell(record.get("Employee")))
    c.setAuthor("Central Valley Helicopters")

    def _s(size, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)

    y = height - 0.4 * inch
    _s(18, True)
    c.drawCentredString(width / 2, y, "Central Valley Helicopters")
    y -= 20
    _s(15, True)
    c.drawCentredString(width / 2, y, "Weekly Time Sheet")
    y -= 22
    _s(13, True)
    c.drawString(0.4 * inch, y, "Name:  " + _cell(record.get("Employee")))
    week = format_equipment_date(record.get("Week Of"))
    c.drawString(4.6 * inch, y, "Week of :  " + week)
    y -= 14
    _s(11, False)
    c.drawString(4.6 * inch, y, "(Sunday's Date)")

    # Grid. Vacation and Sick are extra rows on the same day columns as worked hours.
    y -= 12
    left = 0.4 * inch
    # Header is tall enough for the day name and date.
    # Data rows are a little shorter so the Daily Total row still fits on one page.
    # A Total column on the far right holds each hour row's weekly sum.
    daily_after = "CVH Paid Holiday"
    grid_rows = []
    for field, label in TIMESHEET_DAY_FIELDS:
        grid_rows.append((field, label))
        if field == daily_after:
            grid_rows.append(("__daily_total__", "Daily Total"))
    grid_totals = timesheet_grid_totals(record)
    col_labels = [""] + list(TIMESHEET_DAYS) + ["Total"]
    col_w = [1.55 * inch] + [0.68 * inch] * 7 + [0.72 * inch]
    row_h = [0.40 * inch] + [0.30 * inch] * len(grid_rows)
    rows = len(row_h)
    cols = len(col_w)
    grid_top = y
    grid_height = sum(row_h)
    grid_width = sum(col_w)
    c.setStrokeColor(black)
    c.setLineWidth(0.7)
    # shade the header, the Total column and the Daily Total row so totals stand out
    c.setFillColor(HexColor("#EEEEEE"))
    total_x = left + sum(col_w[:-1])
    c.rect(total_x, grid_top - grid_height, col_w[-1], grid_height, stroke=0, fill=1)
    daily_idx = [i for i, (f, _l) in enumerate(grid_rows) if f == "__daily_total__"][0]
    daily_top = grid_top - sum(row_h[: daily_idx + 1])
    c.rect(left, daily_top - row_h[daily_idx + 1], grid_width, row_h[daily_idx + 1], stroke=0, fill=1)
    c.setFillColor(black)
    # horizontal lines
    yy = grid_top
    for r in range(rows + 1):
        c.line(left, yy, left + grid_width, yy)
        if r < rows:
            yy -= row_h[r]
    xx = left
    for col in range(cols + 1):
        c.line(xx, grid_top, xx, grid_top - grid_height)
        if col < cols:
            xx += col_w[col]

    dates = timesheet_day_dates(week)
    _s(12, True)
    xx = left + col_w[0]
    for i, day in enumerate(TIMESHEET_DAYS):
        c.drawCentredString(xx + col_w[i + 1] / 2, grid_top - 14, day)
        _s(11, False)
        c.drawCentredString(xx + col_w[i + 1] / 2, grid_top - 26, dates[i].strftime("%m/%d"))
        _s(12, True)
        xx += col_w[i + 1]
    c.drawCentredString(xx + col_w[-1] / 2, grid_top - 18, "Total")
    # labels and values
    yy = grid_top - row_h[0]
    for r, (field, label) in enumerate(grid_rows):
        is_daily = field == "__daily_total__"
        _s(12 if is_daily else 11, True)
        text_y = yy - 14 if not is_daily else yy - 16
        for line in _timesheet_wrap_label(label, 22):
            c.drawString(left + 3, text_y, line)
            text_y -= 12
        xx = left + col_w[0]
        _s(12, is_daily)
        for i, day in enumerate(TIMESHEET_DAYS):
            if is_daily:
                val = timesheet_format_hours(grid_totals["days"][i]) or "0"
            else:
                val = _cell(record.get(timesheet_day_column(day, field)))
            if val:
                c.drawCentredString(xx + col_w[i + 1] / 2, yy - 16, val[:14])
            xx += col_w[i + 1]
        # far right: weekly sum of the hour row, or the week's grand total
        if is_daily:
            _s(13, True)
            c.drawCentredString(xx + col_w[-1] / 2, yy - 16, timesheet_format_hours(grid_totals["grand"]) or "0")
        elif field in grid_totals["rows"]:
            _s(12, True)
            c.drawCentredString(
                xx + col_w[-1] / 2, yy - 16,
                timesheet_format_hours(grid_totals["rows"][field]) or "0",
            )
        yy -= row_h[r + 1]

    y = grid_top - grid_height - 14
    _s(11, True)
    for line in timesheet_hour_total_lines(record):
        c.drawString(left, y, line)
        y -= 13
    y -= 4
    _s(12, True)
    c.drawString(left, y, "Perdiem Rates -")
    _s(11, False)
    c.drawString(left + 1.35 * inch, y, "$60.00 per day with company paid hotel")
    y -= 13
    c.drawString(left + 1.35 * inch, y, "$100.00 per day without company paid hotel")

    y -= 16
    _s(13, True)
    c.drawString(left, y, "Mileage Reimbursement  (prior approval required)")
    y -= 14
    _s(11, False)
    rate_line = timesheet_mileage_rate_line(record)
    # Official typo "vechicle" is preserved; wrap the longer rate sentence.
    for line in _timesheet_wrap_label(rate_line, 110):
        c.drawString(left, y, line)
        y -= 13
    trips = timesheet_mileage_trips_for_display(record)
    if len(trips) <= 1:
        trip = trips[0] if trips else {}
        start = _cell(trip.get("Start Location"))
        c.drawString(left, y, "Start Location; " + (start or "_________________________"))
        y -= 14
        end = _cell(trip.get("End Location"))
        travel = _cell(trip.get("Travel Date"))
        end_line = "End Location: " + (end or "__________________________")
        if travel:
            end_line += "    Travel date: " + travel
        c.drawString(left, y, end_line)
        y -= 14
        miles = _cell(trip.get("Miles")) or "______"
        rate = _cell(trip.get("Rate")) or "______"
        amount = _cell(trip.get("Amount"))
        money = ("$" + amount) if amount else "$______________"
        c.drawString(left, y, "# of miles  " + miles + "     X " + rate + " =     " + money)
        y -= 13
    else:
        for i, trip in enumerate(trips, start=1):
            c.drawString(
                left,
                y,
                "Trip " + str(i) + "  " + _cell(trip.get("Travel Date"))
                + "  " + _cell(trip.get("Start Location")) + " to " + _cell(trip.get("End Location"))
                + "   " + _cell(trip.get("Miles")) + " mi X " + _cell(trip.get("Rate"))
                + " = $" + _cell(trip.get("Amount")),
            )
            y -= 13
        total = _cell(record.get("Mileage Amount"))
        c.drawString(left, y, "Mileage total  $" + (total or "______________"))
        y -= 13
    for line in _timesheet_wrap_label(timesheet_mileage_source_note(record), 100):
        c.drawString(left, y, line)
        y -= 13

    y -= 14
    _s(13, True)
    c.drawString(left, y, "Other Reimbursements")
    y -= 13
    _s(11, False)
    c.drawString(left, y, "Receipts must be attached for reimbursement with description on receipt")
    y -= 15
    for label, key in (("Parts", "Parts"), ("Fuel", "Fuel"), ("Other", "Other Reimb"), ("Total", "Reimb Total")):
        val = _cell(record.get(key))
        shown = ("$" + val) if val else "$"
        _s(12, True if label == "Total" else False)
        c.drawString(left, y, label)
        c.drawString(left + 1.2 * inch, y, shown)
        if label == "Total":
            c.line(left + 1.2 * inch, y - 2, left + 2.4 * inch, y - 2)
        y -= 14

    y -= 6
    _s(12, False)
    comments = _cell(record.get("Comments"))
    c.drawString(left, y, "Comments: " + (comments[:110] if comments else "________________________________________________"))
    y -= 12
    if comments and len(comments) > 110:
        c.drawString(left, y, comments[110:220])
        y -= 14
    else:
        c.line(left, y, left + 7.4 * inch, y)
        y -= 16

    y -= 8
    _s(11, False)
    sig = _cell(record.get("Signature"))
    initials = _cell(record.get("Initials"))
    c.drawString(left, y + 10, sig)
    c.line(left, y + 8, left + 2.6 * inch, y + 8)
    c.drawString(left, y - 4, "Employee Signature")
    if initials:
        c.drawString(left + 2.8 * inch, y + 10, "Initials: " + initials)
    date_text = format_equipment_date(record.get("Signature Date"))
    c.drawString(4.7 * inch, y + 10, date_text)
    c.line(4.7 * inch, y + 8, 6.6 * inch, y + 8)
    c.drawString(4.7 * inch, y - 4, "Date")
    _draw_timesheet_location_lines(c, record, left, y - 20)
    c.showPage()
    c.save()
    return buf.getvalue()


def _timesheet_wrap_label(text, width):
    if len(text) <= width:
        return [text]
    words = text.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = word if cur == "" else cur + " " + word
        if len(trial) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [text]


def anthony_timesheet_columns():
    cols = ["Timestamp", "Entry ID", "Action", "Form", "Employee", "Week Of"]
    for day in ANTHONY_TIMESHEET_DAYS:
        cols.append(timesheet_day_column(day, "Date"))
        for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
            cols.append(timesheet_day_column(day, field))
    cols.extend(["Initials", "Content Hash", "Status"])
    cols.extend(timesheet_location_columns())
    return cols


def anthony_timesheet_template_labels():
    return [
        "Employee",
        "Week of",
        "Date",
        "L&I Ground Hours",
        "L&I Flight Hours",
        "Spraying App Acres",
        "Forestry App Acres",
        "BNSF App Acres",
        "Seeding Acres",
        "Survery Hrs",
        "Standby Hrs",
        "Per Diem",
        "Notes",
    ]


def anthony_timesheet_display_label(field):
    """Short header for the screen, PDF, and generated workbook. Storage keys stay official."""
    key = _cell(field)
    return ANTHONY_TIMESHEET_DISPLAY_LABELS.get(key, key)


def anthony_timesheet_display_headers():
    return ["Date"] + [
        anthony_timesheet_display_label(field) for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS
    ]


def anthony_timesheet_legend_pairs():
    """Abbreviations that are not already the official name."""
    pairs = []
    for field, label in ANTHONY_TIMESHEET_DAY_FIELDS:
        short = anthony_timesheet_display_label(field)
        if short != field and short != label:
            pairs.append((short, field))
    return pairs


def anthony_timesheet_legend_lines():
    """Short legend lines that fit a letter page on one line each."""
    parts = [short + " = " + full for short, full in anthony_timesheet_legend_pairs()]
    lines = []
    for i in range(0, len(parts), 3):
        lines.append("   ".join(parts[i:i + 3]))
    return lines


def anthony_timesheet_legend_text():
    return "  ·  ".join(short + " = " + full for short, full in anthony_timesheet_legend_pairs())


def anthony_timesheet_column_totals(record):
    """Week sums for Anthony's numeric columns. Notes are not totaled.

    Per Diem is summed as dollars, the same amount stored on each day.
    Blank cells count as zero. Display only; these sums are not stored.
    """
    totals = {}
    for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
        if field == "Notes":
            continue
        total = 0.0
        for day in ANTHONY_TIMESHEET_DAYS:
            number = timesheet_parse_number((record or {}).get(timesheet_day_column(day, field)))
            if number is not None:
                total += float(number)
        totals[field] = round(total, 2)
    return totals


def anthony_timesheet_total_values(record):
    """Display cells for the Total row: Total, each numeric sum, blank notes."""
    totals = anthony_timesheet_column_totals(record)
    values = ["Total"]
    for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
        if field == "Notes":
            values.append("")
        elif field == "Per Diem":
            values.append(timesheet_format_money(totals.get(field)))
        else:
            values.append(timesheet_format_hours(totals.get(field)))
    return values


def anthony_timesheet_grid_markup(record):
    """On-screen week grid with abbreviated headers and a Total row."""
    def _html(text):
        return (
            _cell(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    headers = anthony_timesheet_display_headers()
    week = (record or {}).get("Week Of")
    dates = timesheet_day_dates(week) if parse_equipment_date(week) else [""] * len(ANTHONY_TIMESHEET_DAYS)
    parts = [
        "<style>"
        ".ats-grid{width:100%;border-collapse:collapse;table-layout:fixed;font-size:15px;}"
        ".ats-grid th,.ats-grid td{border:1px solid #d1d5db;padding:4px 2px;text-align:center;"
        "white-space:nowrap;overflow:hidden;}"
        ".ats-grid th{background:#f3f4f6;font-weight:700;}"
        ".ats-grid tr.total td{font-weight:700;background:#eef6ff;border-top:2px solid #111;}"
        "</style>",
        "<table class='ats-grid'><thead><tr>",
    ]
    for label in headers:
        parts.append("<th>" + _html(label) + "</th>")
    parts.append("</tr></thead><tbody>")
    for index, day in enumerate(ANTHONY_TIMESHEET_DAYS):
        shown_date = format_equipment_date(dates[index]) if dates[index] else _cell(
            (record or {}).get(timesheet_day_column(day, "Date"))
        )
        cells = [shown_date]
        for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
            cells.append(_cell((record or {}).get(timesheet_day_column(day, field))))
        parts.append("<tr>")
        for value in cells:
            parts.append("<td>" + _html(value) + "</td>")
        parts.append("</tr>")
    parts.append("<tr class='total'>")
    for value in anthony_timesheet_total_values(record):
        parts.append("<td>" + _html(value) + "</td>")
    parts.append("</tr></tbody></table>")
    return "".join(parts)


def anthony_timesheet_content_payload(record):
    """Fields that initials lock on Anthony's form; initials metadata excluded."""
    days = {}
    for day in ANTHONY_TIMESHEET_DAYS:
        days[day] = {
            "Date": format_equipment_date((record or {}).get(timesheet_day_column(day, "Date"))),
        }
        for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
            value = (record or {}).get(timesheet_day_column(day, field))
            if field == "Per Diem":
                days[day][field] = timesheet_format_money(value)
            elif field in ANTHONY_TIMESHEET_NUMERIC_FIELDS:
                days[day][field] = timesheet_format_hours(value)
            else:
                days[day][field] = _cell(value)
    return {
        "Form": "Anthony",
        "Employee": _cell((record or {}).get("Employee")),
        "Week Of": format_equipment_date((record or {}).get("Week Of")),
        "Days": days,
    }


def new_anthony_timesheet_entry_id(when=None):
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return "ANT-" + when.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


def build_anthony_timesheet_record(
    employee,
    week_of,
    day_values=None,
    initials="",
    when=None,
    entry_id=None,
    today=None,
    location_stamps=None,
):
    employee = _cell(employee)
    if not employee_has_anthony_timesheet(employee):
        raise ValueError("This employee does not have Anthony's time sheet")
    week = timesheet_week_start(week_of, today=today)
    if parse_equipment_date(week_of) is None:
        raise ValueError("Week of (Sunday's Date) is required")
    day_values = day_values or {}
    dates = timesheet_day_dates(week, today=today)
    cleaned = {}
    for i, day in enumerate(ANTHONY_TIMESHEET_DAYS):
        row = dict(day_values.get(day) or {})
        row["Date"] = format_equipment_date(dates[i])
        for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
            raw = row.get(field, "")
            if field in ANTHONY_TIMESHEET_NUMERIC_FIELDS or field == "Per Diem":
                if _cell(raw) and timesheet_parse_number(raw) is None:
                    raise ValueError(day + " " + field + " must be a number")
                number = timesheet_parse_number(raw)
                if number is not None and number < 0:
                    raise ValueError(day + " " + field + " cannot be negative")
                row[field] = (
                    timesheet_format_money(raw) if field == "Per Diem" else timesheet_format_hours(raw)
                )
            else:
                row[field] = _cell(raw)
        cleaned[day] = row
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    record = {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Entry ID": _cell(entry_id) or new_anthony_timesheet_entry_id(when=when),
        "Action": "Save",
        "Form": "Anthony",
        "Employee": employee,
        "Week Of": format_equipment_date(week),
        "Initials": _cell(initials),
        "Status": "Saved",
    }
    for day in ANTHONY_TIMESHEET_DAYS:
        record[timesheet_day_column(day, "Date")] = cleaned[day]["Date"]
        for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
            record[timesheet_day_column(day, field)] = cleaned[day].get(field, "")
    timesheet_apply_location_stamps(record, location_stamps)
    if record["Initials"]:
        record["Content Hash"] = timesheet_content_hash(record)
        record["Status"] = "Initialed"
    else:
        record["Content Hash"] = ""
    return record


def ensure_anthony_timesheets_worksheet(spreadsheet):
    """Create the Anthony Time Sheets tab with a header when it is missing.

    Never alters an existing header, and never writes FRAT, Time Sheets, or other tabs.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, ANTHONY_TIMESHEET_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(anthony_timesheet_columns())
    ws = _worksheet_or_none(spreadsheet, ANTHONY_TIMESHEET_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=ANTHONY_TIMESHEET_SHEET_TITLE, rows=400, cols=max(len(cols), 16))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
        else:
            ensure_timesheet_location_columns(ws)
            ensure_timesheet_late_columns(ws)
    finish_ensure_worksheet(spreadsheet, ANTHONY_TIMESHEET_SHEET_TITLE, ws)
    return ws, created


def load_anthony_timesheet_records(spreadsheet=None):
    return load_records_with_ensure(ANTHONY_TIMESHEET_SHEET_TITLE, anthony_timesheet_columns, ensure_anthony_timesheets_worksheet, spreadsheet)


def load_anthony_timesheet_records_readonly(spreadsheet=None, employee=None):
    """Read the Anthony Time Sheets tab without creating or changing it.

    When employee is set, only that person's rows are returned.
    """
    records = load_records_readonly(ANTHONY_TIMESHEET_SHEET_TITLE, anthony_timesheet_columns, spreadsheet=spreadsheet)
    wanted = _cell(employee)
    if wanted:
        records = [row for row in records if _cell(row.get("Employee")) == wanted]
    return records


def save_anthony_timesheet_record(record, spreadsheet=None):
    ws, _created = ensure_anthony_timesheets_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Anthony Time Sheets worksheet has no header")
    _upsert_week_row(ws, header, [str(record.get(c, "")) for c in header], record)
    clear_sheet_records_cache(ANTHONY_TIMESHEET_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Anthony Time Sheets)"


def anthony_timesheet_pdf_filename(record):
    employee = _cell(record.get("Employee")).replace(" ", "_") or "Anthony_Root"
    week = format_equipment_date(record.get("Week Of")) or "week"
    return "Anthony_Time_Sheet_" + employee + "_" + week + ".pdf"


def anthony_timesheet_xlsx_filename(record):
    employee = _cell(record.get("Employee")).replace(" ", "_") or "Anthony_Root"
    week = format_equipment_date(record.get("Week Of")) or "week"
    return "Anthony_Time_Sheet_" + employee + "_" + week + ".xlsx"


def build_anthony_timesheet_xlsx(record):
    """Fill Anthony's official template workbook. Extra blank rows stay blank.

    Header text and fonts on the generated file are display-only abbreviations.
    The template file and the Google Sheets column names stay the official labels.
    """
    import io
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    path = timesheet_bundle_path(ANTHONY_TIMESHEET_TEMPLATE)
    wb = load_workbook(path)
    ws = wb[wb.sheetnames[0]]
    employee = _cell(record.get("Employee")) or ANTHONY_TIMESHEET_EMPLOYEE
    week = format_equipment_date(record.get("Week Of"))
    ws["A1"] = "Employee"
    ws["B1"] = employee
    ws["A4"] = "Week of " + week
    header_font = Font(name="Calibri", size=ANTHONY_TIMESHEET_XLSX_HEADER_FONT, bold=True)
    value_font = Font(name="Calibri", size=ANTHONY_TIMESHEET_XLSX_VALUE_FONT)
    center = Alignment(horizontal="center", vertical="center", wrap_text=False)
    # Widths in Excel character units. Sum stays inside a portrait letter page.
    for index, width in enumerate([12, 8, 8, 8, 8, 8, 8, 8, 8, 8, 18], start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.row_dimensions[8].height = 22
    for col, label in enumerate(anthony_timesheet_display_headers(), start=1):
        cell = ws.cell(8, col, label)
        cell.font = header_font
        cell.alignment = center
    dates = timesheet_day_dates(week)
    for i, day in enumerate(ANTHONY_TIMESHEET_DAYS):
        row = 9 + i
        date_cell = ws.cell(row, 1, format_equipment_date(dates[i]))
        date_cell.font = value_font
        date_cell.alignment = center
        for col, (field, _label) in enumerate(ANTHONY_TIMESHEET_DAY_FIELDS, start=2):
            value_cell = ws.cell(row, col, _cell(record.get(timesheet_day_column(day, field))))
            value_cell.font = value_font
            value_cell.alignment = center
    total_font = Font(name="Calibri", size=ANTHONY_TIMESHEET_XLSX_VALUE_FONT, bold=True)
    for col, value in enumerate(anthony_timesheet_total_values(record), start=1):
        if value == "" and col == len(ANTHONY_TIMESHEET_DAY_FIELDS) + 1:
            continue
        cell = ws.cell(16, col, value)
        cell.font = total_font
        cell.alignment = center
    # Rows 17-30 stay blank. The Total row is display-only and is not stored.
    initials = _cell(record.get("Initials"))
    if initials:
        ws["A32"] = "Initials: " + initials
    legend_font = Font(name="Calibri", size=10)
    for offset, line in enumerate(anthony_timesheet_legend_lines()):
        row = 33 + offset
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=11)
        cell = ws.cell(row, 1, line)
        cell.font = legend_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=False)
        ws.row_dimensions[row].height = 16
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_anthony_timesheet_pdf(record, logo_path=None):
    """One-page landscape letter PDF matching Anthony's official daily-row form."""
    import io
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import black

    buf = io.BytesIO()
    page = landscape(letter)
    c = canvas.Canvas(buf, pagesize=page)
    width, height = page
    employee = _cell(record.get("Employee")) or ANTHONY_TIMESHEET_EMPLOYEE
    week = format_equipment_date(record.get("Week Of"))
    c.setTitle("Time Sheet — " + employee)
    c.setAuthor("Central Valley Helicopters")

    def _s(size, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)

    y = height - 0.45 * inch
    _s(16, True)
    c.drawString(0.4 * inch, y, "Employee  " + employee)
    y -= 22
    _s(14, True)
    c.drawString(0.4 * inch, y, "Week of  " + week)

    from reportlab.pdfbase.pdfmetrics import stringWidth

    headers = anthony_timesheet_display_headers()
    header_font = "Helvetica-Bold"
    value_font = "Helvetica"
    header_size = ANTHONY_TIMESHEET_PDF_HEADER_FONT
    value_size = ANTHONY_TIMESHEET_PDF_VALUE_FONT
    left = 0.4 * inch
    usable = width - left - 0.4 * inch
    pad = 10
    col_w = []
    for i, label in enumerate(headers):
        sample = "2026-12-30" if i == 0 else "8888.88"
        needed = max(
            stringWidth(label, header_font, header_size),
            stringWidth(sample, value_font, value_size),
        ) + pad
        col_w.append(needed)
    extra = usable - sum(col_w)
    if extra >= 0:
        col_w[-1] += extra
    else:
        scale = usable / sum(col_w)
        col_w = [w * scale for w in col_w]
    header_h = 0.32 * inch
    row_h = 0.34 * inch
    # Header, seven days, and the Total row.
    rows = 2 + ANTHONY_TIMESHEET_WEEK_ROWS
    cols = len(headers)
    grid_top = y - 16
    grid_height = header_h + row_h * (ANTHONY_TIMESHEET_WEEK_ROWS + 1)
    grid_width = sum(col_w)
    c.setStrokeColor(black)
    c.setLineWidth(0.6)
    yy = grid_top
    for r in range(rows + 1):
        c.line(left, yy, left + grid_width, yy)
        yy -= header_h if r == 0 else row_h
    xx = left
    for col in range(cols + 1):
        c.line(xx, grid_top, xx, grid_top - grid_height)
        if col < cols:
            xx += col_w[col]

    def _clip(text, font, size, max_w):
        text = _cell(text)
        if not text or stringWidth(text, font, size) <= max_w:
            return text
        ellipsis = "..."
        while text and stringWidth(text + ellipsis, font, size) > max_w:
            text = text[:-1]
        return (text + ellipsis) if text else ""

    _s(header_size, True)
    xx = left
    for i, label in enumerate(headers):
        c.drawCentredString(xx + col_w[i] / 2, grid_top - header_h + 9, label)
        xx += col_w[i]

    dates = timesheet_day_dates(week)
    yy = grid_top - header_h
    for r, day in enumerate(ANTHONY_TIMESHEET_DAYS):
        values = [format_equipment_date(dates[r])]
        for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
            values.append(_cell(record.get(timesheet_day_column(day, field))))
        xx = left
        for i, val in enumerate(values):
            _s(value_size, False)
            shown = _clip(val, value_font, value_size, col_w[i] - 6)
            if shown:
                c.drawCentredString(xx + col_w[i] / 2, yy - row_h + 10, shown)
            xx += col_w[i]
        yy -= row_h

    total_values = anthony_timesheet_total_values(record)
    xx = left
    for i, val in enumerate(total_values):
        _s(value_size, True)
        shown = _clip(val, header_font, value_size, col_w[i] - 6)
        if shown:
            c.drawCentredString(xx + col_w[i] / 2, yy - row_h + 10, shown)
        xx += col_w[i]

    y = grid_top - grid_height - 18
    _s(ANTHONY_TIMESHEET_PDF_INITIALS_FONT, True)
    initials = _cell(record.get("Initials"))
    c.drawString(0.4 * inch, y, "Initials: " + (initials or "________"))
    _s(ANTHONY_TIMESHEET_PDF_LEGEND_FONT, False)
    for line in anthony_timesheet_legend_lines():
        y -= 14
        c.drawString(0.4 * inch, y, line)
    _draw_timesheet_location_lines(c, record, 0.4 * inch, y - 16)
    c.showPage()
    c.save()
    return buf.getvalue()


def _timesheet_note_manual_clocks(state, day, prefix):
    """Remember a typed clock time. A location reading must not replace it."""
    manual_day = state.setdefault("manual_time", {}).setdefault(day, {})
    seen_day = state.setdefault("seen_clock", {}).setdefault(day, {})
    day_stamps = (state.get("stamps") or {}).get(day) or {}
    for kind, _label in (("in", "Clock in"), ("out", "Clock out")):
        key = prefix + day + "_clock_" + kind
        stamp = day_stamps.get(kind) if isinstance(day_stamps, dict) else None
        stamped = duty_log._stamp_time(stamp) if isinstance(stamp, dict) else None
        if key not in st.session_state:
            if kind in manual_day:
                st.session_state[key] = duty_log.clock_to_time(manual_day[kind]) if manual_day[kind] else None
            else:
                st.session_state[key] = stamped
        current = st.session_state.get(key)
        current_text = duty_log.format_clock(current) if current else ""
        if kind in seen_day and current_text != seen_day[kind]:
            manual_day[kind] = current_text
        elif kind not in manual_day and stamped is not None and current is None:
            st.session_state[key] = stamped
            current_text = duty_log.format_clock(stamped)
        seen_day[kind] = current_text
    return manual_day


def show_timesheet_day_clocks(employee, day, day_date, week, prefix, flight_records):
    """Editable clock times, and that day's flight rows, inside one day."""
    state = timesheet_location_state(employee, week)
    _timesheet_note_manual_clocks(state, day, prefix)
    for kind, label in (("in", "Clock in"), ("out", "Clock out")):
        key = prefix + day + "_clock_" + kind
        st.time_input(label, key=key, step=timedelta(minutes=1), persist_state="session")
    out_key = prefix + day + "_clock_out"
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if day_date == today and st.session_state.get(out_key):
        st.button(
            "Clear clock out",
            key=prefix + "clear_clock_out",
            use_container_width=True,
            on_click=clear_timesheet_clock_out,
            args=(employee, week, day, prefix),
        )
    st.caption(duty_log.CLOCK_24H_CAPTION)
    if duty_log.clocks_out_before_in(
        st.session_state.get(prefix + day + "_clock_in"),
        st.session_state.get(prefix + day + "_clock_out"),
    ):
        st.warning(duty_log.CLOCK_ORDER_WARNING)
    try:
        rest_records = rest_log.load_rest_records(_gsheets_spreadsheet())
    except Exception:
        rest_records = []
    rest_drafts = rest_log.rest_drafts(st.session_state, employee, day_date)
    rest_outcome = rest_log.render_day_rests(
        employee, day_date, rest_records, rest_drafts, prefix + "rest_" + day + "_",
    )
    if rest_outcome and rest_outcome[0] == "add":
        rest_drafts.append(rest_log.new_rest_draft())
        st.rerun()
    if rest_outcome and rest_outcome[0] in ("save", "edit", "remove"):
        try:
            rest_log.save_rest_rows([rest_outcome[1]], _gsheets_spreadsheet())
        except Exception as exc:
            st.error("Could not save rest: " + str(exc)[:200])
        else:
            if rest_outcome[0] == "save" and rest_outcome[2] in rest_drafts:
                rest_drafts.remove(rest_outcome[2])
            st.rerun()
    if flight_time.is_flight_pilot(employee):
        todays = [
            record for record in flight_time.current_flights(flight_records or [])
            if str(record.get("Pilot") or "").strip() == _cell(employee)
            and flight_time._parse_date(record.get("Date")) == day_date
        ]
        if not todays:
            st.caption("No flights saved for this day yet.")
        for record in todays:
            eid = str(record.get("Entry ID") or "")
            st.caption("Flight " + eid)
            ac_key = prefix + day + "_flt_" + eid + "_ac"
            hrs_key = prefix + day + "_flt_" + eid + "_hrs"
            part_key = prefix + day + "_flt_" + eid + "_part"
            if ac_key not in st.session_state:
                st.session_state[ac_key] = record.get("Aircraft")
            if hrs_key not in st.session_state:
                st.session_state[hrs_key] = float(record.get("Hours") or 0)
            if part_key not in st.session_state:
                st.session_state[part_key] = record.get("FAR Part")
            date_key = prefix + day + "_flt_" + eid + "_date"
            if date_key not in st.session_state:
                st.session_state[date_key] = flight_time._parse_date(record.get("Date")) or day_date
            st.date_input("Flight date", key=date_key)
            st.segmented_control(
                "Aircraft",
                flight_time.aircraft_choices(record.get("Aircraft")),
                key=ac_key,
                required=False,
                wrap=True,
                persist_state="session",
            )
            st.number_input("Flight hours", min_value=0.0, step=0.1, key=hrs_key, persist_state="session")
            st.segmented_control(
                "FAR part", list(flight_time.FAR_PARTS), key=part_key,
                required=False, wrap=True, persist_state="session",
            )
        drafts = flight_time.flight_drafts(st.session_state, employee, day_date)
        outcome = flight_time.render_added_flights(
            employee, day_date, drafts,
            prefix + "addflt_" + day + "_",
            _flight_clock_out_text(employee, week, day, day_date, prefix),
        )
        if outcome and outcome[0] == "add":
            drafts.append(flight_time.new_flight_draft())
            st.rerun()
        if outcome and outcome[0] == "save":
            try:
                flight_time.save_flight_rows([outcome[1]], _gsheets_spreadsheet())
            except Exception as exc:
                st.error("Could not save flight: " + str(exc)[:200])
            else:
                if outcome[2] in drafts:
                    drafts.remove(outcome[2])
                st.rerun()


def _flight_clock_out_text(employee, week, day, day_date, prefix):
    """Clock-out on that work day, or noon that day when none was recorded."""
    key = prefix + day + "_clock_out"
    if key in st.session_state and st.session_state.get(key):
        face = duty_log.format_clock(st.session_state.get(key))
        if face:
            return day_date.isoformat() + " " + face + ":00"
    state = timesheet_location_state(employee, week)
    stamp = ((state.get("stamps") or {}).get(day) or {}).get("out")
    if isinstance(stamp, dict) and str(stamp.get("time") or "").strip():
        return str(stamp.get("time")).strip()
    return day_date.isoformat() + " 12:00:00"


def _timesheet_apply_clock_edits(employee, week, days, dates, prefix):
    state = timesheet_location_state(employee, week)
    stamps = dict(state.get("stamps") or {})
    manual = state.get("manual_time") or {}
    for day, day_date in zip(days, dates):
        day_stamps = dict(stamps.get(day) or {})
        day_manual = manual.get(day) or {}
        for kind in ("in", "out"):
            key = prefix + day + "_clock_" + kind
            if day_manual.get(kind) == "":
                if isinstance(day_stamps.get(kind), dict):
                    cleared = dict(day_stamps[kind])
                    cleared["time"] = ""
                    day_stamps[kind] = cleared
                continue
            widget = st.session_state.get(key) if key in st.session_state else None
            typed = day_manual.get(kind) if kind in day_manual else None
            clock_value = widget if widget not in (None, "") else typed
            if clock_value in (None, ""):
                continue
            existing = day_stamps.get(kind) if isinstance(day_stamps.get(kind), dict) else None
            same_face = (duty_log.format_clock(clock_value) or "") == (duty_log._clock_face((existing or {}).get("time")) or "")
            if same_face and kind not in day_manual:
                continue
            day_stamps[kind] = duty_log.updated_clock_stamp(existing, day_date, clock_value)
            if kind in day_manual or not same_face:
                state.setdefault("clock_touched", {}).setdefault(day, {})[kind] = True
        if day_stamps:
            stamps[day] = day_stamps
    state["stamps"] = stamps
    st.session_state[_timesheet_location_state_key(employee, week)] = state


def _timesheet_save_log_edits(employee, week, days, dates, prefix, flight_records):
    if not flight_time.is_flight_pilot(employee):
        return
    edits = []
    if flight_records is not None:
        for day, day_date in zip(days, dates):
            todays = [
                record for record in flight_time.current_flights(flight_records)
                if str(record.get("Pilot") or "").strip() == _cell(employee)
                and flight_time._parse_date(record.get("Date")) == day_date
            ]
            for record in todays:
                eid = str(record.get("Entry ID") or "")
                date_key = prefix + day + "_flt_" + eid + "_date"
                changed = flight_time.flight_edit_if_changed(
                    record,
                    st.session_state.get(prefix + day + "_flt_" + eid + "_ac", record.get("Aircraft")),
                    st.session_state.get(prefix + day + "_flt_" + eid + "_hrs", record.get("Hours")),
                    st.session_state.get(prefix + day + "_flt_" + eid + "_part", record.get("FAR Part")),
                    entry_date=st.session_state.get(date_key) if date_key in st.session_state else None,
                )
                if changed is not None:
                    edits.append(changed)
    added = []
    for day, day_date in zip(days, dates):
        drafts = flight_time.flight_drafts(st.session_state, employee, day_date)
        for draft in list(drafts):
            local_id = str(draft.get("local_id") or "")
            ac_key = prefix + "addflt_" + day + "_" + local_id + "_ac"
            if ac_key in st.session_state:
                flight_time.remember_flight_draft(
                    draft,
                    st.session_state.get(ac_key),
                    st.session_state.get(prefix + "addflt_" + day + "_" + local_id + "_hrs"),
                    st.session_state.get(prefix + "addflt_" + day + "_" + local_id + "_part"),
                    True,
                )
        ready, remain = flight_time.take_complete_drafts(
            employee, day_date, drafts,
            _flight_clock_out_text(employee, week, day, day_date, prefix),
        )
        drafts[:] = remain
        added.extend(ready)
    if edits or added:
        flight_time.save_flight_rows(edits + added, _gsheets_spreadsheet())


def _timesheet_related_logs():
    try:
        return flight_time.load_flight_records(_gsheets_spreadsheet())
    except Exception:
        return None


def show_anthony_timesheet(employee):
    """Anthony Root's official daily-row weekly time sheet."""
    st.markdown(timesheet_screen_font_markup(), unsafe_allow_html=True)
    st.subheader("Time Sheet")
    st.caption("Official time sheet for Anthony Root. Name is filled from this employee page.")
    if not show_timesheet_pin_gate(employee, "ts_gate_" + employee_button_key(employee)):
        return
    show_vacation_balance_banner(employee)
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        records = load_anthony_timesheet_records_readonly(employee=employee)
        load_ok = True
    except Exception as exc:
        records = []
        load_ok = False
        st.error("Could not load time sheets: " + friendly_sheets_error_message(exc))

    default_week = timesheet_week_start(today, today=today)
    if st.session_state.get("anthony_ts_week_" + employee) is None:
        st.session_state["anthony_ts_week_" + employee] = default_week
    nav1, nav2, nav3 = st.columns(3)
    with nav1:
        if st.button("Previous week", key="ats_prev_" + employee, use_container_width=True):
            current = timesheet_week_start(st.session_state.get("anthony_ts_week_" + employee), today=today)
            st.session_state["anthony_ts_week_" + employee] = current - timedelta(days=7)
            st.session_state["anthony_ts_gen_" + employee] = int(st.session_state.get("anthony_ts_gen_" + employee) or 0) + 1
            st.rerun()
    with nav3:
        if st.button("Next week", key="ats_next_" + employee, use_container_width=True):
            current = timesheet_week_start(st.session_state.get("anthony_ts_week_" + employee), today=today)
            st.session_state["anthony_ts_week_" + employee] = current + timedelta(days=7)
            st.session_state["anthony_ts_gen_" + employee] = int(st.session_state.get("anthony_ts_gen_" + employee) or 0) + 1
            st.rerun()
    week_picked = st.date_input(
        "Week of (Sunday's Date)",
        value=st.session_state.get("anthony_ts_week_" + employee) or default_week,
        format="YYYY-MM-DD",
        key="ats_week_input_" + employee,
    )
    week = timesheet_week_start(week_picked, today=today)
    if week != week_picked:
        st.caption("Week of uses Sunday's date. This week starts " + week.isoformat() + ".")
    if week != st.session_state.get("anthony_ts_week_" + employee):
        st.session_state["anthony_ts_week_" + employee] = week
        st.session_state["anthony_ts_gen_" + employee] = int(st.session_state.get("anthony_ts_gen_" + employee) or 0) + 1
        st.rerun()
    with nav2:
        st.markdown("**Week of " + week.isoformat() + "**")

    saved = latest_timesheet_record(records, employee, week, today=today) if load_ok else None
    gen = int(st.session_state.get("anthony_ts_gen_" + employee) or 0)
    prefix = "ats_" + employee_button_key(employee) + "_" + week.isoformat() + "_" + str(gen) + "_"

    if st.session_state.get("anthony_ts_saved_" + employee):
        st.success(st.session_state.pop("anthony_ts_saved_" + employee))
    show_timesheet_save_reminder(saved, load_ok)
    timesheet_location_state(employee, week, saved)
    settle_timesheet_location_pending(employee, week, ANTHONY_TIMESHEET_SHEET_TITLE, today=today)
    flight_records = _timesheet_related_logs()

    def _saved(field, default=""):
        return (saved or {}).get(field, default) if saved else default

    timesheet_seed_kept_days(prefix, saved, ANTHONY_TIMESHEET_DAYS, ANTHONY_TIMESHEET_DAY_FIELDS)

    def _anthony_kept(day_name, field):
        widget_key = prefix + day_name + "_" + field.replace(" ", "_")
        return timesheet_kept_day_value(
            prefix, day_name, field, widget_key,
            _saved(timesheet_day_column(day_name, field)),
        )

    st.markdown("**Employee:** " + ANTHONY_TIMESHEET_EMPLOYEE)
    st.caption(anthony_timesheet_legend_text())
    dates = timesheet_day_dates(week, today=today)
    apply_pending_clock_out(employee, dates, prefix)

    def _anthony_clock_out(shift, chosen):
        if shift["date"] not in dates:
            st.session_state["anthony_ts_week_" + employee] = timesheet_week_start(shift["date"])
            st.session_state["forgot_apply_" + employee] = {"date": shift["date"].isoformat(), "time": chosen}
            st.rerun()
        day_name = ANTHONY_TIMESHEET_DAYS[list(dates).index(shift["date"])]
        st.session_state[prefix + day_name + "_clock_out"] = chosen
        st.session_state[prefix + "day_pick"] = day_name

    show_forgotten_clock_warnings(records, employee, prefix + "forgot_", _anthony_clock_out)
    timesheet_show_today_banner(today, dates)
    anthony_titles = [
        timesheet_day_expander_title(day, dates[i], is_today=(dates[i] == today))
        for i, day in enumerate(ANTHONY_TIMESHEET_DAYS)
    ]
    day = timesheet_pick_day(ANTHONY_TIMESHEET_DAYS, dates, today, anthony_titles, prefix + "day_pick")
    day_index = list(ANTHONY_TIMESHEET_DAYS).index(day)
    show_timesheet_clock_in(employee, day, dates[day_index], today, week, prefix)
    show_timesheet_day_clocks(employee, day, dates[day_index], week, prefix, flight_records)
    st.markdown("**Date:** " + dates[day_index].isoformat())
    for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
        key = prefix + day + "_" + field.replace(" ", "_")
        timesheet_prepare_kept_widget(
            prefix, day, field, key, _saved(timesheet_day_column(day, field)),
        )
        timesheet_text_input(
            anthony_timesheet_display_label(field),
            key,
            _saved(timesheet_day_column(day, field)),
            persist_state="session",
        )
        _anthony_kept(day, field)
    show_part135_clock_duty(
        employee, records, flight_records, when=datetime.now(ZoneInfo("America/Los_Angeles")),
        live_marks=timesheet_live_clock_marks(employee, dates, ANTHONY_TIMESHEET_DAYS, prefix, records),
    )

    try:
        live_days = {}
        for day in ANTHONY_TIMESHEET_DAYS:
            live_days[day] = {}
            for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
                live_days[day][field] = _anthony_kept(day, field)
        live_grid = build_anthony_timesheet_record(
            employee, week, day_values=live_days, initials="", today=today,
        )
    except Exception:
        live_grid = None
    if live_grid:
        st.markdown(anthony_timesheet_grid_markup(live_grid), unsafe_allow_html=True)

    timesheet_text_input("Initials (required before email)", prefix + "initials", _saved("Initials"))

    def _form_record(initials=None):
        day_values = {}
        for day in ANTHONY_TIMESHEET_DAYS:
            day_values[day] = {}
            for field, _label in ANTHONY_TIMESHEET_DAY_FIELDS:
                day_values[day][field] = _anthony_kept(day, field)
        return build_anthony_timesheet_record(
            employee,
            week,
            day_values=day_values,
            initials=initials if initials is not None else st.session_state.get(prefix + "initials", ""),
            today=today,
            location_stamps=timesheet_location_state(employee, week).get("stamps"),
        )

    try:
        preview = _form_record()
        form_ok = True
        form_error = ""
    except Exception as exc:
        preview = None
        form_ok = False
        form_error = str(exc)

    if form_ok and preview:
        if timesheet_initials_match_current(saved, preview):
            st.success("Initialed for this week's current time-sheet content: " + _cell((saved or preview).get("Initials")))
        elif saved and timesheet_initials_valid(saved):
            st.warning("Time-sheet content changed since the last initials. Save the week again with initials to re-initial.")
        else:
            st.info("Initial this week before email. Initials no longer count if the time sheet changes after you save.")

    show_timesheet_save_reminder(saved, load_ok)
    if st.button("Save week", type="primary", key=prefix + "save", use_container_width=True):
        try:
            _timesheet_apply_clock_edits(employee, week, ANTHONY_TIMESHEET_DAYS, dates, prefix)
            record = _form_record()
            save_anthony_timesheet_record(record)
            _timesheet_save_log_edits(employee, week, ANTHONY_TIMESHEET_DAYS, dates, prefix, flight_records)
        except Exception as exc:
            st.error("Could not save time sheet: " + str(exc))
        else:
            st.session_state["anthony_ts_gen_" + employee] = gen + 1
            st.session_state["anthony_ts_saved_" + employee] = "Saved time sheet for week of " + week.isoformat() + "."
            st.rerun()

    show_timesheet_clock_out(employee, week, prefix)
    if form_ok and preview:
        show_timesheet_location_lines(preview)
        pdf_bytes = build_anthony_timesheet_pdf(preview)
        xlsx_bytes = build_anthony_timesheet_xlsx(preview)
        d1, d2 = st.columns(2)
        with d1:
            import pdf_open
            pdf_open.show_pdf_download(pdf_bytes, anthony_timesheet_pdf_filename(preview), preview=False)
        with d2:
            st.download_button(
                "Download Excel",
                data=xlsx_bytes,
                file_name=anthony_timesheet_xlsx_filename(preview),
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key=prefix + "xlsx",
            )
    elif form_error:
        st.error(form_error)

    show_timesheet_email_section(
        employee,
        preview if form_ok else None,
        saved=saved,
        form_ok=form_ok,
        prefix=prefix,
        pdf_bytes=pdf_bytes if form_ok and preview else None,
    )



def show_employee_timesheet(employee):
    """Weekly time sheet for one eligible employee, matching the official form."""
    st.markdown(timesheet_screen_font_markup(), unsafe_allow_html=True)
    st.subheader("Weekly Time Sheet")
    st.caption("Official Central Valley Helicopters weekly time sheet. Name is filled from this employee page.")
    if not show_timesheet_pin_gate(employee, "ts_gate_" + employee_button_key(employee)):
        return
    show_vacation_balance_banner(employee)
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        records = load_timesheet_records_readonly(employee=employee)
        load_ok = True
    except Exception as exc:
        records = []
        load_ok = False
        st.error("Could not load time sheets: " + friendly_sheets_error_message(exc))

    default_week = timesheet_week_start(today, today=today)
    if st.session_state.get("timesheet_week_" + employee) is None:
        st.session_state["timesheet_week_" + employee] = default_week
    nav1, nav2, nav3 = st.columns(3)
    with nav1:
        if st.button("Previous week", key="ts_prev_" + employee, use_container_width=True):
            current = timesheet_week_start(st.session_state.get("timesheet_week_" + employee), today=today)
            st.session_state["timesheet_week_" + employee] = current - timedelta(days=7)
            st.session_state["timesheet_gen_" + employee] = int(st.session_state.get("timesheet_gen_" + employee) or 0) + 1
            st.rerun()
    with nav3:
        if st.button("Next week", key="ts_next_" + employee, use_container_width=True):
            current = timesheet_week_start(st.session_state.get("timesheet_week_" + employee), today=today)
            st.session_state["timesheet_week_" + employee] = current + timedelta(days=7)
            st.session_state["timesheet_gen_" + employee] = int(st.session_state.get("timesheet_gen_" + employee) or 0) + 1
            st.rerun()
    week_picked = st.date_input(
        "Week of (Sunday's Date)",
        value=st.session_state.get("timesheet_week_" + employee) or default_week,
        format="YYYY-MM-DD",
        key="ts_week_input_" + employee,
    )
    week = timesheet_week_start(week_picked, today=today)
    if week != week_picked:
        st.caption("Week of uses Sunday's date. This week starts " + week.isoformat() + ".")
    if week != st.session_state.get("timesheet_week_" + employee):
        st.session_state["timesheet_week_" + employee] = week
        st.session_state["timesheet_gen_" + employee] = int(st.session_state.get("timesheet_gen_" + employee) or 0) + 1
        st.rerun()
    with nav2:
        st.markdown("**Week of " + week.isoformat() + "**")

    saved = latest_timesheet_record(records, employee, week, today=today) if load_ok else None
    gen = int(st.session_state.get("timesheet_gen_" + employee) or 0)
    prefix = "ts_" + employee_button_key(employee) + "_" + week.isoformat() + "_" + str(gen) + "_"

    if st.session_state.get("timesheet_saved_" + employee):
        st.success(st.session_state.pop("timesheet_saved_" + employee))
    show_timesheet_save_reminder(saved, load_ok)
    timesheet_location_state(employee, week, saved)
    settle_timesheet_location_pending(employee, week, TIMESHEET_SHEET_TITLE, today=today)
    flight_records = _timesheet_related_logs()

    def _saved(field, default=""):
        return (saved or {}).get(field, default) if saved else default

    timesheet_seed_kept_days(prefix, saved, TIMESHEET_DAYS, TIMESHEET_DAY_FIELDS)
    st.markdown("**Name:** " + employee)
    dates = timesheet_day_dates(week, today=today)
    apply_pending_clock_out(employee, dates, prefix)

    def _standard_clock_out(shift, chosen):
        if shift["date"] not in dates:
            st.session_state["timesheet_week_" + employee] = timesheet_week_start(shift["date"])
            st.session_state["forgot_apply_" + employee] = {"date": shift["date"].isoformat(), "time": chosen}
            st.rerun()
        day_name = TIMESHEET_DAYS[list(dates).index(shift["date"])]
        st.session_state[prefix + day_name + "_clock_out"] = chosen
        st.session_state[prefix + "day_pick"] = day_name

    show_forgotten_clock_warnings(records, employee, prefix + "forgot_", _standard_clock_out)
    st.caption("Perdiem Rates — $60.00 per day with company paid hotel; $100.00 per day without company paid hotel.")

    def _kept(day_name, field, widget_suffix):
        return timesheet_kept_day_value(
            prefix, day_name, field, prefix + day_name + "_" + widget_suffix,
            _saved(timesheet_day_column(day_name, field)),
        )

    def _live_hour_record():
        live = {}
        for day_name in TIMESHEET_DAYS:
            live[timesheet_day_column(day_name, "CVH Hours")] = _kept(day_name, "CVH Hours", "CVH")
            live[timesheet_day_column(day_name, "Forestry Hours")] = _kept(day_name, "Forestry Hours", "Forestry")
            live[timesheet_day_column(day_name, "BNSF Hours")] = _kept(day_name, "BNSF Hours", "BNSF")
            live[timesheet_day_column(day_name, "Vacation Hours")] = _kept(day_name, "Vacation Hours", "Vacation")
            live[timesheet_day_column(day_name, "Sick Hours")] = _kept(day_name, "Sick Hours", "Sick")
            live[timesheet_day_column(day_name, "CVH Paid Holiday")] = _kept(day_name, "CVH Paid Holiday", "Holiday")
        return live

    timesheet_show_today_banner(today, dates)
    day_titles = [
        timesheet_day_expander_title(
            day, dates[i], timesheet_day_hour_breakdown(_live_hour_record(), day)["Total"],
            is_today=(dates[i] == today),
        )
        for i, day in enumerate(TIMESHEET_DAYS)
    ]
    day = timesheet_pick_day(TIMESHEET_DAYS, dates, today, day_titles, prefix + "day_pick")
    day_index = list(TIMESHEET_DAYS).index(day)
    show_timesheet_clock_in(employee, day, dates[day_index], today, week, prefix)
    show_timesheet_day_clocks(employee, day, dates[day_index], week, prefix, flight_records)
    location_key = prefix + day + "_Location"
    timesheet_prepare_kept_widget(
        prefix, day, "Location", location_key,
        _saved(timesheet_day_column(day, "Location")),
    )
    timesheet_text_input(
        "Work location",
        location_key,
        _saved(timesheet_day_column(day, "Location")),
        persist_state="session",
        autocomplete="one-time-code",
    )
    location_value = timesheet_kept_day_value(
        prefix, day, "Location", location_key, _saved(timesheet_day_column(day, "Location")),
    )
    if "@" in str(location_value or ""):
        st.warning(
            "Work location looks like an email. Type the place, such as the shop or a job. "
            "The saved value stays until you change it."
        )
    saved_cvh = _saved(timesheet_day_column(day, "CVH Hours"))
    duty_hours = timesheet_sync_cvh_to_clocks(prefix, day, saved_cvh)
    cvh_key = prefix + day + "_CVH"
    timesheet_prepare_kept_widget(prefix, day, "CVH Hours", cvh_key, saved_cvh)
    hours_col, duty_col = st.columns([2, 1])
    with hours_col:
        timesheet_text_input("CVH # work hours", cvh_key, saved_cvh, persist_state="session")
    with duty_col:
        now_pt = datetime.now(ZoneInfo("America/Los_Angeles"))
        try:
            duty_rests = rest_log.intervals_for(rest_log.load_rest_records(_gsheets_spreadsheet()), employee)
        except Exception:
            duty_rests = []
        duty_marks = timesheet_live_clock_marks(employee, dates, TIMESHEET_DAYS, prefix, records)
        duty_periods = duty_log.subtract_intervals(
            duty_log.periods_from_marks(duty_marks, employee, now_pt),
            duty_rests,
        )
        worked_sum = 0.0
        saw_worked = False
        for field, suffix in (("CVH Hours", "CVH"), ("Forestry Hours", "Forestry"), ("BNSF Hours", "BNSF")):
            number = timesheet_parse_number(_kept(day, field, suffix))
            if number:
                worked_sum += round(number, 2)
                saw_worked = True
        net_duty, _duty_source = duty_log.duty_hours_on_day(
            dates[day_index],
            duty_periods,
            worked_sum if saw_worked and worked_sum > 0 else None,
            duty_rests,
        )
        shown_hours = timesheet_format_hours(net_duty)
        if shown_hours:
            duty_text = "Hours: " + shown_hours + " hrs"
        else:
            duty_text = "Hours: —"
        st.markdown("**" + duty_text + "**")
        gross_clock = timesheet_hours_from_clocks(
            st.session_state.get(prefix + day + "_clock_in"),
            st.session_state.get(prefix + day + "_clock_out"),
        )
        if net_duty is not None and gross_clock is not None and abs(float(net_duty) - float(gross_clock)) > 0.01:
            st.caption(
                "Time sheet " + timesheet_format_hours(gross_clock)
                + " hrs minus rest. This matches the Flight and Duty Report."
            )
    timesheet_kept_day_value(prefix, day, "CVH Hours", cvh_key, saved_cvh)
    show_part135_clock_duty(
        employee, records, flight_records, when=datetime.now(ZoneInfo("America/Los_Angeles")),
        live_marks=timesheet_live_clock_marks(employee, dates, TIMESHEET_DAYS, prefix, records),
    )

    with st.expander("Time sheet extras (payroll)"):
        st.caption(
            "Forestry, BNSF, vacation, sick, holiday, per diem, and other. "
            "These still print on the time sheet emailed to Patti."
        )
        for i, day in enumerate(TIMESHEET_DAYS):
            st.markdown("**" + day + "  " + dates[i].isoformat() + "**")
            timesheet_text_input(
                "Forestry #  work hours",
                prefix + day + "_Forestry",
                _saved(timesheet_day_column(day, "Forestry Hours")),
            )
            timesheet_text_input(
                "BNSF # work hours",
                prefix + day + "_BNSF",
                _saved(timesheet_day_column(day, "BNSF Hours")),
            )
            leave_vacation, leave_sick, leave_holiday = st.columns(3)
            with leave_vacation:
                saved_vacation = timesheet_leave_hours(_saved(timesheet_day_column(day, "Vacation Hours")))
                if saved_vacation < 0:
                    saved_vacation = 0.0
                if saved_vacation > TIMESHEET_LEAVE_HOURS_MAX:
                    saved_vacation = float(TIMESHEET_LEAVE_HOURS_MAX)
                st.number_input(
                    "Vacation Hours",
                    min_value=0.0,
                    max_value=float(TIMESHEET_LEAVE_HOURS_MAX),
                    value=float(saved_vacation),
                    step=0.25,
                    format="%.2f",
                    key=prefix + day + "_Vacation",
                    help="Paid vacation hours for this day. 0 to 24.",
                )
            with leave_sick:
                saved_sick = timesheet_leave_hours(_saved(timesheet_day_column(day, "Sick Hours")))
                if saved_sick < 0:
                    saved_sick = 0.0
                if saved_sick > TIMESHEET_LEAVE_HOURS_MAX:
                    saved_sick = float(TIMESHEET_LEAVE_HOURS_MAX)
                st.number_input(
                    "Sick Hours",
                    min_value=0.0,
                    max_value=float(TIMESHEET_LEAVE_HOURS_MAX),
                    value=float(saved_sick),
                    step=0.25,
                    format="%.2f",
                    key=prefix + day + "_Sick",
                    help="Paid sick hours for this day. 0 to 24.",
                )
            with leave_holiday:
                saved_holiday = timesheet_leave_hours(_saved(timesheet_day_column(day, "CVH Paid Holiday")))
                if saved_holiday < 0:
                    saved_holiday = 0.0
                if saved_holiday > TIMESHEET_LEAVE_HOURS_MAX:
                    saved_holiday = float(TIMESHEET_LEAVE_HOURS_MAX)
                st.number_input(
                    "CVH Paid Holiday",
                    min_value=0.0,
                    max_value=float(TIMESHEET_LEAVE_HOURS_MAX),
                    value=float(saved_holiday),
                    step=0.25,
                    format="%.2f",
                    key=prefix + day + "_Holiday",
                    help="Company-paid holiday hours for this day. 0 to 24.",
                )
            timesheet_text_input(
                "Perdiem Rate",
                prefix + day + "_Perdiem",
                _saved(timesheet_day_column(day, "Perdiem Rate")),
            )
            timesheet_text_input(
                "Other",
                prefix + day + "_Other",
                _saved(timesheet_day_column(day, "Other")),
            )

    live_hours = _live_hour_record()
    week_totals = timesheet_weekly_hour_totals(live_hours)
    st.markdown("**Worked hours: " + timesheet_format_hours(week_totals["Worked Hours"]) + "**")
    st.markdown(
        timesheet_hour_summary_html(timesheet_hour_summary_rows(live_hours, dates=dates)),
        unsafe_allow_html=True,
    )
    st.caption(
        "Worked hours are CVH, Forestry, and BNSF only. Vacation, sick, and CVH Paid Holiday "
        "are paid leave, 0 to 24 hours a day, and are not included in worked hours. "
        "Total hours including paid leave adds them on."
    )

    saved_trips = timesheet_structured_mileage_trips(saved) if saved else []
    if saved and not saved_trips and any(_saved(key) for key in (
        "Mileage Start", "Mileage End", "Mileage Miles", "Mileage Rate", "Mileage Amount",
    )):
        saved_trips = [{
            "Travel Date": "",
            "Start Location": _saved("Mileage Start"),
            "End Location": _saved("Mileage End"),
            "Miles": _saved("Mileage Miles"),
            "Rate": _saved("Mileage Rate"),
            "Amount": _saved("Mileage Amount"),
            "Rate Source": TIMESHEET_MILEAGE_SOURCE_SAVED,
            "Company Override": "",
        }]
    count_key = "ts_mileage_count_" + employee + "_" + week.isoformat()
    if st.session_state.get(count_key) is None:
        st.session_state[count_key] = max(len(saved_trips), 1)

    st.markdown("**Mileage Reimbursement  (prior approval required)**")
    st.caption(timesheet_mileage_help_caption())
    week_date_options = [""] + [day.isoformat() for day in dates] + ["Other date"]
    trip_count = int(st.session_state.get(count_key) or 1)
    for i in range(trip_count):
        trip_saved = saved_trips[i] if i < len(saved_trips) else {}
        with st.expander("Mileage trip " + str(i + 1), expanded=True):
            saved_date = _cell(trip_saved.get("Travel Date"))
            if saved_date and saved_date not in week_date_options:
                default_choice = "Other date"
            elif saved_date in week_date_options:
                default_choice = saved_date
            else:
                default_choice = ""
            choice_key = prefix + "trip" + str(i) + "_date_choice"
            choice = st.selectbox(
                "Travel date",
                week_date_options,
                index=week_date_options.index(default_choice),
                key=choice_key,
            )
            travel = ""
            if choice == "Other date":
                other_default = parse_equipment_date(saved_date) or week
                other = st.date_input(
                    "Other travel date",
                    value=other_default,
                    format="YYYY-MM-DD",
                    key=prefix + "trip" + str(i) + "_other_date",
                )
                travel = format_equipment_date(other)
            elif choice:
                travel = choice
            if travel:
                irs_rate = timesheet_irs_business_mileage_rate(travel)
                if irs_rate is not None:
                    st.caption(
                        "IRS business rate for " + travel + ": $"
                        + timesheet_format_mileage_rate(irs_rate) + " per mile."
                    )
                else:
                    st.warning(timesheet_irs_mileage_unsupported_reason(travel))
            elif _cell(trip_saved.get("Rate Source")) == TIMESHEET_MILEAGE_SOURCE_SAVED and _cell(trip_saved.get("Rate")):
                st.caption(
                    "Previously saved rate: $" + _cell(trip_saved.get("Rate"))
                    + "/mile. Enter a travel date to apply the IRS rate for that date, "
                    "or a company mileage rate override."
                )
            timesheet_text_input(
                "Start Location",
                prefix + "trip" + str(i) + "_start",
                _cell(trip_saved.get("Start Location")),
            )
            timesheet_text_input(
                "End Location",
                prefix + "trip" + str(i) + "_end",
                _cell(trip_saved.get("End Location")),
            )
            override_default = ""
            if _cell(trip_saved.get("Rate Source")) == TIMESHEET_MILEAGE_SOURCE_COMPANY:
                override_default = _cell(trip_saved.get("Company Override") or trip_saved.get("Rate"))
            miles_now = timesheet_text_input(
                "# of miles",
                prefix + "trip" + str(i) + "_miles",
                _cell(trip_saved.get("Miles")),
            )
            override_now = timesheet_text_input(
                "Company mileage rate override (optional, not the IRS rate)",
                prefix + "trip" + str(i) + "_override",
                override_default,
            )
            live_rate = timesheet_parse_number(override_now)
            live_source = TIMESHEET_MILEAGE_SOURCE_COMPANY if live_rate is not None else ""
            if live_rate is None and travel:
                live_rate = timesheet_irs_business_mileage_rate(travel)
                if live_rate is not None:
                    live_source = TIMESHEET_MILEAGE_SOURCE_IRS
            if live_rate is None and _cell(trip_saved.get("Rate")) and not travel and not _cell(override_now):
                live_rate = timesheet_parse_number(trip_saved.get("Rate"))
                live_source = TIMESHEET_MILEAGE_SOURCE_SAVED
            live_amount = timesheet_mileage_amount(st.session_state.get(prefix + "trip" + str(i) + "_miles"), live_rate)
            st.text_input(
                "Mileage amount $",
                value=timesheet_format_money(live_amount) if live_amount is not None else "",
                disabled=True,
                key=prefix + "trip" + str(i) + "_amount_show",
                autocomplete="off",
            )
            if live_source and live_rate is not None:
                st.caption("Using " + live_source + " rate $" + timesheet_format_mileage_rate(live_rate) + "/mile.")
    add1, add2 = st.columns(2)
    with add1:
        if st.button("Add another mileage trip", key=prefix + "add_trip", use_container_width=True):
            st.session_state[count_key] = trip_count + 1
            st.rerun()
    with add2:
        if trip_count > 1 and st.button("Remove last mileage trip", key=prefix + "remove_trip", use_container_width=True):
            st.session_state[count_key] = trip_count - 1
            st.rerun()

    st.markdown("**Other Reimbursements**")
    st.caption("Receipts must be attached for reimbursement with description on receipt")
    r1, r2, r3, r4 = st.columns(4)
    with r1:
        timesheet_text_input("Parts $", prefix + "parts", _saved("Parts"))
    with r2:
        timesheet_text_input("Fuel $", prefix + "fuel", _saved("Fuel"))
    with r3:
        timesheet_text_input("Other $", prefix + "other_reimb", _saved("Other Reimb"))
    live_reimb = timesheet_reimb_total(
        st.session_state.get(prefix + "parts"),
        st.session_state.get(prefix + "fuel"),
        st.session_state.get(prefix + "other_reimb"),
    )
    with r4:
        st.text_input(
            "Total $",
            value=timesheet_format_money(live_reimb) if prefix + "parts" in st.session_state else _saved("Reimb Total"),
            disabled=True,
            key=prefix + "reimb_total_show",
            autocomplete="off",
        )

    st.text_area("Comments", value=_saved("Comments"), key=prefix + "comments")
    s1, s2, s3 = st.columns(3)
    with s1:
        timesheet_text_input("Employee Signature", prefix + "signature", _saved("Signature"))
    with s2:
        sig_date = parse_equipment_date(_saved("Signature Date")) or today
        st.date_input("Date", value=sig_date, format="YYYY-MM-DD", key=prefix + "sig_date")
    with s3:
        timesheet_text_input("Initials (required before email)", prefix + "initials", _saved("Initials"))

    def _form_record(initials=None):
        day_values = {}
        for day in TIMESHEET_DAYS:
            day_values[day] = {
                "Location": _kept(day, "Location", "Location"),
                "CVH Hours": _kept(day, "CVH Hours", "CVH"),
                "Forestry Hours": _kept(day, "Forestry Hours", "Forestry"),
                "BNSF Hours": _kept(day, "BNSF Hours", "BNSF"),
                "Vacation Hours": _kept(day, "Vacation Hours", "Vacation"),
                "Sick Hours": _kept(day, "Sick Hours", "Sick"),
                "CVH Paid Holiday": _kept(day, "CVH Paid Holiday", "Holiday"),
                "Perdiem Rate": _kept(day, "Perdiem Rate", "Perdiem"),
                "Other": _kept(day, "Other", "Other"),
            }
        trips = []
        for i in range(int(st.session_state.get(count_key) or 1)):
            choice = st.session_state.get(prefix + "trip" + str(i) + "_date_choice", "")
            if choice == "Other date":
                travel = format_equipment_date(st.session_state.get(prefix + "trip" + str(i) + "_other_date"))
            else:
                travel = _cell(choice)
            trips.append({
                "Travel Date": travel,
                "Start Location": st.session_state.get(prefix + "trip" + str(i) + "_start", ""),
                "End Location": st.session_state.get(prefix + "trip" + str(i) + "_end", ""),
                "Miles": st.session_state.get(prefix + "trip" + str(i) + "_miles", ""),
                "Company Override": st.session_state.get(prefix + "trip" + str(i) + "_override", ""),
            })
        filled = [trip for trip in trips if not timesheet_mileage_trip_is_blank(trip)]
        legacy_saved = bool(saved and not timesheet_structured_mileage_trips(saved))
        use_legacy = (
            len(filled) == 1
            and not _cell(filled[0].get("Travel Date"))
            and not _cell(filled[0].get("Company Override"))
            and legacy_saved
        )
        if use_legacy:
            return build_timesheet_record(
                employee,
                week,
                day_values=day_values,
                mileage_start=filled[0].get("Start Location", ""),
                mileage_end=filled[0].get("End Location", ""),
                mileage_miles=filled[0].get("Miles", ""),
                mileage_rate=_saved("Mileage Rate"),
                parts=st.session_state.get(prefix + "parts", ""),
                fuel=st.session_state.get(prefix + "fuel", ""),
                other_reimb=st.session_state.get(prefix + "other_reimb", ""),
                comments=st.session_state.get(prefix + "comments", ""),
                signature=st.session_state.get(prefix + "signature", ""),
                signature_date=st.session_state.get(prefix + "sig_date"),
                initials=initials if initials is not None else st.session_state.get(prefix + "initials", ""),
                today=today,
                location_stamps=timesheet_location_state(employee, week).get("stamps"),
            )
        return build_timesheet_record(
            employee,
            week,
            day_values=day_values,
            mileage_trips=trips,
            parts=st.session_state.get(prefix + "parts", ""),
            fuel=st.session_state.get(prefix + "fuel", ""),
            other_reimb=st.session_state.get(prefix + "other_reimb", ""),
            comments=st.session_state.get(prefix + "comments", ""),
            signature=st.session_state.get(prefix + "signature", ""),
            signature_date=st.session_state.get(prefix + "sig_date"),
            initials=initials if initials is not None else st.session_state.get(prefix + "initials", ""),
            today=today,
            location_stamps=timesheet_location_state(employee, week).get("stamps"),
        )

    try:
        preview = _form_record()
        form_ok = True
        form_error = ""
    except Exception as exc:
        preview = None
        form_ok = False
        form_error = str(exc)

    if form_ok and preview:
        if timesheet_initials_match_current(saved, preview):
            st.success("Initialed for this week's current time-sheet content: " + _cell((saved or preview).get("Initials")))
        elif saved and timesheet_initials_valid(saved):
            st.warning("Time-sheet content changed since the last initials. Save the week again with initials to re-initial.")
        else:
            st.info("Initial this week before email. Initials no longer count if the time sheet changes after you save.")

    show_timesheet_save_reminder(saved, load_ok)
    if st.button("Save week", type="primary", key=prefix + "save", use_container_width=True):
        try:
            _timesheet_apply_clock_edits(employee, week, TIMESHEET_DAYS, dates, prefix)
            record = _form_record()
            save_timesheet_record(record)
            _timesheet_save_log_edits(employee, week, TIMESHEET_DAYS, dates, prefix, flight_records)
        except Exception as exc:
            st.error("Could not save time sheet: " + str(exc))
        else:
            st.session_state["timesheet_gen_" + employee] = gen + 1
            st.session_state["timesheet_saved_" + employee] = "Saved time sheet for week of " + week.isoformat() + "."
            st.rerun()

    show_timesheet_clock_out(employee, week, prefix)
    if form_ok and preview:
        show_timesheet_location_lines(preview)
    pdf_bytes = None
    if form_ok and preview:
        pdf_bytes = build_timesheet_pdf(preview)
        xlsx_bytes = build_timesheet_xlsx(preview)
        d1, d2 = st.columns(2)
        with d1:
            import pdf_open
            pdf_open.show_pdf_download(pdf_bytes, timesheet_pdf_filename(preview), preview=False)
        with d2:
            st.download_button(
                "Download Excel",
                data=xlsx_bytes,
                file_name=timesheet_xlsx_filename(preview),
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key=prefix + "xlsx",
            )
    elif form_error:
        st.error(form_error)

    show_timesheet_email_section(
        employee,
        preview if form_ok else None,
        saved=saved,
        form_ok=form_ok,
        prefix=prefix,
        pdf_bytes=pdf_bytes if form_ok and preview else None,
    )


def _mail_runtime_secrets():
    try:
        return st.secrets
    except Exception:
        return {}


def _take_timesheet_mail_ticket():
    """Read and clear the one-time ready ticket. Never an access token."""
    try:
        params = st.query_params
        ready = params.get("timesheet_mail")
        ticket = params.get("ticket")
    except Exception:
        return ""
    if isinstance(ready, (list, tuple)):
        ready = ready[0] if ready else ""
    if isinstance(ticket, (list, tuple)):
        ticket = ticket[0] if ticket else ""
    ready = _cell(ready)
    ticket = _cell(ticket)
    if ready != "ready" or not ticket:
        return ""
    try:
        if "timesheet_mail" in params:
            del params["timesheet_mail"]
        if "ticket" in params:
            del params["ticket"]
    except Exception:
        pass
    return ticket


def show_timesheet_email_section(employee, preview, saved=None, form_ok=False, prefix="ts_mail_", pdf_bytes=None):
    """Preview, then an explicit Send from the company mailbox.

    Employees only enter their PIN. This does not start Google consent,
    ask for a mail password, or call the Cloud Run callback.
    """
    secrets = _mail_runtime_secrets()
    if preview and employee_has_anthony_timesheet(employee):
        filename = anthony_timesheet_pdf_filename(preview)
    elif preview:
        filename = timesheet_pdf_filename(preview)
    else:
        filename = ""
    identity = timesheet_verified_pin_employee(secrets)
    access_ok = timesheet_access_state(
        employee, secrets=secrets, pin_employee=identity, failures=_timesheet_pin_failures(),
    ) == "allowed"
    initials_ok = bool(preview and timesheet_initials_match_current(saved, preview))
    setup_ready = timesheet_company_mail.company_mail_ready(secrets)
    recipient = timesheet_mail.timesheet_mail_recipient(secrets)
    reply_to = timesheet_company_mail.employee_reply_to(employee, secrets)
    from_line = timesheet_company_mail.from_header(employee, secrets)
    audit_records = []
    audit_failed = False
    if setup_ready and access_ok and identity == employee:
        try:
            loaded = load_timesheet_mail_records_readonly()
            audit_records = timesheet_mail.compact_mail_audit(loaded, employee)
        except Exception:
            audit_failed = True
            audit_records = None
    uncertain = bool(preview and audit_records and timesheet_mail.timesheet_uncertain_send(audit_records, preview))
    acknowledge = False
    if uncertain and initials_ok and access_ok and identity == employee:
        acknowledge = st.checkbox(
            "I checked the company Sent folder. Send again only if it is not there. This is not an automatic retry.",
            key=prefix + "ack_uncertain",
        )
    resend_key = "timesheet_resend_last_" + employee
    already_sent = bool(
        preview and audit_records and timesheet_mail.timesheet_already_sent(audit_records, preview)
    )
    # Every employee's timesheet (Anthony's separate one included) may send an updated copy.
    resend_offered = bool(already_sent and initials_ok and access_ok and identity == employee)
    allow_resend = False
    if resend_offered:
        # The checkbox key changes after every Sent row, so it starts unchecked again.
        allow_resend = st.checkbox(
            "Send an updated copy to Patti",
            key=prefix + "resend_" + str(timesheet_company_mail.sent_count(audit_records, preview)),
        )
        last_resend = st.session_state.get(resend_key)
        if allow_resend and last_resend and (time_module.time() - last_resend) < timesheet_company_mail.RESEND_COOLDOWN_SECONDS:
            allow_resend = False
            st.caption(timesheet_company_mail.RESEND_BLOCKED_MESSAGE)
    updated_copy = bool(allow_resend and already_sent)
    can_send = False
    if not audit_failed:
        can_send = timesheet_email_can_send(
            preview,
            user_employee=identity,
            secrets=secrets,
            initials_match=initials_ok,
            access_allowed=access_ok,
            pdf_bytes=pdf_bytes,
            filename=filename,
            audit_records=audit_records,
            acknowledge_uncertain=acknowledge,
            saved_content_hash=_cell((saved or preview).get("Content Hash")) if preview else None,
            allow_resend=allow_resend,
        )
    if audit_failed:
        block = "Time-sheet mail history could not be read, so sending stays off."
    elif not access_ok or identity != employee:
        block = timesheet_email_block_reason(
            preview,
            saved=saved,
            current=preview,
            secrets=secrets,
            pin_employee=identity,
            failures=_timesheet_pin_failures(),
        )
    elif not initials_ok:
        block = (
            "Initial and save this week's current time-sheet content before sending email "
            "to " + recipient + ". This app does not send mail."
        )
    elif not setup_ready:
        block = timesheet_company_mail.NOT_READY_MESSAGE
    elif can_send and updated_copy:
        block = (
            "Review the message, then press Send. This sends an updated copy of the time sheet "
            "Patti already received, from the company mailbox."
        )
    elif can_send:
        block = "Review the message, then press Send. This sends from the company mailbox."
    else:
        block = timesheet_company_mail.block_reason(
            preview,
            user_employee=identity,
            secrets=secrets,
            initials_match=initials_ok,
            access_allowed=access_ok,
            pdf_bytes=pdf_bytes,
            filename=filename,
            audit_records=audit_records,
            acknowledge_uncertain=acknowledge,
            saved_content_hash=_cell((saved or preview).get("Content Hash")) if preview else None,
            allow_resend=allow_resend,
        )
    st.markdown("**Email this week's time sheet**")
    st.caption(block)
    if preview and form_ok:
        st.markdown("**To:** " + recipient)
        st.markdown("**From:** " + from_line)
        if reply_to:
            st.markdown("**Reply-To:** " + reply_to)
        st.markdown("**Subject:** " + timesheet_email_subject(preview, updated_copy))
        st.text_area(
            "Message body (not sent until you press Send)",
            value=timesheet_email_body(preview, updated_copy),
            height=140,
            disabled=True,
            key=prefix + "email_body",
        )
        st.caption("Attachment: " + (filename or "weekly time sheet PDF") + " — official generated PDF only.")
        send_clicked = st.button(
            ("Send updated copy to " if updated_copy else "Send to ") + recipient if can_send else "Email to " + recipient,
            disabled=not can_send,
            use_container_width=True,
            key=prefix + "email",
        )
        if send_clicked and can_send and pdf_bytes:
            if updated_copy:
                # Stamp before sending so a quick second tap is refused.
                st.session_state[resend_key] = time_module.time()
            result = timesheet_company_mail.send_company_timesheet(
                preview,
                pdf_bytes,
                filename,
                secrets=secrets,
                user_employee=identity,
                initials_match=True,
                saved_content_hash=_cell((saved or preview).get("Content Hash")),
                audit_records=audit_records,
                acknowledge_uncertain=acknowledge,
                access_allowed=True,
                allow_resend=allow_resend,
            )
            flash = {
                "status": result.get("status") or "",
                "error": timesheet_mail.scrub_audit_detail(result.get("error") or ""),
            }
            try:
                apply_timesheet_send_result(preview, result, pin_employee=identity)
            except Exception as exc:
                flash["audit_error"] = timesheet_mail.scrub_audit_detail(exc)
            st.session_state["timesheet_mail_flash_" + employee] = flash
        flash = st.session_state.get("timesheet_mail_flash_" + employee) or {}
        if flash.get("status") == timesheet_mail.TIMESHEET_MAIL_STATUS_SENT:
            st.success("Sent this week's time sheet to " + recipient + ".")
        elif flash.get("status") == timesheet_mail.TIMESHEET_MAIL_STATUS_UNCERTAIN:
            st.warning(flash.get("error") or "No clear send result. Check the company Sent folder. The app will not retry automatically.")
        elif flash.get("status"):
            st.error(flash.get("error") or "Send was not accepted.")
        if flash.get("audit_error"):
            st.caption("The send result could not be recorded in the mail history. It was not sent again.")
    else:
        st.button(
            "Email to " + recipient,
            disabled=True,
            use_container_width=True,
            key=prefix + "email",
        )


# ────────────────────────────────────────────────
# Employee receipts (photo kept on Drive, one row per receipt in the Receipts tab)
# Logic lives in employee_receipts.py. Categories: employee_receipts.RECEIPT_CATEGORIES.
# The Equipment list on a receipt reuses receipts_equipment_choices(), the live Equipment page list.
# ────────────────────────────────────────────────
RECEIPTS_CACHE_TTL_SECONDS = 60
RECEIPT_VIEWS = ("This period", "Last period", "All")


def _receipts_spreadsheet():
    return _gsheets_spreadsheet()


def cached_receipt_records(employee=None, force=False):
    """Read the Receipts tab with a brief per-session cache to keep Sheets reads low."""
    key = "_receipts_cache_" + (_cell(employee) or "*")
    now = time_module.time()
    cache = st.session_state.get(key)
    if not force and cache and now - cache[0] < RECEIPTS_CACHE_TTL_SECONDS:
        return list(cache[1])
    records = employee_receipts.load_receipts_readonly(_receipts_spreadsheet(), employee=employee)
    st.session_state[key] = (now, list(records))
    return records


def clear_receipts_cache():
    for name in [k for k in list(st.session_state.keys()) if str(k).startswith("_receipts_cache_")]:
        st.session_state.pop(name, None)


def receipt_records_for_view(records, view, today=None):
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if view == "All":
        return list(records or [])
    if view == "Last period":
        start, end = employee_receipts.previous_period(today)
    else:
        start, end = employee_receipts.period_for(today)
    return [r for r in (records or []) if employee_receipts.in_period(r, start, end)]


def receipt_totals_rows(records):
    """Category / Detail / Total rows: each category's sub-items, the category subtotal, then all categories."""
    return [dict(row, Total=employee_receipts.format_receipt_amount(row["Total"]))
            for row in employee_receipts.totals_rows(records)]


def receipt_vendor_totals_rows(records):
    return [dict(row, Total=employee_receipts.format_receipt_amount(row["Total"]))
            for row in employee_receipts.vendor_totals_rows(records)]


def receipt_statement_totals_rows(records):
    """Back-compat alias for receipt_vendor_totals_rows."""
    return receipt_vendor_totals_rows(records)


def receipt_table_rows(records):
    rows = []
    for rec in records or []:
        rows.append({
            "Date": rec.get("Date", ""),
            "Amount": employee_receipts.format_receipt_amount(rec.get("Amount")),
            "Category": employee_receipts.receipt_category(rec),
            "Detail": employee_receipts.receipt_detail(rec),
            "Purpose": rec.get("Purpose", ""),
            "Vendor": employee_receipts.receipt_vendor(rec),
            "Receipt #": rec.get("Receipt Number", ""),
            "Photo": employee_receipts.receipt_photo_display(rec),
        })
    return rows


def receipt_photo_column_config():
    """Photo column: a clickable Drive link, or the text 'No photo' (not a broken Open)."""
    return st.column_config.LinkColumn("Photo")


def _reset_receipt_entry(p):
    st.session_state[p + "gen"] = int(st.session_state.get(p + "gen") or 0) + 1
    st.session_state[p + "step"] = None


def apply_receipt_fields_to_session(session, w, fields):
    """Put read-back fields into the form widgets. Only fields that were found."""
    if fields.get("date"):
        session[w + "date"] = fields["date"]
    for name in ("amount", "number"):
        if fields.get(name):
            session[w + name] = fields[name]
    if fields.get("vendor"):
        choice, other = employee_receipts.vendor_choice_from_text(fields["vendor"])
        if choice:
            session[w + "vendor_choice"] = choice
        if other:
            session[w + "vendor_other"] = other
    if fields.get("gallons") and not session.get(w + "ifta_gallons"):
        session[w + "ifta_gallons"] = fields["gallons"]


def _receipt_options(options, current=""):
    """Keep a saved value in a dropdown even if it is not on the current list."""
    out = list(options)
    current = _cell(current)
    if current and current not in out:
        out.append(current)
    return out


def apply_existing_receipt_to_session(session, w, record):
    """Prefill the edit form from a saved receipt. Call once before the widgets are drawn."""
    record = record or {}
    day = employee_receipts.parse_receipt_date(record.get("Date"))
    if day:
        session[w + "date"] = day
    amount_n = employee_receipts.parse_amount(record.get("Amount"))
    session[w + "credit"] = amount_n is not None and amount_n < 0
    if amount_n is not None:
        session[w + "amount"] = employee_receipts.format_amount(abs(amount_n))
    else:
        session[w + "amount"] = _cell(record.get("Amount"))
    session[w + "number"] = _cell(record.get("Receipt Number"))
    choice, other = employee_receipts.vendor_choice_from_text(employee_receipts.receipt_vendor(record))
    if choice:
        session[w + "vendor_choice"] = choice
    if other:
        session[w + "vendor_other"] = other
    session[w + "purpose"] = _cell(record.get("Purpose"))
    category = employee_receipts.receipt_category(record)
    if category:
        session[w + "category"] = category
    sub = employee_receipts.receipt_subcategory(record)
    if category == employee_receipts.CATEGORY_BUILDINGS and sub:
        session[w + "building"] = sub
        session[w + "building_other"] = _cell(record.get("Subcategory Detail"))
    elif category in (employee_receipts.CATEGORY_BNSF, employee_receipts.CATEGORY_FORESTRY) and sub:
        session[w + "job_sub"] = sub
    elif category == employee_receipts.CATEGORY_FUEL and sub:
        session[w + "fuel_type"] = sub
    elif category == employee_receipts.CATEGORY_OTHER:
        session[w + "other_comment"] = (
            employee_receipts.notes_without_no_copy(record.get("Notes"))
            or _cell(record.get("Purpose"))
        )
    reason = employee_receipts.receipt_no_copy_reason(record)
    if reason:
        session[w + "no_copy_reason"] = reason
    for name, amount in employee_receipts.parse_equipment_shares(record.get("Equipment Shares")):
        session[w + "eq_" + name] = True
        share_n = employee_receipts.parse_amount(amount)
        session[w + "eqshare_" + name] = employee_receipts.format_amount(abs(share_n) if share_n is not None else amount)
    if _cell(record.get("Equipment Purpose")):
        session[w + "eq_purpose"] = _cell(record.get("Equipment Purpose"))
    session[w + "memo"] = employee_receipts.receipt_memo(record)
    state = employee_receipts.ifta_state(record)
    if state:
        session[w + "ifta_state"] = employee_receipts.ifta_jurisdiction_label(state)
    gallons_n = employee_receipts.parse_gallons(record.get("IFTA Gallons"))
    if gallons_n is not None:
        session[w + "ifta_gallons"] = employee_receipts.format_gallons(abs(gallons_n))
    elif _cell(record.get("IFTA Gallons")):
        session[w + "ifta_gallons"] = _cell(record.get("IFTA Gallons"))
    session[w + "complete"] = True


def show_receipt_entry(employee, p, secrets, existing=None, editor="", office=False):
    """Photo, then the pre-filled form, then the category menu, then Save.

    Pass existing to edit a saved receipt in place. A new photo is optional;
    the Drive photo already on the row is kept unless a new one is stored.
    """
    existing = existing or None
    editing = bool(existing)
    editor = _cell(editor) or _cell(employee)
    if editing:
        w = p + "edit_" + employee_receipts.receipt_entry_id(existing) + "_"
        if not st.session_state.get(w + "prefilled"):
            apply_existing_receipt_to_session(st.session_state, w, existing)
            st.session_state[w + "prefilled"] = True
        st.markdown("**Edit receipt**")
        if office or _cell(existing.get("Employee")) != _cell(employee):
            st.caption("Employee: " + (_cell(existing.get("Employee")) or "Unknown"))
    else:
        gen = int(st.session_state.get(p + "gen") or 0)
        w = p + str(gen) + "_"
        st.markdown("**1. Photo of the receipt**")
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    url, token = employee_receipts.upload_config(secrets)
    if url and token:
        st.caption("The photo is kept on Google Drive in case of an audit.")
    else:
        st.warning("Receipt photo storage is not set up yet. The receipt will save, but keep the paper copy.")
    if editing:
        link = _cell(existing.get("Photo Link"))
        if link.startswith("http"):
            st.markdown("Current photo: [Open](" + link + ")")
        elif _cell(existing.get("Photo File")):
            st.caption("Current photo file: " + _cell(existing.get("Photo File")) + " (not on Drive).")
        else:
            st.caption("No photo is stored for this receipt.")
        st.caption("A new photo is optional. Leave this blank to keep the photo already on file.")
    sources = (
        list(employee_receipts.RECEIPT_PHOTO_SOURCES)
        if editing else list(employee_receipts.RECEIPT_PHOTO_SOURCES_NEW)
    )
    source = st.radio(
        "Photo" if not editing else "Replace photo (optional)",
        sources, horizontal=True, key=w + "source",
        label_visibility="collapsed" if not editing else "visible",
    )
    no_copy = source == employee_receipts.RECEIPT_PHOTO_NO_COPY
    if no_copy:
        shot = None
        st.caption("This receipt will be saved without a photo. Add a short note explaining why.")
    elif source == employee_receipts.RECEIPT_PHOTO_TAKE:
        shot = st.camera_input("Take a photo of the receipt", key=w + "camera")
    else:
        shot = st.file_uploader(
            "Photo or PDF of the receipt", type=list(employee_receipts.RECEIPT_UPLOAD_TYPES), key=w + "upload",
        )
        st.caption("On a phone this also offers Take Photo with the full camera, which reads small print better.")
    if st.button("Cancel", key=w + "cancel", use_container_width=True):
        if editing:
            st.session_state.pop(p + "edit_id", None)
        else:
            _reset_receipt_entry(p)
        st.rerun()
    draft_started = page_place.receipt_draft_started(st.session_state, w)
    if page_place.form_needs_photo_first(shot is not None, editing, no_copy, draft_started):
        st.info("Take or choose a photo of the receipt first.")
        return
    if shot is None and not editing and not no_copy and draft_started:
        st.info("The phone reloaded, so choose the photo again. What you already typed is still here.")
    data = shot.getvalue() if (shot is not None and hasattr(shot, "getvalue")) else b""
    name = _cell(getattr(shot, "name", "")) or "receipt.jpg" if shot is not None else ""
    fp = employee_receipts.fingerprint(data) if data else ""
    if data and fp and st.session_state.get(w + "fp") != fp:
        # On edit, a new photo is only a replacement file. Do not overwrite the saved fields.
        if not editing:
            fields, note = employee_receipts.read_receipt(data, name)
            apply_receipt_fields_to_session(st.session_state, w, fields)
            st.session_state[w + "note"] = note
            st.session_state[w + "complete"] = False
        st.session_state[w + "fp"] = fp
    if data and employee_receipts.upload_extension(name, data) not in ("pdf", "heic", "heif"):
        try:
            st.image(data, width=260)
        except Exception:
            pass
    note = st.session_state.get(w + "note")
    if note:
        st.info(note)

    no_copy_reason = st.session_state.get(w + "no_copy_reason") or ""
    has_new_photo = bool(data)
    show_no_copy_reason = no_copy or (
        editing and (
            employee_receipts.receipt_requires_no_copy_reason(
                has_new_photo=has_new_photo, existing=existing,
            )
            or bool(employee_receipts.receipt_no_copy_reason(existing))
        )
    )
    if show_no_copy_reason:
        no_copy_reason = st.text_area(
            "Why is there no receipt copy?",
            key=w + "no_copy_reason",
            placeholder="Lost, card statement only, ...",
        )
        if employee_receipts.receipt_requires_no_copy_reason(
            has_new_photo=has_new_photo, existing=existing if editing else None,
        ):
            st.caption("Required when there is no photo.")

    st.markdown("**2. Check and fill in**")
    if w + "date" not in st.session_state:
        st.session_state[w + "date"] = today
    st.date_input("Date", key=w + "date", format="YYYY-MM-DD")
    st.text_input("Amount ($)", key=w + "amount", placeholder="42.50")
    st.checkbox("This is a credit / refund", key=w + "credit")
    if st.session_state.get(w + "credit"):
        st.caption("Type a positive amount. It is saved as a credit and subtracted from the totals.")
    st.text_input("Receipt or invoice number", key=w + "number")
    vendor_choice = st.selectbox(
        "Vendor",
        _receipt_options(employee_receipts.RECEIPT_VENDORS, st.session_state.get(w + "vendor_choice")),
        index=None,
        placeholder="Choose a vendor",
        key=w + "vendor_choice",
    )
    vendor_other = ""
    if vendor_choice == employee_receipts.RECEIPT_VENDOR_OTHER:
        vendor_other = st.text_input(
            "Vendor name", key=w + "vendor_other", placeholder="Type the vendor name",
        )
    vendor = employee_receipts.resolve_vendor(vendor_choice, vendor_other)
    st.text_input("Purpose", key=w + "purpose", placeholder="What it was for (job, aircraft, truck...)")
    fields = {"date": st.session_state.get(w + "date"), "amount": st.session_state.get(w + "amount"),
              "number": st.session_state.get(w + "number"), "vendor": vendor,
              "purpose": st.session_state.get(w + "purpose"), "memo": st.session_state.get(w + "memo"),
              "credit": bool(st.session_state.get(w + "credit"))}

    st.markdown("**Category**")
    category = st.selectbox(
        "Category",
        _receipt_options(employee_receipts.RECEIPT_CATEGORIES, st.session_state.get(w + "category")),
        index=None,
        placeholder="Choose a category", key=w + "category",
    )
    subcategory = ""
    subcategory_detail = ""
    equipment_shares = []
    equipment_purpose = ""
    memo = ""
    other_comment = ""
    share_warning = ""
    if category == employee_receipts.CATEGORY_EQUIPMENT:
        extra_shares = []
        if existing:
            extra_shares = employee_receipts.parse_equipment_shares(existing.get("Equipment Shares"))
        aircraft_names, ground_names = employee_receipts.group_receipt_equipment(
            receipts_equipment_choices(), receipts_aircraft_choices(), extra_shares,
        )
        if not aircraft_names and not ground_names:
            st.warning("The equipment list could not be loaded. Tell the office.")

        def _equipment_share_box(eq_name):
            checked = st.checkbox(eq_name, key=w + "eq_" + eq_name)
            if checked:
                st.text_input("Share for " + eq_name + " ($)", key=w + "eqshare_" + eq_name, placeholder="0.00")
                equipment_shares.append((eq_name, st.session_state.get(w + "eqshare_" + eq_name)))

        st.markdown("**Aircraft**")
        for eq_name in aircraft_names:
            _equipment_share_box(eq_name)
        st.markdown("**Ground equipment**")
        for eq_name in ground_names:
            _equipment_share_box(eq_name)
        leftover = employee_receipts.equipment_share_remaining(fields.get("amount"), equipment_shares)
        if leftover == 0 and equipment_shares:
            st.caption("Remaining amount: $0.00")
        elif leftover > 0:
            st.caption("Remaining amount: " + employee_receipts.format_money(leftover))
        else:
            st.caption("Shares are " + employee_receipts.format_money(-leftover) + " over the receipt total.")
        share_warning = employee_receipts.equipment_share_warning(fields.get("amount"), equipment_shares)
        equipment_purpose = st.selectbox(
            "Purpose",
            _receipt_options(employee_receipts.RECEIPT_EQUIPMENT_PURPOSES, st.session_state.get(w + "eq_purpose")),
            index=None,
            placeholder="Choose a purpose", key=w + "eq_purpose",
        ) or ""
        memo = st.text_area("Memo (optional)", key=w + "memo")
    elif category == employee_receipts.CATEGORY_BUILDINGS:
        subcategory = st.selectbox(
            "Building",
            _receipt_options(employee_receipts.RECEIPT_BUILDINGS, st.session_state.get(w + "building")),
            index=None,
            placeholder="Choose a building", key=w + "building",
        ) or ""
        if subcategory == "Other":
            subcategory_detail = st.text_input("Building name", key=w + "building_other")
    elif category in (employee_receipts.CATEGORY_BNSF, employee_receipts.CATEGORY_FORESTRY):
        subcategory = st.selectbox(
            category + " type",
            _receipt_options(employee_receipts.RECEIPT_JOB_SUBCATEGORIES, st.session_state.get(w + "job_sub")),
            index=None,
            placeholder="Choose a type", key=w + "job_sub",
        ) or ""
    elif category == employee_receipts.CATEGORY_FUEL:
        subcategory = st.selectbox(
            "Fuel type",
            _receipt_options(employee_receipts.RECEIPT_FUEL_TYPES, st.session_state.get(w + "fuel_type")),
            index=None,
            placeholder="Choose a fuel type", key=w + "fuel_type",
        ) or ""
    elif category == employee_receipts.CATEGORY_OTHER:
        other_comment = st.text_area("Comment", key=w + "other_comment")

    ifta_state = ""
    ifta_gallons = ""
    ifta_warn = ""
    if employee_receipts.is_ifta_fuel(category or "", subcategory, equipment_purpose):
        st.markdown("**IFTA fuel**")
        labels = [code + " — " + name for code, name in employee_receipts.IFTA_JURISDICTIONS]
        ifta_state = st.selectbox(
            "State",
            _receipt_options(labels, st.session_state.get(w + "ifta_state")),
            index=None,
            placeholder="Choose the state or province", key=w + "ifta_state",
        ) or ""
        ifta_gallons = st.text_input("Gallons purchased", key=w + "ifta_gallons", placeholder="18.2")
        ifta_warn = employee_receipts.ifta_warning(
            category, subcategory, equipment_purpose, ifta_state, ifta_gallons,
        )
        if ifta_warn:
            st.caption(ifta_warn)

    if category != employee_receipts.CATEGORY_EQUIPMENT:
        memo = st.text_area("Memo (optional)", key=w + "memo")
    fields = {"date": st.session_state.get(w + "date"), "amount": st.session_state.get(w + "amount"),
              "number": st.session_state.get(w + "number"), "vendor": vendor,
              "purpose": st.session_state.get(w + "purpose"), "memo": st.session_state.get(w + "memo"),
              "credit": bool(st.session_state.get(w + "credit"))}

    save_label = "Save changes" if editing else "Save receipt"
    if st.button(save_label, key=w + "save", use_container_width=True, type="primary"):
        problems = employee_receipts.validate_receipt(fields)
        has_new_photo = bool(data)
        if employee_receipts.receipt_requires_no_copy_reason(
            has_new_photo=has_new_photo, existing=existing if editing else None,
        ):
            problems.extend(employee_receipts.validate_no_copy_reason(no_copy_reason, required=True))
        if problems:
            st.session_state[w + "complete"] = False
            for problem in problems:
                st.error(problem)
            return
        alloc_fields = dict(
            fields,
            other_comment=other_comment,
            notes=fields.get("notes") or other_comment,
            no_copy_reason=no_copy_reason,
        )
        problems = employee_receipts.validate_receipt_allocation(
            alloc_fields, category, subcategory=subcategory, subcategory_detail=subcategory_detail,
            equipment_shares=equipment_shares, equipment_purpose=equipment_purpose,
            other_comment=other_comment, existing=existing,
        )
        for problem in problems:
            st.error(problem)
        if problems:
            return
        when = datetime.now(ZoneInfo("America/Los_Angeles"))
        owner = _cell(existing.get("Employee")) if editing else employee
        notice = ""
        link = _cell(existing.get("Photo Link")) if editing else ""
        stored = _cell(existing.get("Photo File")) if editing else ""
        if data:
            link, stored, notice = employee_receipts.store_receipt_file(
                data, name, owner, fields.get("date"), fields.get("amount"), secrets, when=when,
            )
            if editing and notice and _cell(existing.get("Photo Link")):
                # Keep the Drive photo already on the row if the replacement did not store.
                link = _cell(existing.get("Photo Link"))
                stored = _cell(existing.get("Photo File")) or stored
        record = employee_receipts.build_receipt_record(
            owner, alloc_fields, category, subcategory=subcategory,
            subcategory_detail=subcategory_detail, equipment_shares=equipment_shares,
            equipment_purpose=equipment_purpose, memo=memo,
            ifta_state=ifta_state, ifta_gallons=ifta_gallons,
            photo_link=link, photo_file=stored or name,
            when=when, entry_id=employee_receipts.receipt_entry_id(existing) if editing else None,
        )
        try:
            if editing:
                record = employee_receipts.prepare_receipt_edit(existing, record, editor, when=when)
                employee_receipts.update_receipt_record(
                    record, _receipts_spreadsheet(), editor, office=office, when=when,
                )
            else:
                employee_receipts.save_receipt_record(record, _receipts_spreadsheet())
        except Exception as exc:
            st.error("Could not save this receipt to Google Sheets. Try again, or tell the office.")
            st.caption(employee_receipts.format_sheets_save_error(exc))
            return
        clear_receipts_cache()
        label = category
        detail = employee_receipts.receipt_detail(record)
        if detail:
            label = category + " / " + detail
        warnings = [msg for msg in (share_warning, ifta_warn) if msg]
        verb = "Updated " if editing else "Saved "
        st.session_state[p + "saved"] = (
            verb + employee_receipts.format_receipt_amount(record["Amount"]) + " to " + label + ".",
            notice,
            link,
            warnings,
        )
        if editing:
            st.session_state.pop(p + "edit_id", None)
        else:
            _reset_receipt_entry(p)
        st.rerun()

    if editing:
        if st.button("Delete this receipt", key=w + "ask_delete", use_container_width=True):
            _begin_receipt_delete(p, existing)
            st.rerun()


def _begin_receipt_delete(p, record):
    """Leave the edit form and open the delete confirmation for this receipt."""
    st.session_state[p + "delete_id"] = employee_receipts.receipt_entry_id(record)
    st.session_state[p + "delete_snap"] = employee_receipts.receipt_delete_snapshot(record)
    st.session_state.pop(p + "edit_id", None)
    st.session_state[p + "saved_list"] = False
    st.session_state.pop(p + "delete_confirm", None)


def _clear_receipt_delete_state(p):
    st.session_state.pop(p + "delete_id", None)
    st.session_state.pop(p + "delete_snap", None)
    st.session_state.pop(p + "delete_confirm", None)


def show_receipt_delete_confirm(p, record, user, office, secrets):
    """Confirm, then delete the receipt. Employees: own only. Office: any."""
    if not record or not employee_receipts.can_delete_receipt(record, user, office=office):
        st.error("That receipt could not be deleted.")
        _clear_receipt_delete_state(p)
        return
    preview = employee_receipts.receipt_delete_preview(record)
    st.markdown("**Delete this receipt?**")
    st.markdown("Employee: **" + preview["Employee"] + "**")
    st.markdown("Date: **" + preview["Date"] + "**")
    st.markdown("Vendor: **" + preview["Vendor"] + "**")
    st.markdown("Amount: **" + preview["Amount"] + "**")
    if employee_receipts.receipt_has_photo_link(record):
        st.warning("This removes the receipt from the list and moves the photo to the Google Drive trash.")
    else:
        st.warning("This removes the receipt from the list.")
    confirmed = st.checkbox("Yes, I want to delete this receipt", key=p + "delete_confirm")
    if st.button("Cancel", key=p + "delete_cancel", use_container_width=True):
        _clear_receipt_delete_state(p)
        st.rerun()
    if st.button(
        "Yes, delete this receipt",
        key=p + "delete_yes",
        type="primary",
        use_container_width=True,
        disabled=not confirmed,
    ):
        if not confirmed:
            st.error("Tick the box first to confirm.")
            return
        try:
            result = employee_receipts.delete_receipt_record(
                record, _receipts_spreadsheet(), user, office=office,
                secrets=secrets, expected=st.session_state.get(p + "delete_snap"),
            )
        except Exception as exc:
            st.error("Could not delete this receipt. Try again, or tell the office.")
            st.caption(employee_receipts.format_sheets_save_error(exc))
            return
        clear_receipts_cache()
        warning = _cell((result or {}).get("warning"))
        st.session_state[p + "saved"] = (
            "Deleted " + preview["Amount"] + " receipt for " + preview["Employee"] + ".",
            warning,
            "",
            [],
        )
        _clear_receipt_delete_state(p)
        st.rerun()


def _receipt_by_id(records, entry_id):
    entry_id = _cell(entry_id)
    if not entry_id:
        return None
    for rec in records or []:
        if employee_receipts.receipt_entry_id(rec) == entry_id:
            return rec
    return None


def show_saved_receipts_picker(records, p, user, office=False):
    """Choose a saved receipt and open it for editing."""
    st.markdown("**Saved receipts**")
    if st.button("Back", key=p + "saved_back", use_container_width=True):
        st.session_state[p + "saved_list"] = False
        st.rerun()
    editable = [r for r in (records or []) if employee_receipts.can_edit_receipt(r, user, office=office)]
    if not editable:
        st.caption("No receipts you can edit or delete in this list.")
        return
    labels = [employee_receipts.receipt_picker_label(r, include_employee=office) for r in editable]
    pick = st.selectbox("Choose a receipt", labels, key=p + "saved_pick")
    rec = editable[labels.index(pick)] if pick in labels else None
    open_col, delete_col = st.columns(2)
    with open_col:
        if st.button("Open", key=p + "saved_open", type="primary", use_container_width=True) and rec:
            st.session_state[p + "edit_id"] = employee_receipts.receipt_entry_id(rec)
            st.session_state[p + "saved_list"] = False
            st.rerun()
    with delete_col:
        if st.button("Delete", key=p + "saved_delete", use_container_width=True) and rec:
            _begin_receipt_delete(p, rec)
            st.rerun()


def show_receipt_list(employee, p):
    st.markdown("**My receipts**")
    view = st.radio("Show", list(RECEIPT_VIEWS), horizontal=True, key=p + "view")
    try:
        records = cached_receipt_records(employee)
    except Exception:
        st.error("Could not load receipts from Google Sheets.")
        return
    shown = receipt_records_for_view(records, view)
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if view == "This period":
        st.caption("Pay period " + employee_receipts.period_label(*employee_receipts.period_for(today)) + " (by date saved).")
    elif view == "Last period":
        st.caption("Pay period " + employee_receipts.period_label(*employee_receipts.previous_period(today)) + " (by date saved).")
    if not shown:
        st.caption("No receipts yet.")
        return
    st.markdown("Totals by category")
    st.dataframe(pd.DataFrame(receipt_totals_rows(shown)), hide_index=True, use_container_width=True)
    st.dataframe(
        pd.DataFrame(receipt_table_rows(shown)),
        hide_index=True,
        use_container_width=True,
        column_config={"Photo": receipt_photo_column_config()},
    )


def receipt_summary_period_options(today=None, count=6):
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    start, end = employee_receipts.previous_period(today)
    options = []
    for _ in range(count):
        options.append((start, end))
        start, end = employee_receipts.previous_period(start)
    current = employee_receipts.period_for(today)
    return options + [current]


def show_receipts_office_gate(key_prefix="rc_office"):
    """Return the signed-in office user (Ron Cline or Patti), or "" after showing the PIN prompt.

    Uses the same PIN hashes ([timesheet_pins]) and remembered-phone cookie as the time sheets.
    """
    secrets = _mail_runtime_secrets()
    allowed = list(employee_receipts.RECEIPTS_OFFICE_USERS)
    identity = _cell(timesheet_verified_pin_employee(secrets))
    if identity in allowed:
        show_timesheet_switch_control(key_prefix)
        return identity
    if identity:
        st.info("This phone is remembered as " + identity + ". Only " + " or ".join(allowed) + " can open the receipts summary.")
        show_timesheet_switch_control(key_prefix + "_other")
        return ""
    failures = _timesheet_pin_failures()
    if failures >= timesheet_pin.MAX_ATTEMPTS:
        st.error(timesheet_access_message("pin_locked"))
        return ""
    who = st.selectbox("Who are you?", allowed, key=key_prefix + "_who")
    if not timesheet_pin.employee_pin_ready(secrets, who):
        st.info("PIN not set up yet - ask the office")
        return ""
    st.caption("Enter your PIN once. This phone will remember you.")
    pin = st.text_input("PIN", type="password", key=key_prefix + "_pin")
    if st.button("Continue", key=key_prefix + "_continue", use_container_width=True):
        status, failures = timesheet_pin.attempt_pin(who, pin, secrets, failures)
        st.session_state["timesheet_pin_failures"] = failures
        if status == "ok":
            st.session_state["timesheet_pin_employee"] = _cell(who)
            st.session_state.pop(key_prefix + "_pin", None)
            try:
                _timesheet_queue_cookie(who, timesheet_pin.cookie_secret(secrets))
            except Exception:
                st.session_state["timesheet_pin_cookie_token"] = ""
            st.rerun()
        elif status == "locked":
            st.rerun()
        elif status == "empty":
            st.error("Enter your PIN.")
        elif status == "not_configured":
            st.info("PIN not set up yet - ask the office")
        else:
            left = timesheet_pin.MAX_ATTEMPTS - int(failures or 0)
            st.error("That PIN is not right. " + str(left) + " tries left on this visit.")
    return ""


def show_receipts_summary_page():
    """Live receipts for Patti and Ron: look at any range and email a summary."""
    st.title("Live receipts")
    user = show_receipts_office_gate()
    if not user:
        return
    show_receipts_summary_office("rc_office_", _mail_runtime_secrets(), user)


def _receipts_office_filter_names(records, start, end):
    names = []
    in_range = employee_receipts.filter_receipts(records, start, end)
    for name in list(EMPLOYEES) + [_cell(r.get("Employee")) for r in in_range]:
        if name and name not in names:
            names.append(name)
    return names


def show_receipts_summary_office(p, secrets, user=""):
    """Live receipts table, totals, and manual email of the shown summary. Office users only."""
    if _cell(user) not in employee_receipts.RECEIPTS_OFFICE_USERS:
        return
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if st.button("Refresh", key=p + "refresh", use_container_width=True, help="Reload receipts from the Receipts tab"):
        clear_receipts_cache()
        st.session_state[p + "force_refresh"] = True
        st.rerun()
    force = bool(st.session_state.pop(p + "force_refresh", False))
    if not st.session_state.get(p + "loaded"):
        force = True
        st.session_state[p + "loaded"] = True
    try:
        records = cached_receipt_records(None, force=force)
        audit = employee_receipts.load_mail_audit_readonly(_receipts_spreadsheet())
    except Exception:
        st.error("Could not load receipts from Google Sheets.")
        return
    saved = st.session_state.pop(p + "saved", None)
    if saved:
        message, notice, link, *rest = saved
        warnings = rest[0] if rest else []
        st.success(message)
        if notice:
            st.warning(notice)
        elif link:
            st.caption("Photo saved to Google Drive.")
        for warning in warnings or []:
            st.warning(warning)
    delete_id = _cell(st.session_state.get(p + "delete_id"))
    if delete_id:
        rec = _receipt_by_id(records, delete_id)
        show_receipt_delete_confirm(p, rec, user, True, secrets)
        return
    edit_id = _cell(st.session_state.get(p + "edit_id"))
    if edit_id:
        rec = _receipt_by_id(records, edit_id)
        if not rec or not employee_receipts.can_edit_receipt(rec, user, office=True):
            st.error("That receipt could not be opened.")
            st.session_state.pop(p + "edit_id", None)
        else:
            show_receipt_entry(_cell(rec.get("Employee")), p, secrets, existing=rec, editor=user, office=True)
        return
    st.caption("Receipts are counted by the day they were entered (Pacific), not the date on the receipt.")
    st.markdown("**Query receipts**")
    kind = st.selectbox(
        "Show receipts for",
        list(employee_receipts.SUMMARY_RANGE_CHOICES),
        index=0,
        key=p + "sum_range_kind",
        help="All dates shows every saved receipt, not just this pay period.",
    )
    period = None
    custom_start = custom_end = None
    if kind == employee_receipts.RANGE_PAY_PERIOD:
        options = receipt_summary_period_options(today)
        current = employee_receipts.period_for(today)
        labels = []
        for start_opt, end_opt in options:
            label = employee_receipts.period_label(start_opt, end_opt)
            if (start_opt, end_opt) == current:
                label += " (in progress)"
            labels.append(label)
        pick = st.selectbox("Pay period", labels, index=len(labels) - 1, key=p + "sum_period")
        period = options[labels.index(pick)]
    elif kind == employee_receipts.RANGE_CUSTOM:
        default_start, default_end = employee_receipts.period_to_date(today)
        left, right = st.columns(2)
        with left:
            custom_start = st.date_input("From", value=default_start, key=p + "sum_from")
        with right:
            custom_end = st.date_input("Through", value=default_end, key=p + "sum_through")
    start, end = employee_receipts.resolve_summary_range(
        kind, today=today, period=period, custom_start=custom_start, custom_end=custom_end,
    )
    names = _receipts_office_filter_names(records, start, end)
    categories = list(employee_receipts.RECEIPT_CATEGORIES)
    details = []
    vendors = list(employee_receipts.RECEIPT_VENDORS_LISTED)
    for rec in employee_receipts.filter_receipts(records, start, end):
        category = employee_receipts.receipt_category(rec)
        detail = employee_receipts.receipt_subcategory(rec)
        vendor = employee_receipts.receipt_vendor(rec)
        if category and category not in categories:
            categories.append(category)
        if detail and detail not in details:
            details.append(detail)
        if vendor and vendor not in vendors:
            vendors.append(vendor)
    st.markdown("**Show receipts by**")
    st.caption("Pick Employee, Vendor, or Category — or leave a menu on All.")
    employee_col, vend_col, cat_col, det_col = st.columns(4)
    with employee_col:
        employee_f = st.selectbox("Employee", [employee_receipts.FILTER_ALL] + names, key=p + "sum_employee")
    with vend_col:
        vendor_f = st.selectbox(
            "Vendor", [employee_receipts.FILTER_ALL] + vendors, key=p + "sum_vendor",
        )
    with cat_col:
        category_f = st.selectbox("Category", [employee_receipts.FILTER_ALL] + categories, key=p + "sum_category")
    with det_col:
        subcategory_f = st.selectbox("Detail", [employee_receipts.FILTER_ALL] + details, key=p + "sum_detail")
    shown = employee_receipts.filter_receipts(
        records, start, end, employee=employee_f, category=category_f,
        subcategory=subcategory_f, vendor=vendor_f,
    )
    summary = employee_receipts.build_summary(
        records, start, end, employees=EMPLOYEES, employee=employee_f, category=category_f,
        subcategory=subcategory_f, vendor=vendor_f, range_kind=kind,
    )
    st.markdown(
        "**" + summary["label"] + "**  ·  " + str(summary["count"]) + " receipts  ·  Total "
        + employee_receipts.format_money(summary["total"])
    )
    if not shown:
        st.caption("No receipts in this range.")
    else:
        for heading, kind_name in employee_receipts.query_subtotal_sections(
            employee=employee_f, vendor=vendor_f, category=category_f,
        ):
            st.markdown(heading)
            if kind_name == "employee":
                emp_rows = employee_receipts.employee_totals_rows(shown)
                st.dataframe(
                    pd.DataFrame([dict(row, Total=employee_receipts.format_money(row["Total"])) for row in emp_rows]),
                    hide_index=True,
                    use_container_width=True,
                )
            elif kind_name == "category":
                st.dataframe(pd.DataFrame(receipt_totals_rows(shown)), hide_index=True, use_container_width=True)
            else:
                vendor_rows = receipt_vendor_totals_rows(shown)
                if vendor_rows:
                    st.dataframe(pd.DataFrame(vendor_rows), hide_index=True, use_container_width=True)
        st.markdown("Receipts")
        st.dataframe(
            pd.DataFrame(employee_receipts.office_table_rows(shown)),
            hide_index=True,
            use_container_width=True,
            column_config={"Photo": receipt_photo_column_config()},
        )
        st.download_button(
            "Download CSV",
            data=employee_receipts.summary_csv(shown),
            file_name=("cvh-receipts-all-dates.csv" if start is None or end is None else "cvh-receipts-" + start.isoformat() + "-to-" + end.isoformat() + ".csv"),
            mime="text/csv",
            key=p + "sum_csv",
            use_container_width=True,
        )
    if st.session_state.get(p + "saved_list"):
        show_saved_receipts_picker(shown, p, user, office=True)
    elif st.button("Saved receipts", key=p + "saved_btn", use_container_width=True,
                     help="Open a saved receipt to edit or delete it"):
        st.session_state[p + "saved_list"] = True
        st.rerun()
    st.subheader("IFTA report")
    st.caption("Ground and vehicle fuel receipts, counted by the date on the receipt.")
    quarter_options = employee_receipts.ifta_quarter_options(today)
    quarter_labels = [
        employee_receipts.ifta_quarter_label(year, quarter) + " (" + employee_receipts.period_label(start, end) + ")"
        for year, quarter, start, end in quarter_options
    ]
    quarter_pick = st.selectbox("IFTA quarter", quarter_labels, index=0, key=p + "ifta_quarter")
    year, quarter, q_start, q_end = quarter_options[quarter_labels.index(quarter_pick)]
    ifta_rows = employee_receipts.ifta_receipts_in_quarter(records, year, quarter)
    state_rows = employee_receipts.ifta_state_rows(ifta_rows)
    st.markdown("Gallons by state")
    if state_rows:
        st.dataframe(pd.DataFrame(state_rows), hide_index=True, use_container_width=True)
    else:
        st.caption("No IFTA fuel receipts in this quarter.")
    if ifta_rows:
        st.markdown("Fuel receipts")
        st.dataframe(
            pd.DataFrame(employee_receipts.ifta_table_rows(ifta_rows)),
            hide_index=True,
            use_container_width=True,
            column_config={"Photo": receipt_photo_column_config()},
        )
        st.download_button(
            "Download IFTA CSV",
            data=employee_receipts.ifta_csv(ifta_rows, year, quarter),
            file_name="cvh-ifta-" + employee_receipts.ifta_quarter_label(year, quarter).replace(" ", "-").lower() + ".csv",
            mime="text/csv",
            key=p + "ifta_csv",
            use_container_width=True,
        )

    st.subheader("Email this summary")
    auto = employee_receipts.auto_send_enabled(secrets)
    st.caption(
        "Automatic email every other Monday: " + ("ON" if auto else "OFF (needs Ron's approval to turn on)") + "."
    )
    st.markdown("**To:** " + employee_receipts.recipient(secrets))
    st.markdown("**From:** " + timesheet_company_mail.mailbox_address(secrets))
    st.markdown("**Subject:** " + employee_receipts.summary_subject(summary))
    with st.container(border=True):
        st.html(employee_receipts.summary_html(summary))
    ready = employee_receipts.mail_ready(secrets)
    if not ready:
        st.info(employee_receipts.MAIL_NOT_READY_MESSAGE)
    sent_before = employee_receipts.already_sent(audit, summary)
    resend = False
    scope_key = employee_receipts.idempotency_key(summary).replace(":", "_")
    if sent_before:
        st.warning("This summary was already sent to Patti.")
        resend = st.checkbox("Send it again", key=p + "sum_resend_" + scope_key)
    confirm = st.checkbox("I checked the preview. Send it to Patti.", key=p + "sum_confirm_" + scope_key)
    just_sent = st.session_state.get(p + "sum_just_sent") == employee_receipts.idempotency_key(summary)
    disabled = (not ready) or (not confirm) or (sent_before and not resend) or just_sent
    if st.button("Email this summary", key=p + "sum_send", type="primary", use_container_width=True, disabled=disabled):
        result = employee_receipts.send_summary(
            summary, secrets, trigger="Manual", audit_records=audit, allow_resend=resend,
        )
        try:
            employee_receipts.save_mail_audit_record(
                employee_receipts.build_mail_audit_record(summary, result, sent_by=user), _receipts_spreadsheet(),
            )
        except Exception:
            st.caption("The send was not logged to the Receipts Mail tab.")
        if result["status"] == employee_receipts.STATUS_SENT:
            st.session_state[p + "sum_just_sent"] = result["idempotency_key"]
            st.success("Sent to " + result["to"] + ".")
        else:
            st.error(result.get("error") or result["status"])


def show_employee_receipts(employee):
    """Receipts for one employee, behind the same PIN as the time sheet."""
    st.subheader("Receipts")
    key = employee_button_key(employee)
    if not show_timesheet_pin_gate(employee, "rc_gate_" + key):
        return
    secrets = _mail_runtime_secrets()
    p = "rc_" + key + "_"
    saved = st.session_state.pop(p + "saved", None)
    if saved:
        message, notice, link, *rest = saved
        warnings = rest[0] if rest else []
        st.success(message)
        if notice:
            st.warning(notice)
        elif link:
            st.caption("Photo saved to Google Drive.")
        for warning in warnings or []:
            st.warning(warning)
    delete_id = _cell(st.session_state.get(p + "delete_id"))
    if delete_id:
        try:
            records = cached_receipt_records(employee)
        except Exception:
            records = []
            st.error("Could not load receipts from Google Sheets.")
        rec = _receipt_by_id(records, delete_id)
        show_receipt_delete_confirm(p, rec, employee, False, secrets)
        return
    edit_id = _cell(st.session_state.get(p + "edit_id"))
    if edit_id:
        try:
            records = cached_receipt_records(employee)
        except Exception:
            records = []
            st.error("Could not load receipts from Google Sheets.")
        rec = _receipt_by_id(records, edit_id)
        if not rec or not employee_receipts.can_edit_receipt(rec, employee, office=False):
            st.error("That receipt could not be opened.")
            st.session_state.pop(p + "edit_id", None)
        else:
            show_receipt_entry(employee, p, secrets, existing=rec, editor=employee, office=False)
        return
    if st.session_state.get(p + "step"):
        show_receipt_entry(employee, p, secrets)
        return
    if st.session_state.get(p + "saved_list"):
        try:
            records = cached_receipt_records(employee)
        except Exception:
            st.error("Could not load receipts from Google Sheets.")
            return
        view = st.radio("Show", list(RECEIPT_VIEWS), horizontal=True, key=p + "view")
        shown = receipt_records_for_view(records, view)
        show_saved_receipts_picker(shown, p, employee, office=False)
        return
    add_col, saved_col = st.columns(2)
    with add_col:
        if st.button("🧾 Add a receipt", key=p + "add", type="primary", use_container_width=True):
            st.session_state[p + "step"] = "photo"
            st.rerun()
    with saved_col:
        if st.button("Saved receipts", key=p + "saved_btn", use_container_width=True,
                     help="Open a saved receipt to edit or delete it"):
            st.session_state[p + "saved_list"] = True
            st.rerun()
    show_receipt_list(employee, p)


def _draw_timesheet_location_lines(canvas_obj, record, x, y):
    """Small clock-location lines on the PDF Patti receives. No new reading."""
    import timesheet_company_mail
    entries = timesheet_company_mail.location_stamp_entries(record)
    if not entries:
        return y
    canvas_obj.setFont("Helvetica", 11)
    for item in entries:
        if y < 28:
            break
        canvas_obj.drawString(x, y, item["text"][:120])
        if item["url"]:
            canvas_obj.linkURL(item["url"], (x, y - 1, x + 460, y + 11), relative=0)
        y -= 13
    return y


def timesheet_location_office_markdown(record):
    """Clickable clock-location lines. Blank when this week has no readings."""
    import timesheet_company_mail
    lines = []
    for item in timesheet_company_mail.location_stamp_entries(record):
        if item["url"]:
            lines.append("[" + item["text"] + "](" + item["url"] + ")")
        else:
            lines.append(item["text"])
    return "  \n".join(lines)


def show_timesheet_location_lines(record):
    markup = timesheet_location_office_markdown(record)
    if markup:
        st.markdown(markup)


def _timesheet_location_state_key(employee, week):
    return "ts_loc_" + _cell(employee) + "_" + format_equipment_date(week)


def timesheet_location_state(employee, week, saved=None):
    """Session copy of this week's clock readings. Seeded once from the saved row."""
    key = _timesheet_location_state_key(employee, week)
    state = st.session_state.get(key)
    if not isinstance(state, dict):
        state = {}
    state.setdefault("pending", "")
    state.setdefault("pending_day", "")
    state.setdefault("prompt_in", False)
    state.setdefault("prompt_out", False)
    if "stamps" not in state or not isinstance(state.get("stamps"), dict):
        state["stamps"] = {}
    if saved:
        token = _timesheet_sort_key(saved)
        previous = state.get("_seeded_token")
        fresh = timesheet_location_stamps_from_record(saved)
        edited, cleared = _clock_flag_lists(state)
        protected = set(edited) | set(cleared)
        stamps = state.get("stamps") or {}
        if not state.get("_seeded") or previous is None or token >= previous:
            if not state.get("_seeded"):
                stamps = fresh
            else:
                for day, kinds in fresh.items():
                    for kind, stamp in kinds.items():
                        if str(day) + "|" + str(kind) in protected:
                            continue
                        stamps.setdefault(day, {})[kind] = stamp
                if previous is not None and token > previous:
                    for day in list(stamps):
                        for kind in list(stamps.get(day) or {}):
                            if str(day) + "|" + str(kind) in protected:
                                continue
                            if kind not in (fresh.get(day) or {}):
                                stamps[day].pop(kind, None)
            state["stamps"] = stamps
            state["_seeded"] = True
            state["_seeded_token"] = token
    st.session_state[key] = state
    return state


def timesheet_location_reading(component_key, when=None):
    """Ask the browser once. None means it has not answered yet.

    A test can set session_state['_timesheet_location_mock'] to a geolocation
    payload, {'error': ...}, or 'waiting'. Denied, missing, or broken GPS
    becomes 'not available' and does not raise.
    """
    try:
        if "_timesheet_location_mock" in st.session_state:
            data = st.session_state.get("_timesheet_location_mock")
        else:
            from streamlit_js_eval import get_geolocation
            data = get_geolocation(component_key=component_key)
    except Exception:
        return timesheet_location_stamp(available=False, when=when)
    if data is None or data == "waiting":
        return None
    stamp = timesheet_stamp_from_geolocation(data, when=when)
    if stamp is None:
        return timesheet_location_stamp(available=False, when=when)
    return stamp


def clock_stamp_keeping_time(stamp, existing, manual_value, day_date):
    """Location from the new reading. A typed time, including a cleared one, stays."""
    stamp = dict(stamp or {})
    if manual_value is not None:
        if not str(manual_value).strip():
            stamp["time"] = ""
            return stamp
        clock_text = str(manual_value).strip()
        if len(clock_text) == 5:
            clock_text += ":00"
        date_part = ""
        if isinstance(existing, dict) and len(str(existing.get("time") or "")) >= 10:
            date_part = str(existing.get("time"))[:10]
        if not date_part and hasattr(day_date, "isoformat"):
            date_part = day_date.isoformat()
        stamp["time"] = (date_part + " " + clock_text).strip()
        return stamp
    if isinstance(existing, dict) and _cell(existing.get("time")):
        stamp["time"] = existing.get("time")
    return stamp


def clear_timesheet_clock_out(employee, week, day, prefix, sheet_title=None):
    """Blank today's clock-out time. Location can stay. The person is still clocked in."""
    state = timesheet_location_state(employee, week)
    state.setdefault("manual_time", {}).setdefault(day, {})["out"] = ""
    state.setdefault("seen_clock", {}).setdefault(day, {})["out"] = ""
    if state.get("pending") == "out":
        state["pending"] = ""
    day_stamps = state.setdefault("stamps", {}).setdefault(day, {})
    existing = day_stamps.get("out") if isinstance(day_stamps.get("out"), dict) else None
    if existing is not None:
        existing = dict(existing)
        existing["time"] = ""
        day_stamps["out"] = existing
    st.session_state[prefix + day + "_clock_out"] = None
    st.session_state[_timesheet_location_state_key(employee, week)] = state
    if existing is None:
        return
    if sheet_title is None:
        sheet_title = ANTHONY_TIMESHEET_SHEET_TITLE if employee_has_anthony_timesheet(employee) else TIMESHEET_SHEET_TITLE
    try:
        save_timesheet_location_stamp(
            employee, week, day, "out", existing,
            sheet_title=sheet_title,
        )
    except Exception:
        pass


def settle_timesheet_location_pending(employee, week, sheet_title, today=None):
    """Store a pending one-time reading when the phone has answered."""
    state = timesheet_location_state(employee, week)
    pending = state.get("pending")
    day = state.get("pending_day")
    if pending not in ("in", "out") or day not in TIMESHEET_DAYS:
        return
    stamp = timesheet_location_reading(
        "ts_geo_" + pending + "_" + employee_button_key(employee) + "_" + format_equipment_date(week),
    )
    if stamp is None:
        st.caption("Getting your location… Allow location access if the phone asks. You can keep filling in the time sheet.")
        return
    existing = (state.get("stamps") or {}).get(day, {}).get(pending)
    manual_day = (state.get("manual_time") or {}).get(day) or {}
    manual_value = manual_day[pending] if pending in manual_day else None
    day_date = timesheet_day_dates(week, today=today)[list(TIMESHEET_DAYS).index(day)]
    stamp = clock_stamp_keeping_time(stamp, existing, manual_value, day_date)
    state["stamps"].setdefault(day, {})[pending] = stamp
    state.setdefault("clock_touched", {}).setdefault(day, {})[pending] = True
    state["pending"] = ""
    st.session_state[_timesheet_location_state_key(employee, week)] = state
    try:
        save_timesheet_location_stamp(
            employee, week, day, pending, stamp,
            sheet_title=sheet_title, today=today,
        )
    except Exception:
        pass


def mark_timesheet_clock_out(employee, week, today):
    """Ask for the clock-out location. Does not run on Save week."""
    day = timesheet_day_label_for_date(today, week, today=today)
    if not day:
        return
    state = timesheet_location_state(employee, week)
    state["pending"] = "out"
    state["pending_day"] = day
    state["prompt_out"] = True
    st.session_state[_timesheet_location_state_key(employee, week)] = state


def _timesheet_has_clock_time(state, day, kind, prefix):
    manual_day = (state.get("manual_time") or {}).get(day) or {}
    if kind in manual_day:
        return bool(str(manual_day[kind] or "").strip()) or bool(st.session_state.get(prefix + day + "_clock_" + kind))
    if st.session_state.get(prefix + day + "_clock_" + kind):
        return True
    stamp = ((state.get("stamps") or {}).get(day) or {}).get(kind)
    return isinstance(stamp, dict) and bool(_cell(stamp.get("time")))


def _timesheet_clock_out_flow_open(employee, week):
    if st.session_state.get(flight_time.pending_key(employee, week)):
        return True
    state = timesheet_location_state(employee, week)
    return state.get("pending") == "out" or bool(state.get("prompt_out"))


def show_timesheet_clock_in(employee, day, day_date, today, week, key_prefix):
    """Clock in, and Clock out once today is started and not yet finished."""
    if day_date != today:
        return
    state = timesheet_location_state(employee, week)
    already = _timesheet_has_clock_time(state, day, "in", key_prefix)
    show_out = (
        already
        and not _timesheet_has_clock_time(state, day, "out", key_prefix)
        and not _timesheet_clock_out_flow_open(employee, week)
    )
    if not already or show_out:
        columns = st.columns(2 if (not already and show_out) else 1)
        if not already:
            with columns[0]:
                if st.button("Clock in", key=key_prefix + "clock_in", use_container_width=True):
                    state["pending"] = "in"
                    state["pending_day"] = day
                    state["prompt_in"] = True
                    st.session_state[_timesheet_location_state_key(employee, week)] = state
                    st.rerun()
        if show_out:
            with columns[-1]:
                if st.button("Clock out", key=key_prefix + "clock_out_start", use_container_width=True):
                    manual_day = state.setdefault("manual_time", {}).setdefault(day, {})
                    if manual_day.get("out") == "":
                        manual_day.pop("out", None)
                    st.session_state[_timesheet_location_state_key(employee, week)] = state
                    begin_timesheet_clock_out(employee, week, today)
                    st.rerun()
    if state.get("prompt_in"):
        st.markdown("**" + MAPS_START_SHARING_PROMPT + "**")
        show_maps_location_link(
            MAPS_SHARE_MY_LOCATION_LABEL,
            MAPS_SHARE_MY_LOCATION_CAPTION,
            key_prefix + "share_start",
        )


def _clock_out_day(value):
    parsed = parse_equipment_date(value)
    if parsed is not None:
        return parsed
    return datetime.now(ZoneInfo("America/Los_Angeles")).date()


def begin_timesheet_clock_out(employee, week, today):
    """Pilots answer flight time first. Then the location stop-sharing prompt."""
    payload = {"date": today.isoformat() if hasattr(today, "isoformat") else str(today)}
    if flight_time.is_flight_pilot(employee):
        st.session_state[flight_time.pending_key(employee, week)] = payload
        return
    mark_timesheet_clock_out(employee, week, today)


def _finish_flight_time(employee, week, entry_date):
    st.session_state.pop(flight_time.pending_key(employee, week), None)
    mark_timesheet_clock_out(employee, week, _clock_out_day(entry_date))


def show_timesheet_clock_out(employee, week, key_prefix):
    pending = st.session_state.get(flight_time.pending_key(employee, week))
    if flight_time.is_flight_pilot(employee) and pending:
        entry_date = pending.get("date") if isinstance(pending, dict) else pending
        try:
            outcome = flight_time.render_clock_out_step(employee, entry_date, key_prefix)
        except Exception as exc:
            st.error("Could not save flight time. " + str(exc)[:200])
            return
        if outcome is None:
            return
        if outcome != "skipped":
            try:
                flight_time.save_flight_rows(outcome, _gsheets_spreadsheet())
            except Exception as exc:
                st.error("Could not save flight time. " + str(exc)[:200])
                return
            st.session_state["flight_time_saved"] = "Flight time saved."
        _finish_flight_time(employee, week, entry_date)
        st.rerun()
        return
    if st.session_state.get("flight_time_saved"):
        st.success(st.session_state.pop("flight_time_saved"))
    state = timesheet_location_state(employee, week)
    if not state.get("prompt_out"):
        return
    st.markdown("**" + MAPS_STOP_SHARING_PROMPT + "**")
    st.link_button(
        MAPS_STOP_SHARING_LABEL,
        MAPS_LOCATION_SHARE_URL,
        key=key_prefix + "share_stop",
        type="primary",
        width="stretch",
    )
    st.caption(MAPS_STOP_SHARING_CAPTION)


def show_maps_location_link(label, caption, key):
    """Open Google Maps in the Maps app or browser. Does not read location."""
    st.link_button(
        label,
        MAPS_LOCATION_SHARE_URL,
        key=key,
        type="primary",
        width="stretch",
    )
    st.caption(caption)


def show_employee_section_switch(selected):
    """Time Sheet / Receipts buttons on each employee page. Returns the open section."""
    section = st.session_state.get("employees_section") or "Time Sheet"
    left, right = st.columns(2)
    with left:
        label = ("● " if section == "Time Sheet" else "") + "Time Sheet"
        if st.button(label, key="employees_section_timesheet", use_container_width=True):
            st.session_state.employees_section = "Time Sheet"
            st.rerun()
    with right:
        label = ("● " if section == "Receipts" else "") + "🧾 Receipts"
        if st.button(label, key="employees_section_receipts", use_container_width=True):
            st.session_state.employees_section = "Receipts"
            st.rerun()
    return section


def _restore_employee_place_once():
    """On a new session, reopen the employee and receipt draft stored in the address."""
    if st.session_state.get("_cvh_employee_place_restored"):
        return
    st.session_state["_cvh_employee_place_restored"] = True
    if st.session_state.get("current_mode") != "EMPLOYEES":
        return
    try:
        page_place.apply_employee_place(st.session_state, st.query_params, EMPLOYEES)
    except Exception:
        return


def show_employees_page():
    """Employee buttons at the top, Calendar below, and per-person pages."""
    _restore_employee_place_once()
    timesheet_verified_pin_employee()
    show_timesheet_switch_control(key_prefix="employees_pin")
    selected = _cell(st.session_state.get("employees_selected"))
    show_cal = bool(st.session_state.get("employees_show_calendar"))
    names = list(EMPLOYEES)
    for i in range(0, len(names), 2):
        cols = st.columns(2)
        for col, name in zip(cols, names[i:i + 2]):
            with col:
                shown = ("● " + name) if selected == name else name
                if st.button(shown, key=employee_button_key(name), use_container_width=True, type="primary"):
                    st.session_state.employees_selected = name
                    st.session_state.employees_show_calendar = False
                    st.session_state.employees_show_receipts_summary = False
                    st.session_state.employees_show_flight_time = False
                    st.session_state.employees_show_duty = False
                    st.session_state.employees_section = "Time Sheet"
                    st.rerun()

    show_summary = bool(st.session_state.get("employees_show_receipts_summary"))
    cal_col, sum_col = st.columns(2)
    with cal_col:
        cal_label = "● Calendar" if show_cal else "Calendar"
        if st.button(cal_label, key="employees_calendar", use_container_width=True, type="primary"):
            st.session_state.employees_show_calendar = True
            st.session_state.employees_show_receipts_summary = False
            st.session_state.employees_show_flight_time = False
            st.session_state.employees_show_duty = False
            st.session_state.employees_selected = None
            st.rerun()
    with sum_col:
        sum_label = ("● " if show_summary else "") + "Receipts summary"
        if st.button(sum_label, key="employees_receipts_summary", use_container_width=True, type="primary",
                     help="Ron and Patti: look at live receipts and email a summary"):
            st.session_state.employees_show_receipts_summary = True
            st.session_state.employees_show_calendar = False
            st.session_state.employees_show_flight_time = False
            st.session_state.employees_show_duty = False
            st.session_state.employees_selected = None
            st.rerun()

    show_flights = bool(st.session_state.get("employees_show_flight_time"))
    flight_label = ("● " if show_flights else "") + "Flight Time"
    if st.button(flight_label, key="employees_flight_time", use_container_width=True, type="primary"):
        st.session_state.employees_show_flight_time = True
        st.session_state.employees_show_calendar = False
        st.session_state.employees_show_receipts_summary = False
        st.session_state.employees_selected = None
        st.rerun()

    if show_cal:
        show_time_off_calendar_page()
        return
    if show_summary:
        show_receipts_summary_page()
        return
    if show_flights:
        if st.button("Back", key="employees_flight_time_back", use_container_width=True):
            st.session_state.employees_show_flight_time = False
            st.rerun()
        flight_time.render_flight_totals(_gsheets_spreadsheet)
        return

    if selected:
        st.title(selected)
        if st.button("Back", key="employees_back", use_container_width=True):
            st.session_state.employees_selected = None
            st.rerun()
        show_maps_location_link(
            MAPS_SHARE_MY_LOCATION_LABEL,
            MAPS_SHARE_MY_LOCATION_CAPTION,
            "employees_share_location",
        )
        if show_employee_section_switch(selected) == "Receipts":
            show_employee_receipts(selected)
            return
        if employee_has_anthony_timesheet(selected):
            show_anthony_timesheet(selected)
        elif employee_has_timesheet(selected):
            show_employee_timesheet(selected)
        return

    st.title("Employees")
    show_maps_location_link(
        MAPS_SHARE_MY_LOCATION_LABEL,
        MAPS_SHARE_MY_LOCATION_CAPTION,
        "employees_share_location",
    )

YEARLY_ITEMS_SHEET_TITLE = "Yearly Items"
YEARLY_ITEMS_COLUMNS = [
    "Timestamp", "Year", "Group", "Item", "Date Done", "Done By", "Notes",
]
# Groups and items in Ron's order. Add items to a group's tuple to extend it.
# WSDA Inspection is the aerial-application self-inspection. Wording matches the
# one-page checklist; bold phrases in that sheet are the same words.
WSDA_INSPECTION_GROUP = "WSDA Inspection"
WSDA_INSPECTION_TITLE = 'WSDA Pesticide Inspection Readiness – Aerial Application (Self-Inspection Checklist)'
WSDA_INSPECTION_FOOTER = "Self-inspection aid built from WAC 16-228, WAC 16-229 and WSDA's WPS Grower/Employer Inspection form (rev. 2020). Not an official WSDA form; product labels and the current rule text govern. Checked against rule text fetched 12/04/2026."
WSDA_INSPECTION_PDF_NAME = "data/WSDA_Aerial_Inspection_Checklist.pdf"
WSDA_AIRCRAFT = ("N893PC", "N480ML")
WSDA_INSPECTION_SECTIONS = (
    (
        'Licenses & Insurance',
        'WAC 16-228-1545, -1520, -1550',
        (
            'Each pilot holds a current commercial applicator/operator license with the Aerial pest control classification, plus the crop/site categories being treated',
            'Financial Responsibility Insurance Certificate (FRIC) on file with WSDA: names insured, policy no., aircraft N-numbers covered, effective period',
            'Coverage ≥ $50K bodily injury + $50K property damage (or $100K combined); deductible ≤ $5,000; excluded pesticides listed; 10-day cancellation notice',
            'Apparatus license plate attached to each aircraft, clearly visible and easy to inspect',
        ),
    ),
    (
        'Application Records',
        'WAC 16-228-1320(1)–(5)',
        (
            'Customer full name & address; commercial firm name & address',
            'Field location (S-T-R, GPS, or block/farm unit) and field marked on the map of the adopted form',
            'Year, month, day, start and stop time',
            'Product name from label and EPA Reg. No.',
            'Wind direction, est. speed (mph), temp (°F), taken near the site',
            'Total amount applied; rate per acre; concentration (e.g., amt/100 gal or GPA)',
            'Crop/site; acres treated; apparatus license plate no.',
            'Licensed applicator name, license no., address, phone; name of each person applying',
            'Records completed and available to WSDA the same day',
            'Kept 7 years; copy to WSDA immediately on written request; to customer on written request',
            'WSDA Pesticide Application Record form used, or any form containing all required fields',
        ),
    ),
    (
        'Aircraft Spray System & Calibration',
        'WAC 16-228-1320(6)–(9); -15451(2)(a)(ii)',
        (
            'Spray system in good repair; only equipment able to apply properly is used',
            'System cleaned so no residue can injure crops, people or animals on next job',
            'Pre-application inspection done: tank/hopper, pump, lines, valves, nozzles',
            'Nozzles: right type/size for droplet size and drift control; checked for wear; placed to offset rotor turbulence',
            'Pressure gauge accurate; filters/screens cleaned on schedule',
            'Flow rate calculated (nozzle chart, airspeed, swath) and verified (timed, known distance, or flow meter); recalibrated when setup changes',
            'Uniform mixture maintained (agitation working)',
            'Pesticides and aircraft made available immediately when WSDA asks',
        ),
    ),
    (
        'Mix/Load Site & Storage',
        'WAC 16-228-1200, -1220, -1320(10); 16-229',
        (
            'Anti-backsiphon device on fill/water source; no water contamination during mixing/loading',
            "Good housekeeping; Danger/Poison products in a locked enclosure; others in secured storage out of children's reach",
            'Danger/Poison storage posted with skull & crossbones “Keep Out” signs (legible at 30 ft)',
            'Mix containers (other than the aircraft) labeled: “pesticide,” active ingredient, precautions',
            'Tank valves closed & lids secured; containers/tanks secured in transit; damaged containers handled safely',
            'Empty containers secured like full ones unless decontaminated (e.g., triple-rinsed); no pesticide or rinsate dumped from aircraft except over target field',
            'If over 300 gal liquid / 3,000 lb dry / 1,500 lb a.i. mixed per year at one site: permanent mix/load rules apply (containment pad, backflow, rinsate, inspections, records, spill plan — 16-229-400 to -450); bulk (>55 gal) tanks have secondary containment',
        ),
    ),
    (
        'Worker Protection / PPE',
        'WSDA WPS checklist; WAC 16-233; 16-228-1320(8)',
        (
            'Handlers (mixers, loaders, flaggers, pilots) WPS-trained before handling and every 12 months; training records kept 2 yrs',
            'Label-required PPE provided, worn correctly, inspected daily, cleaned/stored properly; employees told how to use it',
            'Decon supplies at mix/load site: water, soap, single-use towels, clean coveralls; 1 pint eye flush where label requires eye protection',
            'Grower given application info before job (product, EPA no., location, time, REI, label restrictions)',
            'Application stopped if anyone enters the application exclusion zone',
        ),
    ),
    (
        'Drift & Label Compliance',
        'WAC 16-228-1220; -15451(2)(a)(i),(iii)–(v)',
        (
            'Label followed: crop, rate, aerial spray volume, timing, buffers/no-spray zones, REI',
            'No spraying when weather may cause drift or volatilization; check for inversions (smoke)',
            'Nothing applied near occupied schools, hospitals or nursing homes if it could reach them',
            'Pollinators protected; care near blooming crops',
            'Drift-reduction setups/flight patterns and label-required conditions recorded',
        ),
    ),
)


def wsda_yearly_group_entries():
    """Section headings include the WAC citation, same order as the checklist."""
    return tuple(
        (heading + " — " + citation, tuple(items))
        for heading, citation, items in WSDA_INSPECTION_SECTIONS
    )


def wsda_notes(checked, aircraft):
    """Notes store the check and the aircraft on each Yearly Items row."""
    craft = ", ".join(craft for craft in WSDA_AIRCRAFT if craft in set(aircraft or []))
    if checked:
        return craft
    if craft:
        return "Not checked — " + craft
    return "Not checked"


def wsda_item_is_checked(record):
    if not record:
        return False
    return not _cell(record.get("Notes")).startswith("Not checked")


def wsda_aircraft_from_notes(notes):
    text = _cell(notes)
    if text.startswith("Not checked"):
        text = text[len("Not checked"):].strip()
        if text.startswith("—"):
            text = text[1:].strip()
        elif text.startswith("-"):
            text = text[1:].strip()
    parts = [part.strip() for part in text.split(",")]
    return [craft for craft in WSDA_AIRCRAFT if craft in parts]


def wsda_saved_fields(records, year):
    """Checked lines plus the latest date, inspector, and aircraft for that year."""
    checked = {}
    latest = None
    latest_key = None
    for item in yearly_items_for_group(WSDA_INSPECTION_GROUP):
        record = latest_yearly_item_record(records, year, WSDA_INSPECTION_GROUP, item)
        checked[item] = wsda_item_is_checked(record)
        if record is None:
            continue
        key = _yearly_item_sort_key(record)
        if latest is None or key >= latest_key:
            latest = record
            latest_key = key
    return {
        "checked": checked,
        "date": parse_equipment_date((latest or {}).get("Date Done")) if latest else None,
        "inspected_by": _cell((latest or {}).get("Done By")) if latest else "",
        "aircraft": wsda_aircraft_from_notes((latest or {}).get("Notes")) if latest else [],
        "saved": latest is not None,
    }


def build_wsda_inspection_records(year, date_done, inspected_by, aircraft, checked_items, when=None):
    """One Yearly Items row per checklist line. They share date, inspector, and aircraft."""
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    selected = [craft for craft in WSDA_AIRCRAFT if craft in set(aircraft or [])]
    checked = set(checked_items or [])
    records = []
    for item in yearly_items_for_group(WSDA_INSPECTION_GROUP):
        records.append(build_yearly_item_record(
            year,
            WSDA_INSPECTION_GROUP,
            item,
            date_done,
            inspected_by,
            wsda_notes(item in checked, selected),
            when=when,
        ))
    return records


YEARLY_ITEM_GROUPS = (
    ("Winterizing", (
        "Office irrigation system",
        "Trucks",
        "Rinse Pad",
        "Pod",
        "Heli hauler",
        "Bounder",
    )),
    ("Fuel Systems", (
        "Tanks",
    )),
    # Placeholder item until Ron lists the rest of this group.
    ("Annual Policies & Procedures (SMS)", (
        "Annual SMS policies & procedures review",
    )),
    # A (heading, items) tuple shows a subheading; stored Item names stay as written.
    ("Training", (
        "WPS Mixer/Loader",
        "WPS Handler Training",
        ("Pilot Training", (
            "Pilot Training - N480ML",
            "Pilot Training - N893PC",
        )),
    )),
    (WSDA_INSPECTION_GROUP, wsda_yearly_group_entries()),
)


# Add a dict to this list to show another aircraft on the DOM page.
DOM_AIRCRAFT = [
    {"id": "N893PC"},
    {"id": "N480ML"},
]
DOM_ACTION_ANNUAL = "Annual/100 Hr"
DOM_ACTION_SYSTEM_MAINT = "System Maintenance"


def aircraft_maint_profile(aircraft_id):
    """Return the per-aircraft Annual/100 Hr profile, or None for a placeholder."""
    return AIRCRAFT_MAINT_PROFILES.get(_cell(aircraft_id))


def parse_hobbs(value):
    """Parse a Hobbs reading. Blank stays blank; unparseable is ignored."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text_value = _cell(value).replace(",", "")
    if not text_value:
        return None
    try:
        return float(text_value)
    except ValueError:
        return None


def format_hobbs(value):
    number = parse_hobbs(value)
    if number is None:
        return ""
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return ("%.4f" % number).rstrip("0").rstrip(".")


def next_hobbs(last, interval):
    last_n = parse_hobbs(last)
    if last_n is None or interval is None:
        return None
    try:
        return last_n + float(interval)
    except (TypeError, ValueError):
        return None


def hobbs_flag(current, next_value, amber_hours=10):
    """'expired' if hobbs >= next, 'soon' if within amber_hours of next, 'ok' if earlier; None if blank."""
    cur = parse_hobbs(current)
    nxt = parse_hobbs(next_value)
    if cur is None or nxt is None:
        return None
    if cur >= nxt:
        return "expired"
    try:
        window = float(amber_hours)
    except (TypeError, ValueError):
        window = 10
    if cur >= nxt - window:
        return "soon"
    return "ok"


def hobbs_status_markup(label, next_value, current, amber_hours=10):
    """Colored next-Hobbs text: red due, amber within the window, green otherwise, gray if blank."""
    nxt = parse_hobbs(next_value)
    kind = hobbs_flag(current, nxt, amber_hours)
    if nxt is None:
        body = "Not set"
        kind = None
    else:
        body = format_hobbs(nxt)
        if kind == "expired":
            body += " — due"
        elif kind == "soon":
            hours = format_hobbs(amber_hours) or "10"
            body += " — within " + hours + " hours"
    color = DATE_STATUS_COLORS[kind]
    safe = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return kind, "**" + label + ":** <span style='color:" + color + "; font-weight:600'>" + safe + "</span>"


def ensure_aircraft_maint_worksheet(spreadsheet):
    """Create the Aircraft Maint tab with a header when it is missing.

    Existing headers are left in place; any newly added columns are appended
    on the right. Never writes FRAT, Equipment, Squawks, or Safety Meetings.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, AIRCRAFT_MAINT_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(AIRCRAFT_MAINT_COLUMNS)
    ws = _worksheet_or_none(spreadsheet, AIRCRAFT_MAINT_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=AIRCRAFT_MAINT_SHEET_TITLE, rows=200, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
        else:
            missing = [col for col in cols if col not in header]
            if missing:
                start = len(header) + 1
                _ensure_worksheet_width(ws, start + len(missing) - 1)
                for offset, col in enumerate(missing):
                    ws.update_cell(1, start + offset, col)
    finish_ensure_worksheet(spreadsheet, AIRCRAFT_MAINT_SHEET_TITLE, ws)
    return ws, created


def load_aircraft_maint_records(spreadsheet=None, aircraft_id=None):
    records = load_records_with_ensure(AIRCRAFT_MAINT_SHEET_TITLE, AIRCRAFT_MAINT_COLUMNS, ensure_aircraft_maint_worksheet, spreadsheet)
    if aircraft_id:
        wanted = _cell(aircraft_id)
        records = [r for r in records if _cell(r.get("Aircraft")) == wanted]
    return records


def latest_aircraft_maint_record(records):
    if not records:
        return None
    return max(records, key=_safety_meeting_sort_key)


def build_aircraft_maint_record(
    aircraft_id, entry_date, hobbs, last_100, annual_due, last_oil, entered_by,
    when=None, profile=None,
):
    aircraft_id = _cell(aircraft_id)
    profile = profile or aircraft_maint_profile(aircraft_id)
    if not profile:
        raise ValueError("No maintenance profile for that aircraft")
    next_100 = next_hobbs(last_100, profile.get("hundred_hr_interval"))
    next_oil = next_hobbs(last_oil, profile.get("oil_interval"))
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Aircraft": aircraft_id,
        "Entry Date": format_equipment_date(entry_date),
        "Hobbs": format_hobbs(hobbs),
        "Last 100 Hr": format_hobbs(last_100),
        "Next 100 Hr": format_hobbs(next_100),
        "Annual Due Date": format_equipment_date(annual_due),
        "Last Oil Change": format_hobbs(last_oil),
        "Next Oil Change": format_hobbs(next_oil),
        "Entered By": _cell(entered_by),
    }


def save_aircraft_maint_record(record, spreadsheet=None):
    """Append one maintenance entry to the Aircraft Maint tab only."""
    ws, _created = ensure_aircraft_maint_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("Aircraft Maint worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(AIRCRAFT_MAINT_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (Aircraft Maint)"


def clear_aircraft_maint_widgets(aircraft_id):
    aid = _cell(aircraft_id)
    if not aid:
        return
    for suffix in ("date", "hobbs", "last100", "annual", "lastoil", "entered_by"):
        st.session_state.pop("maint_" + suffix + "_" + aid, None)


def show_aircraft_annual_page(aircraft_id, profile, spreadsheet=None):
    """Phone-friendly Annual/100 Hr form for one aircraft, with latest values and history."""
    aid = _cell(aircraft_id)
    st.title("Aircraft")
    st.subheader(DOM_ACTION_ANNUAL + " — " + aid)
    if st.button("Back", key="dom_annual_back", use_container_width=True):
        clear_aircraft_maint_widgets(aid)
        st.session_state.dom_annual_aircraft = None
        st.rerun()

    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    amber_hours = profile.get("amber_hours", 10)
    try:
        spreadsheet = spreadsheet or _gsheets_spreadsheet()
        history = load_aircraft_maint_records(spreadsheet, aircraft_id=aid)
    except Exception as exc:
        st.error("Could not load aircraft maintenance: " + friendly_sheets_error_message(exc))
        return
    latest = latest_aircraft_maint_record(history)

    if st.session_state.get("aircraft_maint_saved"):
        st.success(st.session_state.pop("aircraft_maint_saved"))

    st.markdown("**Latest values**")
    if not latest:
        st.caption("No entries yet for this aircraft.")
    else:
        current = latest.get("Hobbs")
        _kind, markup = hobbs_status_markup("Next 100 Hr", latest.get("Next 100 Hr"), current, amber_hours)
        st.markdown(markup, unsafe_allow_html=True)
        _kind, markup = hobbs_status_markup("Next Oil Change", latest.get("Next Oil Change"), current, amber_hours)
        st.markdown(markup, unsafe_allow_html=True)
        _kind, markup = date_status_markup(
            "Annual Due Date", latest.get("Annual Due Date"),
            parse_equipment_date(latest.get("Annual Due Date")), today,
        )
        st.markdown(markup, unsafe_allow_html=True)
        bits = []
        if _cell(latest.get("Entry Date")):
            bits.append("Entry Date " + _cell(latest.get("Entry Date")))
        if _cell(latest.get("Hobbs")):
            bits.append("Current Hobbs " + _cell(latest.get("Hobbs")))
        if _cell(latest.get("Last 100 Hr")):
            bits.append("Last 100 Hr " + _cell(latest.get("Last 100 Hr")))
        if _cell(latest.get("Last Oil Change")):
            bits.append("Last Oil Change " + _cell(latest.get("Last Oil Change")))
        if _cell(latest.get("Entered By")):
            bits.append("Entered By " + _cell(latest.get("Entered By")))
        if bits:
            st.caption(" · ".join(bits))

    def _init(key, value):
        if key not in st.session_state:
            st.session_state[key] = value

    _init("maint_date_" + aid, today)
    st.date_input("Date", format="YYYY-MM-DD", key="maint_date_" + aid)
    _init("maint_hobbs_" + aid, _cell(latest.get("Hobbs")) if latest else "")
    st.text_input("Current Hobbs", key="maint_hobbs_" + aid)
    _init("maint_last100_" + aid, _cell(latest.get("Last 100 Hr")) if latest else "")
    st.text_input("Last 100 Hr (Hobbs)", key="maint_last100_" + aid)
    computed_100 = next_hobbs(st.session_state.get("maint_last100_" + aid), profile.get("hundred_hr_interval"))
    _kind, markup = hobbs_status_markup(
        "Next 100 Hr", computed_100, st.session_state.get("maint_hobbs_" + aid), amber_hours,
    )
    st.markdown(markup, unsafe_allow_html=True)
    _init(
        "maint_annual_" + aid,
        parse_equipment_date(latest.get("Annual Due Date")) if latest else None,
    )
    st.date_input("Annual Due Date", format="YYYY-MM-DD", key="maint_annual_" + aid)
    _init("maint_lastoil_" + aid, _cell(latest.get("Last Oil Change")) if latest else "")
    st.text_input("Last Oil Change (Hobbs)", key="maint_lastoil_" + aid)
    computed_oil = next_hobbs(st.session_state.get("maint_lastoil_" + aid), profile.get("oil_interval"))
    _kind, markup = hobbs_status_markup(
        "Next Oil Change", computed_oil, st.session_state.get("maint_hobbs_" + aid), amber_hours,
    )
    st.markdown(markup, unsafe_allow_html=True)
    recorded_options = [""] + list(REPORTERS)
    default_entered = _cell(latest.get("Entered By")) if latest else ""
    if default_entered and default_entered not in recorded_options:
        recorded_options = [default_entered] + recorded_options
    _init("maint_entered_by_" + aid, default_entered if default_entered in recorded_options else "")
    st.selectbox("Entered By", recorded_options, key="maint_entered_by_" + aid)

    if st.button("Save", type="primary", key="maint_save_" + aid, use_container_width=True):
        record = build_aircraft_maint_record(
            aid,
            st.session_state.get("maint_date_" + aid),
            st.session_state.get("maint_hobbs_" + aid),
            st.session_state.get("maint_last100_" + aid),
            st.session_state.get("maint_annual_" + aid),
            st.session_state.get("maint_lastoil_" + aid),
            st.session_state.get("maint_entered_by_" + aid, ""),
            profile=profile,
        )
        try:
            save_aircraft_maint_record(record, spreadsheet=spreadsheet)
        except Exception as exc:
            st.error(f"Could not save aircraft maintenance: {exc}")
        else:
            clear_aircraft_maint_widgets(aid)
            st.session_state.aircraft_maint_saved = "Saved " + DOM_ACTION_ANNUAL + " entry for " + aid + "."
            st.rerun()

    st.markdown("---")
    st.subheader("History")
    if not history:
        st.info("No maintenance entries recorded for this aircraft.")
        return
    for item in sorted(history, key=_safety_meeting_sort_key, reverse=True):
        stamp = _cell(item.get("Timestamp"))
        entry_date = _cell(item.get("Entry Date")) or "Entry"
        title = entry_date
        if _cell(item.get("Hobbs")):
            title = title + " — Hobbs " + _cell(item.get("Hobbs"))
        if stamp:
            title = title + "  (" + stamp + ")"
        with st.expander(title):
            lines = [
                ("Entry Date", item.get("Entry Date")),
                ("Current Hobbs", item.get("Hobbs")),
                ("Last 100 Hr", item.get("Last 100 Hr")),
                ("Next 100 Hr", item.get("Next 100 Hr")),
                ("Annual Due Date", item.get("Annual Due Date")),
                ("Last Oil Change", item.get("Last Oil Change")),
                ("Next Oil Change", item.get("Next Oil Change")),
                ("Entered By", item.get("Entered By")),
            ]
            for label, raw in lines:
                st.markdown("**" + label + ":** " + (_cell(raw) if _cell(raw) else "—"))


def grease_offsets_for(profile):
    offsets = (profile or {}).get("grease_offsets") or ()
    return tuple(int(offset) for offset in offsets)


def grease_checkpoint_label(offset):
    return str(int(offset)) + " Hr"


def grease_checkpoint_columns(offset):
    label = str(int(offset))
    return (
        "Grease " + label + " Done",
        "Grease " + label + " Initials",
        "Grease " + label + " Hobbs/Date",
    )


def n480ml_maint_columns(offsets=None):
    cols = [
        "Timestamp", "Aircraft", "Entry Date", "Hobbs",
        "Last 100 Hr", "Next 100 Hr", "Grease Hobbs",
    ]
    for offset in (offsets or GREASE_CHECKPOINT_OFFSETS):
        cols.extend(grease_checkpoint_columns(offset))
    cols.append("Entered By")
    return cols


def grease_due_hobbs(grease_hobbs, offset):
    return next_hobbs(grease_hobbs, offset)


def grease_amber_hours(profile=None):
    """Grease checkpoints turn amber within 2 hours, not the 10-hour 100 Hr window."""
    raw = (profile or {}).get("grease_amber_hours", GREASE_AMBER_HOURS)
    try:
        return float(raw)
    except (TypeError, ValueError):
        return float(GREASE_AMBER_HOURS)


def format_grease_hobbs_date(hobbs, when):
    """Store 'Hobbs / YYYY-MM-DD' in the checkpoint Hobbs/Date column."""
    if hasattr(when, "strftime"):
        if hasattr(when, "date"):
            try:
                date_text = format_equipment_date(when.date())
            except Exception:
                date_text = format_equipment_date(when)
        else:
            date_text = format_equipment_date(when)
    else:
        date_text = format_equipment_date(when)
    hobbs_text = format_hobbs(hobbs)
    if hobbs_text and date_text:
        return hobbs_text + " / " + date_text
    return hobbs_text or date_text or ""


def is_grease_checkpoint_done(record, offset):
    done_col, _initials_col, _when_col = grease_checkpoint_columns(offset)
    return _cell((record or {}).get(done_col)).lower() in {"yes", "y", "true", "1"}


def grease_done_markup(label, record, offset):
    """Gray completed checkpoint: check mark, initials, and Hobbs/date when greased."""
    _done_col, initials_col, when_col = grease_checkpoint_columns(offset)
    initials = _cell((record or {}).get(initials_col))
    when_text = _cell((record or {}).get(when_col))
    body = "✓ Done"
    if initials:
        body += " — " + initials
    if when_text:
        body += " (" + when_text + ")"
    color = DATE_STATUS_COLORS[None]
    safe = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "**" + label + ":** <span style='color:" + color + "; font-weight:600'>" + safe + "</span>"


def ensure_n480ml_maint_worksheet(spreadsheet):
    """Create the N480ML Maint tab with a header when it is missing.

    Never alters an existing header, and never writes Aircraft Maint, FRAT,
    Equipment, Squawks, or Safety Meetings.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, N480ML_MAINT_SHEET_TITLE)
    if skip:
        return ws, created

    cols = n480ml_maint_columns()
    ws = _worksheet_or_none(spreadsheet, N480ML_MAINT_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=N480ML_MAINT_SHEET_TITLE, rows=200, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, N480ML_MAINT_SHEET_TITLE, ws)
    return ws, created


def load_n480ml_maint_records(spreadsheet=None):
    records = load_records_with_ensure(N480ML_MAINT_SHEET_TITLE, n480ml_maint_columns, ensure_n480ml_maint_worksheet, spreadsheet)
    return [r for r in records if _cell(r.get("Aircraft")) in {"", "N480ML"}]


def build_n480ml_maint_record(
    entry_date, hobbs, last_100, grease_hobbs, entered_by,
    checkpoints=None, when=None, profile=None,
):
    profile = profile or aircraft_maint_profile("N480ML")
    if not profile or not grease_offsets_for(profile):
        raise ValueError("No N480ML grease maintenance profile")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    record = {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Aircraft": "N480ML",
        "Entry Date": format_equipment_date(entry_date),
        "Hobbs": format_hobbs(hobbs),
        "Last 100 Hr": format_hobbs(last_100),
        "Next 100 Hr": format_hobbs(next_hobbs(last_100, profile.get("hundred_hr_interval"))),
        "Grease Hobbs": format_hobbs(grease_hobbs),
        "Entered By": _cell(entered_by),
    }
    states = checkpoints or {}
    for offset in grease_offsets_for(profile):
        done_col, initials_col, when_col = grease_checkpoint_columns(offset)
        state = states.get(offset) or states.get(str(offset)) or {}
        initials = _cell(state.get("initials"))
        done = state.get("done") in (True, "Yes", "yes", "Y", "y", "1", "true", "True")
        record[done_col] = ""
        record[initials_col] = ""
        record[when_col] = ""
        if done:
            record[done_col] = "Yes"
            record[initials_col] = initials
            record[when_col] = format_grease_hobbs_date(
                state.get("hobbs", hobbs), state.get("when", when),
            )
    return record


def save_n480ml_maint_record(record, spreadsheet=None):
    """Append one N480ML maintenance entry to the N480ML Maint tab only."""
    ws, _created = ensure_n480ml_maint_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("N480ML Maint worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(N480ML_MAINT_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (N480ML Maint)"


def update_n480ml_grease_checkpoint(timestamp, offset, initials, hobbs, when=None, spreadsheet=None):
    """Mark one grease checkpoint on the matching row only. Never other tabs or the header."""
    timestamp = _cell(timestamp)
    initials = _cell(initials)
    if not timestamp:
        raise ValueError("Timestamp is required")
    if not initials:
        raise ValueError("Initials are required to mark a grease checkpoint")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    done_col, initials_col, when_col = grease_checkpoint_columns(offset)
    ws, _created = ensure_n480ml_maint_worksheet(spreadsheet or _gsheets_spreadsheet())
    values = sheet_all_values(ws)
    if not values:
        raise RuntimeError("N480ML Maint worksheet has no header")
    header = [_cell(c) for c in values[0]]
    try:
        ts_idx = header.index("Timestamp")
        done_number = header.index(done_col) + 1
        initials_number = header.index(initials_col) + 1
        when_number = header.index(when_col) + 1
    except ValueError as exc:
        raise RuntimeError("N480ML Maint worksheet is missing required columns") from exc
    for row_number, row in enumerate(values[1:], start=2):
        row_ts = _cell(row[ts_idx]) if ts_idx < len(row) else ""
        if row_ts != timestamp:
            continue
        ws.update_cell(row_number, done_number, "Yes")
        ws.update_cell(row_number, initials_number, initials)
        ws.update_cell(row_number, when_number, format_grease_hobbs_date(hobbs, when))
        clear_sheet_records_cache(N480ML_MAINT_SHEET_TITLE, spreadsheet=spreadsheet)
        return True
    raise RuntimeError("Could not find that N480ML maintenance entry")


def clear_n480ml_maint_widgets():
    aid = "N480ML"
    for suffix in ("date", "hobbs", "last100", "grease", "entered_by"):
        st.session_state.pop("n480_" + suffix + "_" + aid, None)
    profile = aircraft_maint_profile(aid) or {}
    for offset in grease_offsets_for(profile) or GREASE_CHECKPOINT_OFFSETS:
        for prefix in ("n480_greased_", "n480_initials_", "n480_latest_greased_", "n480_latest_initials_"):
            st.session_state.pop(prefix + str(int(offset)) + "_" + aid, None)


def show_n480ml_annual_page(profile, spreadsheet=None):
    """Phone-friendly N480ML Annual/100 Hr + grease cycle form."""
    aid = "N480ML"
    amber_hours = profile.get("amber_hours", 10)
    offsets = grease_offsets_for(profile)
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    st.title("Aircraft")
    st.subheader(DOM_ACTION_ANNUAL + " — " + aid)
    if st.button("Back", key="dom_annual_back", use_container_width=True):
        clear_n480ml_maint_widgets()
        st.session_state.dom_annual_aircraft = None
        st.rerun()

    try:
        spreadsheet = spreadsheet or _gsheets_spreadsheet()
        history = load_n480ml_maint_records(spreadsheet)
    except Exception as exc:
        st.error("Could not load N480ML maintenance: " + friendly_sheets_error_message(exc))
        return
    latest = latest_aircraft_maint_record(history)

    if st.session_state.get("n480ml_maint_saved"):
        st.success(st.session_state.pop("n480ml_maint_saved"))
    if st.session_state.get("n480ml_grease_saved"):
        st.success(st.session_state.pop("n480ml_grease_saved"))

    def _init(key, value):
        if key not in st.session_state:
            st.session_state[key] = value

    st.markdown("**Latest values**")
    if not latest:
        st.caption("No entries yet for this aircraft.")
    else:
        current = latest.get("Hobbs")
        _kind, markup = hobbs_status_markup("Next 100 Hr", latest.get("Next 100 Hr"), current, amber_hours)
        st.markdown(markup, unsafe_allow_html=True)
        grease_hobbs = latest.get("Grease Hobbs")
        st.markdown("**Grease Hobbs:** " + (format_hobbs(grease_hobbs) or "—"))
        bits = []
        if _cell(latest.get("Entry Date")):
            bits.append("Entry Date " + _cell(latest.get("Entry Date")))
        if _cell(latest.get("Hobbs")):
            bits.append("Current Hobbs " + _cell(latest.get("Hobbs")))
        if _cell(latest.get("Last 100 Hr")):
            bits.append("Last 100 Hr " + _cell(latest.get("Last 100 Hr")))
        if _cell(latest.get("Entered By")):
            bits.append("Entered By " + _cell(latest.get("Entered By")))
        if bits:
            st.caption(" · ".join(bits))
        pending = False
        for offset in offsets:
            label = grease_checkpoint_label(offset)
            if is_grease_checkpoint_done(latest, offset):
                st.markdown(grease_done_markup(label, latest, offset), unsafe_allow_html=True)
                continue
            due = grease_due_hobbs(grease_hobbs, offset)
            _kind, markup = hobbs_status_markup(label, due, current, grease_amber_hours(profile))
            st.markdown(markup, unsafe_allow_html=True)
            st.checkbox("Greased", key="n480_latest_greased_" + str(int(offset)) + "_" + aid)
            st.text_input("Initials", key="n480_latest_initials_" + str(int(offset)) + "_" + aid)
            pending = True
        if pending and st.button("Save grease checks", key="n480_latest_grease_save", use_container_width=True):
            when = datetime.now(ZoneInfo("America/Los_Angeles"))
            current_hobbs = st.session_state.get("n480_hobbs_" + aid) or latest.get("Hobbs")
            errors = []
            saved_any = False
            for offset in offsets:
                if is_grease_checkpoint_done(latest, offset):
                    continue
                checked = bool(st.session_state.get("n480_latest_greased_" + str(int(offset)) + "_" + aid))
                initials = _cell(st.session_state.get("n480_latest_initials_" + str(int(offset)) + "_" + aid))
                if checked and not initials:
                    errors.append("Initials are required for " + grease_checkpoint_label(offset))
                    continue
                if not checked:
                    continue
                try:
                    update_n480ml_grease_checkpoint(
                        latest.get("Timestamp"), offset, initials, current_hobbs,
                        when=when, spreadsheet=spreadsheet,
                    )
                    saved_any = True
                except Exception as exc:
                    errors.append(str(exc))
            for msg in errors:
                st.error(msg)
            if saved_any and not errors:
                st.session_state.n480ml_grease_saved = "Saved grease checks for N480ML."
                for offset in offsets:
                    st.session_state.pop("n480_latest_greased_" + str(int(offset)) + "_" + aid, None)
                    st.session_state.pop("n480_latest_initials_" + str(int(offset)) + "_" + aid, None)
                st.rerun()

    st.markdown("---")
    st.subheader("New entry")
    st.caption("Enter a new Grease Hobbs to start a new 25 / 50 / 75 / 100 hour cycle.")
    _init("n480_date_" + aid, today)
    st.date_input("Date", format="YYYY-MM-DD", key="n480_date_" + aid)
    _init("n480_hobbs_" + aid, _cell(latest.get("Hobbs")) if latest else "")
    st.text_input("Current Hobbs", key="n480_hobbs_" + aid)
    _init("n480_last100_" + aid, _cell(latest.get("Last 100 Hr")) if latest else "")
    st.text_input("Last 100 Hr Hobbs", key="n480_last100_" + aid)
    computed_100 = next_hobbs(st.session_state.get("n480_last100_" + aid), profile.get("hundred_hr_interval"))
    _kind, markup = hobbs_status_markup(
        "Next 100 Hr", computed_100, st.session_state.get("n480_hobbs_" + aid), amber_hours,
    )
    st.markdown(markup, unsafe_allow_html=True)
    _init("n480_grease_" + aid, "")
    st.text_input("Grease Hobbs", key="n480_grease_" + aid)
    current_grease = st.session_state.get("n480_grease_" + aid)
    current_hobbs_val = st.session_state.get("n480_hobbs_" + aid)
    for offset in offsets:
        label = grease_checkpoint_label(offset)
        due = grease_due_hobbs(current_grease, offset)
        _kind, markup = hobbs_status_markup(label, due, current_hobbs_val, grease_amber_hours(profile))
        st.markdown(markup, unsafe_allow_html=True)
        st.checkbox("Greased", key="n480_greased_" + str(int(offset)) + "_" + aid)
        st.text_input("Initials", key="n480_initials_" + str(int(offset)) + "_" + aid)

    recorded_options = [""] + list(REPORTERS)
    _init("n480_entered_by_" + aid, "")
    st.selectbox("Entered By", recorded_options, key="n480_entered_by_" + aid)

    if st.button("Save", type="primary", key="n480_save_" + aid, use_container_width=True):
        when = datetime.now(ZoneInfo("America/Los_Angeles"))
        hobbs_val = st.session_state.get("n480_hobbs_" + aid)
        checkpoints = {}
        errors = []
        for offset in offsets:
            checked = bool(st.session_state.get("n480_greased_" + str(int(offset)) + "_" + aid))
            initials = _cell(st.session_state.get("n480_initials_" + str(int(offset)) + "_" + aid))
            if checked and not initials:
                errors.append("Initials are required for " + grease_checkpoint_label(offset))
                continue
            if checked:
                checkpoints[offset] = {
                    "done": True,
                    "initials": initials,
                    "hobbs": hobbs_val,
                    "when": when,
                }
        if errors:
            for msg in errors:
                st.error(msg)
        else:
            record = build_n480ml_maint_record(
                st.session_state.get("n480_date_" + aid),
                hobbs_val,
                st.session_state.get("n480_last100_" + aid),
                st.session_state.get("n480_grease_" + aid),
                st.session_state.get("n480_entered_by_" + aid, ""),
                checkpoints=checkpoints,
                when=when,
                profile=profile,
            )
            try:
                save_n480ml_maint_record(record, spreadsheet=spreadsheet)
            except Exception as exc:
                st.error(f"Could not save N480ML maintenance: {exc}")
            else:
                clear_n480ml_maint_widgets()
                st.session_state.n480ml_maint_saved = "Saved " + DOM_ACTION_ANNUAL + " entry for N480ML."
                st.rerun()

    st.markdown("---")
    st.subheader("History")
    if not history:
        st.info("No maintenance entries recorded for this aircraft.")
        return
    for item in sorted(history, key=_safety_meeting_sort_key, reverse=True):
        stamp = _cell(item.get("Timestamp"))
        entry_date = _cell(item.get("Entry Date")) or "Entry"
        title = entry_date
        if _cell(item.get("Hobbs")):
            title = title + " — Hobbs " + _cell(item.get("Hobbs"))
        if stamp:
            title = title + "  (" + stamp + ")"
        with st.expander(title):
            lines = [
                ("Entry Date", item.get("Entry Date")),
                ("Current Hobbs", item.get("Hobbs")),
                ("Last 100 Hr", item.get("Last 100 Hr")),
                ("Next 100 Hr", item.get("Next 100 Hr")),
                ("Grease Hobbs", item.get("Grease Hobbs")),
            ]
            for label, raw in lines:
                st.markdown("**" + label + ":** " + (_cell(raw) if _cell(raw) else "—"))
            for offset in offsets:
                label = grease_checkpoint_label(offset)
                if is_grease_checkpoint_done(item, offset):
                    st.markdown(grease_done_markup(label, item, offset), unsafe_allow_html=True)
                else:
                    due = grease_due_hobbs(item.get("Grease Hobbs"), offset)
                    _kind, markup = hobbs_status_markup(label, due, item.get("Hobbs"), grease_amber_hours(profile))
                    st.markdown(markup, unsafe_allow_html=True)
            if _cell(item.get("Entered By")):
                st.markdown("**Entered By:** " + _cell(item.get("Entered By")))



def load_aircraft_maint_records_readonly(spreadsheet=None, aircraft_id=None):
    """Read the Aircraft Maint tab without creating or changing it."""
    records = load_records_readonly(AIRCRAFT_MAINT_SHEET_TITLE, AIRCRAFT_MAINT_COLUMNS, spreadsheet=spreadsheet)
    if aircraft_id:
        wanted = _cell(aircraft_id)
        records = [r for r in records if _cell(r.get("Aircraft")) == wanted]
    return records


def load_n480ml_maint_records_readonly(spreadsheet=None):
    """Read the N480ML Maint tab without creating or changing it."""
    records = load_records_readonly(N480ML_MAINT_SHEET_TITLE, n480ml_maint_columns, spreadsheet=spreadsheet)
    return [r for r in records if _cell(r.get("Aircraft")) in {"", "N480ML"}]


def combine_maint_status(*kinds):
    """Worst of expired, soon, and ok. None if nothing can be scored."""
    rank = {"expired": 3, "soon": 2, "ok": 1}
    worst = None
    worst_rank = 0
    for kind in kinds:
        value = rank.get(kind, 0)
        if value > worst_rank:
            worst_rank = value
            worst = kind
    return worst


def n893pc_annual_status(record, today=None, profile=None):
    """Roll up N893PC 100 Hr, oil, and annual-date flags."""
    if not record:
        return None
    profile = profile or aircraft_maint_profile("N893PC") or {}
    amber = profile.get("amber_hours", 10)
    current = record.get("Hobbs")
    return combine_maint_status(
        hobbs_flag(current, record.get("Next 100 Hr"), amber),
        hobbs_flag(current, record.get("Next Oil Change"), amber),
        date_flag(parse_equipment_date(record.get("Annual Due Date")), today),
    )


def n480ml_annual_status(record, today=None, profile=None):
    """Roll up N480ML 100 Hr and undone grease checkpoints (2-hour grease window)."""
    if not record:
        return None
    profile = profile or aircraft_maint_profile("N480ML") or {}
    amber = profile.get("amber_hours", 10)
    current = record.get("Hobbs")
    kinds = [hobbs_flag(current, record.get("Next 100 Hr"), amber)]
    grease_hobbs = record.get("Grease Hobbs")
    grease_window = grease_amber_hours(profile)
    for offset in grease_offsets_for(profile):
        if is_grease_checkpoint_done(record, offset):
            continue
        kinds.append(hobbs_flag(current, grease_due_hobbs(grease_hobbs, offset), grease_window))
    return combine_maint_status(*kinds)


def aircraft_annual_status(aircraft_id, record, today=None, profile=None):
    """Overall Annual/100 Hr status for one aircraft, or None when nothing is saved."""
    profile = profile or aircraft_maint_profile(aircraft_id)
    if profile and grease_offsets_for(profile):
        return n480ml_annual_status(record, today=today, profile=profile)
    if profile:
        return n893pc_annual_status(record, today=today, profile=profile)
    return None


def aircraft_annual_button_label(status):
    if status is None:
        return DOM_ACTION_ANNUAL + " — No data"
    return DOM_ACTION_ANNUAL


def aircraft_annual_button_color(status):
    return DATE_STATUS_COLORS[status]


def load_latest_annual_record_readonly(aircraft_id, spreadsheet=None):
    profile = aircraft_maint_profile(aircraft_id)
    if profile and grease_offsets_for(profile):
        records = load_n480ml_maint_records_readonly(spreadsheet)
    elif profile:
        records = load_aircraft_maint_records_readonly(spreadsheet, aircraft_id=aircraft_id)
    else:
        return None
    return latest_aircraft_maint_record(records)


def dom_annual_statuses(spreadsheet=None, today=None):
    """Read-only Annual/100 Hr status for each DOM aircraft. Missing tabs count as no data."""
    spreadsheet = spreadsheet or _gsheets_spreadsheet()
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    statuses = {}
    for aircraft in DOM_AIRCRAFT:
        aid = _cell(aircraft.get("id") or aircraft.get("name"))
        if not aid:
            continue
        latest = load_latest_annual_record_readonly(aid, spreadsheet)
        statuses[aid] = aircraft_annual_status(aid, latest, today=today)
    return statuses


def apply_dom_annual_button_styles(statuses):
    """Color each DOM Annual/100 Hr button from its status."""
    css = ["<style>"]
    for aid, status in (statuses or {}).items():
        color = aircraft_annual_button_color(status)
        key = "dom_annual_" + _cell(aid)
        css.append(
            ".st-key-" + key + " button,"
            ".st-key-" + key + " button[data-baseweb='button'][kind='primary']{"
            "background-color:" + color + " !important;"
            "color:#ffffff !important;"
            "border-color:" + color + " !important;"
            "}"
        )
    css.append("</style>")
    st.markdown("".join(css), unsafe_allow_html=True)
    return statuses


def ensure_system_maint_worksheet(spreadsheet):
    """Create the System Maint tab with a header when it is missing.

    Never alters an existing header, and never writes Aircraft Maint,
    N480ML Maint, FRAT, Equipment, Squawks, or Safety Meetings.
    """
    ws, created, skip = begin_ensure_worksheet(spreadsheet, SYSTEM_MAINT_SHEET_TITLE)
    if skip:
        return ws, created

    cols = list(SYSTEM_MAINT_COLUMNS)
    ws = _worksheet_or_none(spreadsheet, SYSTEM_MAINT_SHEET_TITLE)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=SYSTEM_MAINT_SHEET_TITLE, rows=200, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, SYSTEM_MAINT_SHEET_TITLE, ws)
    return ws, created


def _system_maint_sort_key(record):
    """Sort by entry date, then timestamp, so same-second saves still stay ordered."""
    entry = parse_equipment_date(record.get("Date"))
    if entry is not None:
        entry_dt = datetime(entry.year, entry.month, entry.day)
    else:
        entry_dt = datetime.min
    text_value = _cell(record.get("Timestamp"))
    stamp_dt = datetime.min
    if text_value:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
            try:
                stamp_dt = datetime.strptime(text_value, fmt)
                break
            except ValueError:
                continue
        else:
            stamp = parse_equipment_date(text_value[:10])
            if stamp is not None:
                stamp_dt = datetime(stamp.year, stamp.month, stamp.day)
    return (entry_dt, stamp_dt)


def load_system_maint_records(spreadsheet=None, aircraft_id=None):
    records = load_records_with_ensure(SYSTEM_MAINT_SHEET_TITLE, SYSTEM_MAINT_COLUMNS, ensure_system_maint_worksheet, spreadsheet)
    if aircraft_id:
        wanted = _cell(aircraft_id)
        records = [r for r in records if _cell(r.get("Aircraft")) == wanted]
    return records


def build_system_maint_record(aircraft_id, entry_date, hobbs, system, work_done, initials, when=None):
    aircraft_id = _cell(aircraft_id)
    if not aircraft_id:
        raise ValueError("Aircraft is required")
    date_text = format_equipment_date(entry_date)
    if not date_text:
        raise ValueError("Date is required")
    system = _cell(system)
    if not system:
        raise ValueError("System is required")
    work_done = _cell(work_done)
    if not work_done:
        raise ValueError("Work done is required")
    initials = _cell(initials)
    if not initials:
        raise ValueError("Initials are required")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Aircraft": aircraft_id,
        "Date": date_text,
        "Hobbs": format_hobbs(hobbs),
        "System": system,
        "Work Done": work_done,
        "Initials": initials,
    }


def save_system_maint_record(record, spreadsheet=None):
    """Append one system maintenance entry to the System Maint tab only."""
    ws, _created = ensure_system_maint_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("System Maint worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(SYSTEM_MAINT_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (System Maint)"


def clear_system_maint_widgets(aircraft_id):
    aid = _cell(aircraft_id)
    if not aid:
        return
    for suffix in ("date", "hobbs", "system", "work", "initials"):
        st.session_state.pop("sysmaint_" + suffix + "_" + aid, None)


def show_system_maint_page(aircraft_id, spreadsheet=None):
    """Phone-friendly System Maintenance log for one aircraft, with past entries."""
    aid = _cell(aircraft_id)
    st.title("Aircraft")
    st.subheader(DOM_ACTION_SYSTEM_MAINT + " — " + aid)
    if st.button("Back", key="dom_sysmaint_back", use_container_width=True):
        clear_system_maint_widgets(aid)
        st.session_state.dom_system_maint_aircraft = None
        st.rerun()

    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        spreadsheet = spreadsheet or _gsheets_spreadsheet()
        history = load_system_maint_records(spreadsheet, aircraft_id=aid)
    except Exception as exc:
        st.error("Could not load system maintenance: " + friendly_sheets_error_message(exc))
        return

    if st.session_state.get("system_maint_saved"):
        st.success(st.session_state.pop("system_maint_saved"))

    def _init(key, value):
        if key not in st.session_state:
            st.session_state[key] = value

    _init("sysmaint_date_" + aid, today)
    st.date_input("Date", format="YYYY-MM-DD", key="sysmaint_date_" + aid)
    _init("sysmaint_hobbs_" + aid, "")
    st.text_input("Hobbs", key="sysmaint_hobbs_" + aid)
    _init("sysmaint_system_" + aid, "")
    st.text_input("System", key="sysmaint_system_" + aid)
    _init("sysmaint_work_" + aid, "")
    st.text_area("Work Done", key="sysmaint_work_" + aid)
    _init("sysmaint_initials_" + aid, "")
    st.text_input("Initials", key="sysmaint_initials_" + aid)

    if st.button("Save", type="primary", key="sysmaint_save_" + aid, use_container_width=True):
        missing = []
        if not format_equipment_date(st.session_state.get("sysmaint_date_" + aid)):
            missing.append("Date is required")
        if not _cell(st.session_state.get("sysmaint_system_" + aid)):
            missing.append("System is required")
        if not _cell(st.session_state.get("sysmaint_work_" + aid)):
            missing.append("Work done is required")
        if not _cell(st.session_state.get("sysmaint_initials_" + aid)):
            missing.append("Initials are required")
        if missing:
            for message in missing:
                st.error(message)
        else:
            try:
                record = build_system_maint_record(
                    aid,
                    st.session_state.get("sysmaint_date_" + aid),
                    st.session_state.get("sysmaint_hobbs_" + aid),
                    st.session_state.get("sysmaint_system_" + aid),
                    st.session_state.get("sysmaint_work_" + aid),
                    st.session_state.get("sysmaint_initials_" + aid),
                )
                save_system_maint_record(record, spreadsheet=spreadsheet)
            except ValueError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Could not save system maintenance: {exc}")
            else:
                clear_system_maint_widgets(aid)
                st.session_state.system_maint_saved = "Saved System Maintenance entry for " + aid + "."
                st.rerun()

    st.markdown("---")
    st.subheader("Past entries")
    if not history:
        st.info("No system maintenance entries recorded for this aircraft.")
        return
    for item in sorted(history, key=_system_maint_sort_key, reverse=True):
        entry_date = _cell(item.get("Date")) or "Entry"
        title = entry_date
        if _cell(item.get("Hobbs")):
            title = title + " — Hobbs " + _cell(item.get("Hobbs"))
        system = _cell(item.get("System"))
        if system:
            title = title + " — " + system
        with st.expander(title):
            lines = [
                ("Date", item.get("Date")),
                ("Hobbs", item.get("Hobbs")),
                ("System", item.get("System")),
                ("Work Done", item.get("Work Done")),
                ("Initials", item.get("Initials")),
            ]
            for label, raw in lines:
                st.markdown("**" + label + ":** " + (_cell(raw) if _cell(raw) else "—"))


def show_dom_annual_panel(aircraft_id):
    """Open the Annual/100 Hr form when a profile exists; otherwise a placeholder."""
    profile = aircraft_maint_profile(aircraft_id)
    if profile and grease_offsets_for(profile):
        show_n480ml_annual_page(profile)
        return
    if profile:
        show_aircraft_annual_page(aircraft_id, profile)
        return
    st.title("Aircraft")
    st.subheader(DOM_ACTION_ANNUAL + " — " + _cell(aircraft_id))
    st.info("Coming soon - Ron to define contents")
    if st.button("Back", key="dom_annual_back", use_container_width=True):
        st.session_state.dom_annual_aircraft = None
        st.rerun()


def _render_aircraft_squawks(aircraft_id, records, spreadsheet):
    aircraft_squawks.render_ship(
        aircraft_id,
        records,
        spreadsheet,
        reporters=REPORTERS,
        save=lambda record, book: _save_aircraft_squawk(record, book),
    )


def show_dom_page():
    """Phone-friendly DOM list: one section per aircraft, actions stacked underneath."""
    selected = _cell(st.session_state.get("dom_annual_aircraft"))
    if selected:
        show_dom_annual_panel(selected)
        return
    selected_sys = _cell(st.session_state.get("dom_system_maint_aircraft"))
    if selected_sys:
        show_system_maint_page(selected_sys)
        return
    st.title("Aircraft")
    spreadsheet = None
    squawk_records = []
    squawk_note = ""
    try:
        spreadsheet = _gsheets_spreadsheet()
        statuses = dom_annual_statuses(spreadsheet)
    except Exception:
        statuses = None
        if spreadsheet is None:
            squawk_note = "Could not load squawks."
    if spreadsheet is not None:
        try:
            squawk_records = load_records_readonly(
                aircraft_squawks.SHEET_TITLE, aircraft_squawks.COLUMNS, spreadsheet=spreadsheet,
            )
        except Exception:
            squawk_note = "Could not load squawks."
    notice = st.session_state.pop("aircraft_squawk_saved", None)
    if notice:
        st.success(notice)
    shown = set()
    for aircraft in DOM_AIRCRAFT:
        aid = _cell(aircraft.get("id") or aircraft.get("name"))
        if not aid:
            continue
        shown.add(aid)
        name = _cell(aircraft.get("name")) or aid
        st.markdown("**" + name + "**")
        if statuses is None:
            button_label = DOM_ACTION_ANNUAL
        else:
            button_label = aircraft_annual_button_label(statuses.get(aid))
        if st.button(button_label, key="dom_annual_" + aid, use_container_width=True, type="primary"):
            st.session_state.dom_annual_aircraft = aid
            st.rerun()
        if st.button(DOM_ACTION_SYSTEM_MAINT, key="dom_sysmaint_" + aid, use_container_width=True):
            st.session_state.dom_system_maint_aircraft = aid
            st.rerun()
        if aid in aircraft_squawks.AIRCRAFT and spreadsheet is not None:
            _render_aircraft_squawks(aid, squawk_records, spreadsheet)
    for aid in aircraft_squawks.AIRCRAFT:
        if aid in shown or spreadsheet is None:
            continue
        st.markdown("**" + aid + "**")
        _render_aircraft_squawks(aid, squawk_records, spreadsheet)
    if squawk_note:
        st.caption(squawk_note)
    if statuses is not None:
        apply_dom_annual_button_styles(statuses)


def clear_equipment_edit_widgets(unit_id):
    """Drop edit-form widget state so the next open starts from the sheet row."""
    unit_id = _cell(unit_id)
    if not unit_id:
        return
    for suffix in (
        "type", "active", "year", "make", "vin", "plate", "notes",
        "reg", "annual", "tonnage_applies", "tonnage_expire",
    ):
        st.session_state.pop(f"edit_{suffix}_{unit_id}", None)


def show_equipment_edit_form(unit, spreadsheet):
    """Phone-friendly editor for one unit. Unit ID and Name stay read-only."""
    unit_id = _cell(unit.get("Unit ID"))
    name = _cell(unit.get("Name")) or unit_id
    st.markdown("**Unit ID:** " + (unit_id if unit_id else "—"))
    st.markdown("**Name:** " + (name if name else "—"))

    def _init(key, value):
        if key not in st.session_state:
            st.session_state[key] = value

    blank_type = "—"
    type_options = [blank_type] + [t for t in EQUIPMENT_TYPES]
    current_type = _cell(unit.get("Type"))
    if current_type and current_type not in type_options:
        type_options = [current_type] + type_options
    _init(f"edit_type_{unit_id}", current_type if current_type else blank_type)
    st.selectbox("Type", type_options, key=f"edit_type_{unit_id}")

    _init(f"edit_active_{unit_id}", "Yes" if is_active_equipment(unit) else "No")
    st.selectbox("Active", ["Yes", "No"], key=f"edit_active_{unit_id}")

    _init(f"edit_year_{unit_id}", _cell(unit.get("Year")))
    st.text_input("Year", key=f"edit_year_{unit_id}")
    _init(f"edit_make_{unit_id}", _cell(unit.get("Make/Model")))
    st.text_input("Make/Model", key=f"edit_make_{unit_id}")
    _init(f"edit_vin_{unit_id}", _cell(unit.get("VIN/Serial")))
    st.text_input("VIN/Serial", key=f"edit_vin_{unit_id}")
    _init(f"edit_plate_{unit_id}", _cell(unit.get("Plate/N-number")))
    st.text_input("Plate/N-number", key=f"edit_plate_{unit_id}")
    _init(f"edit_notes_{unit_id}", _cell(unit.get("Notes")))
    st.text_area("Notes", key=f"edit_notes_{unit_id}")

    _init(f"edit_reg_{unit_id}", parse_equipment_date(unit.get(REGISTRATION_EXPIRE_COL)))
    st.date_input("Registration Expire Date", format="YYYY-MM-DD", key=f"edit_reg_{unit_id}")
    _init(f"edit_annual_{unit_id}", parse_equipment_date(unit.get(ANNUAL_MAINT_COL)))
    st.date_input("Annual Maint Date", format="YYYY-MM-DD", key=f"edit_annual_{unit_id}")

    # Read the widget first so a toggle immediately shows or hides the expire date.
    _init(f"edit_tonnage_applies_{unit_id}", "Yes" if tonnage_applies(unit) else "No")
    applies_choice = st.selectbox(
        "Tonnage Applies",
        ["Yes", "No"],
        key=f"edit_tonnage_applies_{unit_id}",
    )
    if applies_choice == "Yes":
        _init(f"edit_tonnage_expire_{unit_id}", parse_equipment_date(unit.get(TONNAGE_EXPIRE_COL)))
        st.date_input("Tonnage Wt Expire Date", format="YYYY-MM-DD", key=f"edit_tonnage_expire_{unit_id}")

    cancel_col, save_col = st.columns(2)
    with cancel_col:
        if st.button("Cancel", key=f"equip_edit_cancel_{unit_id}", use_container_width=True):
            clear_equipment_edit_widgets(unit_id)
            st.session_state.edit_unit_id = None
            st.rerun()
    with save_col:
        if st.button("Save", type="primary", key=f"equip_edit_save_{unit_id}", use_container_width=True):
            fields = {
                "Type": ("" if st.session_state.get(f"edit_type_{unit_id}", "") == "—" else st.session_state.get(f"edit_type_{unit_id}", "")),
                "Active": st.session_state.get(f"edit_active_{unit_id}", ""),
                "Year": st.session_state.get(f"edit_year_{unit_id}", ""),
                "Make/Model": st.session_state.get(f"edit_make_{unit_id}", ""),
                "VIN/Serial": st.session_state.get(f"edit_vin_{unit_id}", ""),
                "Plate/N-number": st.session_state.get(f"edit_plate_{unit_id}", ""),
                "Notes": st.session_state.get(f"edit_notes_{unit_id}", ""),
                REGISTRATION_EXPIRE_COL: st.session_state.get(f"edit_reg_{unit_id}"),
                ANNUAL_MAINT_COL: st.session_state.get(f"edit_annual_{unit_id}"),
                TONNAGE_APPLIES_COL: st.session_state.get(f"edit_tonnage_applies_{unit_id}", ""),
            }
            if _cell(fields[TONNAGE_APPLIES_COL]).lower() in {"yes", "y", "true", "1"}:
                fields[TONNAGE_EXPIRE_COL] = st.session_state.get(f"edit_tonnage_expire_{unit_id}")
            try:
                update_equipment_record(unit_id, fields, spreadsheet=spreadsheet)
            except Exception as exc:
                st.error(f"Could not save equipment updates: {exc}")
                return
            clear_equipment_edit_widgets(unit_id)
            st.session_state.edit_unit_id = None
            if _cell(fields.get("Active")).lower() in {"no", "n", "false", "0", "inactive"}:
                st.session_state.info_unit_id = None
                st.session_state.equipment_saved = (
                    "Saved updates for " + name + ". It is now inactive and hidden from this list."
                )
            else:
                st.session_state.equipment_saved = "Saved updates for " + name + "."
            st.rerun()


def show_equipment_info(unit, squawks, spreadsheet=None):
    """Details from the Equipment tab plus this unit's squawk history. Blank fields stay blank."""
    name = _cell(unit.get("Name")) or _cell(unit.get("Unit ID"))
    unit_id = _cell(unit.get("Unit ID"))
    st.markdown("---")
    st.subheader("Info — " + name)
    editing = st.session_state.get("edit_unit_id") == unit_id
    if not editing:
        if st.button("Edit", key=f"equip_edit_btn_{unit_id}", use_container_width=True):
            st.session_state.edit_unit_id = unit_id
            st.rerun()
        today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
        for col in EQUIPMENT_COLUMNS:
            if col == TONNAGE_APPLIES_COL:
                continue
            if col == TONNAGE_EXPIRE_COL and not tonnage_applies(unit):
                continue
            if col == REGISTRATION_EXPIRE_COL:
                _kind, markup = date_status_markup(col, unit.get(col), registration_due_date(unit), today)
                st.markdown(markup, unsafe_allow_html=True)
                continue
            if col == ANNUAL_MAINT_COL:
                _kind, markup = date_status_markup(
                    col, unit.get(col), annual_maint_due_date(unit), today, due_note=True
                )
                st.markdown(markup, unsafe_allow_html=True)
                continue
            if col == TONNAGE_EXPIRE_COL:
                _kind, markup = date_status_markup(col, unit.get(col), tonnage_due_date(unit), today)
                st.markdown(markup, unsafe_allow_html=True)
                continue
            value = _cell(unit.get(col))
            st.markdown("**" + col + ":** " + (value if value else "—"))
    else:
        show_equipment_edit_form(unit, spreadsheet)
    history = list(reversed(squawks_for(unit.get("Unit ID"), squawks)))
    st.markdown("**Squawk history**")
    if not history:
        st.info("No squawks recorded for this unit.")
    else:
        for item in history:
            status = _cell(item.get("Status")) or STATUS_OPEN
            shown_risk = equipment_squawk_risk(item) or _cell(item.get("Severity"))
            line = (
                "**" + _cell(item.get("Timestamp")) + "** — " + status
                + " — " + shown_risk
                + ((" — " + _cell(item.get("Category"))) if _cell(item.get("Category")) else "")
            )
            st.markdown(line)
            if _cell(item.get("Description")):
                st.markdown(_cell(item.get("Description")))
            extras = []
            if _cell(item.get("Reported By")):
                extras.append("Reported by " + _cell(item.get("Reported By")))
            if _cell(item.get("Odometer/Hours")):
                extras.append("Odometer/Hours " + _cell(item.get("Odometer/Hours")))
            if _cell(item.get("Resolved Date")) or _cell(item.get("Resolved By")):
                extras.append(
                    "Resolved " + " ".join(
                        part for part in [_cell(item.get("Resolved Date")), _cell(item.get("Resolved By"))] if part
                    )
                )
            if _cell(item.get("Notes")):
                extras.append("Notes: " + _cell(item.get("Notes")))
            if extras:
                st.caption(" · ".join(extras))
    st.markdown("---")



def unit_has_ifta(unit):
    """True when this equipment unit should show an IFTA button."""
    wanted = {_cell(item) for item in IFTA_UNITS}
    if isinstance(unit, dict):
        return _cell(unit.get("Unit ID")) in wanted or _cell(unit.get("Name")) in wanted
    return _cell(unit) in wanted


def ifta_jurisdiction_label(code):
    code = _cell(code).upper()
    for item_code, name in IFTA_JURISDICTIONS:
        if item_code == code:
            return item_code + " — " + name
    return _cell(code)


def ifta_jurisdiction_options():
    return [ifta_jurisdiction_label(code) for code, _name in IFTA_JURISDICTIONS]


def parse_ifta_jurisdiction(value):
    """Accept a code, 'WA — Washington', or a full name; store the two-letter code."""
    text_value = _cell(value)
    if not text_value:
        return ""
    if "—" in text_value:
        text_value = text_value.split("—", 1)[0].strip()
    elif "-" in text_value and len(text_value.split("-", 1)[0].strip()) <= 3:
        maybe = text_value.split("-", 1)[0].strip()
        if maybe.isalpha() and len(maybe) <= 3:
            text_value = maybe
    upper = text_value.upper()
    for code, name in IFTA_JURISDICTIONS:
        if upper == code or text_value.lower() == name.lower():
            return code
    if len(upper) <= 3 and upper.isalpha():
        return upper
    return _cell(value)


def parse_ifta_number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text_value = _cell(value).replace(",", "").replace("$", "")
    if not text_value:
        return None
    try:
        return float(text_value)
    except ValueError:
        return None


def format_ifta_number(value, places=None):
    number = parse_ifta_number(value)
    if number is None:
        return ""
    if places is not None:
        return ("%." + str(int(places)) + "f") % number
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return ("%.4f" % number).rstrip("0").rstrip(".")


def ifta_trip_miles(start_odometer, end_odometer):
    start = parse_ifta_number(start_odometer)
    end = parse_ifta_number(end_odometer)
    if start is None or end is None:
        return None
    return end - start


def ifta_fuel_amounts(gallons, price_per_gal, total_cost):
    """Fill a blank Price/Gal or Total Cost when the other amount and gallons are known."""
    gallons_n = parse_ifta_number(gallons)
    price_n = parse_ifta_number(price_per_gal)
    total_n = parse_ifta_number(total_cost)
    if gallons_n is not None and price_n is not None and total_n is None:
        total_n = gallons_n * price_n
    elif gallons_n is not None and total_n is not None and price_n is None and gallons_n != 0:
        price_n = total_n / gallons_n
    return gallons_n, price_n, total_n


def ifta_quarter_range(year, quarter):
    from datetime import date, timedelta
    year = int(year)
    quarter = int(quarter)
    start_month = (quarter - 1) * 3 + 1
    start = date(year, start_month, 1)
    if quarter == 4:
        end = date(year, 12, 31)
    else:
        end = date(year, start_month + 3, 1) - timedelta(days=1)
    return start, end


def ifta_in_quarter(record, year, quarter):
    entry = parse_equipment_date((record or {}).get("Date"))
    if entry is None:
        return False
    start, end = ifta_quarter_range(year, quarter)
    return start <= entry <= end


def _ensure_ifta_worksheet(spreadsheet, title, columns):
    """Create an IFTA tab with a header when it is missing. Never alter an existing header."""
    ws, created, skip = begin_ensure_worksheet(spreadsheet, title)
    if skip:
        return ws, created

    cols = list(columns)
    ws = _worksheet_or_none(spreadsheet, title)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=title, rows=400, cols=max(len(cols), 8))
        ws.append_row(cols, value_input_option="RAW")
        created = True
    else:
        header = [_cell(c) for c in sheet_row_values(ws, 1)]
        if not header:
            ws.append_row(cols, value_input_option="RAW")
            created = True
    finish_ensure_worksheet(spreadsheet, title, ws)
    return ws, created


def ensure_ifta_trips_worksheet(spreadsheet):
    return _ensure_ifta_worksheet(spreadsheet, IFTA_TRIPS_SHEET_TITLE, IFTA_TRIPS_COLUMNS)


def ensure_ifta_fuel_worksheet(spreadsheet):
    return _ensure_ifta_worksheet(spreadsheet, IFTA_FUEL_SHEET_TITLE, IFTA_FUEL_COLUMNS)


def format_ifta_have_receipt(value):
    """Store Yes if they have a receipt, otherwise No."""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    text = _cell(value).strip()
    if not text:
        return "No"
    if text.lower() in {"no", "n", "false", "0", "✗", "x"}:
        return "No"
    # "Yes", "✓", or a leftover receipt number from before the checkbox.
    return "Yes"


def ifta_have_receipt_checked(value):
    return format_ifta_have_receipt(value) == "Yes"


def ifta_have_receipt_display(value):
    """Show a saved receipt flag as a check or cross."""
    return "✓" if ifta_have_receipt_checked(value) else "✗"


def ifta_receipt_from_record(record):
    if not record:
        return ""
    if IFTA_RECEIPT_COLUMN in record:
        return record.get(IFTA_RECEIPT_COLUMN)
    for key in ("Have Receipt", "Receipt", "Receipt #"):
        if key in record:
            return record.get(key)
    return ""



def load_ifta_trip_records(spreadsheet=None, unit_id=None):
    records = load_records_with_ensure(IFTA_TRIPS_SHEET_TITLE, IFTA_TRIPS_COLUMNS, ensure_ifta_trips_worksheet, spreadsheet)
    if unit_id:
        wanted = _cell(unit_id)
        records = [r for r in records if _cell(r.get("Unit")) == wanted]
    return records


def load_ifta_fuel_records(spreadsheet=None, unit_id=None):
    records = load_records_with_ensure(IFTA_FUEL_SHEET_TITLE, IFTA_FUEL_COLUMNS, ensure_ifta_fuel_worksheet, spreadsheet)
    if unit_id:
        wanted = _cell(unit_id)
        records = [r for r in records if _cell(r.get("Unit")) == wanted]
    return records


def _ifta_row_sort_key(record):
    entry = parse_equipment_date((record or {}).get("Date"))
    stamp = _cell((record or {}).get("Timestamp"))
    stamp_dt = datetime.min
    if stamp:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
            try:
                stamp_dt = datetime.strptime(stamp, fmt)
                break
            except ValueError:
                continue
    entry_dt = datetime(entry.year, entry.month, entry.day) if entry is not None else datetime.min
    return (entry_dt, stamp_dt)


def build_ifta_trip_record(entry_date, unit_id, driver, jurisdiction, start_odometer, end_odometer, notes, when=None):
    miles = ifta_trip_miles(start_odometer, end_odometer)
    if miles is None:
        raise ValueError("Start and End Odometer are required")
    if miles < 0:
        raise ValueError("Miles must be 0 or greater (End Odometer cannot be less than Start Odometer)")
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Date": format_equipment_date(entry_date),
        "Unit": _cell(unit_id),
        "Driver": _cell(driver),
        "Jurisdiction": parse_ifta_jurisdiction(jurisdiction) or IFTA_DEFAULT_JURISDICTION,
        "Start Odometer": format_ifta_number(start_odometer),
        "End Odometer": format_ifta_number(end_odometer),
        "Miles": format_ifta_number(miles),
        "Notes": _cell(notes),
    }


def build_ifta_fuel_record(entry_date, unit_id, jurisdiction, gallons, price_per_gal, total_cost, vendor, receipt, notes, when=None):
    gallons_n = parse_ifta_number(gallons)
    if gallons_n is None or gallons_n < 0:
        raise ValueError("Gallons is required and must be 0 or greater")
    gallons_n, price_n, total_n = ifta_fuel_amounts(gallons, price_per_gal, total_cost)
    when = when or datetime.now(ZoneInfo("America/Los_Angeles"))
    return {
        "Timestamp": when.strftime("%Y-%m-%d %H:%M:%S"),
        "Date": format_equipment_date(entry_date),
        "Unit": _cell(unit_id),
        "Jurisdiction": parse_ifta_jurisdiction(jurisdiction) or IFTA_DEFAULT_JURISDICTION,
        "Gallons": format_ifta_number(gallons_n, 3),
        "Price/Gal": format_ifta_number(price_n, 3) if price_n is not None else "",
        "Total Cost": format_ifta_number(total_n, 2) if total_n is not None else "",
        "Vendor/Location": _cell(vendor),
        IFTA_RECEIPT_COLUMN: format_ifta_have_receipt(receipt),
        "Notes": _cell(notes),
    }


def save_ifta_trip_record(record, spreadsheet=None):
    ws, _created = ensure_ifta_trips_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("IFTA Trips worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(IFTA_TRIPS_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (IFTA Trips)"


def save_ifta_fuel_record(record, spreadsheet=None):
    ws, _created = ensure_ifta_fuel_worksheet(spreadsheet or _gsheets_spreadsheet())
    header = [_cell(c) for c in sheet_row_values(ws, 1)]
    if not header:
        raise RuntimeError("IFTA Fuel worksheet has no header")
    ws.append_row([str(record.get(c, "")) for c in header], value_input_option="RAW")
    clear_sheet_records_cache(IFTA_FUEL_SHEET_TITLE, spreadsheet=spreadsheet)
    return "Google Sheets (IFTA Fuel)"


def ifta_mpg(miles, gallons):
    miles_n = parse_ifta_number(miles) or 0
    gallons_n = parse_ifta_number(gallons) or 0
    if gallons_n <= 0:
        return None
    return miles_n / gallons_n


def build_ifta_quarterly_summary(trips, fuel, year, quarter, unit_id=None):
    """Miles and gallons by jurisdiction, unit totals, fleet totals, and overall MPG."""
    year = int(year)
    quarter = int(quarter)
    start, end = ifta_quarter_range(year, quarter)
    trip_rows = [r for r in (trips or []) if ifta_in_quarter(r, year, quarter)]
    fuel_rows = [r for r in (fuel or []) if ifta_in_quarter(r, year, quarter)]
    wanted = _cell(unit_id)

    def _accumulate(rows, field, unit_filter=None):
        totals = {}
        for record in rows:
            if unit_filter and _cell(record.get("Unit")) != unit_filter:
                continue
            code = parse_ifta_jurisdiction(record.get("Jurisdiction")) or "—"
            totals[code] = totals.get(code, 0) + (parse_ifta_number(record.get(field)) or 0)
        return totals

    fleet_miles = _accumulate(trip_rows, "Miles")
    fleet_gallons = _accumulate(fuel_rows, "Gallons")
    unit_miles = _accumulate(trip_rows, "Miles", wanted) if wanted else dict(fleet_miles)
    unit_gallons = _accumulate(fuel_rows, "Gallons", wanted) if wanted else dict(fleet_gallons)

    def _rows(miles_map, gallons_map):
        codes = sorted(set(miles_map) | set(gallons_map), key=lambda code: (code == "—", code))
        rows = []
        total_miles = 0
        total_gallons = 0
        for code in codes:
            miles_n = miles_map.get(code, 0)
            gallons_n = gallons_map.get(code, 0)
            total_miles += miles_n
            total_gallons += gallons_n
            rows.append({
                "Jurisdiction": code,
                "Jurisdiction Label": ifta_jurisdiction_label(code) if code != "—" else "—",
                "Miles": miles_n,
                "Gallons": gallons_n,
                "MPG": ifta_mpg(miles_n, gallons_n),
            })
        return rows, total_miles, total_gallons, ifta_mpg(total_miles, total_gallons)

    unit_rows, unit_total_miles, unit_total_gallons, unit_mpg = _rows(unit_miles, unit_gallons)
    fleet_rows, fleet_total_miles, fleet_total_gallons, fleet_mpg = _rows(fleet_miles, fleet_gallons)
    units = sorted({_cell(r.get("Unit")) for r in trip_rows + fuel_rows if _cell(r.get("Unit"))})
    return {
        "year": year,
        "quarter": quarter,
        "start": start,
        "end": end,
        "unit_id": wanted,
        "units": units,
        "unit_rows": unit_rows,
        "unit_total_miles": unit_total_miles,
        "unit_total_gallons": unit_total_gallons,
        "unit_mpg": unit_mpg,
        "fleet_rows": fleet_rows,
        "fleet_total_miles": fleet_total_miles,
        "fleet_total_gallons": fleet_total_gallons,
        "fleet_mpg": fleet_mpg,
    }


def build_ifta_summary_csv(summary):
    import csv
    from io import StringIO
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Year", "Quarter", "Scope", "Unit", "Jurisdiction", "Miles", "Gallons", "MPG"])
    year = summary.get("year")
    quarter = "Q" + str(summary.get("quarter"))
    unit_id = _cell(summary.get("unit_id")) or "—"

    def _emit(scope, unit_name, rows, total_miles, total_gallons, mpg):
        for row in rows:
            writer.writerow([
                year, quarter, scope, unit_name, row["Jurisdiction"],
                format_ifta_number(row["Miles"], 1),
                format_ifta_number(row["Gallons"], 3),
                format_ifta_number(row["MPG"], 2) if row["MPG"] is not None else "",
            ])
        writer.writerow([
            year, quarter, scope, unit_name, "TOTAL",
            format_ifta_number(total_miles, 1),
            format_ifta_number(total_gallons, 3),
            format_ifta_number(mpg, 2) if mpg is not None else "",
        ])

    _emit("Unit", unit_id, summary.get("unit_rows") or [], summary.get("unit_total_miles"), summary.get("unit_total_gallons"), summary.get("unit_mpg"))
    _emit("Fleet", "Fleet", summary.get("fleet_rows") or [], summary.get("fleet_total_miles"), summary.get("fleet_total_gallons"), summary.get("fleet_mpg"))
    return buf.getvalue()


def ifta_summary_pdf_filename(summary):
    year = str(summary.get("year") or "")
    quarter = "Q" + str(summary.get("quarter") or "")
    unit_id = _cell(summary.get("unit_id"))
    bits = ["CVH_IFTA"]
    if unit_id:
        bits.append(unit_id)
    bits.append(quarter)
    bits.append(year)
    return "_".join(bits) + ".pdf"


def build_ifta_summary_pdf(summary, logo_path=None):
    """One-page letter PDF of an IFTA quarterly summary, in the flag-logo report style."""
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    def _esc(value):
        text = _cell(value)
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    logo_path = logo_path if logo_path is not None else safety_meeting_report_logo_path()
    buf = BytesIO()
    title = "IFTA Quarterly Summary"
    doc = SimpleDocTemplate(
        buf, pagesize=letter,
        leftMargin=0.7 * inch, rightMargin=0.7 * inch,
        topMargin=0.55 * inch, bottomMargin=0.55 * inch,
        title=title, author="Central Valley Helicopters",
    )
    ss = getSampleStyleSheet()
    company = ParagraphStyle("co", parent=ss["Normal"], fontSize=9, leading=11, alignment=TA_LEFT, textColor=colors.HexColor("#222222"))
    company_sm = ParagraphStyle("cosm", parent=company, fontSize=8, leading=10, textColor=colors.HexColor("#333333"))
    title_style = ParagraphStyle("t", parent=ss["Title"], fontSize=15, leading=18, spaceAfter=2, spaceBefore=4, alignment=TA_LEFT)
    heading = ParagraphStyle("h", parent=ss["Heading2"], fontSize=11, leading=14, spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("n", parent=ss["Normal"], fontSize=9, leading=12)
    small = ParagraphStyle("c", parent=body, fontSize=8.5, leading=11)
    story = []
    logo_flow = None
    if logo_path:
        try:
            logo_flow = Image(logo_path, width=1.25 * inch, height=1.25 * inch * 214 / 320)
        except Exception:
            logo_flow = None
    company_lines = [
        Paragraph("<b>Cline Air Services LLC dba Central Valley Helicopters</b>", company),
        Paragraph("891 Prater Rd, Ellensburg, WA 98926", company_sm),
        Paragraph("Phone: (509) 968-9300", company_sm),
        Paragraph("Email: cvh@centralvalleyheli.com", company_sm),
    ]
    company_block = Table([[line] for line in company_lines], colWidths=[5.8 * inch])
    company_block.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    if logo_flow is not None:
        head = Table([[logo_flow, company_block]], colWidths=[1.4 * inch, 5.8 * inch])
        head.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(head)
    else:
        for line in company_lines:
            story.append(line)
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"), spaceBefore=2, spaceAfter=8))
    story.append(Paragraph(title, title_style))
    quarter = "Q" + str(summary.get("quarter"))
    start = format_equipment_date(summary.get("start"))
    end = format_equipment_date(summary.get("end"))
    unit_id = _cell(summary.get("unit_id")) or "—"
    story.append(Paragraph("<b>Period:</b> " + _esc(quarter + " " + str(summary.get("year")) + "  (" + start + " to " + end + ")"), body))
    story.append(Paragraph("<b>Unit:</b> " + _esc(unit_id), body))
    if summary.get("units"):
        story.append(Paragraph("<b>Fleet units in this quarter:</b> " + _esc(", ".join(summary.get("units"))), body))

    def _mpg(value):
        return format_ifta_number(value, 2) if value is not None else "—"

    def _table(title_text, rows, total_miles, total_gallons, mpg):
        story.append(Paragraph(title_text, heading))
        data = [[
            Paragraph("<b>Jurisdiction</b>", small),
            Paragraph("<b>Miles</b>", small),
            Paragraph("<b>Gallons</b>", small),
            Paragraph("<b>MPG</b>", small),
        ]]
        for row in rows:
            data.append([
                Paragraph(_esc(row.get("Jurisdiction Label") or row.get("Jurisdiction")), small),
                Paragraph(_esc(format_ifta_number(row.get("Miles"), 1)), small),
                Paragraph(_esc(format_ifta_number(row.get("Gallons"), 3)), small),
                Paragraph(_esc(_mpg(row.get("MPG"))), small),
            ])
        data.append([
            Paragraph("<b>Total</b>", small),
            Paragraph("<b>" + _esc(format_ifta_number(total_miles, 1)) + "</b>", small),
            Paragraph("<b>" + _esc(format_ifta_number(total_gallons, 3)) + "</b>", small),
            Paragraph("<b>" + _esc(_mpg(mpg)) + "</b>", small),
        ])
        table = Table(data, colWidths=[2.8 * inch, 1.4 * inch, 1.4 * inch, 1.4 * inch])
        table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F3F4F6")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ]))
        story.append(table)

    _table("Unit miles and fuel", summary.get("unit_rows") or [], summary.get("unit_total_miles"), summary.get("unit_total_gallons"), summary.get("unit_mpg"))
    _table("Fleet totals", summary.get("fleet_rows") or [], summary.get("fleet_total_miles"), summary.get("fleet_total_gallons"), summary.get("fleet_mpg"))
    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>Overall fleet MPG:</b> " + _esc(_mpg(summary.get("fleet_mpg"))), body))
    doc.build(story)
    return buf.getvalue()


def show_ifta_page(unit, spreadsheet):
    """Phone-friendly IFTA trip, fuel, and quarterly summary page for one unit."""
    unit_id = _cell(unit.get("Unit ID")) or _cell(unit.get("Name"))
    name = _cell(unit.get("Name")) or unit_id
    st.title("IFTA")
    st.subheader(name)
    st.caption("Trip miles and fuel purchases are saved to the IFTA Trips and IFTA Fuel tabs.")
    if st.button("Back", key="ifta_back", use_container_width=True):
        st.session_state.ifta_unit_id = None
        st.rerun()

    if st.session_state.get("ifta_trip_saved"):
        st.success(st.session_state.pop("ifta_trip_saved"))
    if st.session_state.get("ifta_fuel_saved"):
        st.success(st.session_state.pop("ifta_fuel_saved"))

    try:
        trips = load_ifta_trip_records(spreadsheet)
        fuel = load_ifta_fuel_records(spreadsheet)
    except Exception as exc:
        st.error("Could not load IFTA records: " + friendly_sheets_error_message(exc))
        return

    if "ifta_view" not in st.session_state:
        st.session_state.ifta_view = IFTA_VIEW_TRIPS
    st.radio("IFTA section", [IFTA_VIEW_TRIPS, IFTA_VIEW_FUEL, IFTA_VIEW_SUMMARY], horizontal=False, key="ifta_view")
    view = st.session_state.ifta_view
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    jurisdiction_options = ifta_jurisdiction_options()
    default_label = ifta_jurisdiction_label(IFTA_DEFAULT_JURISDICTION)

    if view == IFTA_VIEW_TRIPS:
        _show_ifta_trips_form(unit_id, trips, spreadsheet, today, jurisdiction_options, default_label)
    elif view == IFTA_VIEW_FUEL:
        _show_ifta_fuel_form(unit_id, fuel, spreadsheet, today, jurisdiction_options, default_label)
    else:
        _show_ifta_summary(unit_id, trips, fuel, today)


def _show_ifta_trips_form(unit_id, trips, spreadsheet, today, jurisdiction_options, default_label):
    unit_trips = [r for r in trips if _cell(r.get("Unit")) == unit_id]
    latest = sorted(unit_trips, key=_ifta_row_sort_key, reverse=True)
    last_end = _cell(latest[0].get("End Odometer")) if latest else ""
    gen = int(st.session_state.get("ifta_trip_gen_" + unit_id) or 0)
    prefix = "ifta_trip_" + unit_id + "_" + str(gen) + "_"
    st.markdown("**New trip**")
    st.date_input("Date", value=today, format="YYYY-MM-DD", key=prefix + "date")
    st.markdown("**Unit:** " + unit_id)
    st.selectbox("Driver", list(DRIVERS), key=prefix + "driver")
    default_index = jurisdiction_options.index(default_label) if default_label in jurisdiction_options else 0
    st.selectbox("Jurisdiction", jurisdiction_options, index=default_index, key=prefix + "jurisdiction")
    st.text_input("Start Odometer", value=last_end, key=prefix + "start")
    st.text_input("End Odometer", key=prefix + "end")
    miles = ifta_trip_miles(st.session_state.get(prefix + "start"), st.session_state.get(prefix + "end"))
    if miles is None:
        st.markdown("**Miles:** —")
    elif miles < 0:
        st.markdown("**Miles:** " + format_ifta_number(miles) + "  (must be 0 or greater)")
    else:
        st.markdown("**Miles:** " + format_ifta_number(miles))
    st.text_input("Notes", key=prefix + "notes")
    if st.button("Save trip", type="primary", key=prefix + "save", use_container_width=True):
        try:
            record = build_ifta_trip_record(
                st.session_state.get(prefix + "date"),
                unit_id,
                st.session_state.get(prefix + "driver", ""),
                st.session_state.get(prefix + "jurisdiction"),
                st.session_state.get(prefix + "start"),
                st.session_state.get(prefix + "end"),
                st.session_state.get(prefix + "notes", ""),
            )
            save_ifta_trip_record(record, spreadsheet=spreadsheet)
        except Exception as exc:
            st.error(f"Could not save the IFTA trip: {exc}")
        else:
            st.session_state.ifta_trip_saved = "Saved IFTA trip for " + unit_id + " on " + (record.get("Date") or "today") + "."
            st.session_state["ifta_trip_gen_" + unit_id] = gen + 1
            st.rerun()

    st.markdown("---")
    st.subheader("Trip history")
    if not latest:
        st.info("No trips recorded yet for this unit.")
        return
    for item in latest:
        title = (_cell(item.get("Date")) or "Trip") + " — " + (ifta_jurisdiction_label(item.get("Jurisdiction")) or "—")
        if _cell(item.get("Miles")):
            title = title + "  (" + _cell(item.get("Miles")) + " mi)"
        with st.expander(title):
            st.markdown("**Date:** " + (_cell(item.get("Date")) or "—"))
            st.markdown("**Driver:** " + (_cell(item.get("Driver")) or "—"))
            st.markdown("**Jurisdiction:** " + (ifta_jurisdiction_label(item.get("Jurisdiction")) or "—"))
            st.markdown("**Start Odometer:** " + (_cell(item.get("Start Odometer")) or "—"))
            st.markdown("**End Odometer:** " + (_cell(item.get("End Odometer")) or "—"))
            st.markdown("**Miles:** " + (_cell(item.get("Miles")) or "—"))
            st.markdown("**Notes:** " + (_cell(item.get("Notes")) or "—"))


def _show_ifta_fuel_form(unit_id, fuel, spreadsheet, today, jurisdiction_options, default_label):
    unit_fuel = [r for r in fuel if _cell(r.get("Unit")) == unit_id]
    latest = sorted(unit_fuel, key=_ifta_row_sort_key, reverse=True)
    gen = int(st.session_state.get("ifta_fuel_gen_" + unit_id) or 0)
    prefix = "ifta_fuel_" + unit_id + "_" + str(gen) + "_"
    st.markdown("**New fuel purchase**")
    st.date_input("Date", value=today, format="YYYY-MM-DD", key=prefix + "date")
    st.markdown("**Unit:** " + unit_id)
    default_index = jurisdiction_options.index(default_label) if default_label in jurisdiction_options else 0
    st.selectbox("Jurisdiction", jurisdiction_options, index=default_index, key=prefix + "jurisdiction")
    st.text_input("Gallons", key=prefix + "gallons")
    st.text_input("Price/Gal", key=prefix + "price")
    st.text_input("Total Cost", key=prefix + "total")
    gallons_n, price_n, total_n = ifta_fuel_amounts(
        st.session_state.get(prefix + "gallons"),
        st.session_state.get(prefix + "price"),
        st.session_state.get(prefix + "total"),
    )
    if gallons_n is not None and (price_n is not None or total_n is not None):
        bits = []
        if price_n is not None and not _cell(st.session_state.get(prefix + "price")):
            bits.append("Price/Gal " + format_ifta_number(price_n, 3))
        if total_n is not None and not _cell(st.session_state.get(prefix + "total")):
            bits.append("Total Cost " + format_ifta_number(total_n, 2))
        if bits:
            st.caption("Computed: " + " · ".join(bits))
    st.text_input("Vendor/Location", key=prefix + "vendor")
    st.checkbox("Have receipt", key=prefix + "receipt")
    st.text_input("Notes", key=prefix + "notes")
    if st.button("Save fuel purchase", type="primary", key=prefix + "save", use_container_width=True):
        try:
            record = build_ifta_fuel_record(
                st.session_state.get(prefix + "date"),
                unit_id,
                st.session_state.get(prefix + "jurisdiction"),
                st.session_state.get(prefix + "gallons"),
                st.session_state.get(prefix + "price"),
                st.session_state.get(prefix + "total"),
                st.session_state.get(prefix + "vendor", ""),
                st.session_state.get(prefix + "receipt", ""),
                st.session_state.get(prefix + "notes", ""),
            )
            save_ifta_fuel_record(record, spreadsheet=spreadsheet)
        except Exception as exc:
            st.error(f"Could not save the IFTA fuel purchase: {exc}")
        else:
            st.session_state.ifta_fuel_saved = "Saved IFTA fuel purchase for " + unit_id + " on " + (record.get("Date") or "today") + "."
            st.session_state["ifta_fuel_gen_" + unit_id] = gen + 1
            st.rerun()

    st.markdown("---")
    st.subheader("Fuel history")
    if not latest:
        st.info("No fuel purchases recorded yet for this unit.")
        return
    for item in latest:
        title = (_cell(item.get("Date")) or "Fuel") + " — " + (ifta_jurisdiction_label(item.get("Jurisdiction")) or "—")
        if _cell(item.get("Gallons")):
            title = title + "  (" + _cell(item.get("Gallons")) + " gal)"
        with st.expander(title):
            st.markdown("**Date:** " + (_cell(item.get("Date")) or "—"))
            st.markdown("**Jurisdiction:** " + (ifta_jurisdiction_label(item.get("Jurisdiction")) or "—"))
            st.markdown("**Gallons:** " + (_cell(item.get("Gallons")) or "—"))
            st.markdown("**Price/Gal:** " + (_cell(item.get("Price/Gal")) or "—"))
            st.markdown("**Total Cost:** " + (_cell(item.get("Total Cost")) or "—"))
            st.markdown("**Vendor/Location:** " + (_cell(item.get("Vendor/Location")) or "—"))
            st.markdown("**Have receipt:** " + ifta_have_receipt_display(ifta_receipt_from_record(item)))
            st.markdown("**Notes:** " + (_cell(item.get("Notes")) or "—"))


def _show_ifta_summary(unit_id, trips, fuel, today):
    trip_years = {parse_equipment_date(r.get("Date")).year for r in trips if parse_equipment_date(r.get("Date"))}
    fuel_years = {parse_equipment_date(r.get("Date")).year for r in fuel if parse_equipment_date(r.get("Date"))}
    years = sorted(trip_years | fuel_years | {today.year}, reverse=True)
    default_year = today.year
    default_quarter = ((today.month - 1) // 3) + 1
    if "ifta_sum_year" not in st.session_state or st.session_state.get("ifta_sum_year") not in years:
        st.session_state.ifta_sum_year = default_year
    year = st.selectbox("Year", years, key="ifta_sum_year")
    quarters = [1, 2, 3, 4]
    if st.session_state.get("ifta_sum_quarter") not in quarters:
        st.session_state.ifta_sum_quarter = default_quarter
    quarter = st.selectbox("Quarter", quarters, format_func=lambda value: "Q" + str(value), key="ifta_sum_quarter")
    summary = build_ifta_quarterly_summary(trips, fuel, year, quarter, unit_id=unit_id)
    start = format_equipment_date(summary["start"])
    end = format_equipment_date(summary["end"])
    st.caption(start + " to " + end)

    def _mpg(value):
        return format_ifta_number(value, 2) if value is not None else "—"

    st.markdown("**" + unit_id + "**")
    if not summary["unit_rows"]:
        st.info("No IFTA trips or fuel purchases for this unit in " + "Q" + str(quarter) + " " + str(year) + ".")
    else:
        for row in summary["unit_rows"]:
            st.markdown(
                "**" + row["Jurisdiction Label"] + ":** "
                + format_ifta_number(row["Miles"], 1) + " mi · "
                + format_ifta_number(row["Gallons"], 3) + " gal · "
                + "MPG " + _mpg(row["MPG"])
            )
        st.markdown(
            "**Unit total:** "
            + format_ifta_number(summary["unit_total_miles"], 1) + " mi · "
            + format_ifta_number(summary["unit_total_gallons"], 3) + " gal · "
            + "MPG " + _mpg(summary["unit_mpg"])
        )

    st.markdown("**Fleet totals**")
    if summary["units"]:
        st.caption("Units in this quarter: " + ", ".join(summary["units"]))
    st.markdown(
        "**Fleet total:** "
        + format_ifta_number(summary["fleet_total_miles"], 1) + " mi · "
        + format_ifta_number(summary["fleet_total_gallons"], 3) + " gal · "
        + "MPG " + _mpg(summary["fleet_mpg"])
    )
    csv_text = build_ifta_summary_csv(summary)
    st.download_button(
        "Download CSV",
        data=csv_text,
        file_name="CVH_IFTA_" + unit_id + "_Q" + str(quarter) + "_" + str(year) + ".csv",
        mime="text/csv",
        key="ifta_csv_" + unit_id + "_" + str(year) + "_" + str(quarter),
        use_container_width=True,
    )
    try:
        pdf_bytes = build_ifta_summary_pdf(summary)
    except Exception as exc:
        st.warning("Could not build the IFTA PDF: " + str(exc))
    else:
        import pdf_open
        pdf_open.show_pdf_download(pdf_bytes, ifta_summary_pdf_filename(summary), preview=False)


def _equipment_risk_buttons(prefix, selected):
    st.caption("Risk" + (" — " + selected if selected else " — pick Blue, Yellow, or Red"))
    css = []
    for risk in SQUAWK_RISKS:
        css.append(squawk_status.button_css(prefix + risk, squawk_status.LEVEL_COLORS[risk]))
    st.markdown("".join(css), unsafe_allow_html=True)
    for risk in SQUAWK_RISKS:
        label = ("● " + risk) if selected == risk else risk
        if st.button(label, key=prefix + risk, use_container_width=True):
            st.session_state[prefix + "value"] = risk
            st.rerun()
    return _cell(st.session_state.get(prefix + "value"))


def _equipment_person(label, key):
    who = st.selectbox(label, REPORTERS + ["Other"], index=None, placeholder="Select name", key=key)
    other = st.text_input("Name if Other", key=key + "_other")
    if who == "Other":
        return _cell(other)
    return _cell(who)


def _squawk_when(day):
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    if hasattr(day, "year") and not hasattr(day, "hour"):
        return datetime(day.year, day.month, day.day, now.hour, now.minute, now.second, tzinfo=ZoneInfo("America/Los_Angeles"))
    return now


def show_equipment_squawk_menu(units, squawks, spreadsheet):
    """One squawk list for every active unit. Phone layout, same colors as aircraft."""
    st.markdown("**Squawks**")
    active_ids = {_cell(unit.get("Unit ID")) for unit in units}
    current = [
        row for row in current_equipment_squawks(squawks)
        if _cell(row.get("Unit ID")) in active_ids
    ]
    open_items = [row for row in current if is_open_squawk(row)]
    closed = [row for row in current if not is_open_squawk(row)]
    open_items.sort(key=lambda row: _cell(row.get("Timestamp")), reverse=True)
    if not open_items:
        st.caption("No open squawks.")
    for item in open_items:
        level = equipment_squawk_risk(item) or "Open"
        name = _cell(item.get("Equipment Name")) or _cell(item.get("Unit ID"))
        badge = equipment_squawk_badge(name, level) if level in SQUAWK_RISKS else ""
        if badge:
            st.markdown(badge, unsafe_allow_html=True)
        title = level + " · " + name + " · " + (_cell(item.get("Date")) or _cell(item.get("Timestamp"))[:10])
        snippet = _cell(item.get("Description"))
        if snippet:
            title = title + " · " + snippet
        squawk_id = squawk_identity(item)
        with st.expander(title, expanded=False):
            st.markdown("**Reported by:** " + (_cell(item.get("Reported By")) or "—"))
            st.markdown("**Description:** " + (_cell(item.get("Description")) or "—"))
            if _cell(item.get("Odometer/Hours")):
                st.markdown("**Odometer/Hours:** " + _cell(item.get("Odometer/Hours")))
            st.markdown("**Change risk**")
            for risk in SQUAWK_RISKS:
                st.markdown(
                    squawk_status.button_css(squawk_id + "_risk_" + risk, squawk_status.LEVEL_COLORS[risk]),
                    unsafe_allow_html=True,
                )
                if st.button(risk, key=squawk_id + "_risk_" + risk, use_container_width=True):
                    try:
                        change_equipment_squawk_risk(item, risk, spreadsheet=spreadsheet)
                    except Exception as exc:
                        st.error(str(exc))
                    else:
                        st.session_state.squawk_saved = "Risk updated for " + name + "."
                        st.rerun()
            st.markdown("**Close squawk**")
            who = _equipment_person("Closed by", squawk_id + "_by")
            close_date = st.date_input("Date closed", key=squawk_id + "_date")
            note = st.text_area("Note", key=squawk_id + "_note")
            if st.button("Close squawk", key=squawk_id + "_close", use_container_width=True):
                try:
                    resolve_squawk(
                        item.get("Timestamp"),
                        item.get("Unit ID"),
                        who,
                        note,
                        _squawk_when(close_date),
                        spreadsheet,
                        resolved_date=close_date,
                    )
                except Exception as exc:
                    st.error(str(exc))
                else:
                    st.session_state.squawk_resolved = "Closed squawk for " + name + "."
                    st.rerun()

    with st.expander("New squawk", expanded=not open_items):
        labels = []
        by_label = {}
        for unit in units:
            uid = _cell(unit.get("Unit ID"))
            name = _cell(unit.get("Name")) or uid
            label = name if name == uid else name + " (" + uid + ")"
            if label in by_label:
                label = name + " (" + uid + ")"
            by_label[label] = unit
            labels.append(label)
        choice = st.selectbox(
            "Equipment", labels, index=None, placeholder="Select equipment", key="eq_new_unit",
        )
        squawk_date = st.date_input("Date", key="eq_new_date")
        who = _equipment_person("Reported by", "eq_new_who")
        description = st.text_area("Description", key="eq_new_desc", placeholder="What is wrong, and where?")
        odometer = st.text_input("Odometer / Hours (optional)", key="eq_new_odo")
        risk = _equipment_risk_buttons("eq_new_risk_", _cell(st.session_state.get("eq_new_risk_value")))
        if st.button("Save squawk", key="eq_new_save", type="primary", use_container_width=True):
            unit = by_label.get(choice)
            try:
                if unit is None:
                    raise ValueError("Select equipment.")
                record = build_squawk_record(
                    unit, who, _squawk_when(squawk_date), "", "", description, odometer, risk=risk,
                )
                save_squawk_record(record, spreadsheet)
            except Exception as exc:
                st.error(str(exc))
            else:
                st.session_state.pop("eq_new_risk_value", None)
                st.session_state.squawk_saved = (
                    "Saved squawk for " + record["Equipment Name"] + " (" + record["Unit ID"] + ")."
                )
                st.rerun()

    with st.expander("Closed squawks", expanded=False):
        if not closed:
            st.caption("No closed squawks.")
        else:
            closed.sort(key=lambda row: _cell(row.get("Resolved Date")), reverse=True)
            for item in closed:
                name = _cell(item.get("Equipment Name")) or _cell(item.get("Unit ID"))
                st.markdown(
                    "**" + name + "** · " + (_cell(item.get("Date")) or _cell(item.get("Timestamp"))[:10])
                    + " · " + (equipment_squawk_risk(item) or "—")
                    + " · " + (_cell(item.get("Description")) or "—")
                )
                st.caption(
                    "Closed " + (_cell(item.get("Resolved Date")) or "—")
                    + " by " + (_cell(item.get("Resolved By")) or "—")
                    + ((" · " + _cell(item.get("Notes"))) if _cell(item.get("Notes")) else "")
                )


def show_equipment_page():
    try:
        spreadsheet = _gsheets_spreadsheet()
        units_all, squawks = load_equipment_and_squawk_records(spreadsheet)
        units = [u for u in units_all if is_active_equipment(u) and _cell(u.get("Unit ID"))]
    except Exception as e:
        st.title("Equipment Squawks")
        st.error("Could not load equipment or squawks: " + friendly_sheets_error_message(e))
        return

    ifta_id = _cell(st.session_state.get("ifta_unit_id"))
    if ifta_id:
        ifta_unit = next((u for u in units if _cell(u.get("Unit ID")) == ifta_id), None)
        if ifta_unit is not None:
            show_ifta_page(ifta_unit, spreadsheet)
            return
        st.session_state.ifta_unit_id = None

    st.title("Equipment Squawks")
    st.caption(
        "Squawks for every unit are at the top. "
        "Edit names on the Equipment tab of the CVH FRAT Log if the list changes."
    )
    st.link_button("Open CVH FRAT Log (Equipment and Squawks tabs)", frat_sheet_url(), use_container_width=True)

    if not units:
        st.warning("No active equipment found. Add units on the Equipment tab (Unit ID, Name, Type, Active).")
        return

    if st.session_state.get("squawk_saved"):
        st.success(st.session_state.pop("squawk_saved"))
    if st.session_state.get("squawk_resolved"):
        st.success(st.session_state.pop("squawk_resolved"))
    if st.session_state.get("equipment_saved"):
        st.success(st.session_state.pop("equipment_saved"))

    show_equipment_squawk_menu(units, squawks, spreadsheet)
    st.markdown("---")
    st.markdown("**Equipment**")
    apply_equipment_info_button_styles(units, squawks)
    info_id = st.session_state.get("info_unit_id")
    for unit in units:
        unit_id = _cell(unit.get("Unit ID"))
        open_items = open_squawks_for(unit_id, squawks)
        grounded = equipment_has_grounding(unit_id, squawks)
        name = _cell(unit.get("Name")) or unit_id
        if unit_has_ifta(unit):
            name_col, info_col, ifta_col = st.columns([3.2, 1, 1])
        else:
            name_col, info_col = st.columns([4, 1])
            ifta_col = None
        with name_col:
            st.markdown("**" + name + "**")
            if unit_id and unit_id != name:
                st.caption(unit_id)
            level = equipment_open_squawk_level(squawks, unit_id)
            if level:
                st.markdown(equipment_squawk_badge(name, level), unsafe_allow_html=True)
            if grounded:
                st.error("GROUNDED — Do not use")
            today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
            # Set dates are colored on the row; blank dates stay off the list (INFO shows gray 'Not set').
            for label, raw, due, due_note in (
                ("Registration Expire Date", unit.get(REGISTRATION_EXPIRE_COL), registration_due_date(unit), False),
                ("Annual Maint Date", unit.get(ANNUAL_MAINT_COL), annual_maint_due_date(unit), True),
                ("Tonnage Wt Expire Date", unit.get(TONNAGE_EXPIRE_COL), tonnage_due_date(unit), False),
            ):
                if due is None:
                    continue
                _kind, markup = date_status_markup(label, raw, due, today, due_note=due_note)
                st.markdown(markup, unsafe_allow_html=True)
            if open_items and not grounded:
                count = len(open_items)
                st.warning(f"{count} open squawk{'s' if count != 1 else ''}")
        with info_col:
            if st.button("INFO", key=f"info_btn_{unit_id}", use_container_width=True):
                clear_equipment_edit_widgets(st.session_state.get("edit_unit_id"))
                st.session_state.info_unit_id = None if info_id == unit_id else unit_id
                st.session_state.edit_unit_id = None
                st.session_state.ifta_unit_id = None
                st.rerun()
        if ifta_col is not None:
            with ifta_col:
                if st.button("IFTA", key=f"ifta_btn_{unit_id}", use_container_width=True):
                    clear_equipment_edit_widgets(st.session_state.get("edit_unit_id"))
                    st.session_state.ifta_unit_id = unit_id
                    st.session_state.info_unit_id = None
                    st.session_state.edit_unit_id = None
                    st.rerun()
        if info_id == unit_id:
            show_equipment_info(unit, squawks, spreadsheet=spreadsheet)

# ────────────────────────────────────────────────
# Risk Assessment – FRAT function (per FAR part; Part 5 §5.51–5.55, records §5.97)
# ────────────────────────────────────────────────
def assessment_key(name):
    """Give each confirmed new assessment fresh frontend widget identities."""
    generation = st.session_state.get("assessment_generation", 0)
    return f"{name}__assessment_{generation}" if generation else name


def request_assessment_reset():
    st.session_state.pilot_reset_pending = True


def cancel_assessment_reset():
    st.session_state.pilot_reset_pending = False


def reset_pilot_assessment():
    """Clear only unsaved Pilot assessment state, never history/configuration."""
    for key in list(st.session_state):
        if (key.startswith(("frat_", "pilot_config_", "pax_w_", "far_part_ctrl__assessment_"))
                or key in ("far_part", "far_part_ctrl")):
            del st.session_state[key]
    # Deleting server values alone can leave browser widgets showing old values.
    # New keys force frontend remounting on the callback-triggered rerun.
    st.session_state.assessment_generation = st.session_state.get("assessment_generation", 0) + 1
    st.session_state.pilot_reset_pending = False


def show_risk_assessment(part, config, da_hint=None, default_aircraft_idx=0):
    st.subheader(f"FRAT – {part}")
    st.caption("Complete before every flight. Score each factor 0–10 (higher = more risk). Records kept 5 years.")
    pax = int(config.get("pax_count") or 0)

    st.markdown("**Flight Information**")
    h1, h2, h3 = st.columns(3)
    with h1:
        frat_date = st.date_input("Date", value=datetime.now(ZoneInfo("America/Los_Angeles")).date(), key=assessment_key("frat_date"))
    with h2:
        pilot = st.selectbox("Pilot", PILOTS, index=None, placeholder="Select pilot", key=assessment_key("frat_pilot"))
    with h3:
        aircraft = FRAT_AIRCRAFT[default_aircraft_idx]
        st.text_input("Aircraft (from configuration)", value=aircraft, disabled=True,
                      key=assessment_key(f"frat_aircraft_display_{default_aircraft_idx}"))
    route_job = st.text_input("Route or job", key=assessment_key("frat_route"))
    st.caption(f"Operation: **{part}**" + (f" · Passengers: **{pax}** (from configuration)" if part == "Part 135" else ""))

    st.caption("0 = not assessed. Review every factor and select 1–10 for this flight. "
               "Every factor must be greater than 0 before completing or saving the assessment.")
    factors = CORE_FACTORS + PART_FACTORS[part]
    scores = {}
    section = None
    for key, sec, label, default in factors:
        if sec != section:
            st.markdown(f"**{sec}**")
            section = sec
        if key == "da_performance" and da_hint is not None:
            st.caption(f"ℹ️ Density altitude from calculator: {da_hint:.0f} ft")
        if key == "passengers" and pax == 0:
            st.caption("No passengers entered. Review this factor before selecting a score.")
        scores[key] = st.slider(label, min_value=0, max_value=10, value=default, step=1, key=assessment_key(f"frat_{part}_{key}"))
    unassessed = [label for key, _, label, _ in factors if scores[key] == 0]
    if unassessed:
        st.warning("NOT RELEASED — risk review incomplete. 0 = not assessed. "
                   "Review these factors and select 1–10:\n\n"
                   + "\n".join(f"- {label}" for label in unassessed))
    total_risk = sum(scores.values())
    frat_max = 10 * len(factors)

    st.markdown("**Stop Items** – any *No* is a NO-GO regardless of score")
    stops = {}
    for key, label in PART_STOPS[part]:
        if key == "stop_pax_brief" and pax == 0:
            stops[key] = "N/A"
            continue
        if key == "stop_duty":
            sheet_name = {"Ronald A Cline": "Ron Cline"}.get(pilot or "", pilot or "")
            if duty_log.is_part135_pilot(sheet_name):
                try:
                    if sheet_name == ANTHONY_TIMESHEET_EMPLOYEE:
                        duty_sheets = load_anthony_timesheet_records_readonly(employee=sheet_name)
                    else:
                        duty_sheets = load_timesheet_records_readonly(employee=sheet_name)
                    duty_flights = flight_time.load_flight_records(_gsheets_spreadsheet())
                except Exception:
                    duty_sheets, duty_flights = [], []
                st.caption("This stop uses today's clock in and clock out, not a separate duty log.")
                show_part135_clock_duty(sheet_name, duty_sheets, duty_flights)
        ans = st.radio(label, ["Yes", "No"], index=None, horizontal=True, key=assessment_key(f"frat_{part}_{key}"))
        stops[key] = ans if ans else ""
    stop_failed = any(v == "No" for v in stops.values())
    stops_incomplete = any(v == "" for v in stops.values())

    st.markdown("---")
    risk_percent = total_risk / frat_max * 100
    cut = RISK_CUTOFFS[part]
    if total_risk <= cut["low_max"]:
        level, color, emoji = "Low Risk", "#4CAF50", "🟢"
    elif total_risk <= cut["med_max"]:
        level, color, emoji = "Medium Risk", "#FF9800", "🟡"
    else:
        level, color, emoji = "High Risk", "#F44336", "🔴"
    if unassessed:
        st.markdown(f"### ⚠️ {total_risk} — Risk review incomplete")
    else:
        st.markdown(f"### {emoji} {total_risk} — {level}")
    st.caption(f"Low 0–{cut['low_max']} · Medium {cut['low_max'] + 1}–{cut['med_max']} "
               f"· High {cut['med_max'] + 1}+")

    st.markdown("**Decision & Sign-off**")
    mitigations, approver, approved = "", "", False
    ron_unreachable = False
    if level == "Medium Risk" and not stop_failed:
        mitigations = st.text_area("Mitigations (required for Medium risk)", key=assessment_key(f"frat_{part}_mitigations"))
        approver = st.selectbox("Medium-risk approver", APPROVERS, index=None, placeholder="Select approver", key=assessment_key(f"frat_{part}_approver"))
        if approver == DIRECTOR_MAINTENANCE:
            ron_unreachable = st.checkbox("Ron could not be reached (required for Carl to approve)", key=assessment_key(f"frat_{part}_ron_unreachable"))
        approved = st.checkbox(f"{approver or 'Selected approver'} approves this flight with the mitigations above", key=assessment_key(f"frat_{part}_approved"))
    elif level == "Low Risk" and not stop_failed:
        mitigations = st.text_area("Mitigations (optional)", key=assessment_key(f"frat_{part}_mitigations"))
    sig_name = st.selectbox("Pilot signature", PILOTS, index=None, placeholder="Select name", key=assessment_key("frat_sig"))
    pilot_accepts = st.checkbox("I have completed this assessment accurately and accept the risk for this flight", key=assessment_key(f"frat_{part}_accept"))

    reasons = []
    if stop_failed:
        decision, reasons = "NO-GO", ["Stop item answered No"]
    elif level == "High Risk":
        decision, reasons = "NO-GO", ["High risk cannot be accepted – re-plan or cancel"]
    else:
        if not pilot:
            reasons.append("Select pilot")
        if stops_incomplete:
            reasons.append("Answer all stop items")
        if level == "Medium Risk":
            if not mitigations.strip():
                reasons.append("Enter mitigations")
            if not (approved and approver in APPROVERS):
                reasons.append("Medium-risk approval required")
            if approver == DIRECTOR_MAINTENANCE and not ron_unreachable:
                reasons.append("Confirm Ron could not be reached before Carl approves")
        if not (pilot_accepts and (sig_name or "").strip()):
            reasons.append("Pilot signature and acceptance required")
        if (sig_name or "").strip() and (sig_name or "").strip().lower() != (pilot or "").lower():
            reasons.append("Signature must match selected pilot")
        decision = "INCOMPLETE" if reasons else "GO"

    if unassessed:
        reasons.append("Review every zero risk factor and select 1–10 before completing or saving")
        if decision != "NO-GO":
            decision = "INCOMPLETE"

    if decision == "GO":
        st.markdown(f"""<div style="background:#4CAF50; color:white; padding:18px; text-align:center; font-size:26px; font-weight:bold; border-radius:8px;">✅ GO – {part} – {level} accepted</div>""", unsafe_allow_html=True)
    elif decision == "NO-GO":
        st.markdown(f"""<div style="background:#F44336; color:white; padding:18px; text-align:center; font-size:26px; font-weight:bold; border-radius:8px;">⛔ NO-GO – {'; '.join(reasons)}</div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"""<div style="background:#FFC107; color:black; padding:18px; text-align:center; font-size:20px; font-weight:bold; border-radius:8px;">⚠️ NOT RELEASED – {'; '.join(reasons)}</div>""", unsafe_allow_html=True)

    st.caption("Fully reviewed NO-GO assessments should also be saved – they are part of the safety record.")
    signoff_complete = bool(pilot and pilot_accepts and sig_name == pilot)
    if not signoff_complete:
        st.caption("Select the matching pilot signature and check the attestation before saving, including NO-GO records.")
    if st.button("💾 Save Assessment", type="primary", use_container_width=True, disabled=(bool(unassessed) or decision == "INCOMPLETE" or not signoff_complete), key=assessment_key(f"frat_{part}_save")):
        record = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "date": frat_date.isoformat(), "part": part, "pilot": pilot,
            "aircraft": aircraft.split(" – ")[0], "route_job": route_job,
            **{k: v for k, v in config.items() if k in CONFIG_FIELDS},
            **scores, **stops,
            "total": total_risk, "max_total": frat_max, "percent": f"{risk_percent:.0f}",
            "risk_level": level, "mitigations": mitigations, "approver": approver if approved else "",
            "approved": "Yes" if approved else "No", "pilot_signature": sig_name, "decision": decision,
            "ron_unreachable": "Yes" if ron_unreachable else "No",
            "pilot_attests": "Yes" if pilot_accepts else "No",
        }
        try:
            where = save_frat_record(record)
            st.success(f"Assessment saved to {where}.")
        except Exception as e:
            st.error(PAPER_BACKUP)
            st.caption(f"Save error: {type(e).__name__}: {e}")
            st.caption("Check Streamlit Secrets (CVHAPP app, not the test app), live Sheet sharing, connectivity and worksheet headers. Verify the last row before retrying to avoid duplicates.")

    st.link_button("📄 Open FRAT Google Sheet", frat_sheet_url(), use_container_width=True)

def show_frat_history():
    st.subheader("FRAT History")
    st.link_button("📄 Open FRAT Google Sheet", frat_sheet_url(), use_container_width=True)
    try:
        df = load_frat_records()
    except Exception as e:
        st.error("Could not load records: " + friendly_sheets_error_message(e))
        return
    if df.empty:
        st.info("No assessments saved yet.")
        return
    part_filter = st.multiselect("Filter by part", PARTS, default=PARTS, key="hist_part_filter")
    if "part" in df.columns:
        df = df[df["part"].isin(part_filter)]
    st.dataframe(df.iloc[::-1], use_container_width=True, hide_index=True)
    st.download_button("⬇️ Download CSV", df.to_csv(index=False).encode(), file_name=f"cvh_frat_log_{datetime.now():%Y%m%d}.csv", mime="text/csv")
# ────────────────────────────────────────────────
# BLT check log (stays under the header; nav buttons now live in the header)
# ────────────────────────────────────────────────
show_blt_check_log()
st.markdown("---")

# ────────────────────────────────────────────────
# Aircraft Database (Helicopters only)
# ────────────────────────────────────────────────
AIRCRAFT_DATA = {
    "Robinson R44 Raven II": {
        "name": "Robinson R44 Raven II",
        "base_climb_rate_fpm": 1200,
        "best_climb_speed_mph": 60,
        "registration": "N893PC",
        # User-supplied aircraft-specific weights (lb); spray weight includes dry gear.
        "base_empty_weight_lbs": 1596,
        "spray_empty_weight_lbs": 1772,
        "base_fuel_capacity_gal": 30,
        "fuel_weight_per_gal": 6.0,
        "hopper_capacity_gal": 83,
        "hopper_weight_per_gal": 8.34,
        "max_takeoff_weight_lbs": 2500,
        "max_landing_weight_lbs": 2500,
        "glide_ratio": 4.0,
        "hover_ceiling_ige_max_gw": 11000,
        "hover_ceiling_oge_max_gw": 8500
    },
    "Enstrom 480": {
        "name": "Enstrom 480",
        "base_takeoff_ground_roll_ft": 0,
        "base_takeoff_to_50ft_ft": 0,
        "base_landing_ground_roll_ft": 0,
        "base_landing_to_50ft_ft": 0,
        "base_climb_rate_fpm": 1100,
        "base_stall_flaps_down_mph": 0,
        "best_climb_speed_mph": 60,
        "registration": "N480ML",
        # User-supplied aircraft-specific weights (lb); spray weight includes dry gear.
        "base_empty_weight_lbs": 1822,
        "spray_empty_weight_lbs": 2013,
        "base_fuel_capacity_gal": 95,
        "fuel_weight_per_gal": 6.7,
        "hopper_capacity_gal": 100,
        "hopper_weight_per_gal": 8.3,
        "max_takeoff_weight_lbs": 2800,
        "max_landing_weight_lbs": 2800,
        "glide_ratio": 4.0,
        "description": "Turbine light utility helicopter (spray capable)",
        "hover_ceiling_ige_max_gw": 11000,
        "hover_ceiling_oge_max_gw": 8500
    }
}

def aircraft_empty_weight(aircraft_data, part):
    """Part 137 includes dry spray equipment once; liquid is a separate payload."""
    field = "spray_empty_weight_lbs" if part == "Part 137" else "base_empty_weight_lbs"
    return aircraft_data[field]


def aircraft_total_weight(aircraft_data, part, pilot_weight, fuel_gal, payload_weight):
    return (aircraft_empty_weight(aircraft_data, part) + pilot_weight
            + fuel_gal * aircraft_data["fuel_weight_per_gal"] + payload_weight)


# ────────────────────────────────────────────────
# Performance Helpers
# ────────────────────────────────────────────────
def calculate_density_altitude(pressure_alt_ft, oat_c):
    isa_temp_c = 15 - (2 * pressure_alt_ft / 1000)
    return pressure_alt_ft + (120 * (oat_c - isa_temp_c))

def compute_climb_rate(alt, oat_c, weight_lbs, aircraft):
    base = AIRCRAFT_DATA[aircraft]["base_climb_rate_fpm"]
    return base * (1 - alt / 10000) * (1 - (weight_lbs - 2000) / 1000)

def compute_hover_ceiling(da_ft, weight_lbs, aircraft):
    data = AIRCRAFT_DATA[aircraft]
    ige = data["hover_ceiling_ige_max_gw"] - (da_ft / 1000 * 500) - ((weight_lbs - 2000) / 100 * 100)
    oge = data["hover_ceiling_oge_max_gw"] - (da_ft / 1000 * 800) - ((weight_lbs - 2000) / 100 * 150)
    return max(0, ige), max(0, oge)

# Color the Monthly Safety Meeting header button from the current Pacific month.
apply_monthly_safety_header_style()


def apply_aircraft_squawk_home_color():
    """Color the home Aircraft and Equipment buttons. No open squawk is green.

    Each sheet is loaded on its own. A failure on Aircraft Squawks still colors
    Equipment, and the other way around.
    """
    def _paint(title, columns, css_fn):
        try:
            if "gcp_service_account" not in st.secrets:
                return
            rows = load_records_readonly(title, columns)
            css = css_fn(rows)
            if css:
                st.markdown(css, unsafe_allow_html=True)
        except Exception:
            return

    _paint(aircraft_squawks.SHEET_TITLE, aircraft_squawks.COLUMNS, aircraft_squawks.home_button_css)
    _paint(SQUAWKS_SHEET_TITLE, SQUAWK_COLUMNS, equipment_home_button_css)


def _save_aircraft_squawk(record, spreadsheet):
    aircraft_squawks.save_row(record, spreadsheet)
    clear_sheet_records_cache(aircraft_squawks.SHEET_TITLE, spreadsheet=spreadsheet)
    return record


def _sms_reporting_employee():
    """Name already on this phone: time-sheet PIN, Employees selection, or sign-in."""
    pin = ""
    try:
        pin = timesheet_verified_pin_employee()
    except Exception:
        pin = ""
    selected = ""
    try:
        selected = st.session_state.get("employees_selected") or ""
    except Exception:
        selected = ""
    signed = ""
    try:
        info = timesheet_user_info()
        if info.get("is_logged_in"):
            signed = info.get("name") or ""
    except Exception:
        signed = ""
    return sms.reporting_employee(pin, selected, signed)


# ────────────────────────────────────────────────
# Pilot Mode
# ────────────────────────────────────────────────
apply_aircraft_squawk_home_color()

if take_fix_clockout_link():
    st.session_state.current_mode = "Pilot"

if st.session_state.current_mode == "Pilot":
    try:
        _home_employee = timesheet_verified_pin_employee()
    except Exception:
        _home_employee = ""
    if _home_employee:
        try:
            _home_sheets = load_timesheet_records_readonly(employee=_home_employee)
        except Exception:
            _home_sheets = []

        def _home_clock_out(shift, chosen, employee=_home_employee):
            week_start = timesheet_week_start(shift["date"])
            st.session_state["timesheet_week_" + employee] = week_start
            st.session_state["anthony_ts_week_" + employee] = week_start
            st.session_state["forgot_apply_" + employee] = {"date": shift["date"].isoformat(), "time": chosen}
            st.session_state.current_mode = "EMPLOYEES"
            st.session_state.employees_selected = employee
            st.session_state.employees_show_calendar = False
            st.session_state.employees_show_duty = False
            st.session_state.employees_show_flight_time = False
            st.session_state.employees_show_receipts_summary = False
            st.session_state.employees_section = "Time Sheet"

        _clock_rows = _open_clock_records(_home_employee)
        if _clock_rows or st.session_state.get("fix_clockout_open"):
            show_forgot_clockout_box(_home_employee, _clock_rows or _home_sheets)
        if duty_log.is_part135_pilot(_home_employee):
            try:
                if _home_employee == ANTHONY_TIMESHEET_EMPLOYEE:
                    _pilot_sheets = load_anthony_timesheet_records_readonly(employee=_home_employee)
                else:
                    _pilot_sheets = _home_sheets
                _home_flights = flight_time.load_flight_records(_gsheets_spreadsheet())
            except Exception:
                _pilot_sheets, _home_flights = [], []
            show_part135_clock_duty(_home_employee, _pilot_sheets, _home_flights)
    if HELICOPTER_ICON_PATH is not None:
        title_icon, title_text = st.columns([1, 6], vertical_alignment="center")
        with title_icon:
            st.image(str(HELICOPTER_ICON_PATH), width=120)
        with title_text:
            st.title("Pilot Performance Calculator")
    else:
        st.title("🚁 Pilot Performance Calculator")
    st.button("Reset / New Assessment", key="pilot_reset_request", on_click=request_assessment_reset)
    st.caption("Clears unsaved assessment only; saved records are kept.")
    st.link_button(
        "🌐 Open SlackMap – Wire & Slackline Map",
        "https://www.slackmap.com",
        key="pilot_slackmap",
        use_container_width=True,
        type="primary",
    )
    if st.session_state.get("pilot_reset_pending", False):
        st.warning("Discard the current unsaved Pilot assessment and start a new one?")
        st.caption("Resets to N893PC / Part 135 with no pilot selected; flight inputs return to "
                   "their defaults (pilot weight 200 lb, fuel 30 gal, altitude 0 ft, OAT 15°C, "
                   "zero passengers/load). Review all defaults for the new flight.")
        confirm_col, cancel_col = st.columns(2)
        with confirm_col:
            st.button("Confirm reset", key="pilot_reset_confirm", on_click=reset_pilot_assessment)
        with cancel_col:
            st.button("Cancel", key="pilot_reset_cancel", on_click=cancel_assessment_reset)
    if "far_part" not in st.session_state:
        st.session_state.far_part = "Part 135"
    selected_aircraft = st.selectbox("Select Aircraft", list(AIRCRAFT_DATA.keys()),
        key=assessment_key("pilot_config_aircraft"), format_func=lambda name: f"{AIRCRAFT_DATA[name]['registration']} – {name}")
    aircraft_data = AIRCRAFT_DATA[selected_aircraft]
    sel = st.segmented_control("Operation (FAR Part)", PARTS, default=st.session_state.far_part, key=assessment_key("far_part_ctrl"))
    if sel:
        st.session_state.far_part = sel
    part = st.session_state.far_part
    bnsf_gate = bnsf_daily_report.pilot_menu_bnsf(
        selected_aircraft, part, opened=st.session_state.get("pilot_bnsf_open")
    )
    if bnsf_gate["button"]:
        if st.button("BNSF", key="pilot_bnsf_open_btn", type="primary", use_container_width=True):
            st.session_state.pilot_bnsf_open = True
            bnsf_gate = bnsf_daily_report.pilot_menu_bnsf(selected_aircraft, part, opened=True)
        if bnsf_gate["pages"]:
            bnsf_label = bnsf_daily_report.bnsf_aircraft_label(aircraft_data["registration"], FRAT_AIRCRAFT)
            if st.session_state.get("pilot_bnsf_aircraft_source") != bnsf_label:
                st.session_state.pilot_bnsf_aircraft_source = bnsf_label
                st.session_state.bnsf_ops_aircraft = bnsf_label
            bnsf_weather.render_bnsf_ops(
                default_pilot=st.session_state.get("bnsf_ops_pilot") or "",
                default_aircraft=bnsf_label,
                pilots=PILOTS,
                aircraft=FRAT_AIRCRAFT,
                spreadsheet_fn=_gsheets_spreadsheet,
            )
    else:
        st.session_state.pilot_bnsf_open = False
    batch_gate = batch_sheet.pilot_menu_batch_sheet(
        selected_aircraft, part, opened=st.session_state.get("pilot_batch_sheet_open")
    )
    if batch_gate["button"]:
        batch_drive = st.segmented_control(
            "Mixtruck",
            list(batch_sheet.DRIVE_NAMES),
            default="Heli4",
            key="batch_sheet_drive",
        )
        if batch_drive not in batch_sheet.DRIVE_NAMES:
            batch_drive = "Heli4"
        st.caption(batch_sheet.drive_summary(batch_drive, aircraft_data["registration"]))
        batch_driver = st.segmented_control(
            "Driver Name",
            list(DRIVERS),
            default=None,
            key="batch_sheet_driver",
        )
        if batch_driver not in DRIVERS:
            batch_driver = None
            st.info(batch_sheet.DRIVER_REQUIRED_PROMPT)
        if st.button("Batch Sheet", key="pilot_batch_sheet_open_btn", type="primary", use_container_width=True):
            st.session_state.pilot_batch_sheet_open = True
            batch_gate = batch_sheet.pilot_menu_batch_sheet(selected_aircraft, part, opened=True)
        if batch_gate["pages"]:
            batch_sheet.render_batch_sheet_panel(
                batch_drive, aircraft_data["registration"], batch_driver
            )
    else:
        st.session_state.pilot_batch_sheet_open = False
    st.subheader(f"Aircraft Configuration – {part}")
    empty_weight = aircraft_empty_weight(aircraft_data, part)
    empty_label = "Aircraft empty weight with spray gear" if part == "Part 137" else "Aircraft empty weight"
    st.metric(f"{aircraft_data['registration']} — {empty_label}", f"{empty_weight:,} lbs")
    st.caption("Empty weight used below excludes pilot, usable fuel and liquid spray load. "
               "Part 137 includes dry spray gear; it is not added again. "
               "This weight calculation does not establish CG compliance or operating authorization; "
               "use current aircraft W&B and approved manuals.")
    if part == "Part 135" and aircraft_data["registration"] == "N480ML":
        st.warning("N480ML is not approved for CVH Part 135 operations. "
                   "Displaying a weight calculation does not authorize this operation.")
    pressure_alt = st.number_input("Pressure Altitude (ft)", key=assessment_key("pilot_config_pressure_alt"), value=0, step=100)
    oat_c = st.number_input("Outside Air Temperature (°C)", key=assessment_key("pilot_config_oat_c"), value=15, step=1)
    pilot_weight = st.number_input("Pilot Weight (lbs)", key=assessment_key("pilot_config_pilot_weight"), value=200, step=10)
    fuel_gal = st.number_input("Fuel (gal)", key=assessment_key("pilot_config_fuel_gal"), value=30, step=5)
    config = {"pilot_weight": pilot_weight, "fuel_gal": fuel_gal}
    payload_weight = 0
    hook_limit = None
    ext_total = 0
    if part == "Part 91":
        pax_bag = st.number_input("Passenger/baggage weight (optional, lbs)", key=assessment_key("pilot_config_pax_bag"), value=0, step=10, min_value=0)
        payload_weight = pax_bag
        config["pax_weight"] = pax_bag
    elif part == "Part 135":
        max_pax = MAX_PAX[selected_aircraft]
        st.caption(f"Max passengers for {selected_aircraft}: {max_pax} (confirm with Ron)")
        pax_count = st.number_input("Number of passengers", key=assessment_key("pilot_config_pax_count"), min_value=0, max_value=max_pax, value=0, step=1)
        pax_mode = st.radio("Passenger weights", key=assessment_key("pilot_config_pax_mode"), options=["Total", "Individual"], horizontal=True)
        if pax_mode == "Individual" and pax_count > 0:
            pcols = st.columns(int(pax_count))
            pax_weight = sum(pcols[i].number_input(f"Pax {i+1} (lbs)", value=170, step=5, min_value=0, key=assessment_key(f"pax_w_{i}")) for i in range(int(pax_count)))
        else:
            pax_weight = st.number_input("Total passenger weight (lbs)", key=assessment_key("pilot_config_pax_weight"), value=0, step=10, min_value=0)
        baggage = st.number_input("Baggage weight (lbs)", key=assessment_key("pilot_config_baggage"), value=0, step=5, min_value=0)
        payload_weight = pax_weight + baggage
        config.update({"pax_count": pax_count, "pax_weight": pax_weight, "baggage_weight": baggage})
    elif part == "Part 137":
        st.info("Part 137: no non-crew passengers may be carried (§137.35/§137.41 – crew members essential to the operation only).")
        hopper_gal = st.number_input("Hopper / Spray load (gal)", key=assessment_key("pilot_config_hopper_gal"), value=0, step=5, min_value=0)
        density = st.number_input("Product density (lb/gal)", key=assessment_key("pilot_config_density"), value=8.34, step=0.01, format="%.2f")
        payload_weight = hopper_gal * density
        st.caption(f"Hopper load weight: {payload_weight:.0f} lbs (hopper capacity {aircraft_data['hopper_capacity_gal']} gal)")
        if hopper_gal > aircraft_data["hopper_capacity_gal"]:
            st.warning("Hopper load exceeds listed hopper capacity.")
        config.update({"hopper_gal": hopper_gal, "product_density": density})
    elif part == "Part 133":
        st.info("Part 133: no passengers. External load weight is limited by the RFM cargo hook limit – enter it from the RFM/supplement.")
        hook_equip = st.number_input("Hook/equipment weight carried internally (lbs)", key=assessment_key("pilot_config_hook_equip"), value=0, step=5, min_value=0)
        ext_load = st.number_input("External load weight (lbs)", key=assessment_key("pilot_config_ext_load"), value=0, step=10, min_value=0)
        longline = st.number_input("Longline length (ft)", key=assessment_key("pilot_config_longline"), value=0, step=10, min_value=0)
        hook_limit = st.number_input("Hook limit (lbs) [confirm hook limit from RFM]", key=assessment_key("pilot_config_hook_limit"), value=0, step=10, min_value=0)
        payload_weight = hook_equip
        ext_total = ext_load
        config.update({"hook_equip_weight": hook_equip, "ext_load_weight": ext_load, "longline_ft": longline, "hook_limit": hook_limit})
    da_ft = calculate_density_altitude(pressure_alt, oat_c)
    st.metric("Density Altitude", f"{da_ft:.0f} ft")
    total_weight = aircraft_total_weight(aircraft_data, part, pilot_weight, fuel_gal, payload_weight)
    st.metric("Total Internal Weight" if part == "Part 133" else "Total Weight", f"{total_weight:.0f} lbs")
    max_gw = aircraft_data["max_takeoff_weight_lbs"]
    if total_weight > max_gw:
        st.error(f"⚠️ OVER MAX GROSS WEIGHT: {total_weight:.0f} lbs exceeds {max_gw} lbs by {total_weight - max_gw:.0f} lbs. Reduce fuel or load.")
    else:
        st.caption(f"Max gross weight {max_gw} lbs – margin {max_gw - total_weight:.0f} lbs")
    if part == "Part 133":
        if not hook_limit:
            st.warning("Enter the hook limit from the RFM [confirm hook limit] to check the external load.")
        elif ext_total > hook_limit:
            st.error(f"⚠️ EXTERNAL LOAD {ext_total:.0f} lbs EXCEEDS HOOK LIMIT {hook_limit:.0f} lbs.")
        else:
            st.caption(f"External load {ext_total:.0f} lbs within hook limit {hook_limit:.0f} lbs")
    config.update({"density_altitude": round(da_ft), "internal_weight": round(total_weight), "max_gross": max_gw})
    st.subheader("Performance Results")
    perf_weight = total_weight + ext_total
    if part == "Part 133":
        st.caption("Performance below includes the external load.")
    climb_rate = compute_climb_rate(pressure_alt, oat_c, perf_weight, selected_aircraft)
    ige, oge = compute_hover_ceiling(da_ft, perf_weight, selected_aircraft)
    st.metric("Climb Rate", f"{climb_rate:.0f} fpm")
    st.metric("IGE Hover Ceiling", f"{ige:.0f} ft")
    st.metric("OGE Hover Ceiling", f"{oge:.0f} ft")
    frat_tab, hist_tab = st.tabs(["📋 FRAT", "🗂️ FRAT History"])
    with frat_tab:
        show_risk_assessment(part, config, da_hint=da_ft, default_aircraft_idx=0 if selected_aircraft.startswith("Robinson") else 1)
    with hist_tab:
        show_frat_history()


# ────────────────────────────────────────────────
# Driver Mode
# ────────────────────────────────────────────────
elif st.session_state.current_mode == "Driver":
    st.title("🚚 Driver Pre-Trip & Water Load Tool")
   
    truck_options = ["Heli2", "Heli3", "Heli4", "Seed1", "C8000"]
    selected = st.selectbox("Select Truck", truck_options, index=0)
    st.session_state.selected_heli = selected
    if st.session_state.get("last_selected") != selected:
        st.session_state.last_max_water_gal = 0
        st.session_state.last_current_weight = 0
        st.session_state.last_selected = selected

    st.markdown("---")
    st.subheader("💧 Compute Water Load")
    DEFAULTS = {
        "Heli2": {"empty": 31120, "gvw": 54000, "truck_fuel_max": 603, "heli_fuel_max": 2948},
        "Heli3": {"empty": 25335, "gvw": 48000, "truck_fuel_max": 1380, "heli_fuel_max": 2948},
        "Heli4": {"empty": 17290, "gvw": 32000, "truck_fuel_max": 670, "heli_fuel_max": 780},
        "Seed1": {"empty": 23400, "gvw": 32000, "truck_fuel_max": 570, "heli_fuel_max": 4020},
        "C8000": {"empty": 24200, "gvw": 32000, "truck_fuel_max": 600, "heli_fuel_max": 6900}
    }
    d = DEFAULTS.get(selected, DEFAULTS["Heli2"])
    empty_weight = st.number_input("Empty Weight (lbs)", value=d["empty"], step=10)
    gvw = st.number_input("GVW (lbs)", value=d["gvw"], step=10)
    product_weight = st.number_input("Product Weight (lbs)", value=0, step=10)
    heli_fuel_pct = st.slider("Heli Fuel Tank % Full", 0, 100, 0)
    truck_fuel_pct = st.slider("Truck Fuel % Full", 0, 100, 0)
    rear_weight = st.number_input("Rear Weight (lbs)", value=0, step=10) if selected == "Heli2" else 0
    truck_fuel_weight = (truck_fuel_pct / 100.0) * d["truck_fuel_max"]
    heli_fuel_weight = (heli_fuel_pct / 100.0) * d["heli_fuel_max"]
    current_weight = empty_weight + truck_fuel_weight + heli_fuel_weight + product_weight + rear_weight
    st.metric("**Current Weight**", f"{current_weight:.0f} lbs")
    if st.button("Compute Water", type="primary", use_container_width=True):
        remaining = gvw - current_weight
        max_water_gal = max(0, remaining / 8.34)
        new_weight = current_weight + max_water_gal * 8.34
        st.session_state.last_max_water_gal = max_water_gal
        st.session_state.last_current_weight = current_weight
        st.success(f"**Maximum water you can load: {max_water_gal:.0f} gallons**")
        st.markdown(f"**New Weight with Water = {new_weight:.0f} lbs**")

    if selected == "Heli2":
        st.subheader("Axle Load Status (Heli2)")
        tag_down = st.checkbox("Tag Axle Down", value=False)
        if tag_down:
            base_front = 9240
            base_drive1 = 9230
            base_drive2 = 9230
            base_tag = 4700
        else:
            base_front = 7960
            base_drive1 = 11580
            base_drive2 = 11580
            base_tag = 0
        truck_front_delta = truck_fuel_weight * 0.65
        truck_drive_delta = truck_fuel_weight * 0.35
        heli_front_delta = heli_fuel_weight * (-0.20)
        heli_drive_delta = heli_fuel_weight * 0.80
        added_water = st.session_state.get("last_max_water_gal", 0) * 8.34 if st.session_state.get("last_max_water_gal", 0) > 0 else 0
        extra_weight = added_water + product_weight + rear_weight
        extra_front_delta = extra_weight * 0.22
        extra_drive_delta = extra_weight * 0.78
        front_loaded = base_front + truck_front_delta + heli_front_delta + extra_front_delta
        drive1_loaded = base_drive1 + (truck_drive_delta * 0.5) + (heli_drive_delta * 0.5) + (extra_drive_delta * 0.5)
        drive2_loaded = base_drive2 + (truck_drive_delta * 0.5) + (heli_drive_delta * 0.5) + (extra_drive_delta * 0.5)
        tag_loaded = base_tag + (extra_weight * 0.2 if tag_down else 0)
        total_axle_sum = front_loaded + drive1_loaded + drive2_loaded + tag_loaded
        total_weight = current_weight + added_water
        if total_axle_sum > 0:
            scale = total_weight / total_axle_sum
            front_loaded *= scale
            drive1_loaded *= scale
            drive2_loaded *= scale
            tag_loaded *= scale
        col_a, col_b, col_c, col_d = st.columns(4)
        col_a.metric("Front Axle", f"{front_loaded:.0f} lbs", delta="OK" if front_loaded <= 12000 else "OVER")
        col_b.metric("Drive 1", f"{drive1_loaded:.0f} lbs", delta="OK" if drive1_loaded <= 20000 else "OVER")
        col_c.metric("Drive 2", f"{drive2_loaded:.0f} lbs", delta="OK" if drive2_loaded <= 20000 else "OVER")
        col_d.metric("Tag Axle", f"{tag_loaded:.0f} lbs", delta="OK" if tag_loaded <= 6000 else "OVER")
        if st.session_state.get("last_max_water_gal", 0) > 0 and current_weight + (st.session_state.last_max_water_gal * 8.34) > 48000 and product_weight > 0:
            st.markdown("""<div style="animation: flash 1s infinite; background:#ff4444; color:white; padding:15px; text-align:center; font-size:18px; font-weight:bold; border-radius:8px;">⚠️ Put Drop Axle Down for weight exceeding 48,000 lbs.</div><style>@keyframes flash {0% {opacity:1;} 50% {opacity:0.3;} 100% {opacity:1;}}</style>""", unsafe_allow_html=True)

    # ────────────────────────────────────────────────
    # CHECKLISTS – ALL WORKING (including Survey)
    # ────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📋 Saved Job Type Checklists")
    checklist_type = st.selectbox(
        "Select Job Type Checklist",
        ["Forestry", "Mt. Vernon", "Seeding", "Local Spraying", driver_checklists.BNSF_HELI2_SPRAY_LABEL, "Survey"],
        help="Load your pre-defined checklist for this job"
    )

    with st.expander(f"✅ {checklist_type} Checklist", expanded=True):
        
        if checklist_type == "Survey":
            st.checkbox("Fuel for Aircraft/Vehicle – Full")
            st.checkbox("Fuel Filter / Aircraft tanks & Vehicle – 1 each")
            st.checkbox("Covers for Aircraft, Wheels, Blade Tie Downs")
            st.checkbox("Oil: Aircraft/Vehicle – 4 each")
            st.checkbox("Radios & Chargers – 2 each")
            st.checkbox("Plexus & White Cloth Rags – 1 & 6")
            st.checkbox("Portable Tool Box – Full")
            st.checkbox("Hearing Protection – 1")
            st.checkbox("Gloves (Fuel & Work) – 1 each")
            st.checkbox("Battery Start Pack (24 volt) – 1")
            st.checkbox("Jumper Cables – 1")
            st.checkbox("Jump Box (12 volt) – 1")
            st.checkbox("Drinking Water – 6")
            st.checkbox("Grease Gun & Grease (480 t/r AeroShell) – 1 each")
            st.checkbox("Cell Phones & Chargers – 1 each")
            st.checkbox("Six-Outlet Surge Protector – 1")
            st.checkbox("Paper Towels – 1 Roll")
            st.checkbox("Red Devil Heater / Propane Bottle Half to Full / Heating Hose – 1 each")
            st.checkbox("Ladder – 1")
            st.checkbox("50' Extension Cord – 1")

        elif checklist_type == "Forestry":
            st.checkbox("Fuel: Aircraft / Vehicle / 2-Gal Fuel Can for Pump (1 per truck) – Full")
            st.checkbox("Oil: Aircraft & Vehicle – 4 qt. ea.")
            st.checkbox("Fuel Filters: Aircraft & Vehicle – 1 each")
            st.checkbox("Portable Tool Box – Full")
            st.checkbox("Torque Wrenches – 2")
            st.checkbox("Radios w headsets & Chargers – 3")
            st.checkbox("Six-Outlet Surge Protector – 1")
            st.checkbox("Covers for Aircraft: Bubble / Head / Tail Rotor – 3")
            st.checkbox("Wheels for Aircraft – 2")
            st.checkbox("Hearing Protection – 2")
            st.checkbox("Gloves: Chemical & Work / Mix Coats – 4 each")
            st.checkbox("Tire chains / per Helitruck – 1 set")
            st.checkbox("Battery Start Pack (24 volt) – 1")
            st.checkbox("Jumper Cables – 1")
            st.checkbox("Jump Box (12 volt) – 1")
            st.checkbox("Battery Charger (12 volt) – 1")
            st.checkbox("Grease Gun & Grease (480 t/r Aeroshell) – 1 each")
            st.checkbox("Plexus & White Cloth Rags – 1 & 1 pack")
            st.checkbox("Paper Towels – 1 Roll")
            st.checkbox("Drinking Water – 12")
            st.checkbox("Dry Brake & Load Hoses & suction screen / per truck – 1 each")
            st.checkbox("Cell Phones & Chargers – 1 each")
            st.checkbox("Pilot Gel Cushions – 2")
            st.checkbox("ELD, iPad – 1 each")
            st.checkbox("Spill Kit per truck – Full")
            st.checkbox("Extra Spray Nozzle Parts – All")
            st.checkbox("Extra Pull Rope & Spark Plug for Pumps – 1 each")
            st.checkbox("Load Secured Properly – All")
            st.checkbox("Pre-Check Vehicles: Lights/Wipers/Heat/Horn/Tires-Air Pressure – All")
            st.checkbox("Fire Extinguisher: HeliTruck & Aircraft – 2 each & 1")
            st.checkbox("Triangles / per truck – 1 set")
            st.checkbox("Ice Scraper – 1")
            st.checkbox("Drill – 1")
            st.checkbox("Di-electrical grease (Check Jet Fuel electrical connections) – 1")

        elif checklist_type == "Mt. Vernon":
            st.checkbox("Fuel: Aircraft / Vehicle / 2-Gal Fuel Can for Pump – Full")
            st.checkbox("Oil: Aircraft & Vehicle – 4 qt. ea.")
            st.checkbox("Fuel Filters: Aircraft & Vehicle – 1 each")
            st.checkbox("Portable Tool Box – Full")
            st.checkbox("Torque Wrenches – 2")
            st.checkbox("Radios & Chargers – 2")
            st.checkbox("Six-Outlet Surge Protector – 1")
            st.checkbox("Covers for Aircraft: Bubble / Head / Tail Rotor – 3")
            st.checkbox("Wheels for Aircraft – 2")
            st.checkbox("Hearing Protection – 2")
            st.checkbox("Gloves: Chemical & Work – 1 each")
            st.checkbox("Battery Start Pack (24 volt) – 1")
            st.checkbox("Jumper Cables – 1")
            st.checkbox("Jump Box (12 volt) – 1")
            st.checkbox("Battery Charger (12 volt) – 1")
            st.checkbox("Grease Gun & Grease (480 t/r Aeroshell) – 1 each")
            st.checkbox("Plexus & White Cloth Rags – 1 & 6")
            st.checkbox("Paper Towels – 1 Roll")
            st.checkbox("Extra Fuel Tank & Filter (As Needed) – 1 each")
            st.checkbox("Drinking Water – 12")
            st.checkbox("Fill Tanker with Water & Chemical as Required – Full")
            st.checkbox("Dry Brake / Load Hoses – 1 & 2")
            st.checkbox("Cell Phones & Chargers – 1 each")
            st.checkbox("Pilot Gel Cushions – 2")
            st.checkbox("Red Devil Heater / Propane Bottle Half to Full – 1 each")
            st.checkbox("ELD, iPad – 1")
            st.checkbox("Spill Kit – Full")
            st.checkbox("Extra Spray Nozzle Parts – All")
            st.checkbox("Extra Pull Rope & Spark Plug for Pumps – 1 each")
            st.checkbox("Load Secured Properly – All")
            st.checkbox("Pre-Check Vehicles: Lights/Wipers/Heat/Horn/Tires-Air Pressure – All")
            st.checkbox("Winter Chains – 2")
            st.checkbox("Fire Extinguisher: HeliTruck & Aircraft – 2 & 1")
            st.checkbox("Triangles – 1 set")
            st.checkbox("Ice Scraper – 1")
            st.checkbox("Drill – 1")
            st.checkbox("Di-electrical grease (Check Jet Fuel electrical connections) – 1")
            st.checkbox("Temp Gun – 1")
            st.checkbox("Wind Meter – 1")

        elif checklist_type == driver_checklists.BNSF_HELI2_SPRAY_LABEL:
            st.markdown("**" + driver_checklists.BNSF_HELI2_SPRAY_TITLE + "**")
            st.markdown(driver_checklists.must_check_legend_html(), unsafe_allow_html=True)
            for item in driver_checklists.BNSF_HELI2_SPRAY_CHECKLIST:
                label = driver_checklists.format_checklist_item_label(item)
                key = driver_checklists.checklist_item_key(item)
                if driver_checklists.is_must_check(item):
                    box_col, text_col = st.columns([0.12, 0.88])
                    with box_col:
                        st.checkbox(label, key=key, label_visibility="collapsed")
                    with text_col:
                        st.markdown(driver_checklists.must_check_item_html(item), unsafe_allow_html=True)
                else:
                    st.checkbox(label, key=key)
                if item.get("note"):
                    st.caption(item["note"])

        elif checklist_type in ["Seeding", "Local Spraying"]:
            st.checkbox("Load Secured Properly – All")
            st.checkbox("Pre-Check Vehicles – All")
            st.checkbox("Fire Extinguisher – Checked")
            st.checkbox("Spill Kit – Full")
            if checklist_type == "Seeding":
                st.checkbox("Check seed hopper calibration and rate")
                st.checkbox("Verify seed type and quantity")
            else:
                st.checkbox("Verify local spraying permits")
                st.checkbox("Confirm spray mixture and rate for local job")
                st.checkbox("Check for buffer zones and no-drift requirements")

        # Mark as completed button (works for all checklists)
        if st.button(f"✅ Mark {checklist_type} Checklist as Completed"):
            st.success(f"✅ {checklist_type} Checklist completed and logged!")
            if 'completed_checklists' not in st.session_state:
                st.session_state.completed_checklists = []
            st.session_state.completed_checklists.append(f"{checklist_type} – {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    # Show completed checklists
    if st.session_state.get('completed_checklists'):
        st.subheader("Completed Checklists")
        for item in st.session_state.completed_checklists:
            st.success(item) 

# ────────────────────────────────────────────────
# HEADER PAGES (Equipment, Monthly Safety Meeting, Yearly Items, DOM, EMPLOYEES)
# ────────────────────────────────────────────────
elif st.session_state.current_mode == "Inventory":
    inventory.render_inventory(DRIVERS, _gsheets_spreadsheet)

elif st.session_state.current_mode == "SMS":
    sms.render_sms(_gsheets_spreadsheet, _sms_reporting_employee())

elif st.session_state.current_mode == "Equipment":
    show_equipment_page()

elif st.session_state.current_mode == "Monthly Safety Meeting":
    show_safety_meetings_page()

elif st.session_state.current_mode == "Yearly Items":
    show_yearly_items_page()

elif st.session_state.current_mode == "DOM":
    show_dom_page()

elif st.session_state.current_mode == "EMPLOYEES":
    show_employees_page()

# ────────────────────────────────────────────────
# EMERGENCY CHECKLIST
# ────────────────────────────────────────────────
elif st.session_state.current_mode == "Emergency":
    st.subheader("🚨 Emergency Response Checklist")
    st.markdown("### Priority (PILOT): Aviate → Navigate → Communicate")
    st.markdown("""
    1. **Declare emergency / Call 911 / First aid**
       - Turn fuel shut-off off, battery switch off.
       - Evacuate upwind if fire or chemical risk.
       - Check for spray/fuel contamination; give SDS to responders.
       - Follow Spill Response Procedure.
       - Preserve wreckage and documents.
    2. **Witnesses & Scene Control**
       - Secure scene with spill response team.
       - Do NOT speak to media or officials.
       - Say only: "Company has contacted appropriate authorities for full investigation to determine root cause and prevent recurrence."
       - Do NOT speculate on cause.
    3. **Media & Press Inquiries**
       - Refer all calls to informed management.
       - Management will notify FAA and NTSB.
       - Direct inquiries to informed managers.
       - Contact local law enforcement.
       - Arrange wreckage preservation.
    4. **Additional Immediate Steps**
       - Is ELT activated?
       - Treat injuries (first aid kit); assure area is protected.
       - Call 911 or local: Kittitas County Sheriff 509-962-1234
    """)
    st.markdown("**Local Emergency Contacts**")
    st.markdown("- **Emergency**: **911**")
    st.markdown("- **Poison Control**: **1-800-222-1222**")
    st.markdown("[Call 911 (Emergency)](tel:911)", unsafe_allow_html=True)
    st.info("Quick-reference only. Follow your company Emergency Response Plan.")

# Keep the open page in the address after every rerun, including a field edit
# on a receipt. The next reload or websocket reconnect reads it back.
try:
    page_place.write_params(
        st.query_params, page_place.params_for_state(st.session_state, EMPLOYEES),
    )
except Exception:
    pass

st.markdown(
    '<div style="color:rgba(49,51,63,0.6);font-size:0.875rem;">'
    "<strong>Safe flying &amp; have a Blessed day</strong> "
    + helicopter_inline_img()
    + "</div>",
    unsafe_allow_html=True,
)

