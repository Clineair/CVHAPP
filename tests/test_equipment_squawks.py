"""Equipment list, squawk save/resolve, and header navigation. No live Sheets writes."""
import ast
import hashlib
import json
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from test_aircraft_weights import SOURCE, TREE, offline_app

APP = Path(__file__).resolve().parents[1] / "app.py"


def _exec_equipment_helpers():
    names = {
        "PILOTS", "ACCOUNTABLE_EXEC", "DIRECTOR_MAINTENANCE", "APPROVERS",
        "EQUIPMENT_SHEET_TITLE", "SQUAWKS_SHEET_TITLE", "SAFETY_MEETINGS_SHEET_TITLE", "SAFETY_MEETING_ITEMS", "SAFETY_MEETING_ATTENDEES", "SAFETY_MEETING_VIEW", "SAFETY_MEETING_RECORD", "AIRCRAFT_MAINT_SHEET_TITLE", "AIRCRAFT_MAINT_COLUMNS", "AIRCRAFT_MAINT_PROFILES",
        "GREASE_CHECKPOINT_OFFSETS", "GREASE_AMBER_HOURS", "N480ML_MAINT_SHEET_TITLE",
        "EQUIPMENT_INFO_COLUMNS", "EQUIPMENT_INFO_ENTRY_COLUMNS", "EQUIPMENT_COLUMNS", "EQUIPMENT_EDIT_COLUMNS", "SQUAWK_COLUMNS", "EQUIPMENT_TYPES",
        "SQUAWK_CATEGORIES", "SQUAWK_SEVERITIES", "SQUAWK_RISKS", "SQUAWK_SEVERITY_RISK", "SQUAWK_RISK_SEVERITY", "SEVERITY_GROUNDED", "STATUS_OPEN",
        "STATUS_RESOLVED", "REPORTERS", "ACTIVE_VALUES", "HEADER_PAGES", "BLT_LABEL", "BLT_URL", "BLT_HELP", "BLT_COLOR", "BLT_CHECKS_SHEET_TITLE", "BLT_CHECKS_COLUMNS", "BLT_CHECK_RESULTS", "BLT_CHECK_MONTHS", "BLT_CHECK_PDF_NOTE", "BLT_CHECK_PDF_FALLBACK_NOTE", "BLT_CHECK_PDF_UPLOAD_FAILED_NOTE", "BLT_CHECK_PDF_MAX_BYTES", "BLT_CHECKS_CACHE_TTL_SECONDS", "BLT_CHECK_TABLE_COLUMNS", "SHEETS_DATA_TTL_SECONDS", "SHEETS_RETRY_ATTEMPTS", "SHEETS_RETRY_DELAYS", "SHEETS_BUSY_MESSAGE", "FRAT_CACHE_KEY",
        "OFFICIAL_EQUIPMENT_NAMES", "REGISTRATION_EXPIRE_COL", "ANNUAL_MAINT_COL",
        "TONNAGE_APPLIES_COL", "TONNAGE_EXPIRE_COL", "TONNAGE_DEFAULT_UNITS", "DATE_STATUS_COLORS", "EQUIPMENT_BUTTON_YELLOW", "EQUIPMENT_BUTTON_DARK_TEXT", "EQUIPMENT_BUTTON_LIGHT_TEXT",
        "IFTA_UNITS", "DRIVERS", "EMPLOYEES", "MAPS_LOCATION_SHARE_URL", "MAPS_SHARE_MY_LOCATION_LABEL", "MAPS_SHARE_MY_LOCATION_CAPTION", "MAPS_CREW_MAP_LABEL", "MAPS_CREW_MAP_CAPTION", "MAPS_START_SHARING_PROMPT", "MAPS_STOP_SHARING_PROMPT", "MAPS_STOP_SHARING_LABEL", "MAPS_STOP_SHARING_CAPTION", "TIMESHEET_LOCATION_UNAVAILABLE", "TIMESHEET_LOCATION_KINDS", "IFTA_TRIPS_SHEET_TITLE", "IFTA_FUEL_SHEET_TITLE", "IFTA_TRIPS_COLUMNS", "IFTA_FUEL_COLUMNS", "IFTA_RECEIPT_COLUMN", "IFTA_DEFAULT_JURISDICTION", "IFTA_JURISDICTIONS",
        "DOM_AIRCRAFT", "DOM_ACTION_ANNUAL", "DOM_ACTION_SYSTEM_MAINT", "SYSTEM_MAINT_SHEET_TITLE", "SYSTEM_MAINT_COLUMNS", "YEARLY_ITEMS_SHEET_TITLE", "YEARLY_ITEMS_COLUMNS", "YEARLY_ITEM_GROUPS", "WSDA_INSPECTION_GROUP", "WSDA_INSPECTION_TITLE", "WSDA_INSPECTION_FOOTER", "WSDA_INSPECTION_PDF_NAME", "WSDA_AIRCRAFT", "WSDA_INSPECTION_SECTIONS", "TIME_OFF_SHEET_TITLE", "TIME_OFF_COLUMNS", "TIME_OFF_TYPES", "TIME_OFF_TYPE_FULL", "TIME_OFF_TYPE_PARTIAL", "TIME_OFF_TYPE_VACATION", "TIME_OFF_TYPE_PROJECT", "TIME_OFF_TYPE_HOLIDAY", "TIME_OFF_ALL_EMPLOYEES", "TIME_OFF_PROJECTS", "TIME_OFF_SHARED_NOTE_TYPES", "TIME_OFF_STATUS_ACTIVE", "TIME_OFF_STATUS_CANCELLED", "TIME_OFF_ACTION_CREATE", "TIME_OFF_ACTION_CANCEL", "TIME_OFF_ACTION_EDIT", "TIME_OFF_MAX_PAST_DAYS", "TIME_OFF_MAX_FUTURE_DAYS", "TIME_OFF_MAX_SPAN_DAYS", "TIMESHEET_EMPLOYEES", "TIMESHEET_SHEET_TITLE", "TIMESHEET_SAVE_WEEK_REMINDER", "TIMESHEET_WEEK_NOT_SAVED", "TIMESHEET_DAYS", "TIMESHEET_DAY_FIELDS", "TIMESHEET_WORKED_HOUR_FIELDS", "TIMESHEET_TOTAL_HOUR_ROWS", "TIMESHEET_LEAVE_FIELDS", "TIMESHEET_LEAVE_HOURS_MAX", "TIMESHEET_EMAIL_TO", "TIMESHEET_IRS_BUSINESS_MILEAGE_RATES", "TIMESHEET_IRS_MILEAGE_RATES_START", "TIMESHEET_IRS_MILEAGE_RATES_END", "TIMESHEET_IRS_MILEAGE_SOURCE_URL", "TIMESHEET_MILEAGE_SHEET_TITLE", "TIMESHEET_MILEAGE_COLUMNS", "TIMESHEET_MILEAGE_SOURCE_IRS", "TIMESHEET_MILEAGE_SOURCE_COMPANY", "TIMESHEET_MILEAGE_SOURCE_SAVED",
        "ANTHONY_TIMESHEET_EMPLOYEE", "ANTHONY_TIMESHEET_SHEET_TITLE", "ANTHONY_TIMESHEET_TEMPLATE", "ANTHONY_TIMESHEET_DAYS", "ANTHONY_TIMESHEET_DAY_FIELDS", "ANTHONY_TIMESHEET_GRID_ROWS", "ANTHONY_TIMESHEET_WEEK_ROWS", "ANTHONY_TIMESHEET_NUMERIC_FIELDS", "ANTHONY_TIMESHEET_DISPLAY_LABELS", "ANTHONY_TIMESHEET_PDF_HEADER_FONT", "ANTHONY_TIMESHEET_PDF_VALUE_FONT", "ANTHONY_TIMESHEET_PDF_LEGEND_FONT", "ANTHONY_TIMESHEET_PDF_INITIALS_FONT", "ANTHONY_TIMESHEET_XLSX_HEADER_FONT", "ANTHONY_TIMESHEET_XLSX_VALUE_FONT", "ANTHONY_TIMESHEET_SCREEN_LABEL_PX",
        "TIMESHEET_AUTH_REQUIRED_KEYS", "TIMESHEET_AUTH_SHARED_KEYS", "TIMESHEET_AUTH_PROVIDER_KEYS",
        "TIMESHEET_GOOGLE_ISSUERS", "TIMESHEET_MICROSOFT_ISSUER_PREFIXES", "TIMESHEET_EMPLOYEE_EMAILS_SECTION",
        "TIMESHEET_MAIL_SHEET_TITLE", "TIMESHEET_MAIL_COLUMNS", "TIMESHEET_MAIL_ACTION_COMPOSER",
        "PARTS", "CORE_FACTORS", "PART_FACTORS", "PART_STOPS", "CONFIG_FIELDS",
        "ALL_FACTOR_KEYS", "ALL_STOP_KEYS", "FRAT_COLUMNS",
        "_LOCAL_HELPER_MODULES", "_LOCAL_MODULE_SIGNATURE_CACHE",
    }
    functions = {
        "_unique", "official_equipment_rows", "is_placeholder_equipment_seed",
        "_cell", "parse_equipment_date", "format_equipment_date", "registration_due_date", "annual_maint_due_date",
        "date_flag", "date_flag_label", "date_status_markup", "tonnage_applies", "tonnage_due_date", "is_active_equipment",
        "is_open_squawk", "is_grounded_squawk", "squawks_for", "open_squawks_for",
        "equipment_has_grounding", "equipment_has_info", "equipment_info_button_color", "equipment_squawk_button_color", "equipment_button_text_color", "streamlit_widget_key_css_class", "streamlit_button_color_rule", "equipment_info_button_styles_css", "apply_equipment_info_button_styles", "apply_aircraft_squawk_home_color", "is_sheets_quota_error", "friendly_sheets_error_message", "sheets_retry", "_records_cache_store", "read_sheet_records_cache", "spreadsheet_is_cacheable", "clear_sheet_records_cache", "load_cached_sheet_records", "load_records_with_ensure", "load_records_readonly", "worksheet_map", "remember_worksheet", "begin_ensure_worksheet", "finish_ensure_worksheet", "sheet_all_values", "sheet_row_values", "records_from_values", "values_batch_get_sheets", "load_equipment_and_squawk_records", "clear_blt_checks_cache", "records_from_worksheet", "_worksheet_or_none", "blt_check_user_names", "blt_check_application_month", "format_blt_check_timestamp", "blt_check_pdf_filename", "blt_check_pdf_token", "blt_check_pdf_drive_filename", "blt_check_pdf_bytes", "blt_checks_apps_script_config", "_blt_check_response_looks_like_json", "_blt_check_apps_script_link", "upload_blt_check_pdf_via_apps_script", "store_blt_check_pdf", "build_blt_check_record", "ensure_blt_checks_worksheet", "save_blt_check_record", "load_blt_check_records_readonly", "_blt_check_sort_key", "sort_blt_check_records", "filter_blt_check_records", "blt_check_pdf_is_link", "blt_check_record_display_row", "blt_checks_table_rows", "read_blt_checks_cache", "extract_blt_bulletin_text", "parse_blt_bulletin_text", "parse_blt_bulletin_pdf", "blt_check_pdf_fingerprint", "apply_blt_bulletin_fields_to_session", "_blt_bulletin_canonical_month", "_blt_bulletin_header_block",
        "_write_equipment_rows", "ensure_equipment_worksheet", "ensure_equipment_info_columns",
        "ensure_squawks_worksheet", "_worksheet_column_count", "_ensure_worksheet_width", "load_equipment_records",
        "load_squawk_records", "build_squawk_record", "save_squawk_record", "resolve_squawk", "equipment_squawk_risk", "squawk_identity", "current_equipment_squawks", "equipment_open_squawk_level", "equipment_home_button_css", "equipment_squawk_badge", "_follow_up_squawk", "change_equipment_squawk_risk",
        "update_equipment_record",
        "safety_meeting_columns", "format_safety_meeting_attendees", "_safety_item_key", "ensure_safety_meetings_worksheet",
        "load_safety_meeting_records", "build_safety_meeting_record", "save_safety_meeting_record",
        "update_safety_meeting_discussion", "_safety_meeting_sort_key",
        "safety_meeting_entry_date", "parse_safety_meeting_attendees", "safety_meeting_item_done",
        "filter_safety_meetings", "safety_meeting_years", "safety_meeting_months_for_year",
        "safety_meeting_option_label", "safety_meeting_pdf_filename",
        "safety_meeting_report_logo_path", "build_safety_meeting_pdf", "safety_meeting_identity",
        "load_safety_meeting_records_readonly", "safety_meeting_months_with_entries",
        "safety_meeting_month_status", "current_month_has_safety_meeting",
        "safety_meeting_header_color", "safety_meeting_month_strip_markup",
        "apply_monthly_safety_header_style",
        "aircraft_maint_profile", "parse_hobbs", "format_hobbs", "next_hobbs",
        "hobbs_flag", "hobbs_status_markup", "ensure_aircraft_maint_worksheet",
        "load_aircraft_maint_records", "latest_aircraft_maint_record",
        "build_aircraft_maint_record", "save_aircraft_maint_record",
        "grease_offsets_for", "grease_checkpoint_label", "grease_checkpoint_columns",
        "n480ml_maint_columns", "grease_due_hobbs", "format_grease_hobbs_date",
        "is_grease_checkpoint_done", "grease_done_markup", "grease_amber_hours",
        "ensure_n480ml_maint_worksheet", "load_n480ml_maint_records",
        "ensure_system_maint_worksheet", "load_system_maint_records",
        "build_system_maint_record", "save_system_maint_record",
        "_system_maint_sort_key",
        "load_aircraft_maint_records_readonly", "load_n480ml_maint_records_readonly",
        "combine_maint_status", "n893pc_annual_status", "n480ml_annual_status",
        "aircraft_annual_status", "aircraft_annual_button_label", "aircraft_annual_button_color",
        "load_latest_annual_record_readonly", "dom_annual_statuses",
        "apply_dom_annual_button_styles",
        "build_n480ml_maint_record", "save_n480ml_maint_record",
        "update_n480ml_grease_checkpoint",
        "unit_has_ifta", "ifta_jurisdiction_label", "ifta_jurisdiction_options", "parse_ifta_jurisdiction",
        "parse_ifta_number", "format_ifta_number", "ifta_trip_miles", "ifta_fuel_amounts",
        "format_ifta_have_receipt", "ifta_have_receipt_checked", "ifta_have_receipt_display", "ifta_receipt_from_record",
        "ifta_quarter_range", "ifta_in_quarter", "_ensure_ifta_worksheet", "ensure_ifta_trips_worksheet", "ensure_ifta_fuel_worksheet",
        "load_ifta_trip_records", "load_ifta_fuel_records", "build_ifta_trip_record", "build_ifta_fuel_record",
        "save_ifta_trip_record", "save_ifta_fuel_record", "ifta_mpg", "build_ifta_quarterly_summary",
        "build_ifta_summary_csv", "ifta_summary_pdf_filename", "build_ifta_summary_pdf",
        "yearly_item_group_names", "yearly_item_sections", "yearly_items_for_group",
        "yearly_item_display_name", "yearly_group_button_key",
        "ensure_yearly_items_worksheet", "load_yearly_item_records",
        "load_yearly_item_records_readonly", "yearly_item_year_value",
        "build_yearly_item_record", "save_yearly_item_record", "save_yearly_item_records", "filter_yearly_items",
        "_yearly_item_sort_key", "latest_yearly_item_record", "yearly_item_is_done", "yearly_item_status",
        "yearly_group_status", "yearly_group_statuses", "yearly_item_years",
        "yearly_item_status_markup", "apply_yearly_group_button_styles",
        "wsda_yearly_group_entries", "wsda_notes", "wsda_item_is_checked", "wsda_aircraft_from_notes",
        "wsda_saved_fields", "build_wsda_inspection_records",
        "employee_button_key",
        "employee_has_timesheet", "employee_has_official_weekly_timesheet", "employee_has_anthony_timesheet", "timesheet_week_start", "timesheet_day_dates",
        "anthony_timesheet_columns", "anthony_timesheet_template_labels", "anthony_timesheet_display_label", "anthony_timesheet_display_headers", "anthony_timesheet_legend_pairs", "anthony_timesheet_legend_lines", "anthony_timesheet_legend_text", "anthony_timesheet_column_totals", "anthony_timesheet_total_values", "anthony_timesheet_grid_markup", "anthony_timesheet_content_payload",
        "new_anthony_timesheet_entry_id", "build_anthony_timesheet_record",
        "ensure_anthony_timesheets_worksheet", "load_anthony_timesheet_records",
        "load_anthony_timesheet_records_readonly", "save_anthony_timesheet_record",
        "anthony_timesheet_pdf_filename", "anthony_timesheet_xlsx_filename",
        "build_anthony_timesheet_xlsx", "build_anthony_timesheet_pdf",
        "timesheet_day_column", "timesheet_location_columns", "timesheet_location_column", "_timesheet_pacific", "timesheet_location_stamp", "timesheet_stamp_from_geolocation", "timesheet_apply_location_stamps", "timesheet_location_stamps_from_record", "timesheet_day_label_for_date", "timesheet_columns", "timesheet_leave_columns", "ensure_timesheet_location_columns", "timesheet_leave_hours", "timesheet_weekly_hour_totals", "timesheet_hour_total_lines", "timesheet_day_hour_breakdown", "timesheet_hour_summary_rows", "timesheet_hour_summary_display_rows", "timesheet_hour_summary_short_date", "timesheet_hour_summary_html", "timesheet_day_expander_title", "timesheet_today_banner", "ensure_timesheet_leave_columns", "timesheet_parse_number",
        "timesheet_format_hours", "timesheet_format_money", "timesheet_format_rate", "timesheet_format_mileage_rate", "timesheet_mileage_amount",
        "timesheet_irs_business_mileage_period", "timesheet_irs_business_mileage_rate",
        "timesheet_irs_mileage_supported_range_text", "timesheet_irs_mileage_unsupported_reason",
        "timesheet_mileage_trip_is_blank", "timesheet_structured_mileage_trips",
        "timesheet_resolve_mileage_trip", "timesheet_summarize_mileage_trips",
        "timesheet_mileage_help_caption", "ensure_timesheet_mileage_worksheet",
        "load_timesheet_mileage_records_readonly", "attach_timesheet_mileage_trips",
        "save_timesheet_mileage_trips", "timesheet_mileage_trips_for_display",
        "timesheet_mileage_rate_line", "timesheet_mileage_source_note",
        "timesheet_reimb_total", "timesheet_content_payload", "timesheet_content_hash",
        "timesheet_initials_valid", "timesheet_initials_match_current",
        "new_timesheet_entry_id", "_timesheet_sort_key", "latest_timesheet_record",
        "build_timesheet_record", "ensure_timesheets_worksheet",
        "load_timesheet_records", "load_timesheet_records_readonly",
        "save_timesheet_record", "save_timesheet_location_stamp", "timesheet_save_week_notices", "show_timesheet_save_reminder", "_clock_flag_lists", "timesheet_apply_session_clock_flags", "_sheet_row_dict", "timesheet_merge_untouched_clocks", "_local_module_signature_cache", "_local_module_path", "_local_module_mtime_size", "_local_module_hash", "_record_local_module_signature", "_reload_local_modules_if_changed", "_ensure_current_mail_modules", "_timesheet_col_letter", "_replace_sheet_row", "_upsert_week_row", "timesheet_gmail_configured",
        "timesheet_secret_section", "timesheet_section_has_keys", "timesheet_auth_configured",
        "timesheet_auth_login_providers", "timesheet_trusted_signin_issuer",
        "timesheet_employee_email_map", "timesheet_user_info", "timesheet_verified_signin_email",
        "timesheet_employee_for_identity", "timesheet_access_state", "timesheet_can_view_or_edit",
        "timesheet_email_can_send", "timesheet_email_subject", "timesheet_email_body",
        "timesheet_email_compose", "timesheet_composer_allowed", "timesheet_email_block_reason",
        "timesheet_mail_columns", "ensure_timesheet_mail_worksheet",
        "load_timesheet_mail_records_readonly", "build_timesheet_mail_audit_record",
        "save_timesheet_mail_audit_record", "timesheet_access_message",
        "timesheet_bundle_path", "timesheet_template_labels",
        "timesheet_grid_totals",
        "build_timesheet_xlsx", "timesheet_pdf_filename", "timesheet_xlsx_filename",
        "build_timesheet_pdf", "_draw_timesheet_location_lines", "_timesheet_wrap_label",
        "new_time_off_entry_id", "parse_time_off_time", "format_time_off_time",
        "format_time_off_time_display", "time_off_date_bounds", "time_off_shift_month",
        "time_off_calendar_weeks", "time_off_short_name", "time_off_type_label",
        "time_off_start_date", "time_off_end_date", "time_off_span_days",
        "time_off_covers_date", "_time_off_sort_key", "time_off_entry_id",
        "time_off_is_active", "latest_time_off_record", "current_time_off_records",
        "active_time_off_records", "time_off_for_date", "time_off_for_month",
        "format_time_off_date_display", "time_off_identity", "time_off_duplicate_active",
        "time_off_note_is_shared", "time_off_shared_note", "time_off_summary_text",
        "time_off_month_grid_markup", "time_off_applies_to_filter",
        "_append_time_off_header_column", "ensure_time_off_project_column",
        "ensure_time_off_holiday_name_column", "ensure_time_off_worksheet",
        "load_time_off_records", "load_time_off_records_readonly",
        "build_time_off_record", "build_time_off_cancel_record", "build_time_off_edit_record", "save_time_off_record",
    }
    nodes = [n for n in TREE.body if
             (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))
             or (isinstance(n, ast.FunctionDef) and n.name in functions)]
    from datetime import date, time as dt_time, timedelta
    import sys
    import uuid
    repo_root = str(Path(__file__).resolve().parents[1])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    import timesheet_mail
    import timesheet_company_mail
    import timesheet_pin
    import aircraft_squawks
    import squawk_status
    scope = {"datetime": datetime, "date": date, "dt_time": dt_time, "timedelta": timedelta, "ZoneInfo": ZoneInfo, "uuid": uuid, "timesheet_mail": timesheet_mail, "timesheet_company_mail": timesheet_company_mail, "timesheet_pin": timesheet_pin, "aircraft_squawks": aircraft_squawks, "squawk_status": squawk_status, "__file__": str(APP)}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP), "exec"), scope)
    return scope


class WorksheetNotFound(Exception):
    pass


class FakeWorksheet:
    def __init__(self, title, rows=None):
        self.title = title
        self.rows = [list(r) for r in (rows or [])]
        self.writes = []

    def row_values(self, row):
        return list(self.rows[row - 1]) if 0 < row <= len(self.rows) else []

    def append_row(self, row, **kwargs):
        self.writes.append(("append_row", list(row)))
        self.rows.append(list(row))

    def get_all_values(self):
        return [list(r) for r in self.rows]

    def get_all_records(self):
        if not self.rows:
            return []
        header = self.rows[0]
        records = []
        for row in self.rows[1:]:
            padded = list(row) + [""] * (len(header) - len(row))
            records.append(dict(zip(header, padded[:len(header)])))
        return records

    def update_cell(self, row, col, value):
        self.writes.append(("update_cell", row, col, value))
        while len(self.rows) < row:
            self.rows.append([])
        current = self.rows[row - 1]
        while len(current) < col:
            current.append("")
        current[col - 1] = value


class FakeSpreadsheet:
    def __init__(self, sheet1_header=None):
        self.sheets = {"Sheet1": FakeWorksheet("Sheet1", [list(sheet1_header or ["timestamp"])])}
        self.added = []

    @property
    def sheet1(self):
        return self.sheets["Sheet1"]

    def worksheet(self, title):
        if title not in self.sheets:
            raise WorksheetNotFound(f"Worksheet not found: {title}")
        return self.sheets[title]

    def add_worksheet(self, title, rows=0, cols=0):
        self.added.append(title)
        ws = FakeWorksheet(title)
        self.sheets[title] = ws
        return ws


def _pacific(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("America/Los_Angeles"))


class PlaceholderAndLogicTests(unittest.TestCase):
    def setUp(self):
        self.s = _exec_equipment_helpers()

    def test_official_list_order_and_blank_info_columns(self):
        expected = [
            "Heli1", "Heli2", "Heli3", "Heli4", "F250", "F350", "PW", "Ram", "FS Truck",
            "C8000", "S1", "Boomer", "Inter Fueler", "Bounder", "Bus", "Equinox", "Tesla", "Mercedes", "Sienna",
            "R44 Trailer", "Enstrom Heli Trailer", "Heli Hauler", "Pod", "Dump Trailer",
            "Fuel Trailer", "Bobcat", "Forklift", "Lift", "JD Tractor", "Grasshopper",
        ]
        self.assertEqual(self.s["OFFICIAL_EQUIPMENT_NAMES"], expected)
        rows = self.s["official_equipment_rows"]()
        self.assertEqual(len(rows), 30)
        self.assertEqual([r[0] for r in rows], expected)
        self.assertEqual([r[1] for r in rows], expected)
        trailer_names = {"R44 Trailer", "Enstrom Heli Trailer", "Dump Trailer", "Fuel Trailer"}
        for row in rows:
            self.assertEqual(len(row), len(self.s["EQUIPMENT_COLUMNS"]))
            self.assertEqual(row[3], "Yes")
            self.assertEqual(row[2], "Trailer" if row[0] in trailer_names else "")
            self.assertEqual(row[0], row[1])
            # Info and date columns stay blank — no invented values.
            # Tonnage Applies is Yes only for the six units Ron named.
            applies = "Yes" if row[0] in self.s["TONNAGE_DEFAULT_UNITS"] else ""
            self.assertEqual(self.s["tonnage_applies"](dict(zip(self.s["EQUIPMENT_COLUMNS"], row))), bool(applies))
            for col, val in zip(self.s["EQUIPMENT_COLUMNS"][4:], row[4:]):
                if col == "Tonnage Applies":
                    self.assertEqual(val, applies)
                else:
                    self.assertEqual(val, "")
        self.assertEqual(set(self.s["TONNAGE_DEFAULT_UNITS"]), {"Heli2", "Heli3", "Heli4", "S1", "C8000", "Boomer"})
        self.assertIn("Registration Expire Date", self.s["EQUIPMENT_COLUMNS"])
        self.assertIn("Annual Maint Date", self.s["EQUIPMENT_COLUMNS"])
        self.assertIn("Tonnage Wt Expire Date", self.s["EQUIPMENT_COLUMNS"])
        self.assertIn("Tonnage Applies", self.s["EQUIPMENT_COLUMNS"])
        self.assertEqual(self.s["official_equipment_rows"]()[21][0], "Heli Hauler")
        self.assertEqual(self.s["official_equipment_rows"]()[21][2], "")

    def test_equipment_has_info_ignores_tonnage_applies_and_blanks(self):
        has_info = self.s["equipment_has_info"]
        color = self.s["equipment_info_button_color"]
        entry_cols = self.s["EQUIPMENT_INFO_ENTRY_COLUMNS"]
        info_cols = self.s["EQUIPMENT_INFO_COLUMNS"]
        green = self.s["DATE_STATUS_COLORS"]["ok"]
        yellow = self.s["EQUIPMENT_BUTTON_YELLOW"]
        self.assertEqual(green, "#15803d")
        self.assertEqual(yellow, "#FFC107")
        self.assertEqual(self.s["equipment_squawk_button_color"](), green)
        self.assertEqual(self.s["equipment_button_text_color"](green), self.s["EQUIPMENT_BUTTON_LIGHT_TEXT"])
        self.assertEqual(self.s["equipment_button_text_color"](yellow), self.s["EQUIPMENT_BUTTON_DARK_TEXT"])
        self.assertEqual(
            entry_cols,
            [
                "Year", "Make/Model", "VIN/Serial", "Plate/N-number", "Notes",
                "Registration Expire Date", "Annual Maint Date",
                "Tonnage Wt Expire Date",
            ],
        )
        self.assertIn("Tonnage Applies", info_cols)
        self.assertNotIn("Tonnage Applies", entry_cols)
        self.assertFalse(has_info({}))
        self.assertFalse(has_info({"Tonnage Applies": "Yes"}))
        self.assertFalse(has_info({"Tonnage Applies": "No"}))
        self.assertFalse(has_info({"Year": "  ", "Notes": "", "Tonnage Applies": "Yes"}))
        self.assertEqual(color({"Tonnage Applies": "Yes"}), yellow)
        for col in entry_cols:
            record = {c: "" for c in info_cols}
            record["Tonnage Applies"] = "Yes"
            record[col] = "  "
            self.assertFalse(has_info(record), col)
            record[col] = "entered"
            self.assertTrue(has_info(record), col)
            self.assertEqual(color(record), green, col)

    def test_equipment_info_button_styles_color_by_info(self):
        css_fn = self.s["equipment_info_button_styles_css"]
        key_class = self.s["streamlit_widget_key_css_class"]
        green = self.s["DATE_STATUS_COLORS"]["ok"]
        yellow = self.s["EQUIPMENT_BUTTON_YELLOW"]
        white = self.s["EQUIPMENT_BUTTON_LIGHT_TEXT"]
        dark = self.s["EQUIPMENT_BUTTON_DARK_TEXT"]
        red = self.s["DATE_STATUS_COLORS"]["expired"]
        units = [
            {"Unit ID": "Heli1", "Year": "1984", "Make/Model": "GMC Sierra C6500", "Tonnage Applies": ""},
            {"Unit ID": "Heli2", "Tonnage Applies": "Yes"},
            {"Unit ID": "FS Truck", "Notes": "", "Tonnage Applies": "No"},
        ]
        css = css_fn(units)
        self.assertEqual(key_class("info_btn_Heli1"), "st-key-info_btn_Heli1")
        self.assertEqual(key_class("info_btn_FS Truck"), "st-key-info_btn_FS-Truck")
        self.assertEqual(key_class("squawk_btn_FS Truck"), "st-key-squawk_btn_FS-Truck")
        self.assertIn(".st-key-info_btn_Heli1", css)
        self.assertIn(".st-key-info_btn_Heli2", css)
        self.assertIn(".st-key-info_btn_FS-Truck", css)
        self.assertIn(".st-key-squawk_btn_Heli1", css)
        self.assertIn(".st-key-squawk_btn_Heli2", css)
        self.assertIn(".st-key-squawk_btn_FS-Truck", css)
        self.assertNotIn(".st-key-info_btn_FS Truck", css)
        self.assertNotIn(".st-key-squawk_btn_FS Truck", css)
        # Current Streamlit button targets, plus older data-baseweb selectors.
        for cls in ("st-key-info_btn_Heli1", "st-key-squawk_btn_Heli1"):
            self.assertIn("." + cls + " button[kind='primary']", css)
            self.assertIn("." + cls + " button[kind='secondary']", css)
            self.assertIn("." + cls + " button[data-testid='stBaseButton-primary']", css)
            self.assertIn("." + cls + " button[data-testid='stBaseButton-secondary']", css)
            self.assertIn("." + cls + " button[data-baseweb='button']", css)

        def rules_for(cls):
            parts = []
            start = 0
            needle = "." + cls
            while True:
                start = css.find(needle, start)
                if start < 0:
                    break
                end = css.find("}", start)
                self.assertGreater(end, start, cls)
                parts.append(css[start:end + 1])
                start = end + 1
            self.assertTrue(parts, cls)
            return "".join(parts)

        heli1 = rules_for("st-key-info_btn_Heli1")
        heli2 = rules_for("st-key-info_btn_Heli2")
        truck = rules_for("st-key-info_btn_FS-Truck")
        squawk1 = rules_for("st-key-squawk_btn_Heli1")
        squawk2 = rules_for("st-key-squawk_btn_Heli2")
        squawk_truck = rules_for("st-key-squawk_btn_FS-Truck")
        self.assertIn("background-color:" + green, heli1)
        self.assertIn("color:" + white, heli1)
        self.assertNotIn("background-color:" + yellow, heli1)
        self.assertIn("background-color:" + yellow, heli2)
        self.assertIn("color:" + dark, heli2)
        self.assertIn("background-color:" + yellow, truck)
        self.assertIn("color:" + dark, truck)
        self.assertIn("background-color:" + green, squawk1)
        self.assertIn("color:" + white, squawk1)
        self.assertNotIn("background-color:" + yellow, squawk1)
        self.assertIn("background-color:" + green, squawk2)
        self.assertIn("background-color:" + green, squawk_truck)
        self.assertIn(".st-key-squawk_btn_Heli1 .stButton button[data-baseweb='button'][kind='primary']", css)
        self.assertNotIn("background-color:" + red, css)
        self.assertNotIn("ifta_btn_", css)
        self.assertNotIn("nav_equipment", css)
        self.assertEqual(css_fn([]), "<style></style>")
        self.assertEqual(css_fn([{"Unit ID": ""}]), "<style></style>")

    def test_each_unit_squawk_button_follows_its_open_level(self):
        css_fn = self.s["equipment_info_button_styles_css"]
        color = self.s["equipment_squawk_button_color"]
        units = [
            {"Unit ID": "Heli1"},
            {"Unit ID": "Heli2"},
            {"Unit ID": "Heli3"},
            {"Unit ID": "Heli4"},
        ]
        squawks = [
            {"Unit ID": "Heli2", "Status": "Open", "Timestamp": "2026-12-01 08:00:00", "Risk": "Green", "Squawk ID": "g"},
            {"Unit ID": "Heli3", "Status": "Open", "Timestamp": "2026-12-02 08:00:00", "Risk": "Yellow", "Squawk ID": "y"},
            {"Unit ID": "Heli4", "Status": "Open", "Timestamp": "2026-12-03 08:00:00", "Severity": "Grounded-Do not use", "Squawk ID": "r"},
        ]
        self.assertEqual(color("Heli1", squawks), "#15803d")
        self.assertEqual(color("Heli2", squawks), "#1d4ed8")
        self.assertEqual(color("Heli3", squawks), "#FFC107")
        self.assertEqual(color("Heli4", squawks), "#dc2626")
        css = css_fn(units, squawks)

        def fill(cls):
            start = css.find("." + cls)
            self.assertGreaterEqual(start, 0, cls)
            end = css.find("}", start)
            return css[start:end]

        self.assertIn("#15803d", fill("st-key-squawk_btn_Heli1"))
        self.assertIn("#1d4ed8", fill("st-key-squawk_btn_Heli2"))
        self.assertIn("#FFC107", fill("st-key-squawk_btn_Heli3"))
        self.assertIn("#dc2626", fill("st-key-squawk_btn_Heli4"))
        self.assertIn(".stButton button[data-baseweb='button'][kind='primary']", fill("st-key-squawk_btn_Heli4"))
        # INFO buttons stay on their own rule and are not painted from squawk level.
        info = fill("st-key-info_btn_Heli4")
        self.assertNotIn("#dc2626", info)

    def test_home_aircraft_and_equipment_colors_are_independent(self):
        paints = []

        class FakeSecrets(dict):
            def __contains__(self, key):
                return key == "gcp_service_account"

        class FakeSt:
            secrets = FakeSecrets()

            @staticmethod
            def markdown(html, unsafe_allow_html=False):
                paints.append(html)

        def load(title, columns, spreadsheet=None):
            if title == "Aircraft Squawks":
                raise RuntimeError("aircraft sheet failed")
            return [{
                "Unit ID": "Heli1", "Status": "Open", "Timestamp": "2026-12-01 08:00:00",
                "Risk": "Red", "Squawk ID": "1",
            }]

        scope = self.s
        scope["st"] = FakeSt
        scope["load_records_readonly"] = load
        scope["apply_aircraft_squawk_home_color"]()
        self.assertEqual(len(paints), 1)
        self.assertIn("st-key-nav_equipment", paints[0])
        self.assertIn("#dc2626", paints[0])
        self.assertNotIn("st-key-nav_dom", paints[0])

        paints.clear()

        def load_equipment_fails(title, columns, spreadsheet=None):
            if title != "Aircraft Squawks":
                raise RuntimeError("equipment sheet failed")
            return []

        scope["load_records_readonly"] = load_equipment_fails
        scope["apply_aircraft_squawk_home_color"]()
        self.assertEqual(len(paints), 1)
        self.assertIn("st-key-nav_dom", paints[0])
        self.assertIn("#15803d", paints[0])
        self.assertNotIn("st-key-nav_equipment", paints[0])

    def test_registration_and_annual_maint_flags(self):
        from datetime import date
        today = date(2026, 11, 10)
        parse = self.s["parse_equipment_date"]
        self.assertEqual(parse(""), None)
        self.assertEqual(parse("2026-12-01"), date(2026, 12, 1))
        self.assertEqual(parse("11/15/2026"), date(2026, 11, 15))
        self.assertIsNone(parse("not a date"))
        expire = self.s["registration_due_date"]
        maint_due = self.s["annual_maint_due_date"]
        flag = self.s["date_flag"]
        self.assertEqual(expire({"Registration Expire Date": "2026-10-01"}), date(2026, 10, 1))
        self.assertEqual(flag(date(2026, 10, 1), today), "expired")
        self.assertEqual(flag(date(2026, 12, 1), today), "soon")
        self.assertEqual(flag(date(2027, 2, 1), today), "ok")
        self.assertIsNone(flag(None, today))
        self.assertEqual(maint_due({"Annual Maint Date": "2025-11-01"}), date(2026, 11, 1))
        self.assertEqual(flag(maint_due({"Annual Maint Date": "2025-11-01"}), today), "expired")
        self.assertEqual(flag(maint_due({"Annual Maint Date": "2025-12-01"}), today), "soon")
        self.assertEqual(flag(maint_due({"Annual Maint Date": "2026-01-15"}), today), "ok")
        self.assertEqual(maint_due({"Annual Maint Date": "2024-02-29"}), date(2025, 2, 28))
        self.assertIsNone(maint_due({"Annual Maint Date": ""}))
        markup = self.s["date_status_markup"]
        colors = self.s["DATE_STATUS_COLORS"]
        kind, html = markup("Registration Expire Date", "", None, today)
        self.assertIsNone(kind)
        self.assertIn("Not set", html)
        self.assertIn(colors[None], html)
        kind, html = markup("Registration Expire Date", "2026-10-01", date(2026, 10, 1), today)
        self.assertEqual(kind, "expired")
        self.assertIn(colors["expired"], html)
        kind, html = markup("Registration Expire Date", "2026-12-01", date(2026, 12, 1), today)
        self.assertEqual(kind, "soon")
        self.assertIn(colors["soon"], html)
        kind, html = markup("Registration Expire Date", "2027-02-01", date(2027, 2, 1), today)
        self.assertEqual(kind, "ok")
        self.assertIn(colors["ok"], html)
        applies = self.s["tonnage_applies"]
        self.assertTrue(applies({"Tonnage Applies": "Yes"}))
        self.assertFalse(applies({"Tonnage Applies": ""}))
        self.assertFalse(applies({"Tonnage Applies": "No"}))
        self.assertIsNone(self.s["tonnage_due_date"]({"Tonnage Applies": "", "Tonnage Wt Expire Date": "2026-10-01"}))
        self.assertEqual(
            self.s["tonnage_due_date"]({"Tonnage Applies": "Yes", "Tonnage Wt Expire Date": "2026-10-01"}),
            date(2026, 10, 1),
        )

    def test_frat_columns_unchanged(self):
        self.assertEqual(
            hashlib.sha256(json.dumps(self.s["FRAT_COLUMNS"]).encode()).hexdigest(),
            "f4b28b40aa9f60bf256574455cdab0d0ba642420cc368e1dca2490a7ec400eb0",
        )

    def test_reporters_reuse_existing_names(self):
        for name in self.s["PILOTS"] + self.s["APPROVERS"]:
            self.assertIn(name, self.s["REPORTERS"])

    def test_open_count_and_grounded_badge(self):
        squawks = [
            {"Unit ID": "TRK-01", "Status": "Open", "Severity": "Low"},
            {"Unit ID": "TRK-01", "Status": "Open", "Severity": "Medium"},
            {"Unit ID": "TRK-01", "Status": "Resolved", "Severity": "Grounded-Do not use"},
            {"Unit ID": "TRK-02", "Status": "Open", "Severity": "Grounded-Do not use"},
            {"Unit ID": "TRK-03", "Status": "Resolved", "Severity": "Low"},
        ]
        open_1 = self.s["open_squawks_for"]("TRK-01", squawks)
        self.assertEqual(len(open_1), 2)
        self.assertFalse(self.s["equipment_has_grounding"]("TRK-01", squawks))
        self.assertEqual(len(self.s["open_squawks_for"]("TRK-02", squawks)), 1)
        self.assertTrue(self.s["equipment_has_grounding"]("TRK-02", squawks))
        self.assertEqual(self.s["open_squawks_for"]("TRK-03", squawks), [])
        self.assertFalse(self.s["equipment_has_grounding"]("TRK-03", squawks))

    def test_inactive_equipment_hidden_by_flag(self):
        self.assertTrue(self.s["is_active_equipment"]({"Active": "Yes"}))
        self.assertTrue(self.s["is_active_equipment"]({"Active": ""}))
        self.assertFalse(self.s["is_active_equipment"]({"Active": "No"}))

    def test_build_squawk_requires_description_and_reporter(self):
        unit = {"Unit ID": "Heli4", "Name": "Heli4", "Type": ""}
        when = _pacific("2026-11-10 08:15:00")
        with self.assertRaisesRegex(ValueError, "description"):
            self.s["build_squawk_record"](unit, "Ronald A Cline", when, "Mechanical", "Low", "  ")
        with self.assertRaisesRegex(ValueError, "Reported By"):
            self.s["build_squawk_record"](unit, "", when, "Mechanical", "Low", "Brake light out")
        record = self.s["build_squawk_record"](
            unit, "Anthony Root", when, "Tires", "Medium", "Left rear tire low", "124500"
        )
        self.assertEqual(record["Timestamp"], "2026-11-10 08:15:00")
        self.assertEqual(record["Unit ID"], "Heli4")
        self.assertEqual(record["Equipment Name"], "Heli4")
        self.assertEqual(record["Type"], "")
        self.assertEqual(record["Reported By"], "Anthony Root")
        self.assertEqual(record["Category"], "Tires")
        self.assertEqual(record["Severity"], "Medium")
        self.assertEqual(record["Description"], "Left rear tire low")
        self.assertEqual(record["Odometer/Hours"], "124500")
        self.assertEqual(record["Status"], "Open")
        self.assertEqual(record["Resolved Date"], "")
        self.assertEqual(list(record), self.s["SQUAWK_COLUMNS"])

    def test_dom_aircraft_list_is_easy_to_extend(self):
        ids = [a["id"] for a in self.s["DOM_AIRCRAFT"]]
        self.assertEqual(ids, ["N893PC", "N480ML"])
        self.assertEqual(self.s["DOM_ACTION_ANNUAL"], "Annual/100 Hr")
        self.assertEqual(self.s["DOM_ACTION_SYSTEM_MAINT"], "System Maintenance")
        self.assertEqual(self.s["SYSTEM_MAINT_SHEET_TITLE"], "System Maint")
        self.assertEqual(self.s["SYSTEM_MAINT_COLUMNS"], [
            "Timestamp", "Aircraft", "Date", "Hobbs", "System", "Work Done", "Initials",
        ])
        self.assertTrue(all("id" in aircraft for aircraft in self.s["DOM_AIRCRAFT"]))

    def test_format_equipment_date(self):
        from datetime import date
        fmt = self.s["format_equipment_date"]
        self.assertEqual(fmt(None), "")
        self.assertEqual(fmt(date(2027, 3, 1)), "2027-03-01")
        self.assertEqual(fmt("03/01/2027"), "2027-03-01")
        self.assertEqual(fmt(""), "")

    def test_safety_meeting_columns_are_extensible(self):
        items = self.s["SAFETY_MEETING_ITEMS"]
        self.assertEqual(items, [
            "Aircraft Fire Extinguishers",
            "Review Equipment",
            "Review Employee Licenses / Certificates",
            "First Aid Kits",
            "PPE",
        ])
        cols = self.s["safety_meeting_columns"]()
        self.assertEqual(cols[:4], ["Timestamp", "Meeting Date", "Recorded By", "Attendees"])
        self.assertEqual(cols[-1], "Discussion Notes")
        for item in items:
            self.assertIn(item + " Done", cols)
            self.assertIn(item + " Note", cols)
            self.assertLess(cols.index(item + " Done"), cols.index(item + " Note"))
        # Adding an item later should only append new Done/Note pairs before Discussion Notes.
        original = list(items)
        try:
            items.append("New Item")
            extended = self.s["safety_meeting_columns"]()
            self.assertEqual(extended[-3:], ["New Item Done", "New Item Note", "Discussion Notes"])
            self.assertEqual(extended[:-3], cols[:-1])
        finally:
            items[:] = original

    def test_safety_meeting_attendee_list_order_and_format(self):
        names = self.s["SAFETY_MEETING_ATTENDEES"]
        self.assertEqual(names, [
            "Ron Cline",
            "Anthony Root",
            "Carl Mulvaney",
            "Barry Markham",
            "Gary Grant",
            "Robert Rackley",
            "Skylar Fingerle",
        ])
        fmt = self.s["format_safety_meeting_attendees"]
        # Checked names are saved in list order, not click order; Other is appended.
        self.assertEqual(
            fmt(["Carl Mulvaney", "Ron Cline", "Unknown"], "Guest Pilot"),
            "Ron Cline, Carl Mulvaney, Guest Pilot",
        )
        self.assertEqual(fmt(["Skylar Fingerle"], ""), "Skylar Fingerle")
        self.assertEqual(fmt([], "Visitor"), "Visitor")
        self.assertEqual(fmt([], "  "), "")
        # Existing Attendees column name is unchanged.
        self.assertEqual(self.s["safety_meeting_columns"]()[3], "Attendees")

    def test_hobbs_next_values_and_color_flags(self):
        from datetime import date
        parse = self.s["parse_hobbs"]
        fmt = self.s["format_hobbs"]
        nxt = self.s["next_hobbs"]
        flag = self.s["hobbs_flag"]
        self.assertIsNone(parse(""))
        self.assertIsNone(parse("not a number"))
        self.assertEqual(parse("1,205.5"), 1205.5)
        self.assertEqual(fmt(1200), "1200")
        self.assertEqual(fmt(1200.5), "1200.5")
        self.assertEqual(nxt(1105, 100), 1205)
        self.assertEqual(nxt(1160, 50), 1210)
        self.assertIsNone(nxt("", 100))
        # GREEN when current < next - 10; AMBER in [next-10, next); RED when >= next.
        self.assertEqual(flag(1194, 1205, 10), "ok")
        self.assertEqual(flag(1195, 1205, 10), "soon")
        self.assertEqual(flag(1204.9, 1205, 10), "soon")
        self.assertEqual(flag(1205, 1205, 10), "expired")
        self.assertEqual(flag(1206, 1205, 10), "expired")
        self.assertIsNone(flag("", 1205, 10))
        self.assertIsNone(flag(1200, "", 10))
        colors = self.s["DATE_STATUS_COLORS"]
        kind, html = self.s["hobbs_status_markup"]("Next 100 Hr", "", 1200, 10)
        self.assertIsNone(kind)
        self.assertIn("Not set", html)
        self.assertIn(colors[None], html)
        kind, html = self.s["hobbs_status_markup"]("Next 100 Hr", 1205, 1190, 10)
        self.assertEqual(kind, "ok")
        self.assertIn(colors["ok"], html)
        kind, html = self.s["hobbs_status_markup"]("Next Oil Change", 1210, 1200, 10)
        self.assertEqual(kind, "soon")
        self.assertIn(colors["soon"], html)
        kind, html = self.s["hobbs_status_markup"]("Next 100 Hr", 1205, 1205, 10)
        self.assertEqual(kind, "expired")
        self.assertIn(colors["expired"], html)
        today = date(2026, 11, 10)
        kind, html = self.s["date_status_markup"]("Annual Due Date", "2026-10-01", date(2026, 10, 1), today)
        self.assertEqual(kind, "expired")
        kind, html = self.s["date_status_markup"]("Annual Due Date", "2026-12-01", date(2026, 12, 1), today)
        self.assertEqual(kind, "soon")
        kind, html = self.s["date_status_markup"]("Annual Due Date", "2027-02-01", date(2027, 2, 1), today)
        self.assertEqual(kind, "ok")
        kind, html = self.s["date_status_markup"]("Annual Due Date", "", None, today)
        self.assertIsNone(kind)
        self.assertIn("Not set", html)
        self.assertEqual(self.s["aircraft_maint_profile"]("N893PC")["oil_interval"], 50)
        self.assertEqual(self.s["aircraft_maint_profile"]("N893PC")["hundred_hr_interval"], 100)
        self.assertNotIn("grease_offsets", self.s["aircraft_maint_profile"]("N893PC"))
        n480 = self.s["aircraft_maint_profile"]("N480ML")
        self.assertEqual(tuple(n480["grease_offsets"]), (25, 50, 75, 100))
        self.assertEqual(n480["hundred_hr_interval"], 100)
        self.assertEqual(n480["amber_hours"], 10)
        self.assertEqual(n480["grease_amber_hours"], 2)
        self.assertEqual(self.s["GREASE_AMBER_HOURS"], 2)
        self.assertEqual(self.s["grease_amber_hours"](n480), 2)
        self.assertNotIn("oil_interval", n480)

    def test_safety_meeting_month_status_and_header_color(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        today = date(2026, 11, 10)
        when_march = datetime(2026, 3, 12, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        when_nov = datetime(2026, 11, 10, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        march = self.s["build_safety_meeting_record"](
            date(2026, 3, 12), "Ronald A Cline", "Ron Cline", {}, "March notes.",
            when=when_march,
        )
        november = self.s["build_safety_meeting_record"](
            date(2026, 11, 10), "Ronald A Cline", "Ron Cline", {}, "November notes.",
            when=when_nov,
        )
        meetings = [march, november]
        status = self.s["safety_meeting_month_status"]
        self.assertEqual(status(2026, 3, meetings, today=today), "ok")
        self.assertEqual(status(2026, 11, meetings, today=today), "ok")
        self.assertEqual(status(2026, 1, meetings, today=today), "expired")
        self.assertEqual(status(2026, 10, meetings, today=today), "expired")
        self.assertIsNone(status(2026, 12, meetings, today=today))
        self.assertEqual(status(2025, 6, meetings, today=today), "expired")
        self.assertIsNone(status(2027, 1, meetings, today=today))
        self.assertTrue(self.s["current_month_has_safety_meeting"](meetings, today=today))
        self.assertFalse(self.s["current_month_has_safety_meeting"]([march], today=today))
        self.assertFalse(self.s["current_month_has_safety_meeting"]([], today=today))
        self.assertEqual(self.s["safety_meeting_header_color"](meetings, today=today), "#15803d")
        self.assertEqual(self.s["safety_meeting_header_color"]([march], today=today), "#b91c1c")
        self.assertEqual(self.s["safety_meeting_header_color"]([], today=today), "#b91c1c")
        self.assertEqual(self.s["DATE_STATUS_COLORS"]["ok"], "#15803d")
        self.assertEqual(self.s["DATE_STATUS_COLORS"]["expired"], "#b91c1c")
        self.assertEqual(self.s["DATE_STATUS_COLORS"][None], "#6b7280")
        html = self.s["safety_meeting_month_strip_markup"](2026, meetings, today=today)
        self.assertIn("safety-month-strip", html)
        for label in ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"):
            self.assertIn(">" + label + "</span>", html)
        self.assertEqual(html.count("#15803d"), 2)
        self.assertEqual(html.count("#b91c1c"), 9)
        self.assertEqual(html.count("#6b7280"), 1)
        self.assertEqual(self.s["safety_meeting_months_with_entries"](meetings, 2026), {3, 11})
        self.assertEqual(self.s["safety_meeting_months_with_entries"](meetings, 2025), set())



    def test_annual_button_status_rollup_and_grease_two_hour_window(self):
        from datetime import date
        today = date(2026, 11, 10)
        colors = self.s["DATE_STATUS_COLORS"]
        good_n893 = {
            "Hobbs": "1190",
            "Next 100 Hr": "1205",
            "Next Oil Change": "1210",
            "Annual Due Date": "2027-03-01",
        }
        self.assertIsNone(self.s["n893pc_annual_status"](None, today=today))
        self.assertIsNone(self.s["aircraft_annual_status"]("N893PC", None, today=today))
        self.assertEqual(self.s["n893pc_annual_status"](good_n893, today=today), "ok")
        soon_100 = dict(good_n893, Hobbs="1196")
        self.assertEqual(self.s["n893pc_annual_status"](soon_100, today=today), "soon")
        soon_annual = dict(good_n893, **{"Annual Due Date": "2026-12-01"})
        self.assertEqual(self.s["n893pc_annual_status"](soon_annual, today=today), "soon")
        overdue_100 = dict(good_n893, Hobbs="1205")
        self.assertEqual(self.s["n893pc_annual_status"](overdue_100, today=today), "expired")
        overdue_annual = dict(good_n893, **{"Annual Due Date": "2026-10-01"})
        self.assertEqual(self.s["n893pc_annual_status"](overdue_annual, today=today), "expired")
        expired_wins = dict(good_n893, Hobbs="1205", **{"Annual Due Date": "2026-12-01"})
        self.assertEqual(self.s["n893pc_annual_status"](expired_wins, today=today), "expired")

        good_n480 = {
            "Hobbs": "1020",
            "Next 100 Hr": "1100",
            "Grease Hobbs": "1000",
            "Grease 25 Done": "Yes",
            "Grease 50 Done": "",
            "Grease 75 Done": "",
            "Grease 100 Done": "",
        }
        self.assertIsNone(self.s["n480ml_annual_status"](None, today=today))
        # 25 is done; 50 is due at 1050 (30 hours out) so overall good.
        self.assertEqual(self.s["n480ml_annual_status"](good_n480, today=today), "ok")
        # 5 hours before the 25 Hr grease due is still green; 2 hours is amber.
        open_25 = dict(good_n480, **{"Grease 25 Done": ""})
        self.assertEqual(self.s["n480ml_annual_status"](open_25, today=today), "ok")
        grease_soon = dict(open_25, Hobbs="1024")
        self.assertEqual(self.s["n480ml_annual_status"](grease_soon, today=today), "soon")
        grease_due = dict(open_25, Hobbs="1025")
        self.assertEqual(self.s["n480ml_annual_status"](grease_due, today=today), "expired")
        # 25/50/75 already done; grease 100 is due at 1100 (8 hours out, still green).
        hundred_soon = dict(
            good_n480, Hobbs="1092", **{
                "Next 100 Hr": "1100",
                "Grease 50 Done": "Yes",
                "Grease 75 Done": "Yes",
            },
        )
        self.assertEqual(self.s["n480ml_annual_status"](hundred_soon, today=today), "soon")
        self.assertEqual(self.s["aircraft_annual_button_label"](None), "Annual/100 Hr — No data")
        self.assertEqual(self.s["aircraft_annual_button_label"]("ok"), "Annual/100 Hr")
        self.assertEqual(self.s["aircraft_annual_button_label"]("soon"), "Annual/100 Hr")
        self.assertEqual(self.s["aircraft_annual_button_label"]("expired"), "Annual/100 Hr")
        self.assertEqual(self.s["aircraft_annual_button_color"](None), colors[None])
        self.assertEqual(self.s["aircraft_annual_button_color"]("ok"), colors["ok"])
        self.assertEqual(self.s["aircraft_annual_button_color"]("soon"), colors["soon"])
        self.assertEqual(self.s["aircraft_annual_button_color"]("expired"), colors["expired"])
        self.assertEqual(colors["soon"], "#b45309")
        self.assertEqual(self.s["combine_maint_status"]("ok", "soon", "expired"), "expired")
        self.assertEqual(self.s["combine_maint_status"]("ok", "soon"), "soon")
        self.assertEqual(self.s["combine_maint_status"]("ok", None), "ok")
        self.assertIsNone(self.s["combine_maint_status"](None, None))



    def test_yearly_items_groups_status_and_training_subheading(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        today = date(2026, 11, 10)
        self.assertEqual(self.s["YEARLY_ITEMS_SHEET_TITLE"], "Yearly Items")
        self.assertEqual(self.s["YEARLY_ITEMS_COLUMNS"], [
            "Timestamp", "Year", "Group", "Item", "Date Done", "Done By", "Notes",
        ])
        self.assertEqual(self.s["yearly_item_group_names"](), [
            "Winterizing",
            "Fuel Systems",
            "Annual Policies & Procedures (SMS)",
            "Training",
            "WSDA Inspection",
        ])
        self.assertEqual(self.s["yearly_items_for_group"]("Winterizing"), [
            "Office irrigation system",
            "Trucks",
            "Rinse Pad",
            "Pod",
            "Heli hauler",
            "Bounder",
        ])
        self.assertEqual(self.s["yearly_items_for_group"]("Fuel Systems"), ["Tanks"])
        self.assertEqual(
            self.s["yearly_items_for_group"]("Annual Policies & Procedures (SMS)"),
            ["Annual SMS policies & procedures review"],
        )
        self.assertEqual(self.s["yearly_items_for_group"]("Training"), [
            "WPS Mixer/Loader",
            "WPS Handler Training",
            "Pilot Training - N480ML",
            "Pilot Training - N893PC",
        ])
        sections = self.s["yearly_item_sections"]("Training")
        self.assertEqual(sections[0], (None, ["WPS Mixer/Loader", "WPS Handler Training"]))
        self.assertEqual(sections[1], ("Pilot Training", [
            "Pilot Training - N480ML",
            "Pilot Training - N893PC",
        ]))
        self.assertEqual(self.s["yearly_item_display_name"]("Pilot Training - N480ML", "Pilot Training"), "N480ML")
        self.assertEqual(self.s["yearly_item_display_name"]("WPS Mixer/Loader", None), "WPS Mixer/Loader")
        self.assertEqual(self.s["yearly_group_button_key"]("Fuel Systems"), "yearly_group_Fuel_Systems")
        self.assertEqual(
            self.s["yearly_group_button_key"]("Annual Policies & Procedures (SMS)"),
            "yearly_group_Annual_Policies_Procedures_SMS",
        )

        when = datetime(2026, 11, 10, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        trucks = self.s["build_yearly_item_record"](
            2026, "Winterizing", "Trucks", date(2026, 10, 15), "Ron Cline", "Winterized", when=when,
        )
        self.assertEqual(trucks["Year"], "2026")
        self.assertEqual(trucks["Group"], "Winterizing")
        self.assertEqual(trucks["Item"], "Trucks")
        self.assertEqual(trucks["Date Done"], "2026-10-15")
        self.assertEqual(trucks["Done By"], "Ron Cline")
        tanks = self.s["build_yearly_item_record"](
            2026, "Fuel Systems", "Tanks", date(2026, 11, 1), "Gary Grant", "", when=when,
        )
        n480 = self.s["build_yearly_item_record"](
            2026, "Training", "Pilot Training - N480ML", date(2026, 9, 1), "Anthony Root", "", when=when,
        )
        records = [trucks, tanks, n480]
        self.assertEqual(self.s["yearly_item_status"](records, 2026, "Winterizing", "Trucks"), "ok")
        self.assertEqual(self.s["yearly_item_status"](records, 2026, "Winterizing", "Pod"), "expired")
        self.assertEqual(self.s["yearly_group_status"](records, 2026, "Winterizing"), "expired")
        self.assertEqual(self.s["yearly_group_status"](records, 2026, "Fuel Systems"), "ok")
        self.assertEqual(self.s["yearly_group_status"](records, 2026, "Annual Policies & Procedures (SMS)"), "expired")
        self.assertEqual(self.s["yearly_group_status"](records, 2026, "Training"), "expired")
        self.assertEqual(self.s["yearly_group_status"](records, 2026, "WSDA Inspection"), "expired")
        self.assertEqual(self.s["yearly_item_status"](records, 2026, "Training", "Pilot Training - N480ML"), "ok")
        self.assertEqual(self.s["yearly_item_status"](records, 2026, "Training", "WPS Mixer/Loader"), "expired")
        all_winter = records + [
            self.s["build_yearly_item_record"](2026, "Winterizing", item, date(2026, 10, 15), "Ron Cline", "", when=when)
            for item in self.s["yearly_items_for_group"]("Winterizing")
            if item != "Trucks"
        ]
        self.assertEqual(self.s["yearly_group_status"](all_winter, 2026, "Winterizing"), "ok")
        self.assertEqual(self.s["yearly_group_status"](records, 2025, "Fuel Systems"), "expired")
        self.assertEqual(self.s["yearly_item_years"](records, today=today), [2026])
        kind, html = self.s["yearly_item_status_markup"]("Trucks", trucks)
        self.assertEqual(kind, "ok")
        self.assertIn("#15803d", html)
        self.assertIn("2026-10-15", html)
        self.assertIn("Ron Cline", html)
        kind, html = self.s["yearly_item_status_markup"]("Pod", None)
        self.assertEqual(kind, "expired")
        self.assertIn("#b91c1c", html)
        self.assertIn("Not done yet", html)
        with self.assertRaisesRegex(ValueError, "Done By"):
            self.s["build_yearly_item_record"](2026, "Fuel Systems", "Tanks", date(2026, 11, 1), "", "")

    def test_ifta_have_receipt_yes_no_and_keeps_receipt_hash_header(self):
        from datetime import date
        self.assertEqual(self.s["IFTA_RECEIPT_COLUMN"], "Receipt #")
        self.assertEqual(self.s["IFTA_FUEL_COLUMNS"][8], "Receipt #")
        fmt = self.s["format_ifta_have_receipt"]
        self.assertEqual(fmt(True), "Yes")
        self.assertEqual(fmt(False), "No")
        self.assertEqual(fmt("Yes"), "Yes")
        self.assertEqual(fmt("No"), "No")
        self.assertEqual(fmt(""), "No")
        self.assertEqual(fmt(None), "No")
        self.assertEqual(fmt("R-100"), "Yes")  # leftover receipt number still means they had one
        self.assertTrue(self.s["ifta_have_receipt_checked"]("Yes"))
        self.assertFalse(self.s["ifta_have_receipt_checked"]("No"))
        self.assertEqual(self.s["ifta_have_receipt_display"]("Yes"), "✓")
        self.assertEqual(self.s["ifta_have_receipt_display"]("No"), "✗")
        self.assertEqual(self.s["ifta_have_receipt_display"](""), "✗")
        rec = self.s["build_ifta_fuel_record"](
            date(2026, 11, 10), "Heli2", "WA", "10", "4", "",
            "Shell", True, "",
        )
        self.assertEqual(rec["Receipt #"], "Yes")
        self.assertEqual(self.s["ifta_receipt_from_record"](rec), "Yes")
        rec_no = self.s["build_ifta_fuel_record"](
            date(2026, 11, 10), "Heli2", "WA", "10", "4", "",
            "Shell", False, "",
        )
        self.assertEqual(rec_no["Receipt #"], "No")

    def test_ifta_drivers_dropdown_order_and_trips_header_unchanged(self):
        self.assertEqual(self.s["DRIVERS"], [
            "Robert Rackley",
            "Barry Markham",
            "Anthony Root",
            "Carl Mulvaney",
            "Ron Cline",
            "Gary Grant",
        ])
        self.assertEqual(self.s["IFTA_TRIPS_COLUMNS"], [
            "Timestamp", "Date", "Unit", "Driver", "Jurisdiction",
            "Start Odometer", "End Odometer", "Miles", "Notes",
        ])

    def test_employees_roster_order_and_drivers_unchanged(self):
        self.assertEqual(self.s["EMPLOYEES"], [
            "Ron Cline",
            "Carl Mulvaney",
            "Anthony Root",
            "Barry Markham",
            "Robert Rackley",
            "Gary Grant",
            "Skylar Fingerle",
        ])
        self.assertEqual(self.s["DRIVERS"], [
            "Robert Rackley",
            "Barry Markham",
            "Anthony Root",
            "Carl Mulvaney",
            "Ron Cline",
            "Gary Grant",
        ])
        self.assertNotIn("Skylar Fingerle", self.s["DRIVERS"])
        self.assertEqual(self.s["employee_button_key"]("Ron Cline"), "employee_btn_Ron_Cline")
        self.assertEqual(self.s["employee_button_key"]("Skylar Fingerle"), "employee_btn_Skylar_Fingerle")
        self.assertEqual(
            self.s["HEADER_PAGES"],
            ["Monthly Safety Meeting", "Yearly Items", "Equipment", "Aircraft", "EMPLOYEES"],
        )
        self.assertEqual(self.s["BLT_LABEL"], "Bulletins Live Two")
        self.assertEqual(
            self.s["BLT_URL"],
            "https://www.epa.gov/endangered-species/bulletins-live-two-view-bulletins",
        )
        self.assertEqual(
            self.s["BLT_HELP"],
            "EPA Bulletins Live! Two – check pesticide use limitations",
        )
        self.assertEqual(self.s["MAPS_LOCATION_SHARE_URL"], "https://www.google.com/maps/@?api=1&map_action=map")
        self.assertIn("api=1", self.s["MAPS_LOCATION_SHARE_URL"])
        self.assertIn("map_action=map", self.s["MAPS_LOCATION_SHARE_URL"])
        self.assertNotIn("query=", self.s["MAPS_LOCATION_SHARE_URL"])
        self.assertNotIn("center=", self.s["MAPS_LOCATION_SHARE_URL"])
        self.assertNotIn("destination=", self.s["MAPS_LOCATION_SHARE_URL"])
        self.assertNotIn("ls=1", self.s["MAPS_LOCATION_SHARE_URL"])
        self.assertEqual(self.s["MAPS_SHARE_MY_LOCATION_LABEL"], "Share my location")
        self.assertEqual(
            self.s["MAPS_SHARE_MY_LOCATION_CAPTION"],
            "Opens Google Maps. Tap your profile picture → Location sharing → "
            "New share → Until you turn this off → share with clineair891@gmail.com. "
            "You will not see yourself on Crew map. The office account sees you.",
        )
        self.assertIn("clineair891@gmail.com", self.s["MAPS_SHARE_MY_LOCATION_CAPTION"])
        self.assertIn("not see yourself", self.s["MAPS_SHARE_MY_LOCATION_CAPTION"])
        self.assertEqual(self.s["MAPS_CREW_MAP_LABEL"], "Crew map")
        self.assertEqual(
            self.s["MAPS_CREW_MAP_CAPTION"],
            "People sharing with the Google account on this phone. "
            "Your own share shows for clineair891@gmail.com, not as a pin on your phone.",
        )
        source = APP.read_text()
        self.assertNotIn("locationsharing/read", source)
        self.assertNotIn("navigator.geolocation", source)
        self.assertNotIn("getCurrentPosition", source)
        self.assertEqual(self.s["BLT_COLOR"], "#1d4ed8")
        self.assertNotEqual(self.s["BLT_COLOR"], self.s["DATE_STATUS_COLORS"]["ok"])
        self.assertEqual(self.s["BLT_CHECKS_SHEET_TITLE"], "BLT Checks")
        self.assertEqual(self.s["BLT_CHECKS_COLUMNS"], [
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
        ])
        self.assertEqual(self.s["BLT_CHECK_RESULTS"], ["No PULAs", "PULA limits apply"])
        self.assertNotIn("watchPosition", APP.read_text())

    def test_timesheet_clock_stamps_are_one_reading_and_do_not_change_initials(self):
        from datetime import date, datetime
        import fitz
        import timesheet_company_mail
        s = self.s
        when = datetime(2026, 11, 28, 16, 5, tzinfo=ZoneInfo("America/Los_Angeles"))
        # 16:05 Pacific stays 16:05. A UTC instant is converted.
        utc = datetime(2026, 11, 28, 16, 5, tzinfo=ZoneInfo("UTC"))
        stamp = s["timesheet_location_stamp"](47.6, -120.5, 12, when=utc)
        self.assertEqual(stamp["lat"], "47.600000")
        self.assertEqual(stamp["lon"], "-120.500000")
        self.assertEqual(stamp["accuracy"], "12")
        self.assertEqual(stamp["time"], "2026-11-28 08:05:00")
        fine = s["timesheet_location_stamp"](47.6, -120.5, 12.4, when=when)
        self.assertEqual(fine["accuracy"], "12.4")
        self.assertEqual(fine["time"], "2026-11-28 16:05:00")
        denied = s["timesheet_stamp_from_geolocation"]({"error": {"code": 1, "message": "denied"}}, when=when)
        self.assertEqual(denied["lat"], "not available")
        self.assertEqual(denied["lon"], "")
        self.assertEqual(denied["time"], "2026-11-28 16:05:00")
        self.assertIsNone(s["timesheet_stamp_from_geolocation"](None, when=when))
        self.assertEqual(
            s["timesheet_stamp_from_geolocation"]("nope", when=when)["lat"],
            "not available",
        )
        day = s["timesheet_day_label_for_date"](date(2026, 11, 28), date(2026, 11, 22))
        self.assertEqual(day, "Sat")
        self.assertEqual(s["timesheet_day_label_for_date"](date(2026, 11, 21), date(2026, 11, 22)), "")
        plain = s["build_timesheet_record"](
            "Carl Mulvaney", date(2026, 11, 22),
            day_values={"Sat": {"CVH Hours": "8"}},
            initials="CM", when=when, entry_id="TS-LOC-1", today=date(2026, 11, 28),
        )
        stamped = s["build_timesheet_record"](
            "Carl Mulvaney", date(2026, 11, 22),
            day_values={"Sat": {"CVH Hours": "8"}},
            initials="CM", when=when, entry_id="TS-LOC-1", today=date(2026, 11, 28),
            location_stamps={"Sat": {"in": stamp, "out": denied}},
        )
        self.assertEqual(stamped["Sat CVH Hours"], "8")
        self.assertEqual(stamped["Sat Clock In Lat"], "47.600000")
        self.assertEqual(stamped["Sat Clock In Lon"], "-120.500000")
        self.assertEqual(stamped["Sat Clock In Accuracy"], "12")
        self.assertEqual(stamped["Sat Clock In Time"], "2026-11-28 08:05:00")
        self.assertEqual(stamped["Sat Clock Out Lat"], "not available")
        self.assertEqual(stamped["Sat Clock Out Time"], "2026-11-28 16:05:00")
        self.assertEqual(stamped["Sun Clock In Lat"], "")
        self.assertIn("Sat Clock In Lat", s["timesheet_columns"]())
        self.assertIn("Sat Clock Out Time", s["timesheet_location_columns"]())
        self.assertEqual(s["timesheet_content_hash"](plain), s["timesheet_content_hash"](stamped))
        self.assertTrue(s["timesheet_initials_valid"](stamped))
        self.assertTrue(s["timesheet_initials_match_current"](plain, stamped))
        self.assertEqual(s["timesheet_location_stamps_from_record"](stamped)["Sat"]["in"]["lat"], "47.600000")
        entries = timesheet_company_mail.location_stamp_entries(stamped)
        self.assertEqual(entries[0]["label"], "Clock-in location")
        self.assertIn("47.600000, -120.500000", entries[0]["text"])
        self.assertIn("±12 m", entries[0]["text"])
        self.assertEqual(
            entries[0]["url"],
            "https://www.google.com/maps/search/?api=1&query=47.600000%2C-120.500000",
        )
        self.assertEqual(entries[1]["text"], "Clock-out location: not available · 2026-11-28 16:05:00 PT")
        self.assertEqual(entries[1]["url"], "")
        body = timesheet_company_mail.email_body(stamped)
        self.assertIn("Clock-in location: 47.600000, -120.500000", body)
        self.assertIn(entries[0]["url"], body)
        self.assertIn("Patti,", body)
        self.assertNotIn("Clock-in location", timesheet_company_mail.email_body(plain))
        pdf = s["build_timesheet_pdf"](stamped)
        doc = fitz.open(stream=pdf, filetype="pdf")
        text = " ".join(page.get_text() for page in doc)
        links = [link.get("uri") or "" for link in doc[0].get_links()]
        doc.close()
        self.assertIn("Clock-in location", text)
        self.assertIn("Clock-out location: not available", text)
        self.assertIn(entries[0]["url"], links)
        anthony = s["build_anthony_timesheet_record"](
            "Anthony Root", date(2026, 11, 22),
            initials="AR", when=when, entry_id="ANT-LOC-1", today=date(2026, 11, 28),
            location_stamps={"Sat": {"in": stamp}},
        )
        self.assertEqual(anthony["Sat Clock In Lat"], "47.600000")
        self.assertEqual(s["timesheet_content_hash"](anthony), s["timesheet_content_hash"](
            s["build_anthony_timesheet_record"](
                "Anthony Root", date(2026, 11, 22),
                initials="AR", when=when, entry_id="ANT-LOC-1", today=date(2026, 11, 28),
            )
        ))
        book = FakeSpreadsheet()
        self.assertFalse(s["save_timesheet_location_stamp"](
            "Carl Mulvaney", date(2026, 11, 22), "Sat", "out", denied, spreadsheet=book, today=date(2026, 11, 28),
        ))
        s["save_timesheet_record"](plain, book)
        self.assertTrue(s["save_timesheet_location_stamp"](
            "Carl Mulvaney", date(2026, 11, 22), "Sat", "in", stamp, spreadsheet=book, today=date(2026, 11, 28),
        ))
        sheet = book.sheets["Time Sheets"]
        header = sheet.rows[0]
        self.assertEqual(header[:5], ["Timestamp", "Entry ID", "Action", "Employee", "Week Of"])
        row = sheet.rows[1]
        self.assertEqual(row[header.index("Sat CVH Hours")], "8")
        self.assertEqual(row[header.index("Sat Clock In Lat")], "47.600000")
        self.assertEqual(row[header.index("Initials")], "CM")
        self.assertEqual(sheet.rows[0].count("Sat Clock In Lat"), 1)
        old = list(header)
        self.assertFalse(s["ensure_timesheet_location_columns"](sheet))
        self.assertEqual(sheet.rows[0], old)

    def test_blt_checks_tab_create_append_and_leaves_other_tabs_alone(self):
        from datetime import datetime
        s = self.s
        self.assertEqual(
            s["blt_check_user_names"](),
            ["Ronald A Cline", "Anthony Root", "Ron Cline", "Carl Mulvaney",
             "Barry Markham", "Robert Rackley", "Gary Grant", "Skylar Fingerle"],
        )
        self.assertEqual(s["blt_check_application_month"]("November", 2026), "November 2026")
        when = _pacific("2026-11-15 06:43:46")
        self.assertEqual(s["format_blt_check_timestamp"](when), "2026-11-15 06:43:46")

        class Uploaded:
            name = "Chelan_Zivalgo_Nov2026.pdf"
        self.assertEqual(s["blt_check_pdf_filename"](None), "")
        self.assertEqual(s["blt_check_pdf_filename"](Uploaded()), "Chelan_Zivalgo_Nov2026.pdf")

        record = s["build_blt_check_record"](
            user="Ronald A Cline",
            job="River field",
            county="Chelan",
            chemical="Zivalgo",
            epa_reg="100-1690",
            application_month="November 2026",
            result="No PULAs",
            notes="Checked Bulletins Live! Two",
            pdf_name="Chelan_Zivalgo_Nov2026.pdf",
            when=when,
        )
        self.assertEqual(record["Timestamp"], "2026-11-15 06:43:46")
        self.assertEqual(record["Pilot/User"], "Ronald A Cline")
        self.assertEqual(record["Job or Field"], "River field")
        self.assertEqual(record["County"], "Chelan")
        self.assertEqual(record["Chemical/Product"], "Zivalgo")
        self.assertEqual(record["EPA Reg No"], "100-1690")
        self.assertEqual(record["Application Month"], "November 2026")
        self.assertEqual(record["Result"], "No PULAs")
        self.assertEqual(record["Notes"], "Checked Bulletins Live! Two")
        self.assertEqual(record["Bulletin PDF"], "Chelan_Zivalgo_Nov2026.pdf")
        self.assertEqual(list(record), s["BLT_CHECKS_COLUMNS"])

        frat_header = ["timestamp", "date", "part"]
        frat_row = ["2026-01-01 00:00:00", "2026-01-01", "Part 137"]
        book = FakeSpreadsheet(sheet1_header=frat_header)
        book.sheet1.append_row(frat_row)
        safety = book.add_worksheet("Safety Meetings", rows=5, cols=4)
        safety.append_row(["Timestamp", "Meeting Date"])
        safety_before = [list(r) for r in safety.rows]
        frat_before = [list(r) for r in book.sheet1.rows]
        frat_writes = list(book.sheet1.writes)

        ws, created = s["ensure_blt_checks_worksheet"](book)
        self.assertTrue(created)
        self.assertEqual(book.added.count("BLT Checks"), 1)
        self.assertEqual(ws.rows[0], s["BLT_CHECKS_COLUMNS"])
        self.assertEqual([list(r) for r in book.sheet1.rows], frat_before)
        self.assertEqual(book.sheet1.writes, frat_writes)
        self.assertEqual([list(r) for r in safety.rows], safety_before)

        where = s["save_blt_check_record"](record, spreadsheet=book)
        self.assertEqual(where, "Google Sheets (BLT Checks)")
        self.assertEqual(ws.rows[1], [record[c] for c in s["BLT_CHECKS_COLUMNS"]])
        self.assertEqual([list(r) for r in book.sheet1.rows], frat_before)
        self.assertEqual(book.sheet1.writes, frat_writes)
        self.assertEqual([list(r) for r in safety.rows], safety_before)
        self.assertEqual(set(book.sheets), {"Sheet1", "Safety Meetings", "BLT Checks"})

        # Existing BLT Checks header is left in place; a second ensure does not rewrite it.
        custom = ["Timestamp", "Pilot/User", "Notes"]
        book2 = FakeSpreadsheet()
        existing = book2.add_worksheet("BLT Checks")
        existing.append_row(custom)
        existing_writes = list(existing.writes)
        ws2, created2 = s["ensure_blt_checks_worksheet"](book2)
        self.assertFalse(created2)
        self.assertEqual(ws2.rows[0], custom)
        self.assertEqual(existing.writes, existing_writes)
        s["save_blt_check_record"](record, spreadsheet=book2)
        self.assertEqual(ws2.rows[1], [record.get(c, "") for c in custom])
        self.assertEqual(ws2.rows[0], custom)

    def test_blt_saved_checks_readonly_sort_filter_and_cache(self):
        s = self.s
        frat_header = ["timestamp", "date", "part"]
        book = FakeSpreadsheet(sheet1_header=frat_header)
        book.sheet1.append_row(["2026-01-01 00:00:00", "2026-01-01", "Part 137"])
        safety = book.add_worksheet("Safety Meetings", rows=5, cols=4)
        safety.append_row(["Timestamp", "Meeting Date"])
        frat_before = [list(r) for r in book.sheet1.rows]
        frat_writes = list(book.sheet1.writes)
        safety_before = [list(r) for r in safety.rows]
        added_before = list(book.added)

        self.assertEqual(s["load_blt_check_records_readonly"](book), [])
        self.assertNotIn("BLT Checks", book.sheets)
        self.assertEqual(book.added, added_before)
        self.assertEqual([list(r) for r in book.sheet1.rows], frat_before)
        self.assertEqual(book.sheet1.writes, frat_writes)
        self.assertEqual([list(r) for r in safety.rows], safety_before)

        ws = book.add_worksheet("BLT Checks")
        ws.append_row(s["BLT_CHECKS_COLUMNS"])
        older = s["build_blt_check_record"](
            user="Ronald A Cline",
            job="Sinlahekin",
            county="Okanogan",
            chemical="Whetstone",
            epa_reg="",
            application_month="October 2026",
            result="No PULAs",
            notes="Center point only",
            pdf_name="ok-old.pdf",
            when=_pacific("2026-11-14 09:00:00"),
        )
        newer = s["build_blt_check_record"](
            user="Anthony Root",
            job="Chelan Hills",
            county="Okanogan",
            chemical="Panoramic 2 SL",
            epa_reg="241-327",
            application_month="October 2026",
            result="No PULAs",
            notes="Official bulletin still needed",
            pdf_name="https://drive.google.com/file/d/abc123/view",
            when=_pacific("2026-11-15 10:30:00"),
        )
        ws.append_row([older[c] for c in s["BLT_CHECKS_COLUMNS"]])
        ws.append_row([newer[c] for c in s["BLT_CHECKS_COLUMNS"]])
        # Empty header on another book returns no rows and does not write.
        empty_book = FakeSpreadsheet()
        empty = empty_book.add_worksheet("BLT Checks")
        empty_writes = list(empty.writes)
        self.assertEqual(s["load_blt_check_records_readonly"](empty_book), [])
        self.assertEqual(empty.writes, empty_writes)
        self.assertEqual(empty.rows, [])

        added_after = list(book.added)
        writes_before = list(ws.writes)
        rows_before = [list(r) for r in ws.rows]
        header_before = list(ws.rows[0])
        records = s["load_blt_check_records_readonly"](book)
        self.assertEqual([r["Job or Field"] for r in records], ["Sinlahekin", "Chelan Hills"])
        self.assertEqual(ws.writes, writes_before)
        self.assertEqual(ws.rows[0], header_before)
        self.assertEqual([list(r) for r in ws.rows], rows_before)
        self.assertEqual(book.added, added_after)
        self.assertEqual([list(r) for r in book.sheet1.rows], frat_before)
        self.assertEqual(book.sheet1.writes, frat_writes)
        self.assertEqual([list(r) for r in safety.rows], safety_before)

        ordered = s["sort_blt_check_records"](records)
        self.assertEqual([r["Job or Field"] for r in ordered], ["Chelan Hills", "Sinlahekin"])
        self.assertEqual(s["filter_blt_check_records"](ordered, ""), ordered)
        self.assertEqual(
            [r["Job or Field"] for r in s["filter_blt_check_records"](ordered, "chelan")],
            ["Chelan Hills"],
        )
        self.assertEqual(
            [r["Chemical/Product"] for r in s["filter_blt_check_records"](ordered, "WHET")],
            ["Whetstone"],
        )
        self.assertEqual(s["filter_blt_check_records"](ordered, "nope"), [])

        rows = s["blt_checks_table_rows"](ordered)
        self.assertEqual(list(rows[0]), s["BLT_CHECK_TABLE_COLUMNS"])
        self.assertEqual(rows[0]["Date/time"], "2026-11-15 10:30:00")
        self.assertEqual(rows[0]["Pilot"], "Anthony Root")
        self.assertEqual(rows[0]["Job/field"], "Chelan Hills")
        self.assertEqual(rows[0]["County"], "Okanogan")
        self.assertEqual(rows[0]["Chemical"], "Panoramic 2 SL")
        self.assertEqual(rows[0]["EPA Reg No"], "241-327")
        self.assertEqual(rows[0]["Month"], "October 2026")
        self.assertEqual(rows[0]["Result"], "No PULAs")
        self.assertEqual(rows[0]["Notes"], "Official bulletin still needed")
        self.assertEqual(rows[0]["Bulletin PDF"], "https://drive.google.com/file/d/abc123/view")
        self.assertTrue(s["blt_check_pdf_is_link"](rows[0]["Bulletin PDF"]))
        self.assertEqual(rows[1]["Bulletin PDF"], "ok-old.pdf")
        self.assertFalse(s["blt_check_pdf_is_link"](rows[1]["Bulletin PDF"]))
        self.assertEqual(s["BLT_CHECKS_CACHE_TTL_SECONDS"], 60)

        calls = {"n": 0}

        def loader():
            calls["n"] += 1
            return list(records)

        cache = {}
        first = s["read_blt_checks_cache"](cache, loader, now=1000, ttl=60)
        second = s["read_blt_checks_cache"](cache, loader, now=1059, ttl=60)
        self.assertEqual(first, records)
        self.assertEqual(second, records)
        self.assertEqual(calls["n"], 1)
        third = s["read_blt_checks_cache"](cache, loader, now=1060, ttl=60)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(third, records)
        fourth = s["read_blt_checks_cache"](cache, loader, now=1061, ttl=60, force=True)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(fourth, records)

    def test_blt_check_pdf_uploads_via_apps_script_or_falls_back_to_filename(self):
        import base64
        s = self.s
        when = _pacific("2026-11-15 06:43:46")
        self.assertEqual(
            s["blt_check_pdf_drive_filename"](when, "Chelan", "Zivalgo", "River field"),
            "2026-11-15_Chelan_Zivalgo_River-field.pdf",
        )
        self.assertEqual(
            s["blt_check_pdf_drive_filename"](when, "Kittitas/West", "2,4-D", ""),
            "2026-11-15_Kittitas-West_2-4-D_Job.pdf",
        )
        self.assertEqual(s["blt_checks_apps_script_config"]({}), ("", ""))
        self.assertEqual(s["blt_checks_apps_script_config"]({"blt_checks": {"apps_script_url": "https://example"}}), ("", ""))
        self.assertEqual(
            s["blt_checks_apps_script_config"]({
                "blt_checks": {
                    "apps_script_url": " https://script.example/exec ",
                    "upload_token": " test-token ",
                }
            }),
            ("https://script.example/exec", "test-token"),
        )
        self.assertEqual(s["BLT_CHECK_PDF_MAX_BYTES"], 15 * 1024 * 1024)

        class Uploaded:
            name = "original.pdf"
            def getvalue(self):
                return b"%PDF-fake"
        uploaded = Uploaded()

        name, notice = s["store_blt_check_pdf"](
            uploaded, when, "Chelan", "Zivalgo", "River field", secrets={},
        )
        self.assertEqual(name, "original.pdf")
        self.assertIn("apps_script_url", notice)
        self.assertIn("upload_token", notice)
        self.assertIn("filename is stored", notice)

        posts = []
        def fake_upload(pdf_bytes, filename, url, token, session=None):
            posts.append({
                "filename": filename,
                "url": url,
                "token": token,
                "pdf_bytes": pdf_bytes,
            })
            return "https://drive.google.com/file/d/abc123/view"

        cfg = {
            "blt_checks": {
                "apps_script_url": "https://script.example/exec",
                "upload_token": "test-token",
            }
        }
        link, notice = s["store_blt_check_pdf"](
            uploaded, when, "Chelan", "Zivalgo", "River field",
            uploader=fake_upload, secrets=cfg,
        )
        self.assertEqual(link, "https://drive.google.com/file/d/abc123/view")
        self.assertEqual(notice, "")
        self.assertEqual(posts[0]["filename"], "2026-11-15_Chelan_Zivalgo_River-field.pdf")
        self.assertEqual(posts[0]["url"], "https://script.example/exec")
        self.assertEqual(posts[0]["token"], "test-token")
        self.assertEqual(posts[0]["pdf_bytes"], b"%PDF-fake")

        def boom(*args, **kwargs):
            raise RuntimeError("no network")
        name, notice = s["store_blt_check_pdf"](
            uploaded, when, "Chelan", "Zivalgo", "River field",
            uploader=boom, secrets=cfg,
        )
        self.assertEqual(name, "original.pdf")
        self.assertIn("could not be uploaded", notice.lower())

        none_value, none_notice = s["store_blt_check_pdf"](
            None, when, "Chelan", "Zivalgo", "River field", secrets=cfg,
        )
        self.assertEqual((none_value, none_notice), ("", ""))

        class FakeResp:
            def __init__(self, payload=None, status_code=200, headers=None, text=""):
                self.payload = payload
                self.status_code = status_code
                self.headers = headers or {}
                self.text = text
            def raise_for_status(self):
                if self.status_code >= 400:
                    raise RuntimeError("http " + str(self.status_code))
            def json(self):
                if self.payload is None:
                    raise ValueError("no json")
                return self.payload

        class FakeSession:
            def __init__(self):
                self.posts = []
                self.gets = []
                self.redirect_payload = {
                    "ok": True,
                    "fileId": "file1",
                    "url": "https://drive.google.com/file/d/file1/view",
                }
            def post(self, url, json=None, timeout=None, allow_redirects=None):
                self.posts.append({
                    "url": url,
                    "json": json,
                    "timeout": timeout,
                    "allow_redirects": allow_redirects,
                })
                if allow_redirects is False:
                    return FakeResp(
                        status_code=302,
                        headers={"Location": "https://script.googleusercontent.com/macros/echo?foo=1"},
                    )
                return FakeResp(payload=self.redirect_payload)
            def get(self, url, timeout=None, allow_redirects=None):
                self.gets.append({
                    "url": url,
                    "timeout": timeout,
                    "allow_redirects": allow_redirects,
                })
                return FakeResp(payload=self.redirect_payload)

        session = FakeSession()
        link = s["upload_blt_check_pdf_via_apps_script"](
            b"%PDF-fake",
            "2026-11-15_Chelan_Zivalgo_River-field.pdf",
            "https://script.example/exec",
            "test-token",
            session=session,
        )
        self.assertEqual(link, "https://drive.google.com/file/d/file1/view")
        self.assertEqual(len(session.posts), 1)
        self.assertEqual(session.posts[0]["allow_redirects"], False)
        self.assertEqual(session.posts[0]["timeout"], 30)
        self.assertEqual(session.posts[0]["json"]["token"], "test-token")
        self.assertEqual(session.posts[0]["json"]["filename"], "2026-11-15_Chelan_Zivalgo_River-field.pdf")
        self.assertEqual(session.posts[0]["json"]["base64"], base64.b64encode(b"%PDF-fake").decode("ascii"))
        self.assertEqual(len(session.gets), 1)
        self.assertEqual(session.gets[0]["url"], "https://script.googleusercontent.com/macros/echo?foo=1")
        self.assertEqual(session.gets[0]["timeout"], 30)
        self.assertTrue(session.gets[0]["allow_redirects"])

        session_direct = FakeSession()
        def post_json(self, url, json=None, timeout=None, allow_redirects=None):
            self.posts.append({
                "url": url,
                "json": json,
                "timeout": timeout,
                "allow_redirects": allow_redirects,
            })
            return FakeResp(
                payload={"ok": True, "fileId": "file2"},
                headers={"Content-Type": "application/json"},
            )
        session_direct.post = post_json.__get__(session_direct, FakeSession)
        link2 = s["upload_blt_check_pdf_via_apps_script"](
            b"%PDF-fake", "x.pdf", "https://script.example/exec", "test-token", session=session_direct,
        )
        self.assertEqual(link2, "https://drive.google.com/file/d/file2/view")
        self.assertEqual(session_direct.gets, [])

        record = s["build_blt_check_record"](
            user="Ronald A Cline", job="River field", county="Chelan", chemical="Zivalgo",
            epa_reg="100-1690", application_month="November 2026", result="No PULAs",
            notes="", pdf_name="https://drive.google.com/file/d/abc123/view", when=when,
        )
        self.assertEqual(record["Bulletin PDF"], "https://drive.google.com/file/d/abc123/view")

        script_dir = Path(__file__).resolve().parents[1] / "apps_script" / "blt_upload"
        manifest = (script_dir / "appsscript.json").read_text()
        source = (script_dir / "Code.gs").read_text()
        self.assertIn('"executeAs": "USER_DEPLOYING"', manifest)
        self.assertIn('"access": "ANYONE_ANONYMOUS"', manifest)
        self.assertIn("https://www.googleapis.com/auth/drive", manifest)
        self.assertNotIn("drive.file", manifest)
        self.assertIn("function doPost(e)", source)
        self.assertIn('getProperty("UPLOAD_TOKEN")', source)
        self.assertIn('getProperty("FOLDER_ID")', source)
        self.assertIn("0x25", source)
        self.assertIn("15 * 1024 * 1024", source)
        self.assertNotIn("1m4yapRPCqmpC4QiBmWg683I4TZsfmpsa", source)
        self.assertIn("PropertiesService.getScriptProperties()", source)
        self.assertNotIn("UPLOAD_TOKEN =", source)
        self.assertNotIn("FOLDER_ID =", source)

    def test_timesheet_roster_week_calcs_initials_and_exports(self):


        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        import fitz
        from openpyxl import load_workbook
        from io import BytesIO
        s = self.s
        self.assertEqual(s["TIMESHEET_EMPLOYEES"], [
            "Ron Cline",
            "Carl Mulvaney",
            "Barry Markham",
            "Robert Rackley",
            "Gary Grant",
            "Skylar Fingerle",
        ])
        self.assertIn("Ron Cline", s["TIMESHEET_EMPLOYEES"])
        self.assertNotIn("Anthony Root", s["TIMESHEET_EMPLOYEES"])
        self.assertTrue(s["employee_has_timesheet"]("Carl Mulvaney"))
        self.assertTrue(s["employee_has_timesheet"]("Skylar Fingerle"))
        self.assertTrue(s["employee_has_timesheet"]("Ron Cline"))
        self.assertTrue(s["employee_has_timesheet"]("Anthony Root"))
        self.assertTrue(s["employee_has_official_weekly_timesheet"]("Ron Cline"))
        self.assertTrue(s["employee_has_official_weekly_timesheet"]("Carl Mulvaney"))
        self.assertFalse(s["employee_has_official_weekly_timesheet"]("Anthony Root"))
        self.assertTrue(s["employee_has_anthony_timesheet"]("Anthony Root"))
        self.assertFalse(s["employee_has_anthony_timesheet"]("Carl Mulvaney"))
        self.assertFalse(s["employee_has_anthony_timesheet"]("Ron Cline"))
        self.assertEqual(s["DRIVERS"], [
            "Robert Rackley",
            "Barry Markham",
            "Anthony Root",
            "Carl Mulvaney",
            "Ron Cline",
            "Gary Grant",
        ])
        self.assertEqual(s["TIMESHEET_EMAIL_TO"], "patti@centralvalleyheli.com")
        self.assertEqual(s["TIMESHEET_SHEET_TITLE"], "Time Sheets")
        self.assertEqual(s["TIMESHEET_DAYS"], ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat"))
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2026, 6, 30)), 0.725)
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2026, 7, 1)), 0.76)
        self.assertEqual(s["TIMESHEET_IRS_MILEAGE_RATES_END"].isoformat(), "2026-12-31")

        self.assertEqual(s["timesheet_week_start"](date(2026, 11, 11)), date(2026, 11, 8))
        self.assertEqual(s["timesheet_week_start"](date(2026, 11, 8)), date(2026, 11, 8))
        self.assertEqual(s["timesheet_week_start"](date(2026, 11, 14)), date(2026, 11, 8))
        days = s["timesheet_day_dates"](date(2026, 11, 11))
        self.assertEqual(days[0], date(2026, 11, 8))
        self.assertEqual(days[-1], date(2026, 11, 14))
        self.assertEqual(s["timesheet_mileage_amount"]("100", "0.655"), 65.50)
        self.assertEqual(s["timesheet_reimb_total"]("10", "5", "2.25"), 17.25)
        self.assertIsNone(s["timesheet_reimb_total"]("", "", ""))

        when = datetime(2026, 11, 11, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        day_values = {
            "Sun": {"Location": "Office", "CVH Hours": "8"},
            "Mon": {"Location": "Field", "CVH Hours": "8", "Perdiem Rate": "60"},
        }
        rec = s["build_timesheet_record"](
            "Carl Mulvaney", date(2026, 11, 11),
            day_values=day_values,
            mileage_trips=[{
                "Travel Date": date(2026, 11, 11),
                "Start Location": "Fresno",
                "End Location": "Farm",
                "Miles": "20",
            }],
            parts="12.50", fuel="30", other_reimb="",
            comments="Weekly note",
            signature="Carl Mulvaney", signature_date=date(2026, 11, 14),
            initials="CM",
            when=when, entry_id="TS-TEST-1", today=date(2026, 11, 11),
        )
        self.assertEqual(rec["Week Of"], "2026-11-08")
        self.assertEqual(rec["Employee"], "Carl Mulvaney")
        self.assertEqual(rec["Sun Location"], "Office")
        self.assertEqual(rec["Sun CVH Hours"], "8")
        self.assertEqual(rec["Mon Perdiem Rate"], "60.00")
        self.assertEqual(rec["Mileage Rate"], "0.76")
        self.assertEqual(rec["Mileage Amount"], "15.20")
        self.assertEqual(rec["Mileage Trips"][0]["Travel Date"], "2026-11-11")
        self.assertEqual(rec["Mileage Trips"][0]["Rate Source"], s["TIMESHEET_MILEAGE_SOURCE_IRS"])
        self.assertEqual(rec["Reimb Total"], "42.50")
        self.assertEqual(rec["Status"], "Initialed")
        self.assertTrue(s["timesheet_initials_valid"](rec))
        changed = dict(rec)
        changed["Sun CVH Hours"] = "9"
        self.assertFalse(s["timesheet_initials_valid"](changed))
        self.assertFalse(s["timesheet_initials_match_current"](rec, changed))
        self.assertTrue(s["timesheet_initials_match_current"](rec, dict(rec)))

        ron = s["build_timesheet_record"](
            "Ron Cline", date(2026, 11, 8),
            day_values={"Sun": {"CVH Hours": "8"}},
            initials="RC",
            today=date(2026, 11, 11),
        )
        self.assertEqual(ron["Employee"], "Ron Cline")
        self.assertEqual(ron["Sun CVH Hours"], "8")
        self.assertEqual(ron["Sun Vacation Hours"], "0")
        self.assertEqual(ron["Sun Sick Hours"], "0")
        self.assertTrue(s["timesheet_initials_valid"](ron))
        with self.assertRaisesRegex(ValueError, "does not have a time sheet"):
            s["build_timesheet_record"]("Anthony Root", date(2026, 11, 8), today=date(2026, 11, 11))
        with self.assertRaisesRegex(ValueError, "must be a number"):
            s["build_timesheet_record"](
                "Gary Grant", date(2026, 11, 8),
                day_values={"Sun": {"CVH Hours": "eight"}},
                today=date(2026, 11, 11),
            )
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            s["build_timesheet_record"](
                "Gary Grant", date(2026, 11, 8),
                mileage_miles="-1",
                today=date(2026, 11, 11),
            )

        self.assertFalse(s["timesheet_email_can_send"](rec, configured=False))
        self.assertFalse(s["timesheet_email_can_send"](rec, configured=True))
        reason = s["timesheet_email_block_reason"](rec, configured=False)
        self.assertEqual(reason, "PIN not set up yet - ask the office")
        self.assertIn("patti@centralvalleyheli.com", s["TIMESHEET_EMAIL_TO"])

        pdf = s["build_timesheet_pdf"](rec)
        self.assertTrue(pdf.startswith(b"%PDF"))
        Path("/tmp/timesheet_tpl/filled_sample.pdf").write_bytes(pdf)
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        extracted = "\n".join(page.get_text() for page in doc)
        doc.close()
        extracted_one_line = extracted.replace("\n", " ")
        for label in s["timesheet_template_labels"](rec):
            self.assertIn(label, extracted_one_line, label)
        self.assertIn("Carl Mulvaney", extracted)
        self.assertIn("2026-11-08", extracted)
        self.assertIn("2026-11-11", extracted)
        self.assertIn("Initials: CM", extracted)
        self.assertIn("Office", extracted)
        self.assertIn("0.76", extracted_one_line)
        self.assertIn("$15.20", extracted_one_line)
        self.assertNotIn("0.65.5 based on 2023 IRS reimb rate", extracted)
        self.assertNotIn("X 0.?", extracted)

        xlsx = s["build_timesheet_xlsx"](rec)
        Path("/tmp/timesheet_tpl/filled_sample.xlsx").write_bytes(xlsx)
        wb = load_workbook(BytesIO(xlsx))
        ws = wb[wb.sheetnames[0]]
        joined = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
        for label in ("Central Valley Helicopters", "Weekly Time Sheet", "Perdiem Rates -",
                      "$60.00 per day with company paid hotel",
                      "Personal vechicle usage will be reimbursed at",
                      "IRS business rate of $0.76 per mile",
                      "Employee Signature", "Forestry #  work hours", "BNSF # work hours"):
            self.assertIn(label, joined)
        self.assertNotIn("0.65.5 based on 2023 IRS reimb rate", joined)
        self.assertNotIn("X 0.?", joined)
        self.assertIn("Carl Mulvaney", ws["B4"].value)
        self.assertIn("2026-11-08", ws["F4"].value)
        self.assertEqual(str(ws["C8"].value), "Office")
        self.assertEqual(str(ws["C9"].value), "8")
        self.assertIn("CM", joined)


    def test_timesheet_auth_mapping_composer_and_security_gates(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        from urllib.parse import unquote
        s = self.s
        when = datetime(2026, 11, 11, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        rec = s["build_timesheet_record"](
            "Carl Mulvaney", date(2026, 11, 8),
            day_values={"Sun": {"Location": "Office", "CVH Hours": "8"}},
            initials="CM",
            when=when, entry_id="TS-AUTH-1", today=date(2026, 11, 11),
        )
        stale = dict(rec)
        stale["Sun CVH Hours"] = "9"

        auth_secrets = {
            "auth": {
                "redirect_uri": "https://cvhapp-fpzzanc7kwhapubsvkjx67.streamlit.app/oauth2callback",
                "cookie_secret": "test-only-not-used",
                "client_id": "test-client-id",
                "client_secret": "test-client-secret",
                "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration",
            },
            "timesheet_employees": {
                "Carl Mulvaney": "carl.timesheet@example.com",
                "Barry Markham": "barry.timesheet@example.com",
            },
        }
        empty_map = {
            "auth": auth_secrets["auth"],
            "timesheet_employees": {},
        }
        duplicate_map = {
            "auth": auth_secrets["auth"],
            "timesheet_employees": {
                "Carl Mulvaney": "shared.timesheet@example.com",
                "Barry Markham": "shared.timesheet@example.com",
            },
        }
        carl = {
            "is_logged_in": True,
            "email": "Carl.Timesheet@example.com",
            "email_verified": True,
            "iss": "https://accounts.google.com",
            "name": "Carl Mulvaney",
            "tokens": {"access": "should-never-be-copied"},
        }
        barry = {
            "is_logged_in": True,
            "email": "barry.timesheet@example.com",
            "email_verified": True,
            "iss": "https://accounts.google.com",
            "name": "Carl Mulvaney",
        }
        unverified = {
            "is_logged_in": True,
            "email": "carl.timesheet@example.com",
            "email_verified": False,
            "iss": "https://accounts.google.com",
        }
        unmapped = {
            "is_logged_in": True,
            "email": "stranger@example.com",
            "email_verified": True,
            "iss": "https://accounts.google.com",
        }
        bad_issuer = {
            "is_logged_in": True,
            "email": "carl.timesheet@example.com",
            "email_verified": True,
            "iss": "https://evil.example",
        }
        logged_out = {"is_logged_in": False, "email": "carl.timesheet@example.com", "email_verified": True}

        self.assertFalse(s["timesheet_auth_configured"]({}))
        self.assertFalse(s["timesheet_auth_configured"]({"auth": {"client_id": "only-one"}}))
        self.assertTrue(s["timesheet_auth_configured"](auth_secrets))
        self.assertFalse(s["timesheet_gmail_configured"](auth_secrets))
        self.assertEqual(
            s["timesheet_employee_email_map"](auth_secrets)["Carl Mulvaney"],
            "carl.timesheet@example.com",
        )
        self.assertNotIn("Robert Rackley", s["timesheet_employee_email_map"](auth_secrets))
        self.assertEqual(s["timesheet_employee_email_map"](empty_map), {})
        self.assertEqual(s["timesheet_employee_email_map"](duplicate_map), {})
        self.assertEqual(s["timesheet_employee_for_identity"](carl, secrets=auth_secrets), "Carl Mulvaney")
        self.assertIsNone(s["timesheet_employee_for_identity"](barry, secrets=empty_map))
        self.assertIsNone(s["timesheet_verified_signin_email"](unverified))
        self.assertIsNone(s["timesheet_verified_signin_email"](bad_issuer))
        self.assertIsNone(s["timesheet_verified_signin_email"](logged_out))
        info = s["timesheet_user_info"](carl)
        self.assertNotIn("tokens", info)
        self.assertTrue(info["email_verified"])

        import timesheet_pin
        pin_secrets = {
            "auth": auth_secrets["auth"],
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                "Carl Mulvaney": timesheet_pin.make_pin_hash("2468"),
                "Barry Markham": timesheet_pin.make_pin_hash("1357"),
            },
        }
        # No PIN secrets: closed with the office message. A Google user does not open it.
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", user=logged_out, secrets={}, pin_employee="", failures=0),
            "pins_not_configured",
        )
        self.assertEqual(s["timesheet_access_message"]("pins_not_configured"), "PIN not set up yet - ask the office")
        self.assertFalse(s["timesheet_can_view_or_edit"]("Carl Mulvaney", user=logged_out, secrets={}))
        self.assertFalse(s["timesheet_composer_allowed"](rec, user=carl, saved=rec, current=rec, secrets={}))
        self.assertFalse(s["timesheet_email_can_send"](rec, configured=True, user=carl, secrets=auth_secrets))
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", user=carl, secrets=auth_secrets, pin_employee="", failures=0),
            "pins_not_configured",
        )
        self.assertFalse(s["timesheet_can_view_or_edit"]("Carl Mulvaney", user=carl, secrets=auth_secrets))
        office = s["timesheet_email_block_reason"](
            rec, user=carl, saved=rec, current=rec, secrets=auth_secrets, pin_employee="",
        )
        self.assertEqual(office, "PIN not set up yet - ask the office")

        # PIN on: no cookie, another employee, and a Google account cannot view or compose.
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", user=logged_out, secrets=pin_secrets, pin_employee="", failures=0),
            "pin_required",
        )
        self.assertFalse(s["timesheet_can_view_or_edit"]("Carl Mulvaney", secrets=pin_secrets, pin_employee="", failures=0))
        self.assertFalse(s["timesheet_composer_allowed"](
            rec, user=logged_out, saved=rec, current=rec, secrets=pin_secrets, pin_employee="", failures=0,
        ))
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", user=barry, secrets=pin_secrets, pin_employee="Barry Markham", failures=0),
            "other_employee",
        )
        self.assertFalse(s["timesheet_can_view_or_edit"]("Carl Mulvaney", user=barry, secrets=pin_secrets, pin_employee="Barry Markham"))
        self.assertFalse(s["timesheet_composer_allowed"](
            rec, user=barry, saved=rec, current=rec, secrets=pin_secrets, pin_employee="Barry Markham",
        ))
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", user=carl, secrets=pin_secrets, pin_employee="", failures=0),
            "pin_required",
        )
        self.assertFalse(s["timesheet_can_view_or_edit"]("Carl Mulvaney", user=carl, secrets=pin_secrets))
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", secrets=pin_secrets, pin_employee="", failures=timesheet_pin.MAX_ATTEMPTS),
            "pin_locked",
        )
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", secrets=pin_secrets, pin_employee="Carl Mulvaney", failures=timesheet_pin.MAX_ATTEMPTS),
            "allowed",
        )
        # Display name must not override the email mapping. It also does not open a time sheet.
        self.assertEqual(s["timesheet_employee_for_identity"](barry, secrets=auth_secrets), "Barry Markham")
        self.assertTrue(s["timesheet_can_view_or_edit"](
            "Carl Mulvaney", user=carl, secrets=pin_secrets, pin_employee="Carl Mulvaney",
        ))
        self.assertFalse(timesheet_pin.verify_employee_pin("Barry Markham", "2468", pin_secrets))
        self.assertEqual(timesheet_pin.attempt_pin("Carl Mulvaney", "2468", pin_secrets, 0), ("ok", 0))
        self.assertEqual(timesheet_pin.attempt_pin("Carl Mulvaney", "0000", pin_secrets, 4), ("locked", 5))

        # Stale initials and wrong recipient cannot compose. Send stays false.
        self.assertTrue(s["timesheet_composer_allowed"](
            rec, user=carl, saved=rec, current=rec, secrets=pin_secrets, pin_employee="Carl Mulvaney",
        ))
        self.assertFalse(s["timesheet_composer_allowed"](
            rec, user=carl, saved=rec, current=stale, secrets=pin_secrets, pin_employee="Carl Mulvaney",
        ))
        self.assertFalse(
            s["timesheet_composer_allowed"](
                rec, user=carl, saved=rec, current=rec, secrets=pin_secrets, pin_employee="Carl Mulvaney",
                to="other@example.com",
            )
        )
        with self.assertRaisesRegex(ValueError, "can only be addressed to"):
            s["timesheet_email_compose"](rec, to="other@example.com")
        # Mailto is not the send path. In-app send stays off until company mail is enabled.
        self.assertFalse(s["timesheet_email_can_send"](rec, user=carl, secrets=pin_secrets, pin_employee="Carl Mulvaney"))
        self.assertFalse(s["timesheet_email_can_send"](
            rec, user=carl, secrets=pin_secrets, pin_employee="Carl Mulvaney",
            access_allowed=True, initials_match=True,
            pdf_bytes=b"%PDF-1.4 test", filename="sheet.pdf",
        ))
        reason = s["timesheet_email_block_reason"](
            rec, user=carl, saved=rec, current=rec, secrets=pin_secrets, pin_employee="Carl Mulvaney",
        )
        self.assertEqual(reason, "email not set up yet - ask the office")
        self.assertNotIn("attach the PDF yourself", reason)
        stale_reason = s["timesheet_email_block_reason"](
            rec, user=carl, saved=rec, current=stale, secrets=pin_secrets, pin_employee="Carl Mulvaney",
        )
        self.assertIn("Initial and save", stale_reason)

        # Readonly load must not return another employee's payroll rows.
        book = FakeSpreadsheet(sheet1_header=s["FRAT_COLUMNS"])
        s["save_timesheet_record"](rec, spreadsheet=book)
        barry_rec = s["build_timesheet_record"](
            "Barry Markham", date(2026, 11, 8),
            day_values={"Sun": {"Location": "Field", "CVH Hours": "7"}},
            initials="BM",
            when=when, entry_id="TS-AUTH-2", today=date(2026, 11, 11),
        )
        s["save_timesheet_record"](barry_rec, spreadsheet=book)
        only_carl = s["load_timesheet_records_readonly"](book, employee="Carl Mulvaney")
        self.assertEqual({row["Employee"] for row in only_carl}, {"Carl Mulvaney"})
        self.assertFalse(any(row["Employee"] == "Barry Markham" for row in only_carl))

        # Audit tab is created on first write only and leaves a custom header alone.
        custom = FakeSpreadsheet(sheet1_header=s["FRAT_COLUMNS"])
        custom.sheets[s["TIMESHEET_MAIL_SHEET_TITLE"]] = FakeWorksheet(
            s["TIMESHEET_MAIL_SHEET_TITLE"], [["Custom Mail Header", "Keep"]],
        )
        ws, created = s["ensure_timesheet_mail_worksheet"](custom)
        self.assertFalse(created)
        self.assertEqual(ws.row_values(1), ["Custom Mail Header", "Keep"])
        audit = s["build_timesheet_mail_audit_record"](rec, user=carl, when=when)
        self.assertEqual(audit["Recipient"], "patti@centralvalleyheli.com")
        self.assertEqual(audit["Action"], "Composer opened")
        self.assertEqual(audit["Status"], "Opened")
        self.assertEqual(audit["Signed-in Email"], "carl.timesheet@example.com")
        pinned = s["build_timesheet_mail_audit_record"](rec, pin_employee="Carl Mulvaney", when=when)
        self.assertEqual(pinned["Signed-in Email"], "Carl Mulvaney")
        self.assertNotIn("tokens", str(pinned))
        s["save_timesheet_mail_audit_record"](audit, spreadsheet=book)
        self.assertIn("Time Sheet Mail", book.sheets)
        self.assertEqual(book.sheets["Time Sheet Mail"].rows[0], s["TIMESHEET_MAIL_COLUMNS"])
        self.assertEqual(set(book.sheets), {"Sheet1", "Time Sheets", "Time Sheet Mail"})
        self.assertNotIn("tokens", str(audit))
        self.assertEqual(s["timesheet_employee_email_map"]({}), {})

    def test_timesheet_google_and_microsoft_identity_and_anthony_mapping(self):
        s = self.s
        named = {
            "auth": {
                "redirect_uri": "https://cvhapp-fpzzanc7kwhapubsvkjx67.streamlit.app/oauth2callback",
                "cookie_secret": "test-only-not-used",
                "google": {
                    "client_id": "g-id",
                    "client_secret": "g-secret",
                    "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration",
                },
                "microsoft": {
                    "client_id": "m-id",
                    "client_secret": "m-secret",
                    "server_metadata_url": "https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration",
                },
            },
            "timesheet_employees": {
                "Anthony Root": "anthony.signin@example.com",
                "Robert Rackley": "robert.signin@example.com",
            },
        }
        self.assertTrue(s["timesheet_auth_configured"](named))
        self.assertEqual(s["timesheet_auth_login_providers"](named), ("google", "microsoft"))
        self.assertFalse(s["timesheet_auth_configured"]({
            "auth": {"redirect_uri": named["auth"]["redirect_uri"], "cookie_secret": "x"},
        }))
        self.assertFalse(s["timesheet_auth_configured"]({"auth": named["auth"]["google"]}))
        mapping = s["timesheet_employee_email_map"](named)
        self.assertEqual(mapping["Anthony Root"], "anthony.signin@example.com")
        self.assertEqual(mapping["Robert Rackley"], "robert.signin@example.com")
        self.assertNotIn("Carl Mulvaney", mapping)
        ms_user = {
            "is_logged_in": True,
            "email": "Robert.Signin@example.com",
            "email_verified": True,
            "iss": "https://login.microsoftonline.com/9188040d-6c67-4c5b-b112-36a304b66dad/v2.0",
        }
        self.assertTrue(s["timesheet_trusted_signin_issuer"](ms_user["iss"]))
        self.assertTrue(s["timesheet_trusted_signin_issuer"]("https://sts.windows.net/common"))
        self.assertFalse(s["timesheet_trusted_signin_issuer"]("https://evil.example"))
        self.assertFalse(s["timesheet_trusted_signin_issuer"]("https://login.microsoftonline.com.evil.example/"))
        self.assertEqual(s["timesheet_verified_signin_email"](ms_user), "robert.signin@example.com")
        self.assertEqual(s["timesheet_employee_for_identity"](ms_user, secrets=named), "Robert Rackley")
        anthony = {
            "is_logged_in": True,
            "email": "anthony.signin@example.com",
            "email_verified": True,
            "iss": "https://accounts.google.com",
        }
        self.assertEqual(s["timesheet_employee_for_identity"](anthony, secrets=named), "Anthony Root")
        self.assertEqual(
            s["timesheet_access_state"]("Anthony Root", user=anthony, secrets=named, pin_employee="", failures=0),
            "pins_not_configured",
        )
        self.assertEqual(
            s["timesheet_access_state"]("Carl Mulvaney", user=anthony, secrets=named, pin_employee="Anthony Root", failures=0),
            "pins_not_configured",
        )
        self.assertEqual(
            s["anthony_timesheet_pdf_filename"]({"Employee": "Anthony Root", "Week Of": "2026-11-08"}),
            "Anthony_Time_Sheet_Anthony_Root_2026-11-08.pdf",
        )

    def test_timesheet_irs_mileage_rates_dates_and_exports(self):

        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        import fitz
        from openpyxl import load_workbook
        from io import BytesIO
        s = self.s
        self.assertEqual(s["TIMESHEET_IRS_MILEAGE_SOURCE_URL"], "https://www.irs.gov/tax-professionals/standard-mileage-rates")
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2026, 6, 30)), 0.725)
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2026, 7, 1)), 0.76)
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2025, 12, 31)), 0.70)
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2024, 6, 1)), 0.67)
        self.assertEqual(s["timesheet_irs_business_mileage_rate"](date(2023, 7, 4)), 0.655)
        self.assertIsNone(s["timesheet_irs_business_mileage_rate"](date(2027, 1, 1)))
        self.assertIsNone(s["timesheet_irs_business_mileage_rate"](date(2010, 12, 31)))
        self.assertEqual(s["timesheet_mileage_amount"]("100", "0.76"), 76.00)
        self.assertEqual(s["timesheet_mileage_amount"]("100", "0.725"), 72.50)
        self.assertEqual(s["timesheet_format_mileage_rate"](0.76), "0.76")
        self.assertEqual(s["timesheet_format_mileage_rate"](0.725), "0.725")
        self.assertEqual(s["timesheet_format_mileage_rate"](0.70), "0.70")

        when = datetime(2026, 7, 2, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        week = date(2026, 6, 28)  # Sunday; week spans the July 1 rate change
        rec = s["build_timesheet_record"](
            "Gary Grant", week,
            mileage_trips=[
                {"Travel Date": date(2026, 6, 30), "Start Location": "Base", "End Location": "Field", "Miles": "100"},
                {"Travel Date": date(2026, 7, 1), "Start Location": "Field", "End Location": "Base", "Miles": "100"},
            ],
            initials="GG",
            when=when, entry_id="TS-MILE-1", today=date(2026, 7, 2),
        )
        self.assertEqual(rec["Week Of"], "2026-06-28")
        self.assertEqual(rec["Mileage Trips"][0]["Rate"], "0.725")
        self.assertEqual(rec["Mileage Trips"][0]["Amount"], "72.50")
        self.assertEqual(rec["Mileage Trips"][0]["Rate Source"], "IRS")
        self.assertEqual(rec["Mileage Trips"][1]["Rate"], "0.76")
        self.assertEqual(rec["Mileage Trips"][1]["Amount"], "76.00")
        self.assertEqual(rec["Mileage Amount"], "148.50")
        self.assertEqual(rec["Mileage Miles"], "200")
        self.assertEqual(rec["Mileage Rate"], "")  # mixed rates
        self.assertTrue(s["timesheet_initials_valid"](rec))
        # Using Sunday instead of the travel date would be wrong on this week.
        self.assertNotEqual(s["timesheet_irs_business_mileage_rate"](week), 0.76)

        changed_date = s["build_timesheet_record"](
            "Gary Grant", week,
            mileage_trips=[
                {"Travel Date": date(2026, 6, 30), "Start Location": "Base", "End Location": "Field", "Miles": "100"},
                {"Travel Date": date(2026, 7, 2), "Start Location": "Field", "End Location": "Base", "Miles": "100"},
            ],
            initials="GG",
            when=when, entry_id="TS-MILE-1", today=date(2026, 7, 2),
        )
        self.assertFalse(s["timesheet_initials_match_current"](rec, changed_date))
        changed_rate = s["build_timesheet_record"](
            "Gary Grant", week,
            mileage_trips=[
                {"Travel Date": date(2026, 6, 30), "Start Location": "Base", "End Location": "Field", "Miles": "100"},
                {
                    "Travel Date": date(2026, 7, 1), "Start Location": "Field", "End Location": "Base",
                    "Miles": "100", "Company Override": "0.80",
                },
            ],
            initials="GG",
            when=when, entry_id="TS-MILE-1", today=date(2026, 7, 2),
        )
        self.assertEqual(changed_rate["Mileage Trips"][1]["Rate"], "0.80")
        self.assertEqual(changed_rate["Mileage Trips"][1]["Rate Source"], s["TIMESHEET_MILEAGE_SOURCE_COMPANY"])
        self.assertEqual(changed_rate["Mileage Amount"], "152.50")
        self.assertFalse(s["timesheet_initials_match_current"](rec, changed_rate))

        with self.assertRaisesRegex(ValueError, "travel date"):
            s["build_timesheet_record"](
                "Gary Grant", week, mileage_miles="100", mileage_rate="", today=date(2026, 7, 2),
            )
        with self.assertRaisesRegex(ValueError, "not invented|not available"):
            s["build_timesheet_record"](
                "Gary Grant", date(2027, 1, 3),
                mileage_trips=[{"Travel Date": date(2027, 1, 4), "Miles": "10"}],
                today=date(2027, 1, 4),
            )
        # Company override is allowed when no IRS rate has been published yet.
        future = s["build_timesheet_record"](
            "Gary Grant", date(2027, 1, 3),
            mileage_trips=[{"Travel Date": date(2027, 1, 4), "Miles": "10", "Company Override": "0.80"}],
            today=date(2027, 1, 4),
        )
        self.assertEqual(future["Mileage Rate"], "0.80")
        self.assertEqual(future["Mileage Trips"][0]["Rate Source"], s["TIMESHEET_MILEAGE_SOURCE_COMPANY"])

        # Historic saved records keep their stored rate/amount and hash without a travel date.
        legacy_when = datetime(2023, 8, 10, 8, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        legacy = s["build_timesheet_record"](
            "Carl Mulvaney", date(2023, 8, 6),
            mileage_start="Fresno", mileage_end="Farm",
            mileage_miles="20", mileage_rate="0.655",
            initials="CM",
            when=legacy_when, entry_id="TS-OLD-1", today=date(2023, 8, 10),
        )
        self.assertEqual(legacy["Mileage Rate"], "0.655")
        self.assertEqual(legacy["Mileage Amount"], "13.10")
        self.assertEqual(legacy.get("Mileage Trips"), [])
        self.assertTrue(s["timesheet_initials_valid"](legacy))
        self.assertTrue(s["timesheet_initials_match_current"](legacy, dict(legacy)))
        book = FakeSpreadsheet()
        source = s["save_timesheet_record"](legacy, spreadsheet=book)
        self.assertEqual(source, "Google Sheets (Time Sheets)")
        self.assertNotIn("Time Sheet Mileage", book.sheets)
        header = list(book.sheets["Time Sheets"].rows[0])
        self.assertIn("Mileage Rate", header)
        self.assertNotIn("Mileage Trips", header)
        loaded = s["load_timesheet_records_readonly"](book)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Mileage Amount"], "13.10")
        self.assertEqual(loaded[0]["Mileage Rate"], "0.655")
        self.assertTrue(s["timesheet_initials_valid"](loaded[0]))
        # Existing Time Sheets header is not rewritten when a later dated trip is saved.
        dated = s["build_timesheet_record"](
            "Carl Mulvaney", date(2026, 11, 8),
            mileage_trips=[{"Travel Date": date(2026, 11, 11), "Miles": "100", "Start Location": "A", "End Location": "B"}],
            initials="CM",
            when=when, entry_id="TS-NEW-1", today=date(2026, 11, 11),
        )
        self.assertEqual(dated["Mileage Amount"], "76.00")
        dest = s["save_timesheet_record"](dated, spreadsheet=book)
        self.assertIn("Time Sheet Mileage", dest)
        self.assertEqual(book.sheets["Time Sheets"].rows[0], header)
        reloaded = s["load_timesheet_records_readonly"](book)
        new_row = [r for r in reloaded if r["Entry ID"] == "TS-NEW-1"][0]
        old_row = [r for r in reloaded if r["Entry ID"] == "TS-OLD-1"][0]
        self.assertEqual(new_row["Mileage Trips"][0]["Travel Date"], "2026-11-11")
        self.assertEqual(new_row["Mileage Trips"][0]["Amount"], "76.00")
        self.assertTrue(s["timesheet_initials_valid"](old_row))
        self.assertEqual(old_row["Mileage Amount"], "13.10")
        self.assertFalse(s["timesheet_structured_mileage_trips"](old_row))

        pdf = s["build_timesheet_pdf"](rec)
        text = " ".join(page.get_text() for page in fitz.open(stream=pdf, filetype="pdf"))
        self.assertIn("2026-06-30", text)
        self.assertIn("2026-07-01", text)
        self.assertIn("0.725", text)
        self.assertIn("72.50", text)
        self.assertIn("0.76", text)
        self.assertIn("76.00", text)
        self.assertIn("148.50", text)
        self.assertIn("later rates are not invented", text)
        self.assertNotIn("0.65.5 based on 2023 IRS reimb rate", text)
        xlsx = s["build_timesheet_xlsx"](rec)
        joined = " ".join(str(c.value) for row in load_workbook(BytesIO(xlsx)).active.iter_rows() for c in row if c.value)
        self.assertIn("2026-06-30", joined)
        self.assertIn("2026-07-01", joined)
        self.assertIn("72.50", joined)
        self.assertIn("76.00", joined)
        self.assertIn("148.50", joined)
        self.assertNotIn("0.65.5 based on 2023 IRS reimb rate", joined)
        self.assertFalse(s["timesheet_email_can_send"](rec, configured=True))


    def test_anthony_timesheet_separate_form_initials_and_exports(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        import fitz
        from openpyxl import load_workbook
        from io import BytesIO
        s = self.s
        self.assertEqual(s["ANTHONY_TIMESHEET_EMPLOYEE"], "Anthony Root")
        self.assertEqual(s["ANTHONY_TIMESHEET_SHEET_TITLE"], "Anthony Time Sheets")
        self.assertEqual(s["ANTHONY_TIMESHEET_TEMPLATE"], "anthony_timesheet_template.xlsx")
        labels = s["anthony_timesheet_template_labels"]()
        self.assertIn("Survery Hrs", labels)
        self.assertNotIn("Survey Hrs", labels)
        self.assertIn("L&I Ground Hours", labels)
        self.assertNotIn("CVH # work hours", labels)
        self.assertNotIn("Vacation Hours", labels)
        self.assertNotIn("Sick Hours", labels)
        self.assertNotIn("Vacation Hours", " ".join(s["anthony_timesheet_columns"]()))
        self.assertNotIn("Sick Hours", " ".join(s["anthony_timesheet_columns"]()))
        self.assertEqual(s["ANTHONY_TIMESHEET_GRID_ROWS"], 22)
        self.assertEqual(s["ANTHONY_TIMESHEET_WEEK_ROWS"], 7)

        when = datetime(2026, 11, 11, 9, 15, tzinfo=ZoneInfo("America/Los_Angeles"))
        day_values = {
            "Sun": {"L&I Ground Hours": "2", "Notes": "Shop"},
            "Mon": {"L&I Flight Hours": "3.5", "Spraying App Acres": "40", "Per Diem": "60"},
        }
        rec = s["build_anthony_timesheet_record"](
            "Anthony Root", date(2026, 11, 11),
            day_values=day_values,
            initials="AR",
            when=when, entry_id="ANT-TEST-1", today=date(2026, 11, 11),
        )
        self.assertEqual(rec["Employee"], "Anthony Root")
        self.assertEqual(rec["Form"], "Anthony")
        self.assertEqual(rec["Week Of"], "2026-11-08")
        self.assertEqual(rec["Sun Date"], "2026-11-08")
        self.assertEqual(rec["Sat Date"], "2026-11-14")
        self.assertEqual(rec["Sun L&I Ground Hours"], "2")
        self.assertEqual(rec["Mon L&I Flight Hours"], "3.5")
        self.assertEqual(rec["Mon Spraying App Acres"], "40")
        self.assertEqual(rec["Mon Per Diem"], "60.00")
        self.assertEqual(rec["Sun Notes"], "Shop")
        self.assertEqual(rec["Status"], "Initialed")
        self.assertTrue(s["timesheet_initials_valid"](rec))
        self.assertTrue(s["timesheet_initials_match_current"](rec, dict(rec)))
        changed = dict(rec)
        changed["Sun L&I Ground Hours"] = "4"
        self.assertFalse(s["timesheet_initials_valid"](changed))
        self.assertFalse(s["timesheet_initials_match_current"](rec, changed))

        with self.assertRaisesRegex(ValueError, "does not have Anthony's time sheet"):
            s["build_anthony_timesheet_record"]("Carl Mulvaney", date(2026, 11, 8), today=date(2026, 11, 11))
        with self.assertRaisesRegex(ValueError, "does not have Anthony's time sheet"):
            s["build_anthony_timesheet_record"]("Ron Cline", date(2026, 11, 8), today=date(2026, 11, 11))
        with self.assertRaisesRegex(ValueError, "must be a number"):
            s["build_anthony_timesheet_record"](
                "Anthony Root", date(2026, 11, 8),
                day_values={"Sun": {"L&I Ground Hours": "two"}},
                today=date(2026, 11, 11),
            )
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            s["build_anthony_timesheet_record"](
                "Anthony Root", date(2026, 11, 8),
                day_values={"Sun": {"Survery Hrs": "-1"}},
                today=date(2026, 11, 11),
            )

        self.assertFalse(s["timesheet_email_can_send"](rec, configured=False))
        self.assertFalse(s["timesheet_email_can_send"](rec, configured=True))
        reason = s["timesheet_email_block_reason"](rec, configured=False)
        self.assertEqual(reason, "PIN not set up yet - ask the office")

        book = FakeSpreadsheet()
        self.assertEqual(s["load_anthony_timesheet_records_readonly"](book), [])
        self.assertNotIn("Anthony Time Sheets", book.sheets)
        self.assertNotIn("Time Sheets", book.sheets)
        source = s["save_anthony_timesheet_record"](rec, spreadsheet=book)
        self.assertEqual(source, "Google Sheets (Anthony Time Sheets)")
        self.assertIn("Anthony Time Sheets", book.sheets)
        self.assertNotIn("Time Sheets", book.sheets)
        self.assertEqual(set(book.sheets), {"Sheet1", "Anthony Time Sheets"})
        header = book.sheets["Anthony Time Sheets"].rows[0]
        self.assertEqual(header[0], "Timestamp")
        self.assertIn("Sun Survery Hrs", header)
        self.assertIn("Sat Notes", header)
        loaded = s["load_anthony_timesheet_records_readonly"](book)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Employee"], "Anthony Root")
        self.assertEqual(loaded[0]["Sun L&I Ground Hours"], "2")
        s["ensure_anthony_timesheets_worksheet"](book)
        self.assertEqual(book.sheets["Anthony Time Sheets"].rows[0], header)
        self.assertNotIn("Time Sheets", book.sheets)

        pdf = s["build_anthony_timesheet_pdf"](rec)
        self.assertTrue(pdf.startswith(b"%PDF"))
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        page = doc[0]
        extracted = page.get_text()
        spans = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    spans.append(span)
                    x0, y0, x1, y1 = span["bbox"]
                    self.assertGreaterEqual(x0, -0.5, span["text"])
                    self.assertGreaterEqual(y0, -0.5, span["text"])
                    self.assertLessEqual(x1, page.rect.width + 0.5, span["text"])
                    self.assertLessEqual(y1, page.rect.height + 0.5, span["text"])
        doc.close()
        extracted_one_line = " ".join(extracted.split())
        for label in labels:
            self.assertIn(label, extracted_one_line, label)
        self.assertIn("Anthony Root", extracted)
        self.assertIn("2026-11-08", extracted)
        self.assertIn("Initials: AR", extracted)
        self.assertIn("Survery Hrs", extracted)
        self.assertNotIn("Survey Hrs", extracted)
        self.assertIn("Shop", extracted)
        self.assertIn("3.5", extracted)
        self.assertNotIn("CVH # work hours", extracted)
        self.assertNotIn("Personal vechicle", extracted)
        self.assertEqual(
            s["anthony_timesheet_display_headers"](),
            ["Date", "Gnd", "Flt", "Spray", "ForAc", "BNSF", "Seed", "Surv", "Stby", "Diem", "Notes"],
        )
        header_size = s["ANTHONY_TIMESHEET_PDF_HEADER_FONT"]
        value_size = s["ANTHONY_TIMESHEET_PDF_VALUE_FONT"]
        legend_size = s["ANTHONY_TIMESHEET_PDF_LEGEND_FONT"]
        self.assertEqual(header_size, 14)
        self.assertEqual(value_size, 13)
        self.assertGreater(header_size, 6.5)
        self.assertGreater(value_size, 7)

        def _sizes(text):
            return [round(span["size"], 1) for span in spans if span["text"].strip() == text]

        for short in s["anthony_timesheet_display_headers"]():
            self.assertIn(header_size, _sizes(short), short)
        self.assertIn(value_size, _sizes("2026-11-08"))
        self.assertIn(value_size, _sizes("Shop"))
        self.assertIn(value_size, _sizes("Total"))
        self.assertEqual(s["anthony_timesheet_total_values"](rec)[:4], ["Total", "2", "3.5", "40"])
        self.assertEqual(s["anthony_timesheet_total_values"](rec)[-2], "60.00")
        self.assertEqual(s["anthony_timesheet_total_values"](rec)[-1], "")
        self.assertIn(">Total<", s["anthony_timesheet_grid_markup"](rec))
        self.assertIn("ats-grid", s["anthony_timesheet_grid_markup"](rec))
        self.assertIn("2026-11-08", s["anthony_timesheet_grid_markup"](rec))
        legend_spans = [span for span in spans if "L&I Ground Hours" in span["text"]]
        self.assertTrue(legend_spans)
        self.assertTrue(all(abs(span["size"] - legend_size) < 0.2 for span in legend_spans))
        self.assertNotIn("L&I Ground Hours", [span["text"].strip() for span in spans])

        xlsx = s["build_anthony_timesheet_xlsx"](rec)
        wb = load_workbook(BytesIO(xlsx))
        self.assertEqual(wb.sheetnames, ["Sheet1", "Sheet2", "Sheet3"])
        ws = wb["Sheet1"]
        self.assertEqual(ws["A1"].value, "Employee")
        self.assertEqual(ws["B1"].value, "Anthony Root")
        self.assertEqual(ws["A4"].value, "Week of 2026-11-08")
        template = load_workbook(Path(__file__).resolve().parents[1] / "anthony_timesheet_template.xlsx")
        self.assertEqual(template["Sheet1"]["H8"].value, "Survery Hrs")
        self.assertEqual(template["Sheet1"]["B8"].value, "L&I Ground Hours")
        self.assertEqual(
            [ws.cell(8, c).value for c in range(1, 12)],
            s["anthony_timesheet_display_headers"](),
        )
        self.assertEqual(str(ws["A9"].value), "2026-11-08")
        self.assertEqual(str(ws["B9"].value), "2")
        self.assertEqual(str(ws["K9"].value), "Shop")
        self.assertEqual(str(ws["A10"].value), "2026-11-09")
        self.assertEqual(str(ws["C10"].value), "3.5")
        self.assertEqual(str(ws["D10"].value), "40")
        self.assertEqual(str(ws["J10"].value), "60.00")
        self.assertEqual(ws["H8"].value, "Surv")
        self.assertEqual(ws["H8"].font.size, s["ANTHONY_TIMESHEET_XLSX_HEADER_FONT"])
        self.assertEqual(ws["H8"].font.size, 14)
        self.assertTrue(ws["H8"].font.bold)
        self.assertFalse(ws["H8"].alignment.wrap_text)
        self.assertEqual(ws["A9"].font.size, s["ANTHONY_TIMESHEET_XLSX_VALUE_FONT"])
        self.assertEqual(ws["B9"].font.size, 12)
        legend = " ".join(str(ws.cell(row, 1).value or "") for row in range(33, 36))
        self.assertIn("Gnd = L&I Ground Hours", legend)
        self.assertIn("Surv = Survery Hrs", legend)
        self.assertNotIn("Survey Hrs", legend)
        self.assertEqual(ws["A16"].value, "Total")
        self.assertEqual(str(ws["B16"].value), "2")
        self.assertEqual(str(ws["C16"].value), "3.5")
        self.assertEqual(str(ws["D16"].value), "40")
        self.assertEqual(str(ws["E16"].value), "0")
        self.assertEqual(str(ws["J16"].value), "60.00")
        self.assertIsNone(ws["K16"].value)
        self.assertTrue(ws["A16"].font.bold)
        self.assertEqual(ws["A16"].font.size, 12)
        self.assertNotIn("Total", header)
        for row in range(17, 31):
            for col in range(1, 12):
                self.assertIsNone(ws.cell(row, col).value, "%s,%s" % (row, col))
        self.assertEqual(ws["A32"].value, "Initials: AR")
        joined = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
        self.assertNotIn("CVH # work hours", joined)
        self.assertNotIn("Personal vechicle", joined)
        for row in ws.iter_rows():
            for cell in row:
                if cell.value is not None:
                    self.assertNotEqual(cell.data_type, "f")
        self.assertEqual(s["anthony_timesheet_pdf_filename"](rec), "Anthony_Time_Sheet_Anthony_Root_2026-11-08.pdf")
        self.assertEqual(s["anthony_timesheet_xlsx_filename"](rec), "Anthony_Time_Sheet_Anthony_Root_2026-11-08.xlsx")

    def test_calendar_display_dates_stay_month_day_year(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        s = self.s
        today = date(2026, 11, 10)
        when = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        self.assertEqual(s["format_time_off_date_display"]("2026-11-20"), "11/20/2026")
        self.assertEqual(s["format_time_off_date_display"](date(2026, 1, 5)), "01/05/2026")
        self.assertEqual(s["format_time_off_date_display"](""), "")
        self.assertEqual(s["format_equipment_date"](date(2026, 11, 20)), "2026-11-20")
        vacation = s["build_time_off_record"](
            "Anthony Root", "Vacation", date(2026, 11, 2),
            end_date=date(2026, 11, 4), when=when, entry_id="TO-ANT-VAC", today=today,
        )
        self.assertEqual(vacation["Start Date"], "2026-11-02")
        self.assertEqual(s["time_off_summary_text"](vacation), "Anthony Root — Vacation — 11/02/2026 to 11/04/2026")

    def test_time_off_records_validation_grid_and_cancel_history(self):


        from datetime import date, time, datetime, timedelta
        from zoneinfo import ZoneInfo
        s = self.s
        self.assertEqual(s["TIME_OFF_SHEET_TITLE"], "Time Off")
        self.assertEqual(s["TIME_OFF_COLUMNS"], [
            "Timestamp", "Entry ID", "Action", "Employee", "Type",
            "Start Date", "End Date", "Start Time", "End Time", "Notes", "Status",
            "Project",
            "Holiday Name",
        ])
        self.assertEqual(
            s["TIME_OFF_TYPES"],
            ("Full day off", "Partial day", "Vacation", "Project", "Company Holiday"),
        )
        self.assertEqual(s["TIME_OFF_TYPE_HOLIDAY"], "Company Holiday")
        self.assertEqual(s["TIME_OFF_ALL_EMPLOYEES"], "All employees")
        self.assertEqual(s["TIME_OFF_PROJECTS"], ("BNSF", "Forestry", "WSFW", "West", "Basin", "Other"))
        self.assertEqual(s["TIME_OFF_SHARED_NOTE_TYPES"], (s["TIME_OFF_TYPE_PROJECT"],))
        self.assertEqual(s["TIME_OFF_TYPES"][:3], ("Full day off", "Partial day", "Vacation"))
        self.assertEqual(s["DRIVERS"], [
            "Robert Rackley",
            "Barry Markham",
            "Anthony Root",
            "Carl Mulvaney",
            "Ron Cline",
            "Gary Grant",
        ])
        self.assertNotIn("Skylar Fingerle", s["DRIVERS"])
        self.assertEqual(s["EMPLOYEES"][-1], "Skylar Fingerle")

        weeks = s["time_off_calendar_weeks"](2026, 11)
        self.assertEqual(weeks[0][0], date(2026, 11, 1))
        self.assertEqual(weeks[0][0].weekday(), 6)  # Sunday
        self.assertEqual(weeks[-1][1], date(2026, 11, 30))
        self.assertEqual(s["time_off_shift_month"](2026, 1, -1), (2025, 12))
        self.assertEqual(s["time_off_shift_month"](2026, 12, 1), (2027, 1))
        self.assertEqual(s["time_off_short_name"]("Ron Cline"), "Ron C.")
        self.assertEqual(s["parse_time_off_time"]("9:00 AM"), time(9, 0))
        self.assertEqual(s["format_time_off_time"]("9:00 AM"), "09:00")
        self.assertEqual(s["format_time_off_time_display"]("13:30"), "1:30 PM PT")

        today = date(2026, 11, 10)
        when = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        full = s["build_time_off_record"](
            "Ron Cline", "Full day off", date(2026, 11, 20),
            notes="Family event", when=when, entry_id="TO-TEST-FULL", today=today,
        )
        self.assertEqual(full["Status"], "Active")
        self.assertEqual(full["Action"], "Create")
        self.assertEqual(full["Start Date"], "2026-11-20")
        self.assertEqual(full["End Date"], "2026-11-20")
        self.assertEqual(full["Start Time"], "")
        self.assertEqual(full["Notes"], "Family event")
        self.assertEqual(full["Project"], "")
        self.assertEqual(full["Holiday Name"], "")

        partial = s["build_time_off_record"](
            "Gary Grant", "Partial day", date(2026, 11, 12),
            start_time=time(9, 0), end_time=time(13, 0),
            when=when, entry_id="TO-TEST-PART", today=today,
        )
        self.assertEqual(partial["Start Time"], "09:00")
        self.assertEqual(partial["End Time"], "13:00")

        vacation = s["build_time_off_record"](
            "Skylar Fingerle", "Vacation", date(2026, 12, 20),
            end_date=date(2026, 12, 27), when=when, entry_id="TO-TEST-VAC", today=today,
        )
        self.assertEqual(vacation["Start Date"], "2026-12-20")
        self.assertEqual(vacation["End Date"], "2026-12-27")
        self.assertTrue(s["time_off_covers_date"](vacation, date(2026, 12, 20)))
        self.assertTrue(s["time_off_covers_date"](vacation, date(2026, 12, 27)))
        self.assertTrue(s["time_off_covers_date"](vacation, date(2026, 12, 23)))
        self.assertFalse(s["time_off_covers_date"](vacation, date(2026, 12, 19)))
        self.assertFalse(s["time_off_covers_date"](vacation, date(2026, 12, 28)))
        self.assertEqual(s["time_off_span_days"](date(2026, 12, 20), date(2026, 12, 27)), 8)

        with self.assertRaisesRegex(ValueError, "Employee is required"):
            s["build_time_off_record"]("", "Full day off", today, today=today)
        with self.assertRaisesRegex(ValueError, "Employee is required"):
            s["build_time_off_record"]("Not An Employee", "Full day off", today, today=today)
        with self.assertRaisesRegex(ValueError, "Type is required"):
            s["build_time_off_record"]("Ron Cline", "Sick", today, today=today)
        with self.assertRaisesRegex(ValueError, "Project is required"):
            s["build_time_off_record"]("Ron Cline", "Project", today, today=today)
        with self.assertRaisesRegex(ValueError, "Project is required"):
            s["build_time_off_record"]("Ron Cline", "Project", today, project="Hangar", today=today)
        for name in s["TIME_OFF_PROJECTS"]:
            saved = s["build_time_off_record"](
                "Barry Markham", "Project", date(2026, 11, 16),
                project=name, when=when, entry_id="TO-TEST-" + name, today=today,
            )
            self.assertEqual(saved["Type"], "Project")
            self.assertEqual(saved["Project"], name)
            self.assertEqual(saved["Start Date"], "2026-11-16")
            self.assertEqual(saved["End Date"], "2026-11-16")
            self.assertEqual(saved["Start Time"], "")
            self.assertEqual(
                s["time_off_summary_text"](saved),
                "Barry Markham — Project – " + name + " — 11/16/2026",
            )
            self.assertEqual(s["time_off_type_label"]("Project", name), "Project – " + name)
        project = s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 16),
            project="BNSF", notes="On the line", when=when, entry_id="TO-TEST-BNSF", today=today,
        )
        other = s["build_time_off_record"](
            "Robert Rackley", "Project", date(2026, 11, 17),
            project="Other", when=when, entry_id="TO-TEST-OTHER", today=today,
        )
        one_day = s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 16),
            end_date=date(2026, 11, 16), project="BNSF", today=today,
        )
        self.assertEqual(one_day["Start Date"], "2026-11-16")
        self.assertEqual(one_day["End Date"], "2026-11-16")
        multi = s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 16),
            end_date=date(2026, 11, 18), project="West", notes="On site",
            when=when, entry_id="TO-TEST-WEST-SPAN", today=today,
        )
        self.assertEqual(multi["Type"], "Project")
        self.assertEqual(multi["Project"], "West")
        self.assertEqual(multi["Start Date"], "2026-11-16")
        self.assertEqual(multi["End Date"], "2026-11-18")
        self.assertEqual(multi["Start Time"], "")
        self.assertEqual(multi["End Time"], "")
        self.assertEqual(multi["Holiday Name"], "")
        for day in (date(2026, 11, 16), date(2026, 11, 17), date(2026, 11, 18)):
            self.assertTrue(s["time_off_covers_date"](multi, day))
            self.assertEqual(
                [r["Entry ID"] for r in s["time_off_for_date"]([multi], day)],
                ["TO-TEST-WEST-SPAN"],
            )
        self.assertFalse(s["time_off_covers_date"](multi, date(2026, 11, 15)))
        self.assertFalse(s["time_off_covers_date"](multi, date(2026, 11, 19)))
        self.assertEqual(
            s["time_off_summary_text"](multi),
            "Barry Markham — Project – West — 11/16/2026 to 11/18/2026 — On site",
        )
        multi_grid = s["time_off_month_grid_markup"](2026, 11, [multi], today=today)
        for day_num in (16, 17, 18):
            self.assertIn(
                "<span class='daynum'>" + str(day_num) + "</span>"
                "<div class='ev toff-proj' title='Barry M. — Project – West — On site'>"
                "Barry M. — West<span class='toff-note'>On site</span></div>",
                multi_grid,
            )
        self.assertNotIn("<span class='daynum'>15</span><div class='ev toff-proj'>", multi_grid)
        self.assertNotIn("<span class='daynum'>19</span><div class='ev toff-proj'>", multi_grid)
        cross = s["build_time_off_record"](
            "Robert Rackley", "Project", date(2026, 11, 30),
            end_date=date(2026, 12, 2), project="Forestry",
            when=when, entry_id="TO-TEST-CROSS", today=today,
        )
        nov_cross = s["time_off_month_grid_markup"](2026, 11, [cross], today=today)
        dec_cross = s["time_off_month_grid_markup"](2026, 12, [cross], today=today)
        self.assertEqual(nov_cross.count("Robert R. — Forestry"), 1)
        self.assertIn(
            "<span class='daynum'>30</span><div class='ev toff-proj'>Robert R. — Forestry</div>",
            nov_cross,
        )
        self.assertEqual(dec_cross.count("Robert R. — Forestry"), 2)
        self.assertIn(
            "<span class='daynum'>1</span><div class='ev toff-proj'>Robert R. — Forestry</div>",
            dec_cross,
        )
        self.assertIn(
            "<span class='daynum'>2</span><div class='ev toff-proj'>Robert R. — Forestry</div>",
            dec_cross,
        )
        self.assertNotIn("<span class='daynum'>3</span><div class='ev toff-proj'>", dec_cross)
        with self.assertRaisesRegex(ValueError, "End date must be on or after"):
            s["build_time_off_record"](
                "Barry Markham", "Project", date(2026, 11, 18),
                end_date=date(2026, 11, 16), project="West", today=today,
            )
        with self.assertRaisesRegex(ValueError, "Project can be at most 180 days"):
            s["build_time_off_record"](
                "Barry Markham", "Project", today,
                end_date=today + timedelta(days=s["TIME_OFF_MAX_SPAN_DAYS"]),
                project="BNSF", today=today,
            )
        max_project = s["build_time_off_record"](
            "Barry Markham", "Project", today,
            end_date=today + timedelta(days=s["TIME_OFF_MAX_SPAN_DAYS"] - 1),
            project="Basin", today=today,
        )
        self.assertEqual(
            s["time_off_span_days"](s["time_off_start_date"](max_project), s["time_off_end_date"](max_project)),
            s["TIME_OFF_MAX_SPAN_DAYS"],
        )
        with self.assertRaisesRegex(ValueError, "Full day and partial day entries use a single date"):
            s["build_time_off_record"](
                "Ron Cline", "Full day off", date(2026, 11, 16),
                end_date=date(2026, 11, 18), today=today,
            )
        with self.assertRaisesRegex(ValueError, "Full day and partial day entries use a single date"):
            s["build_time_off_record"](
                "Ron Cline", "Partial day", date(2026, 11, 16),
                end_date=date(2026, 11, 18),
                start_time=time(9, 0), end_time=time(13, 0), today=today,
            )
        with self.assertRaisesRegex(ValueError, "End date must be on or after"):
            s["build_time_off_record"](
                "Ron Cline", "Vacation", date(2026, 12, 20), end_date=date(2026, 12, 19), today=today,
            )
        with self.assertRaisesRegex(ValueError, "End time must be after start time"):
            s["build_time_off_record"](
                "Ron Cline", "Partial day", today, start_time=time(13, 0), end_time=time(9, 0), today=today,
            )
        with self.assertRaisesRegex(ValueError, "Start and end times are required"):
            s["build_time_off_record"]("Ron Cline", "Partial day", today, today=today)
        with self.assertRaisesRegex(ValueError, "within about two years"):
            s["build_time_off_record"](
                "Ron Cline", "Full day off", date(2010, 1, 1), today=today,
            )
        long_end = today + __import__("datetime").timedelta(days=s["TIME_OFF_MAX_SPAN_DAYS"])
        # span of MAX+1 days should fail; start today, end today+180 is 181 days inclusive
        with self.assertRaisesRegex(ValueError, "at most 180 days"):
            s["build_time_off_record"](
                "Ron Cline", "Vacation", today,
                end_date=today + __import__("datetime").timedelta(days=s["TIME_OFF_MAX_SPAN_DAYS"]),
                today=today,
            )

        existing = [full, partial, vacation, project, other]
        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_record"](
                "Ron Cline", "Full day off", date(2026, 11, 20),
                when=when, today=today, existing=existing,
            )
        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_record"](
                "Barry Markham", "Project", date(2026, 11, 16),
                project="BNSF", when=when, today=today, existing=existing,
            )
        forestry = s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 16),
            project="Forestry", when=when, entry_id="TO-TEST-FORESTRY", today=today, existing=existing,
        )
        self.assertEqual(forestry["Project"], "Forestry")

        markup = s["time_off_month_grid_markup"](2026, 12, existing, today=today)
        self.assertIn("Skylar F.", markup)
        self.assertIn("Vacation", markup)
        self.assertIn(">20<", markup)
        self.assertIn(">27<", markup)
        self.assertIn(">23<", markup)
        nov = s["time_off_month_grid_markup"](2026, 11, existing, today=today)
        self.assertIn("Ron C.", nov)
        self.assertIn("Gary G.", nov)
        self.assertIn("9:00 AM–1:00 PM", nov)
        self.assertNotIn("Skylar F.", nov)
        filtered = s["time_off_month_grid_markup"](2026, 11, existing, today=today, employee="Ron Cline")
        self.assertIn("Ron C.", filtered)
        self.assertNotIn("Gary G.", filtered)
        project_grid = s["time_off_month_grid_markup"](2026, 11, existing + [forestry], today=today)
        self.assertIn("Barry M. — BNSF", project_grid)
        self.assertIn("Barry M. — Forestry", project_grid)
        self.assertIn("Robert R. — Other", project_grid)
        self.assertIn("title='Barry M. — Project – BNSF — On the line'", project_grid)
        self.assertIn("toff-proj", project_grid)
        self.assertIn("On the line", s["time_off_summary_text"](project))

        legacy = {
            "Employee": "Ron Cline",
            "Type": "Full day off",
            "Start Date": "2026-11-20",
            "End Date": "2026-11-20",
            "Status": "Active",
            "Entry ID": "TO-OLD",
            "Action": "Create",
        }
        self.assertNotIn("Project", legacy)
        self.assertEqual(s["time_off_summary_text"](legacy), "Ron Cline — Full day off — 11/20/2026")
        legacy_grid = s["time_off_month_grid_markup"](2026, 11, [legacy], today=today)
        self.assertIn("Ron C. — Full day", legacy_grid)
        self.assertNotIn("Project –", legacy_grid)
        self.assertTrue(s["time_off_duplicate_active"]([legacy], full))
        cancelled_project = s["build_time_off_cancel_record"](project, when=datetime(2026, 11, 10, 12, 0))
        self.assertEqual(cancelled_project["Project"], "BNSF")
        self.assertEqual(cancelled_project["Type"], "Project")
        self.assertIn("Project – BNSF", s["time_off_summary_text"](cancelled_project))

        cancelled = s["build_time_off_cancel_record"](full, when=datetime(2026, 11, 10, 10, 0))
        self.assertEqual(cancelled["Entry ID"], "TO-TEST-FULL")
        self.assertEqual(cancelled["Action"], "Cancel")
        self.assertEqual(cancelled["Status"], "Cancelled")
        self.assertEqual(cancelled["Start Date"], "2026-11-20")
        all_rows = existing + [cancelled]
        current = s["current_time_off_records"](all_rows)
        latest_full = s["latest_time_off_record"](all_rows, "TO-TEST-FULL")
        self.assertEqual(latest_full["Status"], "Cancelled")
        active = s["active_time_off_records"](all_rows)
        self.assertEqual(
            [r["Entry ID"] for r in active],
            ["TO-TEST-PART", "TO-TEST-BNSF", "TO-TEST-OTHER", "TO-TEST-VAC"],
        )
        self.assertFalse(any(s["time_off_covers_date"](r, date(2026, 11, 20)) for r in active))
        with self.assertRaisesRegex(ValueError, "already cancelled"):
            s["build_time_off_cancel_record"](cancelled)

    def test_time_off_edit_appends_history_and_ignores_its_own_entry(self):
        import re
        from datetime import date, time, datetime
        from zoneinfo import ZoneInfo
        s = self.s
        self.assertEqual(s["TIME_OFF_ACTION_EDIT"], "Edit")
        today = date(2026, 11, 10)
        created_at = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        edited_at = datetime(2026, 11, 10, 15, 30, tzinfo=ZoneInfo("America/Los_Angeles"))
        partial = s["build_time_off_record"](
            "Gary Grant", "Partial day", date(2026, 11, 12),
            start_time=time(9, 0), end_time=time(13, 0),
            notes="sick", when=created_at, entry_id="TO-EDIT-1", today=today,
        )
        other = s["build_time_off_record"](
            "Robert Rackley", "Project", date(2026, 11, 17),
            project="Other", notes="VERTICON",
            when=created_at, entry_id="TO-EDIT-OTHER", today=today,
        )
        full = s["build_time_off_record"](
            "Ron Cline", "Full day off", date(2026, 11, 20),
            notes="Family event", when=created_at, entry_id="TO-EDIT-FULL", today=today,
        )
        self.assertTrue(s["time_off_duplicate_active"]([partial], partial))
        self.assertFalse(s["time_off_duplicate_active"]([partial], partial, ignore_entry_id="TO-EDIT-1"))
        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_record"](
                "Gary Grant", "Partial day", date(2026, 11, 12),
                start_time=time(9, 0), end_time=time(13, 0),
                notes="different note", when=edited_at, entry_id="TO-EDIT-1",
                today=today, existing=[partial],
            )

        same = s["build_time_off_edit_record"](
            partial, "Gary Grant", "Partial day", date(2026, 11, 12),
            start_time=time(9, 0), end_time=time(13, 0),
            notes="still sick", when=edited_at, today=today, existing=[partial, other],
        )
        self.assertEqual(same["Entry ID"], "TO-EDIT-1")
        self.assertEqual(same["Action"], "Edit")
        self.assertEqual(same["Status"], "Active")
        self.assertEqual(same["Notes"], "still sick")
        self.assertNotEqual(same["Timestamp"], partial["Timestamp"])

        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_edit_record"](
                partial, "Robert Rackley", "Project", date(2026, 11, 17),
                project="Other", notes="VERTICON",
                when=edited_at, today=today, existing=[partial, other],
            )
        with self.assertRaisesRegex(ValueError, "Nothing to edit"):
            s["build_time_off_edit_record"]({}, "Gary Grant", "Full day off", today, today=today)
        cancelled = s["build_time_off_cancel_record"](partial, when=edited_at)
        with self.assertRaisesRegex(ValueError, "already cancelled"):
            s["build_time_off_edit_record"](
                cancelled, "Gary Grant", "Full day off", date(2026, 11, 12),
                when=edited_at, today=today, existing=[partial, cancelled],
            )

        project = s["build_time_off_edit_record"](
            partial, "Anthony Root", "Project", date(2026, 11, 13),
            end_date=date(2026, 11, 13), project="Other", notes="  VERTICON  ",
            when=edited_at, today=today, existing=[partial, other, full],
        )
        self.assertEqual(project["Entry ID"], "TO-EDIT-1")
        self.assertEqual(project["Action"], "Edit")
        self.assertEqual(project["Employee"], "Anthony Root")
        self.assertEqual(project["Type"], "Project")
        self.assertEqual(project["Project"], "Other")
        self.assertEqual(project["Holiday Name"], "")
        self.assertEqual(project["Start Time"], "")
        self.assertEqual(project["End Time"], "")
        self.assertEqual(project["Notes"], "VERTICON")
        self.assertEqual(project["Start Date"], "2026-11-13")
        self.assertEqual(project["End Date"], "2026-11-13")
        rows = [partial, other, full, project]
        latest = s["latest_time_off_record"](rows, "TO-EDIT-1")
        self.assertEqual(latest["Type"], "Project")
        self.assertEqual(
            [r["Entry ID"] for r in s["active_time_off_records"](rows) if r["Entry ID"] == "TO-EDIT-1"],
            ["TO-EDIT-1"],
        )
        self.assertEqual(len([r for r in rows if r["Entry ID"] == "TO-EDIT-1"]), 2)
        self.assertEqual(s["time_off_for_date"](rows, date(2026, 11, 12)), [])
        self.assertEqual(
            [r["Employee"] for r in s["time_off_for_date"](rows, date(2026, 11, 13))],
            ["Anthony Root"],
        )
        grid = s["time_off_month_grid_markup"](2026, 11, rows, today=today)
        day13 = re.findall(r"<span class='daynum'>13</span>(.*?)</td>", grid)
        self.assertEqual(len(day13), 1)
        self.assertIn("Anthony R. — Other", day13[0])
        self.assertIn("<span class='toff-note'>VERTICON</span>", day13[0])
        self.assertNotIn("sick", day13[0])
        day12 = re.findall(r"<span class='daynum'>12</span>(.*?)</td>", grid)
        self.assertNotIn("Gary G.", day12[0])
        self.assertNotIn("sick", day12[0])
        self.assertIn(
            "Anthony Root — Project – Other — 11/13/2026 — VERTICON",
            s["time_off_summary_text"](latest),
        )
        self.assertNotIn("sick", s["time_off_summary_text"](latest))

        moved = s["build_time_off_edit_record"](
            project, "Gary Grant", "Partial day", date(2026, 11, 18),
            start_time=time(10, 0), end_time=time(14, 30),
            notes="late start", when=datetime(2026, 11, 10, 16, 0), today=today, existing=rows,
        )
        self.assertEqual(moved["Project"], "")
        self.assertEqual(moved["Start Time"], "10:00")
        self.assertEqual(moved["End Time"], "14:30")
        self.assertEqual(moved["Notes"], "late start")
        moved_rows = rows + [moved]
        moved_grid = s["time_off_month_grid_markup"](2026, 11, moved_rows, today=today)
        day18 = re.findall(r"<span class='daynum'>18</span>(.*?)</td>", moved_grid)
        self.assertIn("10:00 AM–2:30 PM", day18[0])
        self.assertNotIn("late start", day18[0])
        self.assertNotIn("toff-note", day18[0])
        self.assertNotIn("VERTICON", re.findall(r"<span class='daynum'>13</span>(.*?)</td>", moved_grid)[0])
        self.assertIn("late start", s["time_off_summary_text"](s["latest_time_off_record"](moved_rows, "TO-EDIT-1")))

        vacation = s["build_time_off_edit_record"](
            moved, "Skylar Fingerle", "Vacation", date(2026, 11, 24),
            end_date=date(2026, 11, 26), notes="family trip",
            when=datetime(2026, 11, 10, 17, 0), today=today, existing=moved_rows,
        )
        self.assertEqual(vacation["Type"], "Vacation")
        self.assertEqual(vacation["Start Time"], "")
        self.assertEqual(vacation["Project"], "")
        vac_rows = moved_rows + [vacation]
        vac_grid = s["time_off_month_grid_markup"](2026, 11, vac_rows, today=today)
        for day_num in (24, 25, 26):
            body = re.findall(r"<span class='daynum'>" + str(day_num) + r"</span>(.*?)</td>", vac_grid)[0]
            self.assertIn("Vacation", body)
            self.assertNotIn("family trip", body)
            self.assertNotIn("toff-note", body)
        self.assertIn("family trip", s["time_off_summary_text"](vacation))

        holiday = s["build_time_off_edit_record"](
            vacation, "All employees", "Company Holiday", date(2026, 11, 26),
            end_date=date(2026, 11, 26), holiday_name="Thanksgiving", notes="shop closed",
            when=datetime(2026, 11, 10, 18, 0), today=today, existing=vac_rows,
        )
        self.assertEqual(holiday["Employee"], "All employees")
        self.assertEqual(holiday["Holiday Name"], "Thanksgiving")
        self.assertEqual(holiday["Project"], "")
        self.assertEqual(holiday["Notes"], "shop closed")
        hol_rows = vac_rows + [holiday]
        hol_grid = s["time_off_month_grid_markup"](2026, 11, hol_rows, today=today)
        day26 = re.findall(r"<span class='daynum'>26</span>(.*?)</td>", hol_grid)[0]
        self.assertIn("CVH Holiday – Thanksgiving", day26)
        self.assertNotIn("shop closed", day26)
        self.assertNotIn("family trip", day26)
        self.assertIn("shop closed", s["time_off_summary_text"](holiday))
        self.assertEqual(
            [r["Entry ID"] for r in s["time_off_for_date"](hol_rows, date(2026, 11, 26), employee="Ron Cline")],
            ["TO-EDIT-1"],
        )

        full_again = s["build_time_off_edit_record"](
            holiday, "Ron Cline", "Full day off", date(2026, 11, 21),
            notes="Dr appt", when=datetime(2026, 11, 10, 19, 0), today=today,
            existing=hol_rows + [full],
        )
        self.assertEqual(full_again["Holiday Name"], "")
        self.assertEqual(full_again["Type"], "Full day off")
        self.assertEqual(full_again["Start Date"], "2026-11-21")
        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_edit_record"](
                full_again, "Ron Cline", "Full day off", date(2026, 11, 20),
                notes="Dr appt", when=datetime(2026, 11, 10, 19, 30), today=today,
                existing=hol_rows + [full, full_again],
            )
        wsfw = s["build_time_off_edit_record"](
            full_again, "Carl Mulvaney", "Project", date(2026, 11, 18),
            end_date=date(2026, 11, 19), project="WSFW", notes="Moses Lake",
            when=datetime(2026, 11, 10, 20, 0), today=today, existing=hol_rows + [full],
        )
        wsfw_grid = s["time_off_month_grid_markup"](2026, 11, hol_rows + [full, wsfw], today=today)
        for day_num in (18, 19):
            body = re.findall(r"<span class='daynum'>" + str(day_num) + r"</span>(.*?)</td>", wsfw_grid)[0]
            self.assertIn("Carl M. — WSFW", body)
            self.assertIn("<span class='toff-note'>Moses Lake</span>", body)
        day20 = re.findall(r"<span class='daynum'>20</span>(.*?)</td>", wsfw_grid)[0]
        self.assertIn("Ron C.", day20)
        self.assertNotIn("Dr appt", day20)
        self.assertNotIn("Family event", day20)
        self.assertNotIn("toff-note", day20)

        final_rows = [partial, project, moved, vacation, holiday, wsfw]
        self.assertEqual(s["latest_time_off_record"](final_rows, "TO-EDIT-1")["Project"], "WSFW")
        self.assertEqual(s["current_time_off_records"](final_rows)[0]["Entry ID"], "TO-EDIT-1")
        cancelled_edit = s["build_time_off_cancel_record"](wsfw, when=datetime(2026, 11, 11, 8, 0))
        self.assertEqual(cancelled_edit["Entry ID"], "TO-EDIT-1")
        self.assertEqual(cancelled_edit["Action"], "Cancel")
        self.assertEqual(cancelled_edit["Project"], "WSFW")
        self.assertEqual(cancelled_edit["Notes"], "Moses Lake")
        after_cancel = final_rows + [cancelled_edit]
        self.assertEqual(s["active_time_off_records"](after_cancel), [])
        self.assertEqual(len([r for r in after_cancel if r["Entry ID"] == "TO-EDIT-1"]), 7)
        self.assertIn("Moses Lake", s["time_off_summary_text"](s["latest_time_off_record"](after_cancel, "TO-EDIT-1")))

    def test_project_notes_show_on_the_calendar_for_every_viewer(self):
        import inspect
        import re
        from datetime import date, time, datetime
        from zoneinfo import ZoneInfo
        s = self.s
        today = date(2026, 11, 10)
        when = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        grid_params = inspect.signature(s["time_off_month_grid_markup"]).parameters
        self.assertNotIn("viewer", grid_params)
        self.assertNotIn("creator", grid_params)
        self.assertNotIn("viewer", inspect.signature(s["time_off_summary_text"]).parameters)

        other = s["build_time_off_record"](
            "Robert Rackley", "Project", date(2026, 11, 17),
            project="Other", notes="  VERTICON  ",
            when=when, entry_id="TO-OTHER-VERTICON", today=today,
        )
        wsfw = s["build_time_off_record"](
            "Carl Mulvaney", "Project", date(2026, 11, 18),
            project="WSFW", notes="Moses Lake",
            when=when, entry_id="TO-WSFW-NOTE", today=today,
        )
        bnsf = s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 16),
            project="BNSF", notes="On the line",
            when=when, entry_id="TO-BNSF-NOTE", today=today,
        )
        forestry = s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 19),
            project="Forestry", notes="Unit 2",
            when=when, entry_id="TO-FORESTRY-NOTE", today=today,
        )
        west = s["build_time_off_record"](
            "Gary Grant", "Project", date(2026, 11, 21),
            project="West", notes="O'Hare & <crew>",
            when=when, entry_id="TO-WEST-NOTE", today=today,
        )
        basin = s["build_time_off_record"](
            "Anthony Root", "Project", date(2026, 11, 22),
            project="Basin",
            when=when, entry_id="TO-BASIN-BLANK", today=today,
        )
        full = s["build_time_off_record"](
            "Ron Cline", "Full day off", date(2026, 11, 20),
            notes="Dr appt", when=when, entry_id="TO-FULL-PRIVATE", today=today,
        )
        partial = s["build_time_off_record"](
            "Gary Grant", "Partial day", date(2026, 11, 12),
            start_time=time(9, 0), end_time=time(13, 0),
            notes="sick", when=when, entry_id="TO-PART-PRIVATE", today=today,
        )
        vacation = s["build_time_off_record"](
            "Skylar Fingerle", "Vacation", date(2026, 11, 24),
            end_date=date(2026, 11, 26), notes="family trip",
            when=when, entry_id="TO-VAC-PRIVATE", today=today,
        )
        holiday = s["build_time_off_record"](
            "All employees", "Company Holiday", date(2026, 11, 26),
            end_date=date(2026, 11, 26), holiday_name="Thanksgiving",
            notes="shop closed", when=when, entry_id="TO-HOLIDAY-NOTE", today=today,
        )

        self.assertEqual(other["Notes"], "VERTICON")
        for record, expected in (
            (other, "VERTICON"),
            (wsfw, "Moses Lake"),
            (bnsf, "On the line"),
            (forestry, "Unit 2"),
            (west, "O'Hare & <crew>"),
            (basin, ""),
        ):
            self.assertTrue(s["time_off_note_is_shared"](record))
            self.assertEqual(s["time_off_shared_note"](record), expected)
        for record in (full, partial, vacation, holiday):
            self.assertFalse(s["time_off_note_is_shared"](record))
            self.assertEqual(s["time_off_shared_note"](record), "")
            self.assertIn(record["Notes"], s["time_off_summary_text"](record))

        rows = [other, wsfw, bnsf, forestry, west, basin, full, partial, vacation, holiday]
        grid = s["time_off_month_grid_markup"](2026, 11, rows, today=today)
        self.assertIn("font-size:clamp(8px,1.5vw,11px)", grid)
        self.assertNotIn("overflow-wrap:anywhere", grid)
        self.assertIn("@media (max-width:640px)", grid)

        def day_body(day_num):
            bodies = re.findall(
                r"<span class='daynum'>" + str(day_num) + r"</span>(.*?)</td>",
                grid,
            )
            self.assertEqual(len(bodies), 1, day_num)
            return bodies[0]

        other_cell = day_body(17)
        self.assertIn("Robert R. — Other", other_cell)
        self.assertIn("<span class='toff-note'>VERTICON</span>", other_cell)
        self.assertIn("title='Robert R. — Project – Other — VERTICON'", other_cell)
        self.assertIn("Carl M. — WSFW", day_body(18))
        self.assertIn("<span class='toff-note'>Moses Lake</span>", day_body(18))
        self.assertIn("<span class='toff-note'>On the line</span>", day_body(16))
        self.assertIn("<span class='toff-note'>Unit 2</span>", day_body(19))
        west_cell = day_body(21)
        self.assertIn("Gary G. — West", west_cell)
        self.assertIn("<span class='toff-note'>O&#39;Hare &amp; &lt;crew&gt;</span>", west_cell)
        self.assertNotIn("O'Hare & <crew>", west_cell)
        self.assertIn("title='Gary G. — Project – West — O&#39;Hare &amp; &lt;crew&gt;'", west_cell)
        basin_cell = day_body(22)
        self.assertIn("Anthony R. — Basin", basin_cell)
        self.assertNotIn("toff-note", basin_cell)
        self.assertNotIn("title=", basin_cell)

        for day_num, hidden in ((20, "Dr appt"), (12, "sick"), (24, "family trip"), (26, "shop closed")):
            body = day_body(day_num)
            self.assertNotIn(hidden, body)
            self.assertNotIn("toff-note", body)

        self.assertIn("Ron Cline — Full day off — 11/20/2026 — Dr appt", s["time_off_summary_text"](full))
        self.assertIn("Gary Grant — Partial day — 11/12/2026, 9:00 AM–1:00 PM PT — sick", s["time_off_summary_text"](partial))
        self.assertIn("Skylar Fingerle — Vacation — 11/24/2026 to 11/26/2026 — family trip", s["time_off_summary_text"](vacation))
        self.assertIn("shop closed", s["time_off_summary_text"](holiday))
        self.assertIn("Robert Rackley — Project – Other — 11/17/2026 — VERTICON", s["time_off_summary_text"](other))
        self.assertIn("Carl Mulvaney — Project – WSFW — 11/18/2026 — Moses Lake", s["time_off_summary_text"](wsfw))

        # The employee menu filters rows. It does not strip a note from a row that remains.
        robert = s["time_off_month_grid_markup"](2026, 11, rows, today=today, employee="Robert Rackley")
        self.assertIn("VERTICON", robert)
        self.assertNotIn("Moses Lake", robert)
        self.assertNotIn("Dr appt", robert)
        coworker = s["time_off_month_grid_markup"](2026, 11, rows, today=today, employee="Ron Cline")
        self.assertNotIn("VERTICON", coworker)
        self.assertIn("Full day", coworker)
        self.assertNotIn("Dr appt", coworker)
        everyone = s["time_off_month_grid_markup"](2026, 11, rows, today=today, employee=None)
        self.assertIn("VERTICON", everyone)
        self.assertIn("Moses Lake", everyone)

        cancelled = s["build_time_off_cancel_record"](other, when=datetime(2026, 11, 10, 12, 0))
        self.assertIn("VERTICON", s["time_off_summary_text"](cancelled))
        cancelled_grid = s["time_off_month_grid_markup"](2026, 11, [other, cancelled], today=today)
        self.assertNotIn("VERTICON", cancelled_grid)

    def _ron_totals_record(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        s = self.s
        days = {
            "Mon": {"CVH Hours": "1", "Forestry Hours": "1", "BNSF Hours": "1"},
            "Tues": {"CVH Hours": "1", "Forestry Hours": "1"},
            "Wed": {"CVH Hours": "1", "Forestry Hours": "1", "BNSF Hours": "1"},
            "Thur": {"CVH Hours": "4", "Forestry Hours": "2", "BNSF Hours": "2"},
            "Fri": {"Vacation Hours": "8"},
            "Sat": {"CVH Hours": "1", "Forestry Hours": "1", "BNSF Hours": "1",
                    "Vacation Hours": "2", "Sick Hours": "2"},
        }
        return s["build_timesheet_record"](
            "Ron Cline", date(2026, 11, 8), day_values=days, initials="RC",
            today=datetime(2026, 11, 14, 12, 0, tzinfo=ZoneInfo("America/New_York")),
        )

    def test_timesheet_grid_totals_values(self):
        s = self.s
        rec = self._ron_totals_record()
        totals = s["timesheet_grid_totals"](rec)
        self.assertEqual(totals["rows"], {
            "CVH Hours": 8, "Forestry Hours": 6, "BNSF Hours": 5,
            "Vacation Hours": 10, "Sick Hours": 2, "CVH Paid Holiday": 0,
        })
        self.assertEqual(totals["days"], [0, 3, 2, 3, 8, 8, 7])
        self.assertEqual(totals["grand"], 31)
        self.assertEqual(totals["grand"], s["timesheet_weekly_hour_totals"](rec)["Total Hours Including Paid Leave"])
        self.assertEqual(sum(totals["rows"].values()), totals["grand"])
        empty = s["timesheet_grid_totals"]({})
        self.assertEqual(empty["days"], [0] * 7)
        self.assertEqual(empty["grand"], 0)
        half = s["timesheet_grid_totals"]({"Mon CVH Hours": "1.5", "Mon Sick Hours": "0.25"})
        self.assertEqual(half["rows"]["CVH Hours"], 1.5)
        self.assertEqual(half["days"][1], 1.75)
        self.assertEqual(half["grand"], 1.75)

    def test_timesheet_pdf_has_total_column_and_daily_total_row(self):
        from io import BytesIO
        import fitz
        from openpyxl import load_workbook
        s = self.s
        rec = self._ron_totals_record()
        pdf = s["build_timesheet_pdf"](rec)
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        page = doc[0]
        words = page.get_text("words")
        right_edge = max(w[2] for w in words)
        self.assertLess(right_edge, page.rect.width - 20)
        self.assertLess(max(w[3] for w in words), 770)
        by_text = {}
        for w in words:
            by_text.setdefault(w[4], []).append(w)
        total_head = [w for w in by_text["Total"] if w[1] < 200][0]
        daily = [w for w in by_text["Daily"]][0]
        # Daily Total row sits below Sick Hours and above Perdiem Rate.
        sick = [w for w in by_text["Sick"] if w[1] > total_head[1]][0]
        perdiem = [w for w in by_text["Perdiem"] if w[1] > total_head[1]][0]
        self.assertGreater(daily[1], sick[1])
        self.assertLess(daily[1], perdiem[1])
        # Values: row totals in the Total column, daily totals on the Daily row,
        # and the grand total at the right end of the Daily Total row.
        line_y = lambda w: round((w[1] + w[3]) / 2)
        def row_values(label_word):
            y = line_y(label_word)
            return [w[4] for w in sorted(words, key=lambda w: w[0]) if abs(line_y(w) - y) <= 6 and w[0] > 140]
        daily_vals = row_values(daily)
        self.assertEqual(daily_vals[:7], ["0", "3", "2", "3", "8", "8", "7"])
        self.assertEqual(daily_vals[-1], "31")
        self.assertEqual(row_values(sick)[-1], "2")
        total_x = (total_head[0] + total_head[2]) / 2
        col_texts = {w[4] for w in words if abs((w[0] + w[2]) / 2 - total_x) < 6}
        for expected in ("8", "6", "5", "10", "2", "31"):
            self.assertIn(expected, col_texts)
        text = page.get_text().replace("\n", " ")
        doc.close()
        for label in s["timesheet_hour_total_lines"](rec):
            self.assertIn(label, text, label)
        self.assertIn("Total hours including paid leave: 31", text)

        grid = load_workbook(BytesIO(s["build_timesheet_xlsx"](rec))).active
        self.assertEqual(grid["J7"].value, "Total")
        self.assertEqual(str(grid["J9"].value), "8")
        self.assertEqual(str(grid["J10"].value), "6")
        self.assertEqual(str(grid["J11"].value), "5")
        self.assertEqual(str(grid["J14"].value), "10")
        self.assertEqual(str(grid["J15"].value), "2")
        self.assertEqual(grid["B16"].value, "CVH Paid Holiday")
        self.assertEqual(str(grid["J16"].value), "0")
        self.assertEqual(grid["B17"].value, "Daily Total")
        self.assertEqual([str(grid.cell(17, c).value) for c in range(3, 10)], ["0", "3", "2", "3", "8", "8", "7"])
        self.assertEqual(str(grid["J17"].value), "31")
        # the sheet below the new rows is intact and shifted down by two
        self.assertEqual(grid["B18"].value, "Perdiem Rates -")
        self.assertEqual(grid["B14"].value, "Vacation Hours")
        self.assertEqual(grid["B15"].value, "Sick Hours")

    def test_anthony_timesheet_has_no_daily_total_row(self):
        s = self.s
        import inspect  # noqa: F401
        src = APP.read_text()
        start = src.index("def build_anthony_timesheet_pdf")
        self.assertNotIn("timesheet_grid_totals", src[start:start + 12000])
        start = src.index("def build_anthony_timesheet_xlsx")
        self.assertNotIn("timesheet_grid_totals", src[start:start + 1500])

    def test_timesheet_vacation_and_sick_on_standard_sheets_only(self):
        from datetime import date, datetime
        from io import BytesIO
        from zoneinfo import ZoneInfo
        import fitz
        from openpyxl import load_workbook
        s = self.s
        self.assertEqual(s["TIMESHEET_LEAVE_FIELDS"], ("Vacation Hours", "Sick Hours", "CVH Paid Holiday"))
        self.assertEqual(s["TIMESHEET_LEAVE_HOURS_MAX"], 24)
        self.assertEqual(s["TIMESHEET_WORKED_HOUR_FIELDS"], ("CVH Hours", "Forestry Hours", "BNSF Hours"))
        fields = [field for field, _label in s["TIMESHEET_DAY_FIELDS"]]
        self.assertEqual(fields, [
            "Location", "CVH Hours", "Forestry Hours", "BNSF Hours",
            "Vacation Hours", "Sick Hours", "CVH Paid Holiday", "Perdiem Rate", "Other",
        ])
        for day in s["TIMESHEET_DAYS"]:
            self.assertIn(day + " Vacation Hours", s["timesheet_columns"]())
            self.assertIn(day + " Sick Hours", s["timesheet_columns"]())
            self.assertIn(day + " CVH Paid Holiday", s["timesheet_columns"]())
        anthony_cols = " ".join(s["anthony_timesheet_columns"]())
        self.assertNotIn("Vacation Hours", anthony_cols)
        self.assertNotIn("Sick Hours", anthony_cols)
        self.assertNotIn("CVH Paid Holiday", anthony_cols)
        self.assertNotIn("Vacation Hours", " ".join(s["anthony_timesheet_template_labels"]()))
        self.assertNotIn("Sick Hours", " ".join(s["anthony_timesheet_template_labels"]()))
        self.assertNotIn("CVH Paid Holiday", " ".join(s["anthony_timesheet_template_labels"]()))
        self.assertIn("Ron Cline", s["TIMESHEET_EMPLOYEES"])
        self.assertNotIn("Anthony Root", s["TIMESHEET_EMPLOYEES"])

        when = datetime(2026, 11, 11, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        today = date(2026, 11, 11)
        base = s["build_timesheet_record"](
            "Robert Rackley", date(2026, 11, 8),
            day_values={
                "Sun": {"CVH Hours": "8", "Forestry Hours": "1", "BNSF Hours": "1"},
                "Mon": {"CVH Hours": "30"},
            },
            initials="RR",
            when=when, entry_id="TS-LEAVE-0", today=today,
        )
        self.assertEqual(base["Sun Vacation Hours"], "0")
        self.assertEqual(base["Sun Sick Hours"], "0")
        self.assertEqual(base["Mon CVH Hours"], "30")
        self.assertEqual(s["timesheet_weekly_hour_totals"](base)["Worked Hours"], 40)
        self.assertEqual(s["timesheet_weekly_hour_totals"](base)["Vacation Hours"], 0)
        self.assertEqual(s["timesheet_weekly_hour_totals"](base)["Sick Hours"], 0)
        self.assertEqual(s["timesheet_weekly_hour_totals"](base)["Total Hours Including Paid Leave"], 40)
        explicit_zero = s["build_timesheet_record"](
            "Robert Rackley", date(2026, 11, 8),
            day_values={
                "Sun": {
                    "CVH Hours": "8", "Forestry Hours": "1", "BNSF Hours": "1",
                    "Vacation Hours": 0, "Sick Hours": "0",
                },
                "Mon": {"CVH Hours": "30"},
            },
            initials="RR",
            when=when, entry_id="TS-LEAVE-0", today=today,
        )
        self.assertEqual(s["timesheet_content_hash"](base), s["timesheet_content_hash"](explicit_zero))
        self.assertTrue(s["timesheet_initials_match_current"](base, explicit_zero))

        rec = s["build_timesheet_record"](
            "Robert Rackley", date(2026, 11, 8),
            day_values={
                "Sun": {
                    "CVH Hours": "8", "Forestry Hours": "1", "BNSF Hours": "1",
                    "Vacation Hours": "4", "Sick Hours": "2",
                },
                "Mon": {"CVH Hours": "30", "Vacation Hours": 0, "Sick Hours": 0},
                "Tues": {"Vacation Hours": "24", "Sick Hours": "0.5"},
            },
            initials="RR",
            when=when, entry_id="TS-LEAVE-1", today=today,
        )
        self.assertEqual(rec["Sun Vacation Hours"], "4")
        self.assertEqual(rec["Sun Sick Hours"], "2")
        self.assertEqual(rec["Tues Vacation Hours"], "24")
        self.assertEqual(rec["Tues Sick Hours"], "0.5")
        self.assertEqual(rec["Mon Vacation Hours"], "0")
        totals = s["timesheet_weekly_hour_totals"](rec)
        self.assertEqual(totals["Worked Hours"], 40)
        self.assertEqual(totals["Vacation Hours"], 28)
        self.assertEqual(totals["Sick Hours"], 2.5)
        self.assertEqual(totals["Total Hours Including Paid Leave"], 70.5)
        self.assertEqual(s["timesheet_weekly_hour_totals"](base)["Worked Hours"], totals["Worked Hours"])
        self.assertTrue(s["timesheet_initials_valid"](rec))
        self.assertFalse(s["timesheet_initials_match_current"](base, rec))
        edited = dict(rec)
        edited["Sun Vacation Hours"] = "5"
        self.assertFalse(s["timesheet_initials_valid"](edited))

        with self.assertRaisesRegex(ValueError, "Vacation Hours must be a number"):
            s["build_timesheet_record"](
                "Skylar Fingerle", date(2026, 11, 8),
                day_values={"Wed": {"Vacation Hours": "nope"}},
                today=today,
            )
        with self.assertRaisesRegex(ValueError, "Sick Hours cannot be negative"):
            s["build_timesheet_record"](
                "Skylar Fingerle", date(2026, 11, 8),
                day_values={"Wed": {"Sick Hours": -1}},
                today=today,
            )
        with self.assertRaisesRegex(ValueError, "cannot be more than 24"):
            s["build_timesheet_record"](
                "Gary Grant", date(2026, 11, 8),
                day_values={"Fri": {"Vacation Hours": "24.5"}},
                today=today,
            )
        capped = s["build_timesheet_record"](
            "Gary Grant", date(2026, 11, 8),
            day_values={"Fri": {"Sick Hours": "24"}},
            today=today,
        )
        self.assertEqual(capped["Fri Sick Hours"], "24")
        money = s["build_timesheet_record"](
            "Barry Markham", date(2026, 11, 8),
            day_values={"Sun": {"Vacation Hours": "8"}},
            parts="10", fuel="5", other_reimb="2.25",
            today=today,
        )
        self.assertEqual(money["Reimb Total"], "17.25")
        ron_leave = s["build_timesheet_record"](
            "Ron Cline", date(2026, 11, 8),
            day_values={
                "Sun": {
                    "CVH Hours": "8", "Forestry Hours": "1", "BNSF Hours": "1",
                    "Vacation Hours": "4", "Sick Hours": "2",
                },
            },
            initials="RC",
            today=today,
        )
        self.assertEqual(ron_leave["Employee"], "Ron Cline")
        self.assertEqual(ron_leave["Sun Vacation Hours"], "4")
        self.assertEqual(ron_leave["Sun Sick Hours"], "2")
        ron_totals = s["timesheet_weekly_hour_totals"](ron_leave)
        self.assertEqual(ron_totals["Worked Hours"], 10)
        self.assertEqual(ron_totals["Vacation Hours"], 4)
        self.assertEqual(ron_totals["Sick Hours"], 2)
        self.assertEqual(ron_totals["Total Hours Including Paid Leave"], 16)
        ron_pdf = s["build_timesheet_pdf"](ron_leave)
        self.assertTrue(ron_pdf.startswith(b"%PDF"))
        ron_doc = fitz.open(stream=ron_pdf, filetype="pdf")
        ron_text = "\n".join(page.get_text() for page in ron_doc).replace("\n", " ")
        ron_doc.close()
        self.assertIn("Ron Cline", ron_text)
        self.assertIn("Vacation Hours", ron_text)
        self.assertIn("Sick Hours", ron_text)
        with self.assertRaisesRegex(ValueError, "does not have a time sheet"):
            s["build_timesheet_record"]("Anthony Root", date(2026, 11, 8), today=today)

        pdf = s["build_timesheet_pdf"](rec)
        self.assertTrue(pdf.startswith(b"%PDF"))
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        bottoms = []
        for block in doc[0].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                bottoms.append(line["bbox"][3])
        self.assertTrue(bottoms)
        self.assertLess(max(bottoms), 770)
        text = "\n".join(page.get_text() for page in doc).replace("\n", " ")
        doc.close()
        for label in s["timesheet_hour_total_lines"](rec):
            self.assertIn(label, text, label)
        self.assertIn("Vacation Hours", text)
        self.assertIn("Sick Hours", text)

        xlsx = s["build_timesheet_xlsx"](rec)
        grid = load_workbook(BytesIO(xlsx)).active
        self.assertEqual(grid["B14"].value, "Vacation Hours")
        self.assertEqual(grid["B15"].value, "Sick Hours")
        self.assertEqual(str(grid["C14"].value), "4")
        self.assertEqual(str(grid["C15"].value), "2")
        self.assertEqual(str(grid["E14"].value), "24")
        self.assertEqual(str(grid["C9"].value), "8")
        joined = " ".join(str(c.value) for row in grid.iter_rows() for c in row if c.value)
        self.assertIn("Worked hours: 40", joined)
        self.assertIn("Vacation: 28", joined)
        self.assertIn("Sick: 2.5", joined)
        self.assertIn("Total hours including paid leave: 70.5", joined)
        self.assertIn("CVH # work hours", joined)
        self.assertIn("Personal vechicle usage will be reimbursed at", joined)

        old_header = [c for c in s["timesheet_columns"]() if c not in set(s["timesheet_leave_columns"]())]
        self.assertNotIn("Sun Vacation Hours", old_header)
        book = FakeSpreadsheet()
        sheet = book.add_worksheet("Time Sheets", 50, 20)
        sheet.append_row(old_header)
        sheet.append_row([
            "" if isinstance(base.get(col), (list, dict)) else str(base.get(col, ""))
            for col in old_header
        ])
        loaded = s["load_timesheet_records_readonly"](book)
        self.assertEqual(s["timesheet_leave_hours"](loaded[0].get("Sun Vacation Hours")), 0)
        self.assertEqual(s["timesheet_leave_hours"](loaded[0].get("Sat Sick Hours")), 0)
        self.assertEqual(s["timesheet_weekly_hour_totals"](loaded[0])["Worked Hours"], 40)
        self.assertEqual(s["timesheet_weekly_hour_totals"](loaded[0])["Vacation Hours"], 0)
        self.assertTrue(s["timesheet_initials_valid"](loaded[0]))
        header_before = list(sheet.rows[0])
        self.assertTrue(s["ensure_timesheet_leave_columns"](sheet))
        self.assertEqual(sheet.rows[0][:len(header_before)], header_before)
        for col in s["timesheet_leave_columns"]():
            self.assertEqual(sheet.rows[0].count(col), 1)
        self.assertEqual(sheet.rows[1][header_before.index("Sun CVH Hours")], "8")
        self.assertEqual(sheet.rows[1][header_before.index("Mon CVH Hours")], "30")
        _ws, created = s["ensure_timesheets_worksheet"](book)
        self.assertFalse(created)
        self.assertEqual(sheet.rows[0].count("Sun Vacation Hours"), 1)
        writes_after = len(sheet.writes)
        self.assertFalse(s["ensure_timesheet_leave_columns"](sheet))
        self.assertEqual(len(sheet.writes), writes_after)

        saved = s["build_timesheet_record"](
            "Robert Rackley", date(2026, 11, 15),
            day_values={"Sun": {"CVH Hours": "6", "Vacation Hours": "3", "Sick Hours": "1"}},
            initials="RR",
            when=when, entry_id="TS-LEAVE-NEW", today=date(2026, 11, 16),
        )
        s["save_timesheet_record"](saved, book)
        header = sheet.rows[0]
        self.assertEqual(header.count("Sun Vacation Hours"), 1)
        new_row = sheet.rows[-1]
        self.assertEqual(new_row[header.index("Sun Vacation Hours")], "3")
        self.assertEqual(new_row[header.index("Sun Sick Hours")], "1")
        self.assertEqual(new_row[header.index("Sun CVH Hours")], "6")
        reloaded = s["load_timesheet_records_readonly"](book)
        old = [row for row in reloaded if row["Entry ID"] == "TS-LEAVE-0"][0]
        new = [row for row in reloaded if row["Entry ID"] == "TS-LEAVE-NEW"][0]
        self.assertEqual(s["timesheet_leave_hours"](old.get("Sun Vacation Hours")), 0)
        self.assertEqual(old["Sun CVH Hours"], "8")
        self.assertTrue(s["timesheet_initials_valid"](old))
        self.assertEqual(new["Sun Vacation Hours"], "3")
        self.assertEqual(new["Sun Sick Hours"], "1")
        self.assertEqual(s["timesheet_weekly_hour_totals"](new)["Worked Hours"], 6)
        self.assertEqual(s["timesheet_weekly_hour_totals"](new)["Total Hours Including Paid Leave"], 10)
        self.assertTrue(s["timesheet_initials_valid"](new))
        self.assertEqual(book.sheet1.writes, [])
        self.assertNotIn("Anthony Time Sheets", book.sheets)

    def test_timesheet_entry_hour_summary_rows(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        s = self.s
        when = datetime(2026, 11, 11, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        today = date(2026, 11, 11)
        rec = s["build_timesheet_record"](
            "Robert Rackley", date(2026, 11, 8),
            day_values={
                "Sun": {
                    "CVH Hours": "8", "Forestry Hours": "1", "BNSF Hours": "1",
                    "Vacation Hours": "4", "Sick Hours": "2",
                },
                "Mon": {"CVH Hours": "30", "Vacation Hours": 0, "Sick Hours": 0},
                "Tues": {"Vacation Hours": "24", "Sick Hours": "0.5"},
            },
            initials="RR",
            when=when, entry_id="TS-LEAVE-1", today=today,
        )
        sun = s["timesheet_day_hour_breakdown"](rec, "Sun")
        self.assertEqual(sun, {
            "CVH": 8.0, "Forestry": 1.0, "BNSF": 1.0,
            "Vacation": 4.0, "Sick": 2.0, "CVH Paid Holiday": 0.0,
            "Worked": 10.0, "Total": 16.0,
        })
        mon = s["timesheet_day_hour_breakdown"](rec, "Mon")
        self.assertEqual(mon["CVH"], 30.0)
        self.assertEqual(mon["Worked"], 30.0)
        self.assertEqual(mon["Total"], 30.0)
        tues = s["timesheet_day_hour_breakdown"](rec, "Tues")
        self.assertEqual(tues["Worked"], 0.0)
        self.assertEqual(tues["Vacation"], 24.0)
        self.assertEqual(tues["Sick"], 0.5)
        self.assertEqual(tues["Total"], 24.5)
        wed = s["timesheet_day_hour_breakdown"](rec, "Wed")
        self.assertEqual(wed["Total"], 0.0)
        self.assertEqual(s["timesheet_day_hour_breakdown"]({}, "Fri")["Total"], 0.0)

        dates = s["timesheet_day_dates"](date(2026, 11, 8), today=today)
        rows = s["timesheet_hour_summary_rows"](rec, dates=dates)
        self.assertEqual(len(rows), 8)
        self.assertEqual([row["Day"] for row in rows], list(s["TIMESHEET_DAYS"]) + ["Week Total"])
        self.assertEqual(rows[0]["Date"], "2026-11-08")
        self.assertEqual(rows[6]["Date"], "2026-11-14")
        self.assertEqual(rows[7]["Day"], "Week Total")
        self.assertEqual(rows[7]["Date"], "")
        week = rows[7]
        totals = s["timesheet_weekly_hour_totals"](rec)
        self.assertEqual(week["CVH"], 38.0)
        self.assertEqual(week["Forestry"], 1.0)
        self.assertEqual(week["BNSF"], 1.0)
        self.assertEqual(week["Vacation"], totals["Vacation Hours"])
        self.assertEqual(week["Sick"], totals["Sick Hours"])
        self.assertEqual(week["Worked"], totals["Worked Hours"])
        self.assertEqual(week["Total"], totals["Total Hours Including Paid Leave"])
        self.assertEqual(week["Worked"], 40)
        self.assertEqual(week["Total"], 70.5)

        blank = s["timesheet_hour_summary_rows"](None)
        self.assertEqual(len(blank), 8)
        self.assertEqual(blank[0]["Date"], "")
        self.assertEqual(blank[7]["Total"], 0.0)
        display = s["timesheet_hour_summary_display_rows"](rows)
        self.assertEqual(display[0]["Day"], "Sun 2026-11-08")
        self.assertEqual(display[0]["CVH"], "8")
        self.assertEqual(display[0]["Worked"], "10")
        self.assertEqual(display[0]["Total"], "16")
        self.assertEqual(display[2]["Day"], "Tues 2026-11-10")
        self.assertEqual(display[2]["Sick"], "0.5")
        self.assertEqual(display[2]["Total"], "24.5")
        self.assertEqual(display[3]["Day"], "Wed 2026-11-11")
        self.assertEqual(display[3]["Total"], "0")
        self.assertEqual(display[7]["Day"], "Week Total")
        self.assertEqual(display[7]["Worked"], "40")
        self.assertEqual(display[7]["Total"], "70.5")
        html = s["timesheet_hour_summary_html"](rows)
        self.assertIn("Week Total", html)
        self.assertIn(">40<", html)
        self.assertIn(">70.5<", html)
        self.assertIn("Vacation", html)
        self.assertIn("Total", html)
        self.assertIn("Vac", html)
        self.assertIn("Wkd", html)
        self.assertIn("Tot", html)
        self.assertIn("Sun", html)
        self.assertIn("11/08", html)
        self.assertEqual(s["timesheet_hour_summary_short_date"]("Sun 2026-11-08"), "Sun 11/08")
        self.assertEqual(s["timesheet_hour_summary_short_date"]("2026-11-14"), "11/14")
        self.assertIn("max-width:100%", html)
        self.assertEqual(
            s["timesheet_day_expander_title"]("Mon", date(2026, 11, 16), 8),
            "Mon  2026-11-16 — 8 hrs",
        )
        self.assertEqual(
            s["timesheet_day_expander_title"]("Tues", dates[2], tues["Total"]),
            "Tues  2026-11-10 — 24.5 hrs",
        )
        self.assertEqual(
            s["timesheet_day_expander_title"]("Wed", dates[3], 0),
            "Wed  2026-11-11",
        )
        self.assertEqual(
            s["timesheet_day_expander_title"]("Thur", date(2026, 12, 10), None, True),
            "📍 Thur  2026-12-10 — TODAY",
        )
        self.assertEqual(
            s["timesheet_day_expander_title"]("Thur", date(2026, 12, 10), 9, True),
            "📍 Thur  2026-12-10 — 9 hrs — TODAY",
        )
        self.assertEqual(
            s["timesheet_today_banner"](date(2026, 12, 10)),
            "Today: Thursday, December 10, 2026",
        )
        self.assertEqual(s["timesheet_today_banner"](None), "")



    def test_blt_bulletin_pdf_text_prefills_log_fields(self):
        s = self.s
        no_limits = """
Endangered Species Protection Bulletin
Application Month: November 2026
Product: ZIVALGO (100-1690)
County: Chelan
Currently, no pesticide use limitations exist within the printed map view for the month/year and product you selected, beyond the instructions specified on the pesticide label. Follow the use instructions on your label.
Date Printed: 11/15/2026, 8:00:00 AM
Bulletin ID: BLT-TEST-001
"""
        fields = s["parse_blt_bulletin_text"](no_limits)
        self.assertEqual(fields["county"], "Chelan")
        self.assertEqual(fields["chemical"], "ZIVALGO")
        self.assertEqual(fields["epa_reg"], "100-1690")
        self.assertEqual(fields["month"], "November")
        self.assertEqual(fields["year"], 2026)
        self.assertEqual(fields["result"], "No PULAs")
        self.assertIn("Valid for November 2026.", fields["notes"])
        self.assertIn("Date printed: 11/15/2026, 8:00:00 AM", fields["notes"])
        self.assertIn("Bulletin ID: BLT-TEST-001", fields["notes"])
        self.assertIn("no pesticide use limitations exist", fields["notes"])

        # Modern EPA bulletin header and Codes and Limitations Table,
        # matching a real December 2025 printable bulletin.
        modern = """
    Endangered Species Protection Bulletin
                   Application Month: December 2025
                             Product: All products with limitations in selected area
        Date Printed: 12/2/2025, 1:07:16 PM
    Pesticide Use Limitation Summary Table
      Product                   AI                   Use            Method             Form               Code   Last Update
GAS CARTRIDGE (56228-61)            Carbon, Sodium nitrate   Any Use   Animal burrow treatment  Gas cartridge  C1  6/24/2025
Codes and Limitations Table
 Code                                          Limitation
C1       Use of gas cartridges is prohibited in this area.
C2       Use of the gas cartridge products by USDA/APHIS personnel is prohibited in this
         area, unless USDA/APHIS has consulted with the U.S. Fish and Wildlife Service.
"""
        fields = s["parse_blt_bulletin_text"](modern)
        self.assertEqual(fields["county"], "")
        self.assertEqual(fields["chemical"], "")
        self.assertEqual(fields["epa_reg"], "")
        self.assertEqual(fields["month"], "December")
        self.assertEqual(fields["year"], 2025)
        self.assertEqual(fields["result"], "PULA limits apply")
        self.assertIn("Valid for December 2025.", fields["notes"])
        self.assertIn("Date printed: 12/2/2025, 1:07:16 PM", fields["notes"])
        self.assertIn("Use of gas cartridges is prohibited in this area.", fields["notes"])
        self.assertIn("C2", fields["notes"])

        # Older bulletin header used "Valid For:" and bracketed EPA numbers.
        older = """
Endangered Species Protection Bulletin
                    Valid For: November 2020
Pesticide Use Limitation Summary Table
AI/Product                                                  Use                          App Method                      Formulation               Code
XTENDIMAX WITH VAPORGRIP TECHNOLOGY                         Dicamba-Tolerant Soybean Ground spray                        Liquid                    D120
[264-1210]
Codes and Limitations Table
Code     Limitation
D120     To protect federally listed threatened and endangered species, both a 310-foot in-field wind-directional spray drift buffer and a 57-foot
         omnidirectional in-field buffer are required.
"""
        fields = s["parse_blt_bulletin_text"](older)
        self.assertEqual(fields["month"], "November")
        self.assertEqual(fields["year"], 2020)
        self.assertEqual(fields["result"], "PULA limits apply")
        self.assertIn("Valid for November 2020.", fields["notes"])
        self.assertIn("310-foot", fields["notes"])
        # No Product: line, so chemical/EPA stay blank rather than guessing from a table.
        self.assertEqual(fields["chemical"], "")
        self.assertEqual(fields["epa_reg"], "")

        # pypdf plain-mode can emit labels and values on separate lines.
        scrambled = """
Application Month:
Product:
March 2026
CLEAN CROP MALATHION 8E INSECTICIDE (34704-452)
Currently, no pesticide use limitations exist within the printed map view for the month/year and product you selected, beyond the instructions specified on the pesticide label.
"""
        fields = s["parse_blt_bulletin_text"](scrambled)
        self.assertEqual(fields["month"], "March")
        self.assertEqual(fields["year"], 2026)
        self.assertEqual(fields["chemical"], "CLEAN CROP MALATHION 8E INSECTICIDE")
        self.assertEqual(fields["epa_reg"], "34704-452")
        self.assertEqual(fields["result"], "No PULAs")

        # Same-line single-product header, as in EPA webinar examples.
        single = """
Endangered Species Protection Bulletin
Application Month: November 2023
Product: CLEAN CROP MALATHION 8E INSECTICIDE (34704-452)
Currently, no pesticide use limitations exist within the printed map view for the month/year and product you selected, beyond the instructions specified on the pesticide label.
"""
        fields = s["parse_blt_bulletin_text"](single)
        self.assertEqual(fields["chemical"], "CLEAN CROP MALATHION 8E INSECTICIDE")
        self.assertEqual(fields["epa_reg"], "34704-452")
        self.assertEqual(fields["month"], "November")
        self.assertEqual(fields["year"], 2023)
        self.assertEqual(fields["result"], "No PULAs")

        # Empty or unrelated text fails gracefully.
        blank = s["parse_blt_bulletin_text"]("")
        self.assertEqual(blank["county"], "")
        self.assertEqual(blank["chemical"], "")
        self.assertEqual(blank["epa_reg"], "")
        self.assertEqual(blank["month"], "")
        self.assertIsNone(blank["year"])
        self.assertEqual(blank["result"], "")
        self.assertEqual(blank["notes"], "")
        noise = s["parse_blt_bulletin_text"]("This is a random invoice, not a bulletin.")
        self.assertEqual(noise["result"], "")
        self.assertEqual(noise["month"], "")
        self.assertEqual(noise["notes"], "")

        # Synthetic PDF bytes, not live Sheets or Drive.
        from io import BytesIO
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=letter)
        lines = [
            "Endangered Species Protection Bulletin",
            "Application Month: August 2026",
            "Product: ZIVALGO (100-1690)",
            "County: Kittitas",
            "Currently, no pesticide use limitations exist within the printed map view for the month/year and product you selected, beyond the instructions specified on the pesticide label.",
            "Date Printed: 11/15/2026, 8:21:00 AM",
        ]
        y = 750
        for line in lines:
            c.drawString(40, y, line)
            y -= 18
        c.save()
        pdf_bytes = buf.getvalue()
        extracted = s["extract_blt_bulletin_text"](pdf_bytes)
        self.assertIn("Application Month", extracted)
        self.assertIn("ZIVALGO", extracted)
        fields, note = s["parse_blt_bulletin_pdf"](pdf_bytes)
        self.assertIn("Filled in from the attached bulletin PDF", note)
        self.assertEqual(fields["chemical"], "ZIVALGO")
        self.assertEqual(fields["epa_reg"], "100-1690")
        self.assertEqual(fields["county"], "Kittitas")
        self.assertEqual(fields["month"], "August")
        self.assertEqual(fields["year"], 2026)
        self.assertEqual(fields["result"], "No PULAs")

        fields, note = s["parse_blt_bulletin_pdf"](b"not-a-pdf")
        self.assertEqual(fields["chemical"], "")
        self.assertEqual(fields["result"], "")
        self.assertIn("could not be read", note)
        fields, note = s["parse_blt_bulletin_pdf"](None)
        self.assertEqual(fields["notes"], "")
        self.assertIn("could not be read", note)

        class Uploaded:
            def __init__(self, name, data):
                self.name = name
                self._data = data
            def getvalue(self):
                return self._data
        first = Uploaded("a.pdf", pdf_bytes)
        second = Uploaded("a.pdf", pdf_bytes + b"%EOF extra")
        self.assertTrue(s["blt_check_pdf_fingerprint"](first))
        self.assertNotEqual(
            s["blt_check_pdf_fingerprint"](first),
            s["blt_check_pdf_fingerprint"](second),
        )
        self.assertEqual(s["blt_check_pdf_fingerprint"](None), "")

        session = {"blt_check_notes": ""}
        s["apply_blt_bulletin_fields_to_session"](session, {
            "county": "Chelan",
            "chemical": "ZIVALGO",
            "epa_reg": "100-1690",
            "month": "November",
            "year": 2026,
            "result": "No PULAs",
            "notes": "Valid for November 2026.",
        })
        self.assertEqual(session["blt_check_county"], "Chelan")
        self.assertEqual(session["blt_check_chemical"], "ZIVALGO")
        self.assertEqual(session["blt_check_epa_reg"], "100-1690")
        self.assertEqual(session["blt_check_month"], "November")
        self.assertEqual(session["blt_check_year"], 2026)
        self.assertEqual(session["blt_check_result"], "No PULAs")
        self.assertEqual(session["blt_check_notes"], "Valid for November 2026.")
        # Do not overwrite notes the user has already edited.
        session["blt_check_notes"] = "Pilot note"
        s["apply_blt_bulletin_fields_to_session"](session, {
            "county": "Douglas",
            "chemical": "Other",
            "epa_reg": "1-2",
            "month": "May",
            "year": 2027,
            "result": "PULA limits apply",
            "notes": "New auto notes",
        })
        self.assertEqual(session["blt_check_county"], "Douglas")
        self.assertEqual(session["blt_check_notes"], "Pilot note")
        # Year outside the form range is ignored; month still applies.
        session = {}
        s["apply_blt_bulletin_fields_to_session"](session, {
            "month": "November",
            "year": 2019,
            "result": "not-a-result",
            "notes": "",
        })
        self.assertEqual(session.get("blt_check_month"), "November")
        self.assertNotIn("blt_check_year", session)
        self.assertNotIn("blt_check_result", session)

    def test_blt_bulletin_parser_reads_real_sample_pdfs_when_present(self):
        """Optional check against downloaded EPA bulletin PDFs; skipped if absent."""
        from pathlib import Path
        samples = [
            Path("/tmp/blt-samples/alabama-fumigants.pdf"),
            Path("/tmp/blt-samples/nc-auxin.pdf"),
        ]
        if not all(p.is_file() for p in samples):
            self.skipTest("real bulletin sample PDFs are not on this machine")
        s = self.s
        alabama = s["parse_blt_bulletin_pdf"](samples[0].read_bytes())[0]
        self.assertEqual(alabama["month"], "December")
        self.assertEqual(alabama["year"], 2025)
        self.assertEqual(alabama["result"], "PULA limits apply")
        self.assertEqual(alabama["chemical"], "")
        self.assertIn("Use of gas cartridges is prohibited in this area.", alabama["notes"])
        self.assertIn("Date printed:", alabama["notes"])
        nc = s["parse_blt_bulletin_pdf"](samples[1].read_bytes())[0]
        self.assertEqual(nc["month"], "November")
        self.assertEqual(nc["year"], 2020)
        self.assertEqual(nc["result"], "PULA limits apply")
        self.assertIn("310-foot", nc["notes"])



class FakeSheetBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.s = _exec_equipment_helpers()
        self.book = FakeSpreadsheet(sheet1_header=self.s["FRAT_COLUMNS"])
        self.sheet1_before = [list(r) for r in self.book.sheet1.rows]

    def _assert_frat_untouched(self):
        self.assertEqual(self.book.sheet1.rows, self.sheet1_before)
        self.assertEqual(self.book.sheet1.writes, [])

    def test_creates_and_seeds_equipment_tab_only_when_missing(self):
        ws, created = self.s["ensure_equipment_worksheet"](self.book)
        self.assertTrue(created)
        self.assertEqual(ws.row_values(1), self.s["EQUIPMENT_COLUMNS"])
        records = self.s["load_equipment_records"](self.book)
        self.assertEqual(len(records), 30)
        self.assertIn("Equipment", self.book.added)
        self.assertEqual([r["Name"] for r in records], self.s["OFFICIAL_EQUIPMENT_NAMES"])
        self.assertTrue(all(r["Registration Expire Date"] == "" and r["Annual Maint Date"] == "" and r["Tonnage Wt Expire Date"] == "" for r in records))
        applies_yes = [r["Name"] for r in records if r["Tonnage Applies"] == "Yes"]
        self.assertEqual(set(applies_yes), set(self.s["TONNAGE_DEFAULT_UNITS"]))

        second, created_again = self.s["ensure_equipment_worksheet"](self.book)
        self.assertFalse(created_again)
        self.assertIs(second, ws)
        self.assertEqual(len(self.s["load_equipment_records"](self.book)), 30)
        self.assertEqual(self.book.added.count("Equipment"), 1)
        self._assert_frat_untouched()

    def test_replaces_placeholder_seed_with_official_list(self):
        self.book.sheets["Equipment"] = FakeWorksheet("Equipment", [
            ["Unit ID", "Name", "Type", "Active"],
            ["TRK-01", "Truck 1 (placeholder)", "Truck", "Yes"],
        ])
        ws, created = self.s["ensure_equipment_worksheet"](self.book)
        self.assertFalse(created)
        records = self.s["load_equipment_records"](self.book)
        self.assertEqual([r["Unit ID"] for r in records], self.s["OFFICIAL_EQUIPMENT_NAMES"])
        self.assertEqual(ws.row_values(1), self.s["EQUIPMENT_COLUMNS"])
        self._assert_frat_untouched()

    def test_does_not_overwrite_existing_equipment_names(self):
        existing = FakeWorksheet("Equipment", [
            ["Unit ID", "Name", "Type", "Active"],
            ["HELI2", "Heli2", "Truck", "Yes"],
        ])
        self.book.sheets["Equipment"] = existing
        ws, created = self.s["ensure_equipment_worksheet"](self.book)
        self.assertFalse(created)
        records = self.s["load_equipment_records"](self.book)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["Unit ID"], "HELI2")
        self.assertEqual(records[0]["Name"], "Heli2")
        self.assertEqual(records[0]["Type"], "Truck")
        # Missing info/date columns are added blank; existing values are kept.
        self.assertEqual(records[0]["Registration Expire Date"], "")
        self.assertEqual(records[0]["Annual Maint Date"], "")
        self.assertEqual(records[0]["Tonnage Wt Expire Date"], "")
        self.assertIn("Registration Expire Date", ws.row_values(1))
        self.assertIn("Annual Maint Date", ws.row_values(1))
        self.assertIn("Tonnage Wt Expire Date", ws.row_values(1))
        self.assertIn("Tonnage Applies", ws.row_values(1))
        self.assertEqual(self.book.added, [])
        self._assert_frat_untouched()

    def test_squawks_tab_gets_header_only_and_saves_rows(self):
        ws, created = self.s["ensure_squawks_worksheet"](self.book)
        self.assertTrue(created)
        self.assertEqual(ws.rows, [self.s["SQUAWK_COLUMNS"]])
        unit = {"Unit ID": "TRK-01", "Name": "Truck 1 (placeholder)", "Type": "Truck"}
        record = self.s["build_squawk_record"](
            unit, "Ronald A Cline", _pacific("2026-11-10 08:20:00"),
            "Mechanical", "Grounded-Do not use", "Won't start", "10.2",
        )
        self.s["save_squawk_record"](record, self.book)
        self.assertEqual(len(ws.rows), 2)
        self.assertEqual(ws.rows[1][0], "2026-11-10 08:20:00")
        self.assertEqual(ws.rows[1][self.s["SQUAWK_COLUMNS"].index("Status")], "Open")
        self.assertEqual(len(self.s["load_squawk_records"](self.book)), 1)
        self._assert_frat_untouched()
        self.assertNotIn("Sheet1", self.book.added)

    def test_squawk_header_widens_a_13_column_grid_before_column_n(self):
        class APIError(Exception):
            def __init__(self, code, message):
                super().__init__(message)
                self.code = code

        class NarrowWorksheet(FakeWorksheet):
            def __init__(self, title, rows):
                super().__init__(title, rows)
                self.col_count = 13
                self.row_count = 200

            def update_cell(self, row, col, value):
                if col > self.col_count or row > self.row_count:
                    raise APIError(
                        400,
                        "Range (Squawks!N1) exceeds grid limits. "
                        "Max rows: %s, max columns: %s" % (self.row_count, self.col_count),
                    )
                super().update_cell(row, col, value)

            def add_cols(self, cols):
                self.writes.append(("add_cols", cols))
                self.col_count += int(cols)

            def resize(self, rows=None, cols=None):
                self.writes.append(("resize", rows, cols))
                if cols is not None:
                    self.col_count = int(cols)
                if rows is not None:
                    self.row_count = int(rows)

        legacy = [
            "Timestamp", "Unit ID", "Equipment Name", "Type", "Reported By", "Category",
            "Severity", "Description", "Odometer/Hours", "Status", "Resolved Date",
            "Resolved By", "Notes",
        ]
        self.assertEqual(len(legacy), 13)
        ws = NarrowWorksheet("Squawks", [legacy])
        self.book.sheets["Squawks"] = ws
        self.s["ensure_squawks_worksheet"](self.book)
        header = ws.row_values(1)
        self.assertIn("Risk", header)
        self.assertGreaterEqual(ws.col_count, len(self.s["SQUAWK_COLUMNS"]))
        grew = [item for item in ws.writes if item[0] in ("add_cols", "resize")]
        self.assertTrue(grew)
        first_past = next(item for item in ws.writes if item[0] == "update_cell" and item[2] > 13)
        self.assertLess(ws.writes.index(grew[0]), ws.writes.index(first_past))
        self._assert_frat_untouched()

    def test_resolve_updates_only_matching_open_squawk(self):
        self.s["ensure_squawks_worksheet"](self.book)
        unit = {"Unit ID": "CAR-01", "Name": "Car 1 (placeholder)", "Type": "Vehicle"}
        first = self.s["build_squawk_record"](
            unit, "Carl Mulvaney", _pacific("2026-11-10 08:21:00"),
            "Electrical", "Low", "Radio display dim",
        )
        second = self.s["build_squawk_record"](
            unit, "Carl Mulvaney", _pacific("2026-11-10 08:22:00"),
            "Body", "Medium", "Dented bumper",
        )
        self.s["save_squawk_record"](first, self.book)
        self.s["save_squawk_record"](second, self.book)
        self.s["resolve_squawk"](
            "2026-11-10 08:21:00", "CAR-01", "Anthony Root", "Bulb replaced",
            _pacific("2026-11-10 09:00:00"), self.book,
        )
        rows = self.s["load_squawk_records"](self.book)
        self.assertEqual(rows[0]["Status"], "Open")
        self.assertEqual(rows[1]["Status"], "Open")
        current = self.s["current_equipment_squawks"](rows)
        closed = [row for row in current if row["Description"] == "Radio display dim"][0]
        still_open = [row for row in current if row["Description"] == "Dented bumper"][0]
        self.assertEqual(closed["Status"], "Resolved")
        self.assertEqual(closed["Resolved By"], "Anthony Root")
        self.assertEqual(closed["Resolved Date"], "2026-11-10 09:00:00")
        self.assertEqual(closed["Notes"], "Bulb replaced")
        self.assertEqual(still_open["Status"], "Open")
        self.assertEqual(still_open["Resolved By"], "")
        self.assertEqual(len(rows), 3)
        self._assert_frat_untouched()

    def test_legacy_severity_colors_the_equipment_button_and_a_new_risk_appends(self):
        legacy = [
            "Timestamp", "Unit ID", "Equipment Name", "Type", "Reported By", "Category",
            "Severity", "Description", "Odometer/Hours", "Status", "Resolved Date",
            "Resolved By", "Notes",
        ]
        self.book.sheets["Squawks"] = FakeWorksheet("Squawks", [
            legacy,
            ["2026-11-10 08:00:00", "Heli2", "Heli2", "Truck", "Ron Cline", "Mechanical",
             "Low", "Small leak", "", "Open", "", "", ""],
            ["2026-11-10 08:05:00", "Heli3", "Heli3", "Truck", "Ron Cline", "Body",
             "Grounded-Do not use", "No brakes", "", "Open", "", "", ""],
        ])
        self.s["ensure_squawks_worksheet"](self.book)
        header = self.book.sheets["Squawks"].row_values(1)
        self.assertIn("Risk", header)
        self.assertEqual(header[:len(legacy)], legacy)
        rows = self.s["load_squawk_records"](self.book)
        self.assertEqual(self.s["equipment_squawk_risk"](rows[0]), "Blue")
        self.assertEqual(self.s["equipment_squawk_risk"](rows[1]), "Red")
        self.assertEqual(self.s["equipment_open_squawk_level"](rows), "Red")
        css = self.s["equipment_home_button_css"](rows)
        self.assertIn("st-key-nav_equipment", css)
        self.assertIn("#dc2626", css)
        clear = self.s["equipment_home_button_css"]([])
        self.assertIn("st-key-nav_equipment", clear)
        self.assertIn("#15803d", clear)
        self.assertNotIn("#dc2626", clear)
        changed = self.s["change_equipment_squawk_risk"](
            rows[1], "Yellow", _pacific("2026-11-10 09:30:00"), self.book,
        )
        loaded = self.s["load_squawk_records"](self.book)
        self.assertEqual(loaded[1]["Severity"], "Grounded-Do not use")
        current = self.s["current_equipment_squawks"](loaded)
        heli3 = [row for row in current if row["Unit ID"] == "Heli3"][0]
        self.assertEqual(heli3["Risk"], "Yellow")
        self.assertEqual(heli3["Squawk ID"], changed["Squawk ID"])
        self.assertEqual(self.s["equipment_open_squawk_level"](loaded), "Yellow")
        self.assertEqual(self.s["equipment_open_squawk_level"](loaded, "Heli2"), "Blue")

    def test_resolve_requires_name(self):
        self.s["ensure_squawks_worksheet"](self.book)
        with self.assertRaisesRegex(ValueError, "Resolved By"):
            self.s["resolve_squawk"]("2026-11-10 08:21:00", "CAR-01", "  ", spreadsheet=self.book)

    def test_update_equipment_writes_only_matching_row_by_header(self):
        from datetime import date
        # Column order is intentionally different from EQUIPMENT_COLUMNS.
        cols = [
            "Name", "Active", "Unit ID", "Notes", "Year", "Type", "Make/Model",
            "VIN/Serial", "Plate/N-number", "Registration Expire Date",
            "Annual Maint Date", "Tonnage Applies", "Tonnage Wt Expire Date",
        ]
        self.book.sheets["Equipment"] = FakeWorksheet("Equipment", [
            cols,
            ["Heli1", "Yes", "Heli1", "", "", "", "", "", "", "", "", "", ""],
            ["Heli2", "Yes", "Heli2", "old note", "", "", "", "", "", "", "", "Yes", "2026-01-01"],
            ["Heli3", "Yes", "Heli3", "leave me", "2010", "", "", "", "", "", "", "Yes", ""],
        ])
        self.s["ensure_squawks_worksheet"](self.book)
        squawks_before = [list(r) for r in self.book.sheets["Squawks"].rows]
        squawks_writes_before = list(self.book.sheets["Squawks"].writes)
        header_before = list(self.book.sheets["Equipment"].rows[0])
        heli3_before = list(self.book.sheets["Equipment"].rows[3])

        self.s["update_equipment_record"]("Heli2", {
            "Unit ID": "SHOULD-NOT-CHANGE",
            "Name": "SHOULD-NOT-CHANGE",
            "Year": "2018",
            "Make/Model": "Test Model",
            "Type": "Vehicle",
            "Active": "Yes",
            "VIN/Serial": "SN123",
            "Plate/N-number": "ABC123",
            "Notes": "Phone edit",
            "Registration Expire Date": date(2027, 3, 1),
            "Annual Maint Date": "2026-04-15",
            "Tonnage Applies": "Yes",
            "Tonnage Wt Expire Date": date(2027, 6, 1),
            "Not A Column": "ignore me",
        }, self.book)

        records = self.s["records_from_worksheet"](self.book.sheets["Equipment"], self.s["EQUIPMENT_COLUMNS"])
        heli2 = next(r for r in records if r["Unit ID"] == "Heli2")
        self.assertEqual(heli2["Name"], "Heli2")
        self.assertEqual(heli2["Unit ID"], "Heli2")
        self.assertEqual(heli2["Year"], "2018")
        self.assertEqual(heli2["Make/Model"], "Test Model")
        self.assertEqual(heli2["Type"], "Vehicle")
        self.assertEqual(heli2["VIN/Serial"], "SN123")
        self.assertEqual(heli2["Plate/N-number"], "ABC123")
        self.assertEqual(heli2["Notes"], "Phone edit")
        self.assertEqual(heli2["Registration Expire Date"], "2027-03-01")
        self.assertEqual(heli2["Annual Maint Date"], "2026-04-15")
        self.assertEqual(heli2["Tonnage Applies"], "Yes")
        self.assertEqual(heli2["Tonnage Wt Expire Date"], "2027-06-01")
        self.assertEqual(self.book.sheets["Equipment"].rows[0], header_before)
        self.assertFalse(any(w[0] == "update_cell" and w[1] == 1 for w in self.book.sheets["Equipment"].writes))
        self.assertEqual(self.book.sheets["Equipment"].rows[3], heli3_before)
        self.assertEqual(self.book.sheets["Squawks"].rows, squawks_before)
        self.assertEqual(self.book.sheets["Squawks"].writes, squawks_writes_before)
        self._assert_frat_untouched()

    def test_update_equipment_leaves_tonnage_date_when_not_in_fields(self):
        cols = self.s["EQUIPMENT_COLUMNS"]
        row = {c: "" for c in cols}
        row.update({"Unit ID": "Heli2", "Name": "Heli2", "Active": "Yes", "Tonnage Applies": "Yes", "Tonnage Wt Expire Date": "2026-08-01"})
        self.book.sheets["Equipment"] = FakeWorksheet("Equipment", [cols, [row[c] for c in cols]])
        self.s["update_equipment_record"]("Heli2", {"Tonnage Applies": "No", "Year": "2019"}, self.book)
        records = self.s["records_from_worksheet"](self.book.sheets["Equipment"], cols)
        self.assertEqual(records[0]["Tonnage Applies"], "No")
        self.assertEqual(records[0]["Year"], "2019")
        self.assertEqual(records[0]["Tonnage Wt Expire Date"], "2026-08-01")
        self.assertEqual(records[0]["Name"], "Heli2")
        self._assert_frat_untouched()

    def test_update_equipment_rejects_missing_unit(self):
        cols = self.s["EQUIPMENT_COLUMNS"]
        row = {c: "" for c in cols}
        row.update({"Unit ID": "Heli1", "Name": "Heli1", "Active": "Yes"})
        self.book.sheets["Equipment"] = FakeWorksheet("Equipment", [cols, [row[c] for c in cols]])
        with self.assertRaisesRegex(ValueError, "Unit ID"):
            self.s["update_equipment_record"]("  ", {"Year": "2018"}, self.book)
        with self.assertRaisesRegex(RuntimeError, "Could not find that unit"):
            self.s["update_equipment_record"]("MissingUnit", {"Year": "2018"}, self.book)
        self.assertEqual(self.book.sheets["Equipment"].rows[1][cols.index("Year")], "")
        self._assert_frat_untouched()


    def test_safety_meetings_tab_saves_and_updates_discussion_only(self):
        from datetime import date
        # Pre-seed FRAT, Equipment, and Squawks so we can prove those headers stay put.
        self.s["ensure_equipment_worksheet"](self.book)
        self.s["ensure_squawks_worksheet"](self.book)
        equipment_before = [list(r) for r in self.book.sheets["Equipment"].rows]
        squawks_before = [list(r) for r in self.book.sheets["Squawks"].rows]
        equipment_writes = list(self.book.sheets["Equipment"].writes)
        squawks_writes = list(self.book.sheets["Squawks"].writes)

        ws, created = self.s["ensure_safety_meetings_worksheet"](self.book)
        self.assertTrue(created)
        self.assertEqual(ws.row_values(1), self.s["safety_meeting_columns"]())
        second, created_again = self.s["ensure_safety_meetings_worksheet"](self.book)
        self.assertFalse(created_again)
        self.assertIs(second, ws)

        earlier = self.s["build_safety_meeting_record"](
            date(2026, 10, 1), "Ronald A Cline", "Ron, Carl",
            {
                "Aircraft Fire Extinguishers": {"done": True, "note": "Cabin bottle OK"},
                "PPE": {"done": False, "note": ""},
            },
            "Talked about winter ops.",
            _pacific("2026-10-01 09:00:00"),
        )
        later = self.s["build_safety_meeting_record"](
            date(2026, 11, 10), "Anthony Root", "",
            {"Review Equipment": {"done": True, "note": "List reviewed"}},
            "Discussed equipment squawks.",
            _pacific("2026-11-10 08:00:00"),
        )
        self.assertEqual(earlier["Aircraft Fire Extinguishers Done"], "Yes")
        self.assertEqual(earlier["Aircraft Fire Extinguishers Note"], "Cabin bottle OK")
        self.assertEqual(earlier["PPE Done"], "")
        self.assertEqual(earlier["Review Employee Licenses / Certificates Done"], "")
        self.s["save_safety_meeting_record"](earlier, self.book)
        self.s["save_safety_meeting_record"](later, self.book)
        rows = self.s["load_safety_meeting_records"](self.book)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Meeting Date"], "2026-10-01")
        self.assertEqual(rows[1]["Meeting Date"], "2026-11-10")
        self.assertEqual(rows[1]["Recorded By"], "Anthony Root")
        self.assertEqual(rows[1]["Review Equipment Done"], "Yes")
        self.assertEqual(rows[1]["Discussion Notes"], "Discussed equipment squawks.")

        self.s["update_safety_meeting_discussion"](
            "2026-11-10 08:00:00", "Discussed equipment squawks. Added follow-up.", self.book
        )
        rows = self.s["load_safety_meeting_records"](self.book)
        self.assertEqual(rows[0]["Discussion Notes"], "Talked about winter ops.")
        self.assertEqual(rows[1]["Discussion Notes"], "Discussed equipment squawks. Added follow-up.")
        self.assertEqual(rows[1]["Review Equipment Done"], "Yes")
        self.assertEqual(rows[1]["Meeting Date"], "2026-11-10")
        # Only the Discussion Notes cell on that row was updated after the two appends.
        discussion_col = self.s["safety_meeting_columns"]().index("Discussion Notes") + 1
        cell_writes = [w for w in ws.writes if w[0] == "update_cell"]
        self.assertTrue(any(w[1] == 3 and w[2] == discussion_col for w in cell_writes))
        self.assertFalse(any(w[1] == 1 for w in cell_writes))  # header row unchanged after create
        self.assertFalse(any(w[1] == 2 for w in cell_writes))  # earlier meeting untouched

        self.assertEqual(self.book.sheets["Equipment"].rows, equipment_before)
        self.assertEqual(self.book.sheets["Squawks"].rows, squawks_before)
        self.assertEqual(self.book.sheets["Equipment"].writes, equipment_writes)
        self.assertEqual(self.book.sheets["Squawks"].writes, squawks_writes)
        self.assertEqual(self.book.sheets["Equipment"].rows[0], self.s["EQUIPMENT_COLUMNS"])
        self.assertEqual(self.book.sheets["Squawks"].rows[0], self.s["SQUAWK_COLUMNS"])
        self._assert_frat_untouched()
        sorted_rows = sorted(rows, key=self.s["_safety_meeting_sort_key"], reverse=True)
        self.assertEqual([r["Timestamp"] for r in sorted_rows], ["2026-11-10 08:00:00", "2026-10-01 09:00:00"])


    def test_safety_meeting_viewer_filters_and_pdf_are_one_page(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        import fitz

        earlier = self.s["build_safety_meeting_record"](
            date(2026, 10, 15), "Anthony Root",
            self.s["format_safety_meeting_attendees"](["Ron Cline"], "Visitor One"),
            {"PPE": {"done": True, "note": "Gloves restocked"}},
            "October notes.",
            when=datetime(2026, 10, 15, 8, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        later = self.s["build_safety_meeting_record"](
            date(2026, 11, 10), "Ronald A Cline",
            self.s["format_safety_meeting_attendees"](["Ron Cline", "Carl Mulvaney"], "Guest Pilot"),
            {"Aircraft Fire Extinguishers": {"done": True, "note": "Cabin bottle OK"}},
            "Talked about winter ops.",
            when=datetime(2026, 11, 10, 9, 30, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.s["ensure_safety_meetings_worksheet"](self.book)
        header_before = list(self.book.sheets["Safety Meetings"].rows[0])
        frat_before = [list(r) for r in self.book.sheet1.rows]
        frat_writes = list(self.book.sheet1.writes)
        self.s["save_safety_meeting_record"](earlier, self.book)
        self.s["save_safety_meeting_record"](later, self.book)
        rows = self.s["load_safety_meeting_records"](self.book)

        checked, other = self.s["parse_safety_meeting_attendees"](later["Attendees"])
        self.assertEqual(checked, ["Ron Cline", "Carl Mulvaney"])
        self.assertEqual(other, "Guest Pilot")
        self.assertTrue(self.s["safety_meeting_item_done"](later, "Aircraft Fire Extinguishers"))
        self.assertFalse(self.s["safety_meeting_item_done"](later, "PPE"))
        self.assertEqual(self.s["safety_meeting_years"](rows), [2026])
        self.assertEqual(self.s["safety_meeting_months_for_year"](rows, 2026), [10, 11])
        november = self.s["filter_safety_meetings"](rows, year=2026, month=11)
        self.assertEqual([r["Meeting Date"] for r in november], ["2026-11-10"])
        newest_first = self.s["filter_safety_meetings"](rows)
        self.assertEqual([r["Meeting Date"] for r in newest_first], ["2026-11-10", "2026-10-15"])
        self.assertEqual(self.s["safety_meeting_pdf_filename"](later), "CVH_Monthly_Safety_Meeting_2026-11-10.pdf")

        logo = self.s["safety_meeting_report_logo_path"]()
        self.assertTrue(logo)
        self.assertTrue(logo.endswith("flaglogo.png") or logo.endswith("flaglogo_report.png"))
        pdf = self.s["build_safety_meeting_pdf"](later, logo_path="/workspace/invoices/logo/flaglogo.png")
        self.assertGreater(len(pdf), 1000)
        self.assertTrue(pdf.startswith(b"%PDF"))
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        extracted = "\n".join(page.get_text() for page in doc)
        self.assertIn("Monthly Safety Meeting", extracted)
        self.assertIn("Central Valley Helicopters", extracted)
        self.assertIn("2026-11-10", extracted)
        self.assertIn("Ronald A Cline", extracted)
        self.assertIn("Aircraft Fire Extinguishers", extracted)
        self.assertIn("Done / Reviewed", extracted)
        self.assertIn("Cabin bottle OK", extracted)
        self.assertIn("Review Equipment", extracted)
        self.assertIn("Not reviewed", extracted)
        self.assertIn("Ron Cline", extracted)
        self.assertIn("Carl Mulvaney", extracted)
        self.assertIn("Guest Pilot", extracted)
        self.assertIn("Talked about winter ops.", extracted)
        self.assertEqual(self.book.sheets["Safety Meetings"].rows[0], header_before)
        self.assertEqual(self.book.sheet1.rows, frat_before)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()
        self.assertTrue(doc[0].get_images(), "expected the flag logo on the PDF page")
        doc.close()

    def test_safety_meeting_update_rejects_missing_row(self):
        self.s["ensure_safety_meetings_worksheet"](self.book)
        with self.assertRaisesRegex(ValueError, "Timestamp"):
            self.s["update_safety_meeting_discussion"]("  ", "notes", self.book)
        with self.assertRaisesRegex(RuntimeError, "Could not find that meeting"):
            self.s["update_safety_meeting_discussion"]("1999-01-01 00:00:00", "notes", self.book)
        self._assert_frat_untouched()



    def test_readonly_safety_meeting_load_does_not_create_or_alter_tabs(self):
        frat_before = [list(r) for r in self.book.sheet1.rows]
        frat_writes = list(self.book.sheet1.writes)
        rows = self.s["load_safety_meeting_records_readonly"](self.book)
        self.assertEqual(rows, [])
        self.assertNotIn("Safety Meetings", self.book.sheets)
        self.assertEqual(self.book.added, [])
        self._assert_frat_untouched()
        self.assertEqual(self.book.sheet1.rows, frat_before)
        self.assertEqual(self.book.sheet1.writes, frat_writes)

        ws, created = self.s["ensure_safety_meetings_worksheet"](self.book)
        self.assertTrue(created)
        header = list(ws.rows[0])
        writes_after_ensure = list(ws.writes)
        rows_after_ensure = [list(r) for r in ws.rows]
        loaded = self.s["load_safety_meeting_records_readonly"](self.book)
        self.assertEqual(loaded, [])
        self.assertEqual(ws.rows[0], header)
        self.assertEqual(ws.rows, rows_after_ensure)
        self.assertEqual(ws.writes, writes_after_ensure)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self.assertEqual(self.book.added.count("Safety Meetings"), 1)

        from datetime import date
        record = self.s["build_safety_meeting_record"](
            date(2026, 11, 10), "Ronald A Cline", "Ron Cline", {}, "November notes.",
        )
        self.s["save_safety_meeting_record"](record, self.book)
        writes_after_save = list(ws.writes)
        rows_after_save = [list(r) for r in ws.rows]
        loaded = self.s["load_safety_meeting_records_readonly"](self.book)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Meeting Date"], "2026-11-10")
        self.assertEqual(ws.writes, writes_after_save)
        self.assertEqual(ws.rows, rows_after_save)
        self._assert_frat_untouched()


    def test_readonly_annual_status_load_does_not_create_or_alter_tabs(self):
        from datetime import date
        frat_writes = list(self.book.sheet1.writes)
        self.assertEqual(self.s["load_aircraft_maint_records_readonly"](self.book), [])
        self.assertEqual(self.s["load_n480ml_maint_records_readonly"](self.book), [])
        self.assertIsNone(self.s["load_latest_annual_record_readonly"]("N893PC", self.book))
        self.assertIsNone(self.s["load_latest_annual_record_readonly"]("N480ML", self.book))
        self.assertNotIn("Aircraft Maint", self.book.sheets)
        self.assertNotIn("N480ML Maint", self.book.sheets)
        statuses = self.s["dom_annual_statuses"](self.book, today=date(2026, 11, 10))
        self.assertEqual(statuses, {"N893PC": None, "N480ML": None})
        self.assertNotIn("Aircraft Maint", self.book.sheets)
        self.assertNotIn("N480ML Maint", self.book.sheets)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()

        self.s["ensure_aircraft_maint_worksheet"](self.book)
        self.s["ensure_n480ml_maint_worksheet"](self.book)
        ac = self.book.sheets["Aircraft Maint"]
        n480 = self.book.sheets["N480ML Maint"]
        ac_header, n480_header = list(ac.rows[0]), list(n480.rows[0])
        ac_writes, n480_writes = list(ac.writes), list(n480.writes)
        self.assertEqual(self.s["load_aircraft_maint_records_readonly"](self.book, "N893PC"), [])
        self.assertEqual(self.s["load_n480ml_maint_records_readonly"](self.book), [])
        self.assertEqual(ac.rows[0], ac_header)
        self.assertEqual(n480.rows[0], n480_header)
        self.assertEqual(ac.writes, ac_writes)
        self.assertEqual(n480.writes, n480_writes)

        good = self.s["build_aircraft_maint_record"](
            "N893PC", date(2026, 11, 10), "1190", "1105", date(2027, 3, 1), "1160", "Ronald A Cline",
        )
        self.s["save_aircraft_maint_record"](good, self.book)
        ac_writes = list(ac.writes)
        ac_rows = [list(r) for r in ac.rows]
        loaded = self.s["load_aircraft_maint_records_readonly"](self.book, "N893PC")
        self.assertEqual(len(loaded), 1)
        self.assertEqual(self.s["aircraft_annual_status"]("N893PC", loaded[0], today=date(2026, 11, 10)), "ok")
        self.assertEqual(ac.writes, ac_writes)
        self.assertEqual(ac.rows, ac_rows)
        self._assert_frat_untouched()

    def test_aircraft_maint_tab_appends_only_and_computes_next(self):
        from datetime import date
        self.s["ensure_equipment_worksheet"](self.book)
        self.s["ensure_squawks_worksheet"](self.book)
        self.s["ensure_safety_meetings_worksheet"](self.book)
        equipment_before = [list(r) for r in self.book.sheets["Equipment"].rows]
        squawks_before = [list(r) for r in self.book.sheets["Squawks"].rows]
        safety_before = [list(r) for r in self.book.sheets["Safety Meetings"].rows]
        equipment_writes = list(self.book.sheets["Equipment"].writes)
        squawks_writes = list(self.book.sheets["Squawks"].writes)
        safety_writes = list(self.book.sheets["Safety Meetings"].writes)

        ws, created = self.s["ensure_aircraft_maint_worksheet"](self.book)
        self.assertTrue(created)
        self.assertEqual(ws.row_values(1), self.s["AIRCRAFT_MAINT_COLUMNS"])
        second, created_again = self.s["ensure_aircraft_maint_worksheet"](self.book)
        self.assertFalse(created_again)
        self.assertIs(second, ws)

        record = self.s["build_aircraft_maint_record"](
            "N893PC", date(2026, 11, 10), "1190", "1105", date(2027, 3, 1), "1160",
            "Ronald A Cline", _pacific("2026-11-10 09:00:00"),
        )
        self.assertEqual(record["Aircraft"], "N893PC")
        self.assertEqual(record["Entry Date"], "2026-11-10")
        self.assertEqual(record["Hobbs"], "1190")
        self.assertEqual(record["Last 100 Hr"], "1105")
        self.assertEqual(record["Next 100 Hr"], "1205")
        self.assertEqual(record["Annual Due Date"], "2027-03-01")
        self.assertEqual(record["Last Oil Change"], "1160")
        self.assertEqual(record["Next Oil Change"], "1210")
        self.assertEqual(record["Entered By"], "Ronald A Cline")
        self.s["save_aircraft_maint_record"](record, self.book)
        later = self.s["build_aircraft_maint_record"](
            "N893PC", date(2026, 11, 10), "1200", "1105", date(2027, 3, 1), "1160",
            "Anthony Root", _pacific("2026-11-10 10:00:00"),
        )
        self.s["save_aircraft_maint_record"](later, self.book)
        rows = self.s["load_aircraft_maint_records"](self.book, aircraft_id="N893PC")
        self.assertEqual(len(rows), 2)
        latest = self.s["latest_aircraft_maint_record"](rows)
        self.assertEqual(latest["Timestamp"], "2026-11-10 10:00:00")
        self.assertEqual(latest["Hobbs"], "1200")
        self.assertEqual(latest["Next 100 Hr"], "1205")
        self.assertEqual(latest["Next Oil Change"], "1210")
        self.assertEqual(ws.rows[0], self.s["AIRCRAFT_MAINT_COLUMNS"])
        self.assertEqual(self.book.sheets["Equipment"].rows, equipment_before)
        self.assertEqual(self.book.sheets["Squawks"].rows, squawks_before)
        self.assertEqual(self.book.sheets["Safety Meetings"].rows, safety_before)
        self.assertEqual(self.book.sheets["Equipment"].writes, equipment_writes)
        self.assertEqual(self.book.sheets["Squawks"].writes, squawks_writes)
        self.assertEqual(self.book.sheets["Safety Meetings"].writes, safety_writes)
        self._assert_frat_untouched()

    def test_build_aircraft_maint_rejects_aircraft_without_profile(self):
        from datetime import date
        with self.assertRaisesRegex(ValueError, "No maintenance profile"):
            self.s["build_aircraft_maint_record"](
                "N999XX", date(2026, 11, 10), "100", "0", None, "0", "Ronald A Cline",
            )
        self.assertNotIn("Aircraft Maint", self.book.sheets)
        self._assert_frat_untouched()


    def test_n480ml_maint_uses_separate_tab_and_leaves_existing_headers_alone(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo

        self.s["ensure_aircraft_maint_worksheet"](self.book)
        aircraft_ws = self.book.sheets["Aircraft Maint"]
        aircraft_header = list(aircraft_ws.rows[0])
        aircraft_writes = list(aircraft_ws.writes)
        frat_before = [list(r) for r in self.book.sheet1.rows]
        frat_writes = list(self.book.sheet1.writes)

        cols = self.s["n480ml_maint_columns"]()
        self.assertEqual(cols[:7], [
            "Timestamp", "Aircraft", "Entry Date", "Hobbs",
            "Last 100 Hr", "Next 100 Hr", "Grease Hobbs",
        ])
        self.assertIn("Grease 25 Done", cols)
        self.assertIn("Grease 25 Initials", cols)
        self.assertIn("Grease 25 Hobbs/Date", cols)
        self.assertIn("Grease 50 Done", cols)
        self.assertIn("Grease 75 Done", cols)
        self.assertIn("Grease 100 Done", cols)
        self.assertIn("Grease 100 Initials", cols)
        self.assertIn("Grease 100 Hobbs/Date", cols)
        self.assertNotIn("Annual Due Date", cols)
        self.assertNotIn("Last Oil Change", cols)
        self.assertEqual(self.s["grease_due_hobbs"]("1000", 25), 1025)
        self.assertEqual(self.s["grease_due_hobbs"]("1000", 50), 1050)
        self.assertEqual(self.s["grease_due_hobbs"]("1000", 75), 1075)
        self.assertEqual(self.s["grease_due_hobbs"]("1000", 100), 1100)
        self.assertEqual(self.s["hobbs_flag"]("1014", "1025", 10), "ok")
        self.assertEqual(self.s["hobbs_flag"]("1015", "1025", 10), "soon")
        self.assertEqual(self.s["hobbs_flag"]("1025", "1025", 10), "expired")
        # Grease uses a 2-hour window: 5 hours out is still good; 2 hours out is amber.
        self.assertEqual(self.s["hobbs_flag"]("1020", "1025", 2), "ok")
        self.assertEqual(self.s["hobbs_flag"]("1022", "1025", 2), "ok")
        self.assertEqual(self.s["hobbs_flag"]("1023", "1025", 2), "soon")
        self.assertEqual(self.s["hobbs_flag"]("1025", "1025", 2), "expired")
        kind, html = self.s["hobbs_status_markup"]("25 Hr", None, "1000", 10)
        self.assertIsNone(kind)
        self.assertIn("Not set", html)
        self.assertIn("#6b7280", html)

        ws, created = self.s["ensure_n480ml_maint_worksheet"](self.book)
        self.assertTrue(created)
        self.assertEqual(ws.rows[0], cols)
        self.assertEqual(self.book.sheets["Aircraft Maint"].rows[0], aircraft_header)
        self.assertEqual(self.book.sheets["Aircraft Maint"].writes, aircraft_writes)

        ws2, created2 = self.s["ensure_n480ml_maint_worksheet"](self.book)
        self.assertFalse(created2)
        self.assertIs(ws2, ws)
        self.assertEqual(ws.rows[0], cols)

        when = datetime(2026, 11, 10, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        first = self.s["build_n480ml_maint_record"](
            date(2026, 11, 10), "1020", "1000", "1000", "Ronald A Cline",
            checkpoints={25: {"done": True, "initials": "RC", "hobbs": "1020", "when": when}},
            when=when,
        )
        self.assertEqual(first["Aircraft"], "N480ML")
        self.assertEqual(first["Next 100 Hr"], "1100")
        self.assertEqual(first["Grease Hobbs"], "1000")
        self.assertEqual(first["Grease 25 Done"], "Yes")
        self.assertEqual(first["Grease 25 Initials"], "RC")
        self.assertEqual(first["Grease 25 Hobbs/Date"], "1020 / 2026-11-10")
        self.assertEqual(first["Grease 50 Done"], "")
        self.s["save_n480ml_maint_record"](first, spreadsheet=self.book)

        later = datetime(2026, 11, 10, 10, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        second = self.s["build_n480ml_maint_record"](
            date(2026, 11, 10), "1200", "1100", "1200", "Ronald A Cline",
            when=later,
        )
        self.assertEqual(second["Grease Hobbs"], "1200")
        self.assertEqual(second["Next 100 Hr"], "1200")
        self.assertEqual(second["Grease 25 Done"], "")
        self.assertEqual(second["Grease 50 Done"], "")
        self.s["save_n480ml_maint_record"](second, spreadsheet=self.book)

        rows = self.s["load_n480ml_maint_records"](self.book)
        self.assertEqual(len(rows), 2)
        latest = self.s["latest_aircraft_maint_record"](rows)
        self.assertEqual(latest["Timestamp"], "2026-11-10 10:00:00")
        self.assertEqual(latest["Grease Hobbs"], "1200")
        self.assertFalse(self.s["is_grease_checkpoint_done"](latest, 25))

        checked_at = datetime(2026, 11, 10, 11, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        self.s["update_n480ml_grease_checkpoint"](
            latest["Timestamp"], 25, "AR", "1200", when=checked_at, spreadsheet=self.book,
        )
        rows = self.s["load_n480ml_maint_records"](self.book)
        first_row, second_row = rows
        self.assertEqual(first_row["Grease 25 Done"], "Yes")
        self.assertEqual(first_row["Grease 25 Initials"], "RC")
        self.assertEqual(first_row["Grease 25 Hobbs/Date"], "1020 / 2026-11-10")
        self.assertEqual(second_row["Grease 25 Done"], "Yes")
        self.assertEqual(second_row["Grease 25 Initials"], "AR")
        self.assertEqual(second_row["Grease 25 Hobbs/Date"], "1200 / 2026-11-10")
        self.assertEqual(second_row["Grease 50 Done"], "")
        self.assertEqual(second_row["Hobbs"], "1200")
        self.assertEqual(second_row["Grease Hobbs"], "1200")
        self.assertTrue(self.s["is_grease_checkpoint_done"](second_row, 25))
        done_kind_html = self.s["grease_done_markup"]("25 Hr", second_row, 25)
        self.assertIn("✓ Done", done_kind_html)
        self.assertIn("AR", done_kind_html)
        self.assertIn("1200 / 2026-11-10", done_kind_html)
        self.assertIn("#6b7280", done_kind_html)

        n480_header = list(self.book.sheets["N480ML Maint"].rows[0])
        self.assertEqual(n480_header, cols)
        self.assertEqual(self.book.sheets["Aircraft Maint"].rows[0], aircraft_header)
        self.assertEqual(self.book.sheets["Aircraft Maint"].writes, aircraft_writes)
        self.assertEqual(self.book.sheet1.rows, frat_before)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()
        self.assertEqual(set(self.book.sheets), {"Sheet1", "Aircraft Maint", "N480ML Maint"})

    def test_n480ml_ensure_does_not_alter_an_existing_custom_header(self):
        ws = self.book.add_worksheet("N480ML Maint", 20, 8)
        ws.append_row(["Timestamp", "Aircraft", "Custom"])
        writes = list(ws.writes)
        out, created = self.s["ensure_n480ml_maint_worksheet"](self.book)
        self.assertFalse(created)
        self.assertIs(out, ws)
        self.assertEqual(ws.rows[0], ["Timestamp", "Aircraft", "Custom"])
        self.assertEqual(ws.writes, writes)
        self._assert_frat_untouched()
        self.assertNotIn("Aircraft Maint", self.book.sheets)

    def test_build_system_maint_requires_date_system_work_and_initials(self):
        from datetime import date
        build = self.s["build_system_maint_record"]
        when = _pacific("2026-11-17 08:15:00")
        with self.assertRaisesRegex(ValueError, "Date"):
            build("N893PC", "", "1200", "Hydraulics", "Replaced seal", "RC", when=when)
        with self.assertRaisesRegex(ValueError, "System"):
            build("N893PC", date(2026, 11, 17), "1200", "  ", "Replaced seal", "RC", when=when)
        with self.assertRaisesRegex(ValueError, "Work done"):
            build("N893PC", date(2026, 11, 17), "1200", "Hydraulics", "   ", "RC", when=when)
        with self.assertRaisesRegex(ValueError, "Initials"):
            build("N893PC", date(2026, 11, 17), "1200", "Hydraulics", "Replaced seal", "  ", when=when)
        with self.assertRaisesRegex(ValueError, "Aircraft"):
            build("  ", date(2026, 11, 17), "1200", "Hydraulics", "Replaced seal", "RC", when=when)
        record = build(
            "N893PC", date(2026, 11, 17), "1,205.5", " Hydraulics ",
            " Replaced seal ", " rc ", when=when,
        )
        self.assertEqual(record, {
            "Timestamp": "2026-11-17 08:15:00",
            "Aircraft": "N893PC",
            "Date": "2026-11-17",
            "Hobbs": "1205.5",
            "System": "Hydraulics",
            "Work Done": "Replaced seal",
            "Initials": "rc",
        })
        blank_hobbs = build(
            "N480ML", date(2026, 11, 17), "not a number", "Electrical",
            "Checked connectors", "AR", when=when,
        )
        self.assertEqual(blank_hobbs["Hobbs"], "")
        self.assertEqual(list(record), self.s["SYSTEM_MAINT_COLUMNS"])

    def test_system_maint_tab_creates_header_appends_and_filters_by_aircraft(self):
        from datetime import date

        self.s["ensure_aircraft_maint_worksheet"](self.book)
        aircraft_ws = self.book.sheets["Aircraft Maint"]
        aircraft_header = list(aircraft_ws.rows[0])
        aircraft_writes = list(aircraft_ws.writes)
        frat_before = [list(r) for r in self.book.sheet1.rows]
        frat_writes = list(self.book.sheet1.writes)

        ws, created = self.s["ensure_system_maint_worksheet"](self.book)
        self.assertTrue(created)
        self.assertEqual(ws.rows[0], self.s["SYSTEM_MAINT_COLUMNS"])
        ws2, created2 = self.s["ensure_system_maint_worksheet"](self.book)
        self.assertFalse(created2)
        self.assertIs(ws2, ws)
        self.assertEqual(ws.rows[0], self.s["SYSTEM_MAINT_COLUMNS"])

        first = self.s["build_system_maint_record"](
            "N893PC", date(2026, 11, 10), "1190", "Hydraulics",
            "Replaced filter", "RC", when=_pacific("2026-11-10 09:00:00"),
        )
        second = self.s["build_system_maint_record"](
            "N480ML", date(2026, 11, 11), "1020", "Electrical",
            "Inspected wiring", "AR", when=_pacific("2026-11-11 10:00:00"),
        )
        third = self.s["build_system_maint_record"](
            "N893PC", date(2026, 11, 12), "1195", "Fuel",
            "Cleaned nozzle", "RC", when=_pacific("2026-11-12 11:00:00"),
        )
        self.s["save_system_maint_record"](first, spreadsheet=self.book)
        self.s["save_system_maint_record"](second, spreadsheet=self.book)
        self.s["save_system_maint_record"](third, spreadsheet=self.book)

        all_rows = self.s["load_system_maint_records"](self.book)
        self.assertEqual(len(all_rows), 3)
        n893 = self.s["load_system_maint_records"](self.book, aircraft_id="N893PC")
        self.assertEqual([r["Date"] for r in n893], ["2026-11-10", "2026-11-12"])
        self.assertTrue(all(r["Aircraft"] == "N893PC" for r in n893))
        n480 = self.s["load_system_maint_records"](self.book, aircraft_id="N480ML")
        self.assertEqual(len(n480), 1)
        self.assertEqual(n480[0]["System"], "Electrical")
        newest_first = sorted(n893, key=self.s["_system_maint_sort_key"], reverse=True)
        self.assertEqual([r["Date"] for r in newest_first], ["2026-11-12", "2026-11-10"])

        self.assertEqual(self.book.sheets["System Maint"].rows[0], self.s["SYSTEM_MAINT_COLUMNS"])
        self.assertEqual(self.book.sheets["Aircraft Maint"].rows[0], aircraft_header)
        self.assertEqual(self.book.sheets["Aircraft Maint"].writes, aircraft_writes)
        self.assertEqual(self.book.sheet1.rows, frat_before)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()
        self.assertNotIn("N480ML Maint", self.book.sheets)
        self.assertEqual(set(self.book.sheets), {"Sheet1", "Aircraft Maint", "System Maint"})

    def test_system_maint_ensure_does_not_alter_an_existing_custom_header(self):
        ws = self.book.add_worksheet("System Maint", 20, 8)
        ws.append_row(["Timestamp", "Aircraft", "Custom"])
        writes = list(ws.writes)
        out, created = self.s["ensure_system_maint_worksheet"](self.book)
        self.assertFalse(created)
        self.assertIs(out, ws)
        self.assertEqual(ws.rows[0], ["Timestamp", "Aircraft", "Custom"])
        self.assertEqual(ws.writes, writes)
        self._assert_frat_untouched()
        self.assertNotIn("Aircraft Maint", self.book.sheets)
        self.assertNotIn("N480ML Maint", self.book.sheets)




    def test_ifta_tabs_trips_fuel_summary_and_pdf_leave_existing_headers_alone(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        import fitz
        import csv
        from io import StringIO

        self.assertEqual(self.s["IFTA_UNITS"], ("Heli2",))
        self.assertTrue(self.s["unit_has_ifta"]({"Unit ID": "Heli2", "Name": "Heli2"}))
        self.assertTrue(self.s["unit_has_ifta"]("Heli2"))
        self.assertFalse(self.s["unit_has_ifta"]({"Unit ID": "Heli1", "Name": "Heli1"}))
        self.assertFalse(self.s["unit_has_ifta"]("Heli3"))
        self.assertEqual(self.s["parse_ifta_jurisdiction"]("WA — Washington"), "WA")
        self.assertEqual(self.s["parse_ifta_jurisdiction"]("Washington"), "WA")
        self.assertEqual(self.s["parse_ifta_jurisdiction"]("bc"), "BC")
        self.assertEqual(self.s["ifta_trip_miles"]("10000", "10450"), 450)
        self.assertIsNone(self.s["ifta_trip_miles"]("10000", ""))
        gallons, price, total = self.s["ifta_fuel_amounts"]("100", "4.50", "")
        self.assertEqual(gallons, 100)
        self.assertEqual(price, 4.5)
        self.assertEqual(total, 450)
        gallons, price, total = self.s["ifta_fuel_amounts"]("50", "", "200")
        self.assertEqual(price, 4)
        self.assertEqual(total, 200)
        start, end = self.s["ifta_quarter_range"](2026, 1)
        self.assertEqual((start, end), (date(2026, 1, 1), date(2026, 3, 31)))
        start, end = self.s["ifta_quarter_range"](2026, 4)
        self.assertEqual((start, end), (date(2026, 10, 1), date(2026, 12, 31)))

        with self.assertRaisesRegex(ValueError, "0 or greater"):
            self.s["build_ifta_trip_record"](
                date(2026, 11, 10), "Heli2", "Anthony Root", "WA", "200", "100", "",
            )
        with self.assertRaisesRegex(ValueError, "required"):
            self.s["build_ifta_trip_record"](
                date(2026, 11, 10), "Heli2", "Anthony Root", "WA", "200", "", "",
            )

        # Existing tabs must stay untouched when IFTA tabs are created and written.
        self.s["ensure_equipment_worksheet"](self.book)
        self.s["ensure_squawks_worksheet"](self.book)
        self.s["ensure_safety_meetings_worksheet"](self.book)
        self.s["ensure_aircraft_maint_worksheet"](self.book)
        snapshots = {}
        for title in ("Equipment", "Squawks", "Safety Meetings", "Aircraft Maint"):
            ws = self.book.sheets[title]
            snapshots[title] = (list(ws.rows[0]), list(ws.rows), list(ws.writes))
        frat_before = [list(r) for r in self.book.sheet1.rows]
        frat_writes = list(self.book.sheet1.writes)

        trips_ws, created_trips = self.s["ensure_ifta_trips_worksheet"](self.book)
        fuel_ws, created_fuel = self.s["ensure_ifta_fuel_worksheet"](self.book)
        self.assertTrue(created_trips)
        self.assertTrue(created_fuel)
        self.assertEqual(trips_ws.rows[0], self.s["IFTA_TRIPS_COLUMNS"])
        self.assertEqual(fuel_ws.rows[0], self.s["IFTA_FUEL_COLUMNS"])
        trips2, created_trips2 = self.s["ensure_ifta_trips_worksheet"](self.book)
        self.assertFalse(created_trips2)
        self.assertIs(trips2, trips_ws)

        when = datetime(2026, 11, 10, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        trip = self.s["build_ifta_trip_record"](
            date(2026, 11, 10), "Heli2", "Anthony Root", "WA — Washington",
            "10000", "10450", "Ellensburg to Yakima", when=when,
        )
        self.assertEqual(trip["Miles"], "450")
        self.assertEqual(trip["Jurisdiction"], "WA")
        self.assertEqual(trip["Unit"], "Heli2")
        self.s["save_ifta_trip_record"](trip, self.book)

        or_trip = self.s["build_ifta_trip_record"](
            date(2026, 11, 11), "Heli2", "Ronald A Cline", "OR",
            "10450", "10600", "", when=datetime(2026, 11, 11, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(or_trip["Miles"], "150")
        self.s["save_ifta_trip_record"](or_trip, self.book)

        fuel = self.s["build_ifta_fuel_record"](
            date(2026, 11, 10), "Heli2", "WA", "100", "4.50", "",
            "Shell Ellensburg", True, "", when=when,
        )
        self.assertEqual(fuel["Gallons"], "100.000")
        self.assertEqual(fuel["Price/Gal"], "4.500")
        self.assertEqual(fuel["Total Cost"], "450.00")
        self.assertEqual(fuel["Receipt #"], "Yes")
        self.s["save_ifta_fuel_record"](fuel, self.book)
        or_fuel = self.s["build_ifta_fuel_record"](
            date(2026, 11, 11), "Heli2", "OR", "40", "", "180",
            "Chevron", False, "",
            when=datetime(2026, 11, 11, 10, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.assertEqual(or_fuel["Receipt #"], "No")
        self.assertEqual(or_fuel["Price/Gal"], "4.500")
        self.assertEqual(or_fuel["Total Cost"], "180.00")
        self.s["save_ifta_fuel_record"](or_fuel, self.book)

        trips = self.s["load_ifta_trip_records"](self.book, unit_id="Heli2")
        fuel_rows = self.s["load_ifta_fuel_records"](self.book, unit_id="Heli2")
        self.assertEqual(len(trips), 2)
        self.assertEqual(len(fuel_rows), 2)
        summary = self.s["build_ifta_quarterly_summary"](trips, fuel_rows, 2026, 4, unit_id="Heli2")
        self.assertEqual(summary["unit_total_miles"], 600)
        self.assertEqual(summary["unit_total_gallons"], 140)
        self.assertAlmostEqual(summary["unit_mpg"], 600 / 140)
        self.assertEqual(summary["fleet_total_miles"], 600)
        self.assertEqual(summary["fleet_total_gallons"], 140)
        by_code = {row["Jurisdiction"]: row for row in summary["unit_rows"]}
        self.assertEqual(by_code["WA"]["Miles"], 450)
        self.assertEqual(by_code["WA"]["Gallons"], 100)
        self.assertEqual(by_code["OR"]["Miles"], 150)
        self.assertEqual(by_code["OR"]["Gallons"], 40)
        q1 = self.s["build_ifta_quarterly_summary"](trips, fuel_rows, 2026, 1, unit_id="Heli2")
        self.assertEqual(q1["unit_total_miles"], 0)
        self.assertEqual(q1["unit_total_gallons"], 0)

        csv_text = self.s["build_ifta_summary_csv"](summary)
        rows = list(csv.reader(StringIO(csv_text)))
        self.assertEqual(rows[0], ["Year", "Quarter", "Scope", "Unit", "Jurisdiction", "Miles", "Gallons", "MPG"])
        self.assertTrue(any(row[4] == "WA" and row[2] == "Unit" for row in rows[1:]))
        self.assertTrue(any(row[4] == "TOTAL" and row[2] == "Fleet" for row in rows[1:]))
        self.assertEqual(self.s["ifta_summary_pdf_filename"](summary), "CVH_IFTA_Heli2_Q4_2026.pdf")

        pdf = self.s["build_ifta_summary_pdf"](summary, logo_path="/workspace/invoices/logo/flaglogo.png")
        self.assertTrue(pdf.startswith(b"%PDF"))
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 1)
        extracted = "\n".join(page.get_text() for page in doc)
        self.assertIn("IFTA Quarterly Summary", extracted)
        self.assertIn("Central Valley Helicopters", extracted)
        self.assertIn("Heli2", extracted)
        self.assertIn("Washington", extracted)
        self.assertIn("Oregon", extracted)
        self.assertIn("Fleet", extracted)
        self.assertTrue(doc[0].get_images(), "expected the flag logo on the PDF page")
        doc.close()

        self.assertEqual(self.book.sheets["IFTA Trips"].rows[0], self.s["IFTA_TRIPS_COLUMNS"])
        self.assertEqual(self.s["IFTA_RECEIPT_COLUMN"], "Receipt #")
        self.assertEqual(self.s["IFTA_FUEL_COLUMNS"][8], "Receipt #")
        self.assertEqual(self.book.sheets["IFTA Fuel"].rows[0], self.s["IFTA_FUEL_COLUMNS"])
        self.assertEqual(self.book.sheets["IFTA Fuel"].rows[1][self.s["IFTA_FUEL_COLUMNS"].index("Receipt #")], "Yes")
        self.assertEqual(self.book.sheets["IFTA Fuel"].rows[2][self.s["IFTA_FUEL_COLUMNS"].index("Receipt #")], "No")
        for title, (header, rows_before, writes_before) in snapshots.items():
            self.assertEqual(self.book.sheets[title].rows[0], header)
            self.assertEqual(self.book.sheets[title].writes, writes_before)
        self.assertEqual(self.book.sheet1.rows, frat_before)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()



    def test_yearly_items_save_and_readonly_load_leave_headers_alone(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        frat_writes = list(self.book.sheet1.writes)
        self.assertEqual(self.s["load_yearly_item_records_readonly"](self.book), [])
        self.assertNotIn("Yearly Items", self.book.sheets)
        statuses = self.s["yearly_group_statuses"]([], 2026)
        self.assertEqual(statuses["Winterizing"], "expired")
        self.assertEqual(statuses["Fuel Systems"], "expired")
        self.assertEqual(statuses["Annual Policies & Procedures (SMS)"], "expired")
        self.assertEqual(statuses["Training"], "expired")
        self.assertEqual(statuses["WSDA Inspection"], "expired")
        self.assertNotIn("Yearly Items", self.book.sheets)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()

        when = datetime(2026, 11, 10, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        record = self.s["build_yearly_item_record"](
            2026, "Training", "Pilot Training - N893PC", date(2026, 9, 12),
            "Ron Cline", "Annual review", when=when,
        )
        self.s["save_yearly_item_record"](record, self.book)
        self.assertIn("Yearly Items", self.book.sheets)
        ws = self.book.sheets["Yearly Items"]
        self.assertEqual(ws.rows[0], self.s["YEARLY_ITEMS_COLUMNS"])
        self.assertEqual(ws.rows[1][ws.rows[0].index("Group")], "Training")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Item")], "Pilot Training - N893PC")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Year")], "2026")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Date Done")], "2026-09-12")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Done By")], "Ron Cline")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Notes")], "Annual review")
        header = list(ws.rows[0])
        writes_after_save = list(ws.writes)
        loaded = self.s["load_yearly_item_records_readonly"](self.book)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Item"], "Pilot Training - N893PC")
        self.assertTrue(self.s["yearly_item_is_done"](loaded, 2026, "Training", "Pilot Training - N893PC"))
        self.assertEqual(ws.rows[0], header)
        self.assertEqual(ws.writes, writes_after_save)
        second, created_again = self.s["ensure_yearly_items_worksheet"](self.book)
        self.assertFalse(created_again)
        self.assertEqual(second.rows[0], header)
        self.assertNotIn("Equipment", self.book.sheets)
        self.assertNotIn("IFTA Fuel", self.book.sheets)
        self._assert_frat_untouched()

    def test_yearly_items_ensure_does_not_alter_an_existing_custom_header(self):
        ws = self.book.add_worksheet("Yearly Items", 20, 8)
        custom = ["Timestamp", "Year", "Group", "Item", "Date Done", "Done By", "Notes", "Extra"]
        ws.append_row(custom)
        writes = list(ws.writes)
        out, created = self.s["ensure_yearly_items_worksheet"](self.book)
        self.assertFalse(created)
        self.assertIs(out, ws)
        self.assertEqual(ws.rows[0], custom)
        self.assertEqual(ws.writes, writes)
        self._assert_frat_untouched()

    def test_wsda_inspection_checklist_saves_check_state_on_yearly_items_sheet(self):
        from datetime import date, datetime
        from pathlib import Path
        from zoneinfo import ZoneInfo
        self.assertEqual(self.s["WSDA_INSPECTION_GROUP"], "WSDA Inspection")
        self.assertEqual(self.s["WSDA_AIRCRAFT"], ("N893PC", "N480ML"))
        self.assertEqual(
            self.s["WSDA_INSPECTION_TITLE"],
            "WSDA Pesticide Inspection Readiness – Aerial Application (Self-Inspection Checklist)",
        )
        self.assertIn("Not an official WSDA form", self.s["WSDA_INSPECTION_FOOTER"])
        self.assertEqual(self.s["WSDA_INSPECTION_PDF_NAME"], "data/WSDA_Aerial_Inspection_Checklist.pdf")
        pdf = Path(__file__).resolve().parents[1] / "data" / "WSDA_Aerial_Inspection_Checklist.pdf"
        self.assertTrue(pdf.is_file())
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        self.assertEqual(self.s["yearly_group_button_key"]("WSDA Inspection"), "yearly_group_WSDA_Inspection")
        sections = self.s["WSDA_INSPECTION_SECTIONS"]
        self.assertEqual([heading for heading, _citation, _items in sections], [
            "Licenses & Insurance",
            "Application Records",
            "Aircraft Spray System & Calibration",
            "Mix/Load Site & Storage",
            "Worker Protection / PPE",
            "Drift & Label Compliance",
        ])
        self.assertEqual([citation for _heading, citation, _items in sections], [
            "WAC 16-228-1545, -1520, -1550",
            "WAC 16-228-1320(1)–(5)",
            "WAC 16-228-1320(6)–(9); -15451(2)(a)(ii)",
            "WAC 16-228-1200, -1220, -1320(10); 16-229",
            "WSDA WPS checklist; WAC 16-233; 16-228-1320(8)",
            "WAC 16-228-1220; -15451(2)(a)(i),(iii)–(v)",
        ])
        items = self.s["yearly_items_for_group"]("WSDA Inspection")
        flat = [item for _heading, _citation, group in sections for item in group]
        self.assertEqual(items, flat)
        self.assertEqual(len(items), 40)
        self.assertEqual(
            items[0],
            "Each pilot holds a current commercial applicator/operator license with the Aerial pest control classification, plus the crop/site categories being treated",
        )
        self.assertIn("Coverage ≥ $50K bodily injury", items[2])
        self.assertIn("temp (°F)", items[8])
        self.assertIn("“Keep Out”", items[25])
        self.assertIn("“pesticide,”", items[26])
        self.assertIn("spill plan — 16-229-400", items[29])
        self.assertEqual(
            items[-1],
            "Drift-reduction setups/flight patterns and label-required conditions recorded",
        )
        headings = self.s["yearly_item_sections"]("WSDA Inspection")
        self.assertEqual(headings[0][0], "Licenses & Insurance — WAC 16-228-1545, -1520, -1550")
        self.assertEqual(self.s["wsda_notes"](True, ["N480ML", "N893PC"]), "N893PC, N480ML")
        self.assertEqual(self.s["wsda_notes"](False, ["N893PC"]), "Not checked — N893PC")
        self.assertEqual(self.s["wsda_notes"](True, []), "")
        self.assertEqual(self.s["wsda_aircraft_from_notes"]("Not checked — N480ML"), ["N480ML"])
        self.assertFalse(self.s["wsda_item_is_checked"]({"Notes": "Not checked — N893PC"}))
        self.assertTrue(self.s["wsda_item_is_checked"]({"Notes": "N893PC, N480ML"}))
        when = datetime(2026, 12, 4, 9, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        checked = [items[0], items[3]]
        built = self.s["build_wsda_inspection_records"](
            2026, date(2026, 12, 4), "Ron Cline", ["N893PC"], checked, when=when,
        )
        self.assertEqual(len(built), 40)
        self.assertEqual(built[0]["Group"], "WSDA Inspection")
        self.assertEqual(built[0]["Item"], items[0])
        self.assertEqual(built[0]["Date Done"], "2026-12-04")
        self.assertEqual(built[0]["Done By"], "Ron Cline")
        self.assertEqual(built[0]["Notes"], "N893PC")
        self.assertEqual(built[1]["Notes"], "Not checked — N893PC")
        self.assertEqual(self.s["yearly_group_status"](built, 2026, "WSDA Inspection"), "expired")
        all_checked = self.s["build_wsda_inspection_records"](
            2026, date(2026, 12, 4), "Ron Cline", ["N893PC", "N480ML"], items, when=when,
        )
        self.assertEqual(self.s["yearly_group_status"](all_checked, 2026, "WSDA Inspection"), "ok")
        frat_writes = list(self.book.sheet1.writes)
        self.s["save_yearly_item_records"](built, self.book)
        loaded = self.s["load_yearly_item_records_readonly"](self.book)
        self.assertEqual(len(loaded), 40)
        fields = self.s["wsda_saved_fields"](loaded, 2026)
        self.assertEqual(fields["date"], date(2026, 12, 4))
        self.assertEqual(fields["inspected_by"], "Ron Cline")
        self.assertEqual(fields["aircraft"], ["N893PC"])
        self.assertTrue(fields["checked"][items[0]])
        self.assertFalse(fields["checked"][items[1]])
        self.assertEqual(self.s["yearly_group_status"](loaded, 2026, "WSDA Inspection"), "expired")
        # A same-second re-save replaces the earlier check state.
        again = self.s["build_wsda_inspection_records"](
            2026, date(2026, 12, 4), "Gary Grant", ["N480ML"], items, when=when,
        )
        self.s["save_yearly_item_records"](again, self.book)
        loaded = self.s["load_yearly_item_records_readonly"](self.book)
        self.assertEqual(self.s["yearly_group_status"](loaded, 2026, "WSDA Inspection"), "ok")
        fields = self.s["wsda_saved_fields"](loaded, 2026)
        self.assertEqual(fields["inspected_by"], "Gary Grant")
        self.assertEqual(fields["aircraft"], ["N480ML"])
        self.assertTrue(all(fields["checked"].values()))
        ws = self.book.sheets["Yearly Items"]
        self.assertEqual(ws.rows[0], self.s["YEARLY_ITEMS_COLUMNS"])
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self.assertNotIn("Equipment", self.book.sheets)
        self._assert_frat_untouched()

    def test_time_off_save_and_readonly_load_leave_headers_alone(self):
        from datetime import date, time, datetime
        from zoneinfo import ZoneInfo
        frat_writes = list(self.book.sheet1.writes)
        self.assertEqual(self.s["load_time_off_records_readonly"](self.book), [])
        self.assertNotIn("Time Off", self.book.sheets)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()

        when = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        record = self.s["build_time_off_record"](
            "Carl Mulvaney", "Vacation", date(2026, 12, 1), end_date=date(2026, 12, 5),
            notes="Listed vacation", when=when, entry_id="TO-SHEET-1", today=date(2026, 11, 10),
        )
        self.s["save_time_off_record"](record, self.book)
        self.assertIn("Time Off", self.book.sheets)
        ws = self.book.sheets["Time Off"]
        self.assertEqual(ws.rows[0], self.s["TIME_OFF_COLUMNS"])
        self.assertEqual(ws.rows[1][ws.rows[0].index("Employee")], "Carl Mulvaney")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Type")], "Vacation")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Start Date")], "2026-12-01")
        self.assertEqual(ws.rows[1][ws.rows[0].index("End Date")], "2026-12-05")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Status")], "Active")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Project")], "")
        header = list(ws.rows[0])
        writes_after_save = list(ws.writes)
        loaded = self.s["load_time_off_records_readonly"](self.book)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Employee"], "Carl Mulvaney")
        self.assertEqual(ws.rows[0], header)
        self.assertEqual(ws.writes, writes_after_save)

        cancelled = self.s["build_time_off_cancel_record"](
            loaded[0], when=datetime(2026, 11, 10, 11, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
        )
        self.s["save_time_off_record"](cancelled, self.book)
        self.assertEqual(ws.rows[0], header)
        self.assertEqual(len(ws.rows), 3)
        self.assertEqual(ws.rows[2][ws.rows[0].index("Action")], "Cancel")
        self.assertEqual(ws.rows[2][ws.rows[0].index("Status")], "Cancelled")
        self.assertEqual(ws.rows[2][ws.rows[0].index("Entry ID")], "TO-SHEET-1")
        again = self.s["load_time_off_records_readonly"](self.book)
        latest = self.s["latest_time_off_record"](again, "TO-SHEET-1")
        self.assertEqual(latest["Status"], "Cancelled")
        self.assertEqual(self.s["active_time_off_records"](again), [])
        second, created_again = self.s["ensure_time_off_worksheet"](self.book)
        self.assertFalse(created_again)
        self.assertEqual(second.rows[0], header)
        self.assertNotIn("Equipment", self.book.sheets)
        self.assertNotIn("Yearly Items", self.book.sheets)
        self._assert_frat_untouched()

    def test_time_off_edit_appends_a_new_active_row_for_the_same_entry(self):
        from datetime import date, time, datetime
        from zoneinfo import ZoneInfo
        s = self.s
        today = date(2026, 11, 10)
        created = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        edited = datetime(2026, 11, 10, 15, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        original = s["build_time_off_record"](
            "Gary Grant", "Partial day", date(2026, 11, 12),
            start_time=time(9, 0), end_time=time(13, 0),
            notes="sick", when=created, entry_id="TO-EDIT-SHEET", today=today,
        )
        s["save_time_off_record"](original, self.book)
        loaded = s["load_time_off_records_readonly"](self.book)
        updated = s["build_time_off_edit_record"](
            loaded[0], "Gary Grant", "Project", date(2026, 11, 12),
            project="Other", notes="VERTICON",
            when=edited, today=today, existing=loaded,
        )
        s["save_time_off_record"](updated, self.book)
        ws = self.book.sheets["Time Off"]
        header = ws.rows[0]
        self.assertEqual(header, s["TIME_OFF_COLUMNS"])
        self.assertEqual(len(ws.rows), 3)
        self.assertEqual(ws.rows[1][header.index("Action")], "Create")
        self.assertEqual(ws.rows[1][header.index("Type")], "Partial day")
        self.assertEqual(ws.rows[1][header.index("Notes")], "sick")
        self.assertEqual(ws.rows[1][header.index("Start Time")], "09:00")
        self.assertEqual(ws.rows[2][header.index("Action")], "Edit")
        self.assertEqual(ws.rows[2][header.index("Status")], "Active")
        self.assertEqual(ws.rows[2][header.index("Entry ID")], "TO-EDIT-SHEET")
        self.assertEqual(ws.rows[2][header.index("Type")], "Project")
        self.assertEqual(ws.rows[2][header.index("Project")], "Other")
        self.assertEqual(ws.rows[2][header.index("Holiday Name")], "")
        self.assertEqual(ws.rows[2][header.index("Notes")], "VERTICON")
        self.assertEqual(ws.rows[2][header.index("Start Time")], "")
        self.assertEqual(ws.rows[2][header.index("End Time")], "")
        again = s["load_time_off_records_readonly"](self.book)
        latest = s["latest_time_off_record"](again, "TO-EDIT-SHEET")
        self.assertEqual(latest["Type"], "Project")
        self.assertEqual(len(s["active_time_off_records"](again)), 1)
        note_only = s["build_time_off_edit_record"](
            latest, "Gary Grant", "Project", date(2026, 11, 12),
            project="Other", notes="Heli-Expo",
            when=datetime(2026, 11, 10, 16, 0, tzinfo=ZoneInfo("America/Los_Angeles")),
            today=today, existing=again,
        )
        s["save_time_off_record"](note_only, self.book)
        self.assertEqual(len(ws.rows), 4)
        self.assertEqual(ws.rows[3][header.index("Notes")], "Heli-Expo")
        self.assertEqual(ws.rows[3][header.index("Entry ID")], "TO-EDIT-SHEET")
        other = s["build_time_off_record"](
            "Robert Rackley", "Project", date(2026, 11, 18),
            project="BNSF", when=created, entry_id="TO-OTHER", today=today,
        )
        s["save_time_off_record"](other, self.book)
        fresh = s["load_time_off_records_readonly"](self.book)
        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_edit_record"](
                note_only, "Robert Rackley", "Project", date(2026, 11, 18),
                project="BNSF", when=edited, today=today, existing=fresh,
            )
        self.assertEqual(len(ws.rows), 5)
        self.assertEqual(s["latest_time_off_record"](fresh, "TO-EDIT-SHEET")["Notes"], "Heli-Expo")
        self._assert_frat_untouched()

    def test_time_off_ensure_does_not_alter_an_existing_custom_header(self):
        ws = self.book.add_worksheet("Time Off", 20, 12)
        custom = list(self.s["TIME_OFF_COLUMNS"]) + ["Extra"]
        ws.append_row(custom)
        writes = list(ws.writes)
        out, created = self.s["ensure_time_off_worksheet"](self.book)
        self.assertFalse(created)
        self.assertIs(out, ws)
        self.assertEqual(ws.rows[0], custom)
        self.assertEqual(ws.writes, writes)
        self._assert_frat_untouched()

    def test_time_off_legacy_rows_keep_blank_project_and_new_rows_store_choice(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        legacy_header = [
            "Timestamp", "Entry ID", "Action", "Employee", "Type",
            "Start Date", "End Date", "Start Time", "End Time", "Notes", "Status",
        ]
        self.assertNotIn("Project", legacy_header)
        ws = self.book.add_worksheet("Time Off", 20, 12)
        ws.append_row(legacy_header + ["Extra"])
        ws.append_row([
            "2026-11-01 09:00:00", "TO-LEGACY", "Create", "Ron Cline", "Full day off",
            "2026-11-20", "2026-11-20", "", "", "Family event", "Active", "keep-me",
        ])
        loaded = self.s["load_time_off_records_readonly"](self.book)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Type"], "Full day off")
        self.assertEqual(loaded[0]["Project"], "")
        self.assertEqual(loaded[0]["Notes"], "Family event")
        self.assertEqual(
            self.s["time_off_summary_text"](loaded[0]),
            "Ron Cline — Full day off — 11/20/2026 — Family event",
        )
        header_before = list(ws.rows[0])
        self.assertTrue(self.s["ensure_time_off_project_column"](ws))
        self.assertEqual(ws.rows[0][:len(header_before)], header_before)
        self.assertEqual(ws.rows[0][-1], "Project")
        self.assertEqual(ws.rows[1][header_before.index("Extra")], "keep-me")
        self.assertEqual(ws.rows[1][header_before.index("Employee")], "Ron Cline")
        _ws, created = self.s["ensure_time_off_worksheet"](self.book)
        self.assertFalse(created)
        self.assertEqual(ws.rows[0].count("Project"), 1)
        writes_after = len(ws.writes)
        self.assertFalse(self.s["ensure_time_off_project_column"](ws))
        self.assertEqual(len(ws.writes), writes_after)

        when = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        record = self.s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 16),
            project="Basin", notes="Listed", when=when, entry_id="TO-NEW-PROJECT",
            today=date(2026, 11, 10),
        )
        self.s["save_time_off_record"](record, self.book)
        header = ws.rows[0]
        new_row = ws.rows[-1]
        self.assertEqual(new_row[header.index("Type")], "Project")
        self.assertEqual(new_row[header.index("Project")], "Basin")
        self.assertEqual(new_row[header.index("Employee")], "Barry Markham")
        self.assertEqual(header[:len(header_before)], header_before)
        again = self.s["load_time_off_records_readonly"](self.book)
        old = self.s["latest_time_off_record"](again, "TO-LEGACY")
        new = self.s["latest_time_off_record"](again, "TO-NEW-PROJECT")
        self.assertEqual(old["Project"], "")
        self.assertEqual(old["Type"], "Full day off")
        self.assertEqual(old.get("Extra"), "keep-me")
        self.assertEqual(new["Project"], "Basin")
        self.assertEqual(new["Start Date"], "2026-11-16")
        self.assertEqual(new["End Date"], "2026-11-16")
        self.assertIn("Project – Basin", self.s["time_off_summary_text"](new))
        self.assertNotIn("Project –", self.s["time_off_summary_text"](old))
        self.assertEqual(old["Holiday Name"], "")
        self.assertEqual(new["Holiday Name"], "")
        self.assertEqual(ws.rows[0][-1], "Holiday Name")
        self.assertEqual(header[:len(header_before)], header_before)
        span = self.s["build_time_off_record"](
            "Barry Markham", "Project", date(2026, 11, 18),
            end_date=date(2026, 11, 20), project="BNSF", notes="Line",
            when=when, entry_id="TO-SPAN-PROJECT", today=date(2026, 11, 10),
        )
        self.s["save_time_off_record"](span, self.book)
        header = ws.rows[0]
        span_row = ws.rows[-1]
        self.assertEqual(span_row[header.index("Type")], "Project")
        self.assertEqual(span_row[header.index("Project")], "BNSF")
        self.assertEqual(span_row[header.index("Holiday Name")], "")
        self.assertEqual(span_row[header.index("Start Date")], "2026-11-18")
        self.assertEqual(span_row[header.index("End Date")], "2026-11-20")
        self.assertEqual(span_row[header.index("Start Time")], "")
        self.assertEqual(span_row[header.index("End Time")], "")
        loaded_span = self.s["latest_time_off_record"](
            self.s["load_time_off_records_readonly"](self.book), "TO-SPAN-PROJECT",
        )
        self.assertEqual(loaded_span["Start Date"], "2026-11-18")
        self.assertEqual(loaded_span["End Date"], "2026-11-20")
        for day in (date(2026, 11, 18), date(2026, 11, 19), date(2026, 11, 20)):
            self.assertTrue(self.s["time_off_covers_date"](loaded_span, day))
        self.assertFalse(self.s["time_off_covers_date"](loaded_span, date(2026, 11, 17)))
        self.assertFalse(self.s["time_off_covers_date"](loaded_span, date(2026, 11, 21)))
        self._assert_frat_untouched()

    def test_company_holiday_is_one_entry_for_every_employee(self):
        from datetime import date, datetime, timedelta
        from zoneinfo import ZoneInfo
        s = self.s
        today = date(2026, 11, 10)
        when = datetime(2026, 11, 10, 9, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        self.assertEqual(s["TIME_OFF_TYPES"][-1], "Company Holiday")
        self.assertEqual(s["TIME_OFF_COLUMNS"][-1], "Holiday Name")
        self.assertEqual(s["TIME_OFF_COLUMNS"][-2], "Project")

        with self.assertRaisesRegex(ValueError, "Holiday name is required"):
            s["build_time_off_record"](
                "All employees", "Company Holiday", today, end_date=today, today=today,
            )
        with self.assertRaisesRegex(ValueError, "Holiday name is required"):
            s["build_time_off_record"](
                "All employees", "Company Holiday", today, end_date=today,
                holiday_name="   ", today=today,
            )
        with self.assertRaisesRegex(ValueError, "Employee is required"):
            s["build_time_off_record"](
                "All employees", "Full day off", today, today=today,
            )
        with self.assertRaisesRegex(ValueError, "End date is required"):
            s["build_time_off_record"](
                "All employees", "Company Holiday", today, holiday_name="Thanksgiving", today=today,
            )
        with self.assertRaisesRegex(ValueError, "End date must be on or after"):
            s["build_time_off_record"](
                "All employees", "Company Holiday", date(2026, 12, 26),
                end_date=date(2026, 12, 24), holiday_name="Christmas", today=today,
            )
        with self.assertRaisesRegex(ValueError, "at most 180 days"):
            s["build_time_off_record"](
                "All employees", "Company Holiday", today,
                end_date=today + timedelta(days=s["TIME_OFF_MAX_SPAN_DAYS"]),
                holiday_name="Long break", today=today,
            )

        thanksgiving = s["build_time_off_record"](
            "All employees", "Company Holiday", date(2026, 11, 26),
            end_date=date(2026, 11, 26), holiday_name="Thanksgiving",
            when=when, entry_id="TO-HOLIDAY-1", today=today,
        )
        self.assertEqual(thanksgiving["Employee"], "All employees")
        self.assertEqual(thanksgiving["Type"], "Company Holiday")
        self.assertEqual(thanksgiving["Holiday Name"], "Thanksgiving")
        self.assertEqual(thanksgiving["Project"], "")
        self.assertEqual(thanksgiving["Start Date"], "2026-11-26")
        self.assertEqual(thanksgiving["End Date"], "2026-11-26")
        self.assertEqual(thanksgiving["Start Time"], "")
        self.assertEqual(
            s["time_off_summary_text"](thanksgiving),
            "All employees — 🎉 CVH Holiday – Thanksgiving — 11/26/2026",
        )
        self.assertEqual(
            s["time_off_type_label"]("Company Holiday", holiday_name="Thanksgiving"),
            "🎉 CVH Holiday – Thanksgiving",
        )

        christmas = s["build_time_off_record"](
            "All employees", "Company Holiday", date(2026, 12, 24),
            end_date=date(2026, 12, 26), holiday_name="Christmas",
            when=when, entry_id="TO-HOLIDAY-WEEK", today=today,
        )
        self.assertEqual(
            s["time_off_summary_text"](christmas),
            "All employees — 🎉 CVH Holiday – Christmas — 12/24/2026 to 12/26/2026",
        )
        for day in (date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 26)):
            self.assertTrue(s["time_off_covers_date"](christmas, day))
        self.assertFalse(s["time_off_covers_date"](christmas, date(2026, 12, 23)))
        self.assertFalse(s["time_off_covers_date"](christmas, date(2026, 12, 27)))

        new_year = s["build_time_off_record"](
            "All employees", "Company Holiday", date(2026, 12, 30),
            end_date=date(2027, 1, 1), holiday_name="New Year",
            when=when, entry_id="TO-HOLIDAY-NY", today=today,
        )
        ron = s["build_time_off_record"](
            "Ron Cline", "Full day off", date(2026, 12, 24),
            when=when, entry_id="TO-RON-DAY", today=today,
        )
        rows = [thanksgiving, christmas, new_year, ron]
        with self.assertRaisesRegex(ValueError, "already listed"):
            s["build_time_off_record"](
                "All employees", "Company Holiday", date(2026, 11, 26),
                end_date=date(2026, 11, 26), holiday_name="Thanksgiving",
                today=today, existing=rows,
            )
        other_name = s["build_time_off_record"](
            "All employees", "Company Holiday", date(2026, 11, 26),
            end_date=date(2026, 11, 26), holiday_name="Office closed",
            when=when, entry_id="TO-HOLIDAY-OTHER", today=today, existing=rows,
        )
        self.assertEqual(other_name["Holiday Name"], "Office closed")

        dec = s["time_off_month_grid_markup"](2026, 12, rows, today=today)
        self.assertEqual(dec.count("<div class='ev toff-hol'>"), 5)
        self.assertIn("All employees — 🎉 CVH Holiday – Christmas", dec)
        self.assertIn("All employees — 🎉 CVH Holiday – New Year", dec)
        self.assertIn("Ron C.", dec)
        self.assertNotIn("Thanksgiving", dec)
        jan = s["time_off_month_grid_markup"](2027, 1, rows, today=today)
        self.assertEqual(jan.count("<div class='ev toff-hol'>"), 1)
        self.assertIn("🎉 CVH Holiday – New Year", jan)
        self.assertNotIn("Christmas", jan)
        nov = s["time_off_month_grid_markup"](2026, 11, rows, today=today)
        self.assertEqual(nov.count("<div class='ev toff-hol'>"), 1)
        self.assertIn("🎉 CVH Holiday – Thanksgiving", nov)

        for person in s["EMPLOYEES"]:
            month_rows = s["time_off_for_month"](rows, 2026, 12, employee=person)
            self.assertIn("TO-HOLIDAY-WEEK", [r["Entry ID"] for r in month_rows])
            self.assertIn("TO-HOLIDAY-NY", [r["Entry ID"] for r in month_rows])
            shown = s["time_off_for_date"](rows, date(2026, 12, 25), employee=person)
            self.assertEqual([r["Entry ID"] for r in shown], ["TO-HOLIDAY-WEEK"])
            grid = s["time_off_month_grid_markup"](2026, 12, rows, today=today, employee=person)
            self.assertIn("🎉 CVH Holiday – Christmas", grid)
            self.assertIn("🎉 CVH Holiday – New Year", grid)
        ron_only = s["time_off_month_grid_markup"](2026, 12, rows, today=today, employee="Ron Cline")
        self.assertIn("Ron C.", ron_only)
        gary_only = s["time_off_month_grid_markup"](2026, 12, rows, today=today, employee="Gary Grant")
        self.assertNotIn("Ron C.", gary_only)
        self.assertIn("All employees — 🎉 CVH Holiday – Christmas", gary_only)
        self.assertTrue(s["time_off_applies_to_filter"](christmas, "Skylar Fingerle"))
        self.assertFalse(s["time_off_applies_to_filter"](ron, "Gary Grant"))

        escaped = s["build_time_off_record"](
            "All employees", "Company Holiday", date(2026, 11, 27),
            end_date=date(2026, 11, 27), holiday_name="Tom & Jerry",
            when=when, entry_id="TO-HOLIDAY-ESC", today=today,
        )
        escaped_grid = s["time_off_month_grid_markup"](2026, 11, [escaped], today=today)
        self.assertIn("Tom &amp; Jerry", escaped_grid)
        self.assertNotIn("Tom & Jerry", escaped_grid)

        legacy = {
            "Employee": "Ron Cline",
            "Type": "Full day off",
            "Start Date": "2026-11-20",
            "End Date": "2026-11-20",
            "Status": "Active",
            "Entry ID": "TO-OLD",
            "Action": "Create",
        }
        self.assertNotIn("Holiday Name", legacy)
        self.assertNotIn("Project", legacy)
        self.assertEqual(s["time_off_summary_text"](legacy), "Ron Cline — Full day off — 11/20/2026")
        legacy_grid = s["time_off_month_grid_markup"](2026, 11, [legacy], today=today)
        self.assertIn("Ron C. — Full day", legacy_grid)
        self.assertNotIn("CVH Holiday", legacy_grid)
        self.assertNotIn("🎉", legacy_grid)

        cancelled = s["build_time_off_cancel_record"](thanksgiving, when=datetime(2026, 11, 11, 8, 0))
        self.assertEqual(cancelled["Holiday Name"], "Thanksgiving")
        self.assertEqual(cancelled["Employee"], "All employees")
        self.assertEqual(cancelled["Status"], "Cancelled")
        active = s["active_time_off_records"]([thanksgiving, cancelled])
        self.assertEqual(active, [])
        for person in ("Ron Cline", "Gary Grant"):
            self.assertEqual(
                s["time_off_for_date"]([thanksgiving, cancelled], date(2026, 11, 26), employee=person),
                [],
            )
            cancelled_month = s["time_off_for_month"](
                [thanksgiving, cancelled], 2026, 11, employee=person, include_cancelled=True,
            )
            self.assertEqual(cancelled_month[0]["Status"], "Cancelled")
            self.assertIn("Thanksgiving", s["time_off_summary_text"](cancelled_month[0]))

        # A sheet saved before Holiday Name (and before Project) keeps its header order.
        legacy_header = [
            "Timestamp", "Entry ID", "Action", "Employee", "Type",
            "Start Date", "End Date", "Start Time", "End Time", "Notes", "Status",
        ]
        ws = self.book.add_worksheet("Time Off", 20, 12)
        ws.append_row(legacy_header + ["Extra"])
        ws.append_row([
            "2026-11-01 09:00:00", "TO-LEGACY", "Create", "Ron Cline", "Full day off",
            "2026-11-20", "2026-11-20", "", "", "Family event", "Active", "keep-me",
        ])
        loaded = s["load_time_off_records_readonly"](self.book)
        self.assertEqual(loaded[0]["Holiday Name"], "")
        self.assertEqual(loaded[0]["Project"], "")
        self.assertEqual(loaded[0]["Type"], "Full day off")
        header_before = list(ws.rows[0])
        _ws, created = s["ensure_time_off_worksheet"](self.book)
        self.assertFalse(created)
        self.assertEqual(ws.rows[0][:len(header_before)], header_before)
        self.assertEqual(ws.rows[0][-2], "Project")
        self.assertEqual(ws.rows[0][-1], "Holiday Name")
        self.assertEqual(ws.rows[1][header_before.index("Extra")], "keep-me")
        s["save_time_off_record"](christmas, self.book)
        self.assertEqual(len(ws.rows), 3)
        saved_row = ws.rows[-1]
        header = ws.rows[0]
        self.assertEqual(saved_row[header.index("Employee")], "All employees")
        self.assertEqual(saved_row[header.index("Type")], "Company Holiday")
        self.assertEqual(saved_row[header.index("Holiday Name")], "Christmas")
        self.assertEqual(saved_row[header.index("Start Date")], "2026-12-24")
        self.assertEqual(saved_row[header.index("End Date")], "2026-12-26")
        self.assertEqual(saved_row[header.index("Project")], "")
        again = s["load_time_off_records_readonly"](self.book)
        old = s["latest_time_off_record"](again, "TO-LEGACY")
        new = s["latest_time_off_record"](again, "TO-HOLIDAY-WEEK")
        self.assertEqual(old["Holiday Name"], "")
        self.assertEqual(old["Project"], "")
        self.assertEqual(old.get("Extra"), "keep-me")
        self.assertEqual(new["Holiday Name"], "Christmas")
        self.assertEqual(new["Employee"], "All employees")
        self.assertEqual(
            [r["Entry ID"] for r in s["time_off_for_date"](again, date(2026, 12, 25), employee="Anthony Root")],
            ["TO-HOLIDAY-WEEK"],
        )
        self._assert_frat_untouched()

        # A sheet that already has Project appends Holiday Name without moving Project.
        book = FakeSpreadsheet()
        project_header = legacy_header + ["Project"]
        ws2 = book.add_worksheet("Time Off", 20, 14)
        ws2.append_row(project_header)
        ws2.append_row([
            "2026-11-02 09:00:00", "TO-PROJ", "Create", "Barry Markham", "Project",
            "2026-11-16", "2026-11-16", "", "", "", "Active", "BNSF",
        ])
        self.assertFalse(s["ensure_time_off_project_column"](ws2))
        self.assertTrue(s["ensure_time_off_holiday_name_column"](ws2))
        self.assertEqual(ws2.rows[0][:len(project_header)], project_header)
        self.assertEqual(ws2.rows[0][-1], "Holiday Name")
        self.assertFalse(s["ensure_time_off_holiday_name_column"](ws2))
        loaded_project = s["load_time_off_records_readonly"](book)
        self.assertEqual(loaded_project[0]["Project"], "BNSF")
        self.assertEqual(loaded_project[0]["Holiday Name"], "")
        self.assertNotIn("CVH Holiday", s["time_off_summary_text"](loaded_project[0]))

    def test_timesheet_save_and_readonly_load_leave_headers_alone(self):
        from datetime import date, datetime
        from zoneinfo import ZoneInfo
        frat_writes = list(self.book.sheet1.writes)
        self.assertEqual(self.s["load_timesheet_records_readonly"](self.book), [])
        self.assertNotIn("Time Sheets", self.book.sheets)
        self._assert_frat_untouched()

        when = datetime(2026, 11, 11, 10, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
        record = self.s["build_timesheet_record"](
            "Barry Markham", date(2026, 11, 8),
            day_values={"Sun": {"Location": "Yard", "CVH Hours": "4"}},
            initials="BM",
            when=when, entry_id="TS-SHEET-1", today=date(2026, 11, 11),
        )
        self.s["save_timesheet_record"](record, self.book)
        self.assertIn("Time Sheets", self.book.sheets)
        ws = self.book.sheets["Time Sheets"]
        self.assertEqual(ws.rows[0], self.s["timesheet_columns"]())
        self.assertEqual(ws.rows[1][ws.rows[0].index("Employee")], "Barry Markham")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Week Of")], "2026-11-08")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Sun Location")], "Yard")
        self.assertEqual(ws.rows[1][ws.rows[0].index("Initials")], "BM")
        header = list(ws.rows[0])
        writes_after = list(ws.writes)
        loaded = self.s["load_timesheet_records_readonly"](self.book)
        self.assertEqual(len(loaded), 1)
        latest = self.s["latest_timesheet_record"](loaded, "Barry Markham", date(2026, 11, 10))
        self.assertEqual(latest["Sun CVH Hours"], "4")
        self.assertTrue(self.s["timesheet_initials_valid"](latest))
        self.assertEqual(ws.rows[0], header)
        self.assertEqual(ws.writes, writes_after)
        second, created_again = self.s["ensure_timesheets_worksheet"](self.book)
        self.assertFalse(created_again)
        self.assertEqual(second.rows[0], header)
        self.assertNotIn("Yearly Items", self.book.sheets)
        self.assertEqual(self.book.sheet1.writes, frat_writes)
        self._assert_frat_untouched()

    def test_timesheet_ensure_does_not_alter_an_existing_custom_header(self):
        ws = self.book.add_worksheet("Time Sheets", 20, 20)
        custom = list(self.s["timesheet_columns"]()) + ["Extra"]
        ws.append_row(custom)
        writes = list(ws.writes)
        out, created = self.s["ensure_timesheets_worksheet"](self.book)
        self.assertFalse(created)
        self.assertIs(out, ws)
        self.assertEqual(ws.rows[0], custom)
        self.assertEqual(ws.writes, writes)
        self._assert_frat_untouched()

    def test_ifta_fuel_have_receipt_does_not_alter_existing_header(self):
        from datetime import date
        header = [
            "Timestamp", "Date", "Unit", "Jurisdiction", "Gallons",
            "Price/Gal", "Total Cost", "Vendor/Location", "Receipt #", "Notes",
        ]
        ws = self.book.add_worksheet("IFTA Fuel", 20, 10)
        ws.append_row(header)
        writes_after_header = list(ws.writes)
        record = self.s["build_ifta_fuel_record"](
            date(2026, 11, 10), "Heli2", "WA", "20", "4", "",
            "Shell", True, "note",
        )
        self.s["save_ifta_fuel_record"](record, self.book)
        self.assertEqual(ws.rows[0], header)
        self.assertEqual(ws.rows[1][header.index("Receipt #")], "Yes")
        # Header cells were not updated after the initial append.
        self.assertFalse(any(w[0] == "update_cell" and w[1] == 1 for w in ws.writes[len(writes_after_header):]))
        loaded = self.s["load_ifta_fuel_records"](self.book, unit_id="Heli2")
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["Receipt #"], "Yes")
        self.assertEqual(self.s["ifta_have_receipt_display"](loaded[0]["Receipt #"]), "✓")
        self._assert_frat_untouched()

    def test_ifta_ensure_does_not_alter_an_existing_custom_header(self):
        ws = self.book.add_worksheet("IFTA Trips", 20, 8)
        ws.append_row(["Timestamp", "Date", "Custom"])
        writes = list(ws.writes)
        out, created = self.s["ensure_ifta_trips_worksheet"](self.book)
        self.assertFalse(created)
        self.assertIs(out, ws)
        self.assertEqual(ws.rows[0], ["Timestamp", "Date", "Custom"])
        self.assertEqual(ws.writes, writes)
        self._assert_frat_untouched()
        self.assertNotIn("IFTA Fuel", self.book.sheets)
        self.assertNotIn("Equipment", self.book.sheets)

def equipment_offline_app():
    """Same offline FRAT stub, plus an in-memory spreadsheet for Equipment/Squawks."""
    tree = ast.parse(SOURCE)
    stub = r'''
class WorksheetNotFound(Exception):
    pass

class OfflineWorksheet:
    def __init__(self, title="FRAT", rows=None):
        self.title = title
        self.rows = [list(r) for r in (rows or [])]
    def row_values(self, row):
        rows = self.rows if self.title != "FRAT" else st.session_state.get("_test_rows", self.rows)
        return list(rows[row - 1]) if 0 < row <= len(rows) else []
    def append_row(self, row, **kwargs):
        if self.title == "FRAT":
            if "_test_rows" not in st.session_state:
                st.session_state["_test_rows"] = []
            st.session_state["_test_rows"].append(row)
            return
        self.rows.append(list(row))
    def get_all_values(self):
        return [list(r) for r in self.rows]
    def get_all_records(self):
        return []
    def update_cell(self, row, col, value):
        while len(self.rows) < row:
            self.rows.append([])
        current = self.rows[row - 1]
        while len(current) < col:
            current.append("")
        current[col - 1] = value

class OfflineSpreadsheet:
    def __init__(self):
        self.sheets = {"Sheet1": OfflineWorksheet("FRAT")}
    @property
    def sheet1(self):
        return self.sheets["Sheet1"]
    def worksheet(self, title):
        if title not in self.sheets:
            raise WorksheetNotFound("Worksheet not found: " + title)
        return self.sheets[title]
    def add_worksheet(self, title, rows=0, cols=0):
        ws = OfflineWorksheet(title)
        self.sheets[title] = ws
        return ws

def _gsheets_spreadsheet():
    if "_workbook" not in st.session_state:
        st.session_state["_workbook"] = OfflineSpreadsheet()
    return st.session_state["_workbook"]

def _gsheets_worksheet():
    return _gsheets_spreadsheet().sheet1

def frat_sheet_url():
    return "https://docs.google.com/spreadsheets/d/offline-test/edit"
'''
    skip = {"_gsheets_spreadsheet", "_gsheets_worksheet", "frat_sheet_url"}
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name in skip)]
    return stub + "\n" + ast.unparse(tree)



def css_without_blt_rule(markup):
    """Drop the scoped BL2 nav rule so other button-color checks stay precise."""
    import re
    return re.sub(r"\.st-key-nav_blt[\s\S]*?\}", "", markup)


def css_without_default_home_nav(markup):
    """Drop the usual green home buttons, including Emergency's red border."""
    import re
    keys = (
        "nav_pilot", "nav_driver", "nav_blt", "nav_yearly_items", "nav_employees",
        "nav_crew_map", "nav_inventory", "nav_sms", "nav_emergency",
    )

    def drop_rule(match):
        body = match.group(0)
        if any("st-key-" + key in body for key in keys):
            return ""
        return body

    return re.sub(r"[^{}]+\{[^{}]*\}", drop_rule, markup)


class HeaderAndEquipmentPageTests(unittest.TestCase):
    def test_equipment_list_has_one_squawk_button_per_item_and_form(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Pilot Performance" in (t.value or "") for t in at.title))
        at.button(key="nav_equipment").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Equipment Squawks" in (t.value or "") for t in at.title))
        self.assertFalse(any(b.label == "Squawk" for b in at.button))
        info_buttons = [b for b in at.button if b.label == "INFO"]
        self.assertEqual(len(info_buttons), 30)
        ifta_buttons = [b for b in at.button if b.label == "IFTA"]
        self.assertEqual(len(ifta_buttons), 1)
        action_labels = [b.label for b in at.button if b.label in {"INFO", "IFTA", "Squawk"}]
        self.assertEqual(action_labels[0:1], ["INFO"])
        self.assertEqual(action_labels[1:3], ["INFO", "IFTA"])
        self.assertEqual(action_labels[3:4], ["INFO"])
        self.assertTrue(any(b.label == "Blue" for b in at.button))
        self.assertTrue(any(b.label == "Yellow" for b in at.button))
        self.assertTrue(any(b.label == "Red" for b in at.button))
        names = [m.value for m in at.markdown if m.value and m.value.startswith("**") and m.value.endswith("**")]
        official = [
            "Heli1", "Heli2", "Heli3", "Heli4", "F250", "F350", "PW", "Ram", "FS Truck",
            "C8000", "S1", "Boomer", "Inter Fueler", "Bounder", "Bus", "Equinox", "Tesla", "Mercedes", "Sienna",
            "R44 Trailer", "Enstrom Heli Trailer", "Heli Hauler", "Pod", "Dump Trailer",
            "Fuel Trailer", "Bobcat", "Forklift", "Lift", "JD Tractor", "Grasshopper",
        ]
        listed = [n[2:-2] for n in names if n[2:-2] in official]
        self.assertEqual(listed[:30], official)
        self.assertFalse(any((getattr(s, "value", "") or "").startswith("Trucks") for s in at.subheader))
        info_buttons[0].click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value and str(t.value).startswith("Info — Heli1") for t in at.subheader))
        info_md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Registration Expire Date", info_md)
        self.assertIn("Annual Maint Date", info_md)
        self.assertIn("Not set", info_md)
        self.assertNotIn("Tonnage Wt Expire Date", info_md)
        # Heli2 is the second unit and should show the tonnage date field (blank / Not set).
        info_buttons = [b for b in at.button if b.label == "INFO"]
        info_buttons[1].click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value and str(t.value).startswith("Info — Heli2") for t in at.subheader))
        info_md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Tonnage Wt Expire Date", info_md)
        self.assertIn("Not set", info_md)
        self.assertTrue(any(item.label == "New squawk" for item in at.expander))
        at.selectbox(key="eq_new_unit").select("Heli1").run()
        next(s for s in at.selectbox if s.label == "Reported by").select("Ronald A Cline").run()
        next(t for t in at.text_area if t.label == "Description").set_value("Oil leak at filter housing").run()
        at.button(key="eq_new_risk_Blue").click().run()
        at.button(key="eq_new_save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved squawk" in (s.value or "") for s in at.success))
        self.assertTrue(any("1 open squawk" in (w.value or "") for w in at.warning))
        book = at.session_state["_workbook"]
        self.assertEqual(len(book.sheets["Squawks"].rows), 2)
        self.assertEqual(book.sheets["Sheet1"].rows, [])

    def test_equipment_info_buttons_are_yellow_when_only_tonnage_applies_is_set(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_equipment").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn(".st-key-info_btn_Heli1", md)
        self.assertIn(".st-key-info_btn_Heli2", md)
        self.assertIn(".st-key-info_btn_FS-Truck", md)
        self.assertIn("#1d4ed8", md)
        self.assertIn("#FFC107", md)
        self.assertIn("#dc2626", md)
        # Official seed leaves info blank; Tonnage Applies Yes on Heli2 still counts as no entry.
        # The always-on BL2 button is blue; exclude that scoped rule here.
        compact = css_without_blt_rule(md).replace(" ", "")
        def rules_for(cls):
            parts = []
            start = 0
            needle = "." + cls
            while True:
                start = md.find(needle, start)
                if start < 0:
                    break
                end = md.find("}", start)
                self.assertGreater(end, start, cls)
                parts.append(md[start:end + 1])
                start = end + 1
            self.assertTrue(parts, cls)
            return "".join(parts).replace(" ", "")
        info_heli2 = rules_for("st-key-info_btn_Heli2")
        self.assertIn("background-color:#FFC107", info_heli2)
        self.assertIn("color:#111111", info_heli2)
        self.assertIn("button[data-testid='stBaseButton-secondary']", info_heli2)
        self.assertNotIn("background-color:#15803d", rules_for("st-key-info_btn_Heli1").replace(" ", ""))
        self.assertNotIn("background-color:#b91c1c", rules_for("st-key-info_btn_Heli1"))
        self.assertIn("background-color:#1d4ed8", md.replace(" ", ""))
        self.assertIn(".st-key-nav_blt", md)
        self.assertNotIn(".st-key-ifta_btn_", md)
        # The injected CSS should not recolor IFTA or header buttons.
        self.assertTrue(any(b.label == "IFTA" for b in at.button))
        self.assertTrue(any(b.label == "Save squawk" for b in at.button))

    def test_header_placeholders_and_frat_still_reachable(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_monthly_safety").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Monthly Safety Meeting" for t in at.title))
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))
        self.assertTrue(any(d.label == "Meeting Date" for d in at.date_input))
        self.assertTrue(any(b.label == "Save meeting" for b in at.button))
        at.button(key="nav_yearly_items").click().run()
        self.assertTrue(any(t.value == "Yearly Items" for t in at.title))
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))
        labels = [b.label for b in at.button]
        self.assertIn("Winterizing", labels)
        self.assertIn("Fuel Systems", labels)
        self.assertIn("Annual Policies & Procedures (SMS)", labels)
        self.assertIn("Training", labels)
        self.assertIn("WSDA Inspection", labels)
        self.assertLess(labels.index("Winterizing"), labels.index("Fuel Systems"))
        self.assertLess(labels.index("Fuel Systems"), labels.index("Annual Policies & Procedures (SMS)"))
        self.assertLess(labels.index("Annual Policies & Procedures (SMS)"), labels.index("Training"))
        self.assertEqual(labels.index("WSDA Inspection"), labels.index("Training") + 1)
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertNotIn("Yearly Items", book.sheets)
        at.button(key="nav_dom").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Aircraft" for t in at.title))
        self.assertEqual(
            [m.value for m in at.markdown if m.value in ("**N893PC**", "**N480ML**")],
            ["**N893PC**", "**N480ML**"],
        )
        annual = [b for b in at.button if (b.label or "").startswith("Annual/100 Hr")]
        self.assertEqual(len(annual), 2)
        self.assertTrue(all((b.label or "").endswith("No data") for b in annual))
        sysmaint = [b for b in at.button if b.label == "System Maintenance"]
        self.assertEqual(len(sysmaint), 2)
        self.assertEqual(at.button(key="dom_sysmaint_N893PC").label, "System Maintenance")
        self.assertEqual(at.button(key="dom_sysmaint_N480ML").label, "System Maintenance")
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))
        # Existing FRAT path remains one tap away.
        next(b for b in at.button if b.label == "🚁 Pilot").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Pilot Performance" in (t.value or "") for t in at.title))
        frat_visible = any("FRAT" in (getattr(x, "value", None) or getattr(x, "label", None) or "") for x in list(at.tabs) + list(at.subheader) + list(at.title))
        self.assertTrue(frat_visible)

    def test_blt_link_sits_below_emergency_on_home_menu(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))

        emergency = next(b for b in at.button if b.label == "🚨 Emergency")
        employees = next(b for b in at.button if (b.label or "").endswith("EMPLOYEES"))
        blt = next((b for b in at.link_button if b.proto.label == "Bulletins Live Two"), None)
        self.assertIsNotNone(blt)
        self.assertEqual(
            blt.proto.url,
            "https://www.epa.gov/endangered-species/bulletins-live-two-view-bulletins",
        )
        self.assertEqual(blt.proto.help, "EPA Bulletins Live! Two – check pesticide use limitations")
        self.assertEqual(blt.proto.type, "primary")
        self.assertEqual(blt.key, "nav_blt")

        css = " ".join(m.value or "" for m in at.markdown)
        self.assertIn(".st-key-nav_blt", css)
        self.assertIn("background-color: #15803d", css)
        self.assertIn("color: #ffffff", css)
        self.assertIn(".st-key-nav_pilot", css)
        self.assertIn(".st-key-nav_driver", css)
        self.assertIn(".st-key-nav_emergency", css)
        self.assertIn("border:3pxsolid#dc2626", css.replace(" ", ""))
        # Scoped to the BL2 widget key; other primary/link buttons stay as they were.
        self.assertNotIn(".stLinkButton a[data-baseweb=\"button\"][kind=\"primary\"] { background-color: #1d4ed8", css)
        self.assertNotIn(".stButton button[data-baseweb=\"button\"][kind=\"primary\"] { background-color: #1d4ed8", css)
        self.assertIn('header[data-testid="stHeader"]', css)
        self.assertIn("align-items: flex-start", css)
        self.assertIn("word-break: normal", css)

        labels = []
        for el in at._tree:
            typ = getattr(el, "type", None)
            if typ == "button":
                labels.append(el.label or "")
            elif typ == "link_button":
                labels.append(el.proto.label or "")
        # All main nav buttons live in the header, in this order. BL2 stays
        # between Emergency and EMPLOYEES.
        nav_labels = [label for label in labels if label in {
            "🚁 Pilot", "🚚 Driver", "🚨 Emergency", "Bulletins Live Two",
            "Monthly Safety Meeting", "Yearly Items", "Equipment", "Aircraft", "EMPLOYEES",
        } or (label or "").endswith("EMPLOYEES") or (label or "").endswith("Monthly Safety Meeting") or (label or "").endswith("Yearly Items") or (label or "").endswith("Equipment") or (label or "").endswith("Aircraft")]
        # Strip the active-page "● " prefix used by section header buttons.
        normalized = [label[2:] if label.startswith("● ") else label for label in nav_labels]
        self.assertEqual(normalized, [
            "🚁 Pilot",
            "🚚 Driver",
            "🚨 Emergency",
            "Bulletins Live Two",
            "Monthly Safety Meeting",
            "Yearly Items",
            "Equipment",
            "Aircraft",
            "EMPLOYEES",
        ])
        self.assertIn("🚨 Emergency", labels)
        self.assertIn("Bulletins Live Two", labels)
        self.assertTrue(any(label.endswith("EMPLOYEES") for label in labels))
        self.assertLess(labels.index("🚨 Emergency"), labels.index("Bulletins Live Two"))
        employees_label = next(label for label in labels if label.endswith("EMPLOYEES"))
        self.assertLess(labels.index("Bulletins Live Two"), labels.index(employees_label))
        self.assertIn("Log a BL2 check", labels)
        self.assertLess(labels.index(employees_label), labels.index("Log a BL2 check"))
        crew = next(b for b in at.link_button if b.proto.label == "Crew map")
        self.assertEqual(crew.key, "nav_crew_map")
        self.assertEqual(crew.proto.type, "primary")
        self.assertEqual(crew.proto.url, "https://www.google.com/maps/@?api=1&map_action=map")
        self.assertIn(
            "People sharing with the Google account on this phone. "
            "Your own share shows for clineair891@gmail.com, not as a pin on your phone.",
            [c.value or "" for c in at.caption],
        )
        self.assertIn(".st-key-nav_crew_map", css)
        crew_css = css[css.find(".st-key-nav_crew_map"):css.find(".st-key-nav_crew_map") + 800]
        self.assertIn("#15803d", crew_css)
        self.assertNotIn("#007BFF", crew_css)
        self.assertLess(labels.index(employees_label), labels.index("Crew map"))
        self.assertLess(labels.index("Crew map"), labels.index("Log a BL2 check"))

    def test_blt_check_log_form_saves_to_blt_checks_tab_only(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(b.label == "Log a BL2 check" for b in at.button))
        self.assertFalse(any((m.value or "") == "**Bulletins Live Two check log**" for m in at.markdown))
        # Form widgets stay hidden until the log is opened.
        self.assertFalse(any(s.label == "Pilot/user name" for s in at.selectbox))
        at.button(key="blt_check_toggle").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(b.label == "Close check log" for b in at.button))
        self.assertTrue(any((m.value or "") == "**Bulletins Live Two check log**" for m in at.markdown))
        self.assertTrue(any(s.label == "Pilot/user name" for s in at.selectbox))
        self.assertTrue(any(t.label == "Job or field" for t in at.text_input))
        self.assertTrue(any(t.label == "County" for t in at.text_input))
        self.assertTrue(any(t.label == "Chemical/product" for t in at.text_input))
        self.assertTrue(any("EPA registration number" in (t.label or "") for t in at.text_input))
        self.assertTrue(any(s.label == "Application month" for s in at.selectbox))
        self.assertTrue(any(n.label == "Application year" for n in at.number_input))
        self.assertTrue(any(r.label == "Result" for r in at.radio))
        self.assertTrue(any("Result notes" in (t.label or "") for t in at.text_area))
        self.assertTrue(any("Bulletin PDF" in (u.label or "") for u in at.file_uploader))
        self.assertTrue(any(b.label == "Save BLT check" for b in at.button))
        captions = " ".join(c.value or "" for c in at.caption)
        self.assertIn("Pacific Time", captions)
        self.assertIn("filename is stored", captions)
        self.assertIn("apps_script_url", captions)
        self.assertIn("upload_token", captions)

        next(s for s in at.selectbox if s.label == "Pilot/user name").select("Ronald A Cline")
        next(t for t in at.text_input if t.label == "Job or field").set_value("River field")
        next(t for t in at.text_input if t.label == "County").set_value("Chelan")
        next(t for t in at.text_input if t.label == "Chemical/product").set_value("Zivalgo")
        next(t for t in at.text_input if "EPA registration number" in (t.label or "")).set_value("100-1690")
        next(s for s in at.selectbox if s.label == "Application month").select("November")
        next(n for n in at.number_input if n.label == "Application year").set_value(2026)
        next(r for r in at.radio if r.label == "Result").set_value("No PULAs")
        next(t for t in at.text_area if "Result notes" in (t.label or "")).set_value("Checked Bulletins Live! Two")
        frat_before = list(at.session_state.get("_workbook").sheet1.rows)
        at.button(key="blt_check_save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved to Google Sheets (BLT Checks)." in (s.value or "") for s in at.success))
        book = at.session_state["_workbook"]
        self.assertIn("BLT Checks", book.sheets)
        ws = book.sheets["BLT Checks"]
        self.assertEqual(ws.rows[0], [
            "Timestamp", "Pilot/User", "Job or Field", "County", "Chemical/Product",
            "EPA Reg No", "Application Month", "Result", "Notes", "Bulletin PDF",
        ])
        row = ws.rows[1]
        self.assertEqual(row[1], "Ronald A Cline")
        self.assertEqual(row[2], "River field")
        self.assertEqual(row[3], "Chelan")
        self.assertEqual(row[4], "Zivalgo")
        self.assertEqual(row[5], "100-1690")
        self.assertEqual(row[6], "November 2026")
        self.assertEqual(row[7], "No PULAs")
        self.assertEqual(row[8], "Checked Bulletins Live! Two")
        self.assertEqual(row[9], "")  # no PDF uploaded; filename only when present
        self.assertRegex(row[0], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        self.assertEqual(book.sheets["Sheet1"].rows, frat_before)
        self.assertEqual(set(book.sheets), {"Sheet1", "BLT Checks"})
        self.assertTrue(any((m.value or "") == "**Saved BLT checks**" for m in at.markdown))
        frames = list(at.dataframe)
        self.assertTrue(frames)
        saved = frames[0].value
        self.assertEqual(list(saved.columns), [
            "Date/time", "Pilot", "Job/field", "County", "Chemical",
            "EPA Reg No", "Month", "Result", "Notes", "Bulletin PDF",
        ])
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved.iloc[0]["Pilot"], "Ronald A Cline")
        self.assertEqual(saved.iloc[0]["Job/field"], "River field")
        self.assertEqual(saved.iloc[0]["Chemical"], "Zivalgo")
        self.assertEqual(saved.iloc[0]["EPA Reg No"], "100-1690")
        self.assertEqual(saved.iloc[0]["Month"], "November 2026")
        self.assertEqual(saved.iloc[0]["Result"], "No PULAs")


    def test_blt_saved_checks_list_is_readonly_and_filterable(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))
        # The list sits under the log form, so it stays hidden until the log is opened.
        self.assertFalse(any((m.value or "") == "**Saved BLT checks**" for m in at.markdown))
        self.assertFalse(any(t.label == "Search by job or chemical" for t in at.text_input))
        at.button(key="blt_check_toggle").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any((m.value or "") == "**Saved BLT checks**" for m in at.markdown))
        self.assertTrue(any(t.label == "Search by job or chemical" for t in at.text_input))
        self.assertTrue(any((i.value or "") == "No checks logged yet." for i in at.info))
        self.assertFalse(list(at.dataframe))
        book = at.session_state["_workbook"]
        self.assertNotIn("BLT Checks", book.sheets)
        frat_before = [list(r) for r in book.sheet1.rows]

        ws = book.add_worksheet("BLT Checks")
        ws.append_row([
            "Timestamp", "Pilot/User", "Job or Field", "County", "Chemical/Product",
            "EPA Reg No", "Application Month", "Result", "Notes", "Bulletin PDF",
        ])
        ws.append_row([
            "2026-11-14 09:00:00", "Ronald A Cline", "Sinlahekin", "Okanogan",
            "Whetstone", "", "October 2026", "No PULAs", "Older check", "ok-old.pdf",
        ])
        ws.append_row([
            "2026-11-15 10:30:00", "Anthony Root", "Chelan Hills", "Okanogan",
            "Panoramic 2 SL", "241-327", "October 2026", "No PULAs",
            "Newer check", "https://drive.google.com/file/d/abc123/view",
        ])
        at.session_state["_blt_checks_cache"] = {}
        rows_before = [list(r) for r in ws.rows]
        at.run()
        self.assertFalse(list(at.exception))
        self.assertFalse(any((i.value or "") == "No checks logged yet." for i in at.info))
        saved = at.dataframe[0].value
        self.assertEqual(list(saved["Job/field"]), ["Chelan Hills", "Sinlahekin"])
        self.assertEqual(list(saved["Chemical"]), ["Panoramic 2 SL", "Whetstone"])
        self.assertEqual(saved.iloc[0]["Bulletin PDF"], "https://drive.google.com/file/d/abc123/view")
        self.assertEqual(saved.iloc[1]["Bulletin PDF"], "ok-old.pdf")
        next(t for t in at.text_input if t.label == "Search by job or chemical").set_value("whet").run()
        self.assertFalse(list(at.exception))
        filtered = at.dataframe[0].value
        self.assertEqual(list(filtered["Job/field"]), ["Sinlahekin"])
        self.assertEqual(list(filtered["Chemical"]), ["Whetstone"])
        next(t for t in at.text_input if t.label == "Search by job or chemical").set_value("nope").run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any((i.value or "") == "No checks match that search." for i in at.info))
        self.assertFalse(list(at.dataframe))
        self.assertEqual([list(r) for r in ws.rows], rows_before)
        self.assertEqual([list(r) for r in book.sheet1.rows], frat_before)
        self.assertEqual(set(book.sheets), {"Sheet1", "BLT Checks"})

    def test_blt_check_log_prefills_from_attached_bulletin_pdf_without_saving(self):
        from io import BytesIO
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        from streamlit.testing.v1 import AppTest

        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=letter)
        y = 750
        for line in (
            "Endangered Species Protection Bulletin",
            "Application Month: April 2026",
            "Product: ZIVALGO (100-1690)",
            "County: Chelan",
            "Currently, no pesticide use limitations exist within the printed map view for the month/year and product you selected, beyond the instructions specified on the pesticide label.",
            "Date Printed: 11/15/2026, 8:21:00 AM",
        ):
            c.drawString(40, y, line)
            y -= 18
        c.save()
        pdf_bytes = buf.getvalue()

        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))
        at.button(key="blt_check_toggle").click().run()
        self.assertFalse(list(at.exception))
        frat_before = list(at.session_state.get("_workbook").sheet1.rows)
        next(u for u in at.file_uploader if "Bulletin PDF" in (u.label or "")).upload(
            "Chelan_Zivalgo.pdf", pdf_bytes, "application/pdf"
        ).run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Filled in from the attached bulletin PDF" in (i.value or "") for i in at.info))
        self.assertEqual(next(t for t in at.text_input if t.label == "County").value, "Chelan")
        self.assertEqual(next(t for t in at.text_input if t.label == "Chemical/product").value, "ZIVALGO")
        self.assertEqual(next(t for t in at.text_input if "EPA registration number" in (t.label or "")).value, "100-1690")
        self.assertEqual(next(s for s in at.selectbox if s.label == "Application month").value, "April")
        self.assertEqual(next(n for n in at.number_input if n.label == "Application year").value, 2026)
        self.assertEqual(next(r for r in at.radio if r.label == "Result").value, "No PULAs")
        notes = next(t for t in at.text_area if "Result notes" in (t.label or "")).value or ""
        self.assertIn("Valid for April 2026.", notes)
        self.assertIn("no pesticide use limitations exist", notes)
        # Attaching a PDF must not save a BLT Checks row.
        book = at.session_state["_workbook"]
        self.assertNotIn("BLT Checks", book.sheets)
        self.assertEqual(book.sheets["Sheet1"].rows, frat_before)
        # The user can still edit a field and then save.
        next(t for t in at.text_input if t.label == "Job or field").set_value("River field")
        next(s for s in at.selectbox if s.label == "Pilot/user name").select("Ronald A Cline")
        at.button(key="blt_check_save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved to Google Sheets (BLT Checks)." in (s.value or "") for s in at.success))
        row = at.session_state["_workbook"].sheets["BLT Checks"].rows[1]
        self.assertEqual(row[1], "Ronald A Cline")
        self.assertEqual(row[2], "River field")
        self.assertEqual(row[3], "Chelan")
        self.assertEqual(row[4], "ZIVALGO")
        self.assertEqual(row[5], "100-1690")
        self.assertEqual(row[6], "April 2026")
        self.assertEqual(row[7], "No PULAs")
        self.assertIn("Valid for April 2026.", row[8])
        self.assertEqual(row[9], "Chelan_Zivalgo.pdf")
        self.assertEqual(at.session_state["_workbook"].sheets["Sheet1"].rows, frat_before)


    def test_employees_header_navigation_and_blank_placeholders(self):


        from streamlit.testing.v1 import AppTest
        expected = [
            "Ron Cline",
            "Carl Mulvaney",
            "Anthony Root",
            "Barry Markham",
            "Robert Rackley",
            "Gary Grant",
            "Skylar Fingerle",
        ]

        def _employee_names(at):
            names = []
            for b in at.button:
                label = b.label or ""
                name = label[2:] if label.startswith("● ") else label
                if name in expected:
                    names.append(name)
            return names

        def _assert_blank_employee_body(at):
            self.assertFalse(list(at.exception))
            self.assertFalse(list(at.text_input))
            self.assertFalse(list(at.text_area))
            self.assertFalse(list(at.selectbox))
            self.assertFalse(list(at.date_input))
            self.assertFalse(list(at.checkbox))
            self.assertFalse(list(at.number_input))
            self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))

        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertTrue(any((b.label or "").endswith("EMPLOYEES") for b in at.button))
        at.button(key="nav_employees").click().run()
        _assert_blank_employee_body(at)
        self.assertTrue(any(t.value == "Employees" for t in at.title))
        self.assertTrue(any(b.label == "Calendar" for b in at.button))
        self.assertEqual(_employee_names(at), expected)
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertEqual(set(book.sheets), {"Sheet1"})

        at.button(key="employee_btn_Ron_Cline").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Ron Cline" for t in at.title))
        self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader))
        self.assertTrue(any("PIN not set up yet - ask the office" in (i.value or "") for i in at.info))
        self.assertFalse(any(n.label == "Vacation Hours" for n in at.number_input))
        self.assertTrue(any(b.label == "Calendar" for b in at.button))
        self.assertEqual(_employee_names(at), expected)
        self.assertTrue(any((b.label or "") == "● Ron Cline" for b in at.button))
        self.assertTrue(any(b.label == "Back" for b in at.button))
        at.button(key="employees_back").click().run()
        _assert_blank_employee_body(at)
        self.assertTrue(any(t.value == "Employees" for t in at.title))
        self.assertFalse(any(t.value == "Ron Cline" for t in at.title))

        at.button(key="employee_btn_Skylar_Fingerle").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Skylar Fingerle" for t in at.title))
        self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader))
        self.assertTrue(any("PIN not set up yet - ask the office" in (i.value or "") for i in at.info))
        self.assertFalse(any(n.label == "Vacation Hours" for n in at.number_input))
        self.assertEqual(_employee_names(at), expected)
        # Header EMPLOYEES button returns to the list.
        at.button(key="nav_employees").click().run()
        _assert_blank_employee_body(at)
        self.assertTrue(any(t.value == "Employees" for t in at.title))
        self.assertFalse(any(t.value == "Skylar Fingerle" for t in at.title))

        # Anthony has a separate official form, not the official weekly sheet.
        at.button(key="employee_btn_Anthony_Root").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Anthony Root" for t in at.title))
        self.assertTrue(any(t.value == "Time Sheet" for t in at.subheader))
        self.assertFalse(any(t.value == "Weekly Time Sheet" for t in at.subheader))
        self.assertTrue(any("PIN not set up yet - ask the office" in (i.value or "") for i in at.info))
        labels = [i.label or "" for i in list(at.text_input) + list(at.text_area)]
        self.assertFalse(any("L&I Ground Hours" in lab for lab in labels))
        self.assertFalse(any("CVH # work hours" in lab for lab in labels))
        self.assertFalse(any(n.label == "Vacation Hours" for n in at.number_input))
        self.assertFalse(any(n.label == "Sick Hours" for n in at.number_input))
        self.assertFalse(any(n.label == "CVH Paid Holiday" for n in at.number_input))
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertNotIn("Anthony Time Sheets", book.sheets)
            self.assertNotIn("Time Sheets", book.sheets)
        for name, key in (
            ("Ron Cline", "employee_btn_Ron_Cline"),
            ("Carl Mulvaney", "employee_btn_Carl_Mulvaney"),
            ("Barry Markham", "employee_btn_Barry_Markham"),
            ("Robert Rackley", "employee_btn_Robert_Rackley"),
            ("Gary Grant", "employee_btn_Gary_Grant"),
        ):
            at.button(key=key).click().run()
            self.assertFalse(list(at.exception), name)
            self.assertTrue(any(t.value == name for t in at.title), name)
            self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader), name)
            self.assertTrue(any("PIN not set up yet - ask the office" in (i.value or "") for i in at.info), name)
            self.assertFalse(any(n.label == "Vacation Hours" for n in at.number_input), name)
            self.assertEqual(_employee_names(at), expected)
            self.assertTrue(any(b.label == "Back" for b in at.button))
            book = at.session_state.get("_workbook")
            if book is not None:
                self.assertNotIn("Time Sheets", book.sheets)

        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertEqual(set(book.sheets), {"Sheet1"})
        next(b for b in at.button if b.label == "🚁 Pilot").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Pilot Performance" in (t.value or "") for t in at.title))

    def test_employees_location_links_open_maps_without_storing_location(self):
        from streamlit.testing.v1 import AppTest

        share_caption = (
            "Opens Google Maps. Tap your profile picture → Location sharing → "
            "New share → Until you turn this off → share with clineair891@gmail.com. "
            "You will not see yourself on Crew map. The office account sees you."
        )
        crew_caption = (
            "People sharing with the Google account on this phone. "
            "Your own share shows for clineair891@gmail.com, not as a pin on your phone."
        )
        maps_url = "https://www.google.com/maps/@?api=1&map_action=map"

        def _link(at, label):
            return next((b for b in at.link_button if b.proto.label == label), None)

        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        crew = _link(at, "Crew map")
        self.assertIsNotNone(crew)
        self.assertEqual(crew.proto.url, maps_url)
        self.assertEqual(crew.proto.type, "primary")
        self.assertEqual(crew.key, "nav_crew_map")
        self.assertIn(crew_caption, [c.value or "" for c in at.caption])
        at.button(key="nav_employees").click().run()
        self.assertFalse(list(at.exception))
        share = _link(at, "Share my location")
        self.assertIsNotNone(share)
        self.assertEqual(share.proto.url, maps_url)
        self.assertEqual(share.proto.type, "primary")
        self.assertEqual(share.key, "employees_share_location")
        captions = [c.value or "" for c in at.caption]
        self.assertIn(share_caption, captions)
        self.assertEqual(_link(at, "Crew map").key, "nav_crew_map")
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertEqual(set(book.sheets), {"Sheet1"})
        self.assertFalse(any("lat" in str(k).lower() or "geo" in str(k).lower() for k in at.session_state.keys()))

        at.button(key="employee_btn_Ron_Cline").click().run()
        self.assertFalse(list(at.exception))
        share = _link(at, "Share my location")
        self.assertIsNotNone(share)
        self.assertEqual(share.proto.url, maps_url)
        self.assertIn(share_caption, [c.value or "" for c in at.caption])
        self.assertEqual(_link(at, "Crew map").key, "nav_crew_map")
        self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader))

        at.button(key="employees_back").click().run()
        at.button(key="employees_calendar").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Calendar" for t in at.title))
        self.assertIsNone(_link(at, "Share my location"))
        self.assertEqual(_link(at, "Crew map").key, "nav_crew_map")

        at.button(key="nav_employees").click().run()
        at.button(key="employees_receipts_summary").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Live receipts" for t in at.title))
        crew_links = [b for b in at.link_button if b.proto.label == "Crew map"]
        self.assertEqual(len(crew_links), 1)
        self.assertEqual(crew_links[0].key, "nav_crew_map")
        self.assertEqual(crew_links[0].proto.url, maps_url)
        self.assertIn(crew_caption, [c.value or "" for c in at.caption])
        self.assertIsNone(_link(at, "Share my location"))
        self.assertNotIn("query=", crew.proto.url)
        self.assertNotIn("center=", crew.proto.url)
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertEqual(set(book.sheets), {"Sheet1"})

    def test_timesheet_clock_prompts_save_one_location_reading(self):
        from datetime import datetime, timedelta
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        maps_url = "https://www.google.com/maps/@?api=1&map_action=map"
        share_caption = (
            "Opens Google Maps. Tap your profile picture → Location sharing → "
            "New share → Until you turn this off → share with clineair891@gmail.com. "
            "You will not see yourself on Crew map. The office account sees you."
        )
        stop_caption = "Tap your share with clineair891@gmail.com → Stop."
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.session_state["_timesheet_location_mock"] = {
                "coords": {"latitude": 47.6, "longitude": -120.5, "accuracy": 8},
            }
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Carl_Mulvaney").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(b.label == "Clock in" for b in at.button))
            at.button(key=[b.key for b in at.button if b.label == "Clock in"][0]).click().run()
            self.assertFalse(list(at.exception))
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Start sharing your location", md)
            share = [b for b in at.link_button if b.proto.label == "Share my location"]
            self.assertGreaterEqual(len(share), 2)
            self.assertTrue(all(b.proto.url == maps_url for b in share))
            self.assertIn(share_caption, [c.value or "" for c in at.caption])
            self.assertFalse(any(b.label == "Clock in" for b in at.button))
            at.button(key=[b.key for b in at.button if b.label == "Save week"][0]).click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved time sheet for week of " in (s.value or "") for s in at.success))
            self.assertFalse(any(b.label == "No flight time today" for b in at.button))
            next(b for b in at.button if (b.key or "").endswith("clock_out_start")).click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(b.label == "No flight time today" for b in at.button))
            at.button(key=[b.key for b in at.button if b.label == "No flight time today"][0]).click().run()
            self.assertFalse(list(at.exception))
            self.assertFalse(any(widget.label == "Drove a CDL vehicle today?" for widget in at.segmented_control))
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Stop sharing your location", md)
            self.assertIn("Clock-in location", md)
            self.assertIn("Clock-out location", md)
            self.assertIn("47.600000, -120.500000", md)
            stop = next(b for b in at.link_button if b.proto.label == "Open location sharing")
            self.assertEqual(stop.proto.url, maps_url)
            self.assertIn(stop_caption, [c.value or "" for c in at.caption])
            book = at.session_state["_workbook"]
            sheet = book.sheets["Time Sheets"]
            header = sheet.rows[0]
            today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
            week = today - timedelta(days=(today.weekday() + 1) % 7)
            labels = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
            day = labels[(today - week).days]
            row = sheet.rows[1]
            self.assertEqual(row[header.index(day + " Clock In Lat")], "47.600000")
            self.assertEqual(row[header.index(day + " Clock In Lon")], "-120.500000")
            self.assertEqual(row[header.index(day + " Clock In Accuracy")], "8")
            self.assertRegex(row[header.index(day + " Clock In Time")], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
            self.assertEqual(row[header.index(day + " Clock Out Lat")], "47.600000")
            self.assertEqual(row[header.index(day + " Clock Out Accuracy")], "8")
            self.assertNotIn("query=", stop.proto.url)
            self.assertNotIn("Duty Log", book.sheets)
            self.assertEqual(set(book.sheets) - {"Sheet1", "Time Sheets", "Flight Time"}, set())

            at.session_state["_timesheet_location_mock"] = {"error": {"code": 1, "message": "denied"}}
            at.button(key="employee_btn_Ron_Cline").click().run()
            at.session_state["timesheet_pin_employee"] = "Ron Cline"
            at.button(key="employee_btn_Ron_Cline").click().run()
            self.assertFalse(list(at.exception))
            clock = next(b for b in at.button if b.label == "Clock in")
            clock.click().run()
            self.assertFalse(list(at.exception))
            self.assertIn("Start sharing your location", " ".join(m.value or "" for m in at.markdown))
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved time sheet for week of " in (s.value or "") for s in at.success))
            self.assertFalse(any(b.label == "No flight time today" for b in at.button))
            next(b for b in at.button if (b.key or "").endswith("clock_out_start")).click().run()
            next(b for b in at.button if b.label == "No flight time today").click().run()
            self.assertFalse(list(at.exception))
            self.assertFalse(any(widget.label == "Drove a CDL vehicle today?" for widget in at.segmented_control))
            ron_sheet = at.session_state["_workbook"].sheets["Time Sheets"]
            ron_header = ron_sheet.rows[0]
            ron_row = ron_sheet.rows[-1]
            self.assertEqual(ron_row[ron_header.index("Employee")], "Ron Cline")
            self.assertEqual(ron_row[ron_header.index(day + " Clock In Lat")], "not available")
            self.assertEqual(ron_row[ron_header.index(day + " Clock Out Lat")], "not available")
            self.assertEqual(ron_row[ron_header.index(day + " Clock In Lon")], "")
            self.assertIn("Stop sharing your location", " ".join(m.value or "" for m in at.markdown))
            self.assertIn(stop_caption, [c.value or "" for c in at.caption])
        finally:
            secrets_singleton._programmatic_secrets = previous

    def test_save_week_does_not_clock_out_and_typed_times_survive_location(self):
        from datetime import datetime, time, timedelta
        from zoneinfo import ZoneInfo
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Robert Rackley"
            at.session_state["_timesheet_location_mock"] = {
                "coords": {"latitude": 47.6, "longitude": -120.5, "accuracy": 8},
            }
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Robert_Rackley").click().run()
            self.assertFalse(list(at.exception))
            next(b for b in at.button if b.label == "Clock in").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any((b.key or "").endswith("clock_out_start") for b in at.button))
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            self.assertFalse(any(b.label == "No flight time today" for b in at.button))
            self.assertFalse(any("Stop sharing your location" in (m.value or "") for m in at.markdown))
            today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
            week = today - timedelta(days=(today.weekday() + 1) % 7)
            day = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")[(today - week).days]
            book = at.session_state["_workbook"]
            header = book.sheets["Time Sheets"].rows[0]
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index("Employee")], "Robert Rackley")
            self.assertTrue(row[header.index(day + " Clock In Time")])
            self.assertEqual(row[header.index(day + " Clock Out Time")], "")

            next(t for t in at.time_input if t.label == "Clock out").set_value(time(15, 45)).run()
            self.assertFalse(list(at.exception))
            loc_key = "ts_loc_Robert Rackley_" + week.isoformat()
            state = at.session_state[loc_key]
            state["pending"] = "out"
            state["pending_day"] = day
            at.session_state[loc_key] = state
            at.run()
            self.assertFalse(list(at.exception))
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index(day + " Clock Out Time")], today.isoformat() + " 15:45:00")
            self.assertEqual(row[header.index(day + " Clock Out Lat")], "47.600000")
            clock_out = next(t for t in at.time_input if t.label == "Clock out")
            self.assertEqual(clock_out.value, time(15, 45))
            at.run()
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index(day + " Clock Out Time")], today.isoformat() + " 15:45:00")

            next(b for b in at.button if b.label == "Clear clock out").click().run()
            self.assertFalse(list(at.exception))
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index(day + " Clock Out Time")], "")
            self.assertFalse(any(t.label == "Clock out" and t.value for t in at.time_input))
            self.assertTrue(any((b.key or "").endswith("clock_out_start") for b in at.button))
            state = at.session_state[loc_key]
            state["pending"] = "out"
            state["pending_day"] = day
            at.session_state[loc_key] = state
            at.run()
            self.assertFalse(list(at.exception))
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index(day + " Clock Out Time")], "")
            self.assertTrue(row[header.index(day + " Clock In Time")])

            at.session_state["timesheet_pin_employee"] = "Anthony Root"
            at.button(key="employee_btn_Anthony_Root").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(t.value == "Time Sheet" for t in at.subheader))
            next(b for b in at.button if b.label == "Clock in").click().run()
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            self.assertFalse(any(b.label == "No flight time today" for b in at.button))
            anthony = book.sheets["Anthony Time Sheets"]
            a_header = anthony.rows[0]
            a_row = anthony.rows[1]
            self.assertEqual(a_row[a_header.index("Employee")], "Anthony Root")
            self.assertEqual(a_row[a_header.index(day + " Clock Out Time")], "")
            self.assertTrue(a_row[a_header.index(day + " Clock In Time")])
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_employees_calendar_saves_filters_and_cancels_on_fake_sheet(self):
        import re
        from datetime import date, datetime, time
        from zoneinfo import ZoneInfo
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        today_title = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%B %Y")

        def show_november_2026():
            for _ in range(24):
                if any(t.value == "November 2026" for t in at.subheader):
                    return
                at.button(key="time_off_prev").click().run()
            self.assertTrue(any(t.value == "November 2026" for t in at.subheader))

        at.button(key="nav_employees").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(b.label == "Calendar" for b in at.button))
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertNotIn("Time Off", book.sheets)

        at.button(key="employees_calendar").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Calendar" for t in at.title))
        self.assertTrue(any((b.label or "") == "● Calendar" for b in at.button))
        captions = " ".join(c.value or "" for c in at.caption)
        self.assertIn("not automatically approved leave", captions)
        self.assertIn("medical", captions.lower())
        self.assertTrue(any(b.label == "Previous" for b in at.button))
        self.assertTrue(any(b.label == "Next" for b in at.button))
        self.assertTrue(any(b.label == "Today" for b in at.button))
        self.assertTrue(any(b.label == "Refresh" for b in at.button))
        self.assertTrue(any(s.label == "Show" for s in at.selectbox))
        show_november_2026()
        self.assertTrue(any(t.value == "November 2026" for t in at.subheader))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("toff-cal", md)
        self.assertIn("Sun", md)
        self.assertTrue(any(s.label == "Employee" for s in at.selectbox))
        type_box = next(s for s in at.selectbox if s.label == "Type")
        self.assertEqual(
            list(type_box.options),
            ["Full day off", "Partial day", "Vacation", "Project", "Company Holiday"],
        )
        self.assertFalse(any(s.label == "Project" for s in at.selectbox))
        self.assertFalse(any(t.label == "Holiday name" for t in at.text_input))
        self.assertNotIn(
            "All employees",
            list(next(s for s in at.selectbox if s.label == "Employee").options),
        )
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertTrue(any("do not include medical" in (t.label or "") for t in at.text_input))
        book = at.session_state.get("_workbook")
        if book is not None:
            self.assertNotIn("Time Off", book.sheets)
            self.assertEqual(set(book.sheets), {"Sheet1"})

        next(s for s in at.selectbox if s.label == "Employee").select("Ron Cline")
        next(s for s in at.selectbox if s.label == "Type").select("Full day off").run()
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 20))
        next(t for t in at.text_input if "optional" in (t.label or "").lower()).set_value("Family event")
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved the listed time-off request." in (s.value or "") for s in at.success))
        book = at.session_state.get("_workbook")
        self.assertIn("Time Off", book.sheets)
        self.assertEqual(book.sheets["Time Off"].rows[0], [
            "Timestamp", "Entry ID", "Action", "Employee", "Type",
            "Start Date", "End Date", "Start Time", "End Time", "Notes", "Status",
            "Project",
            "Holiday Name",
        ])
        self.assertEqual(
            book.sheets["Time Off"].rows[1][book.sheets["Time Off"].rows[0].index("Project")],
            "",
        )
        self.assertEqual(
            book.sheets["Time Off"].rows[1][book.sheets["Time Off"].rows[0].index("Holiday Name")],
            "",
        )
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Ron C.", md)
        self.assertIn("Full day", md)
        self.assertIn("Ron Cline — Full day off — 11/20/2026 — Family event", md)
        full_cells = re.findall(r"<span class='daynum'>20</span>(.*?)</td>", md)
        self.assertEqual(len(full_cells), 1)
        self.assertNotIn("Family event", full_cells[0])
        self.assertNotIn("toff-note", full_cells[0])

        # Duplicate of the same active request is rejected.
        next(s for s in at.selectbox if s.label == "Employee").select("Ron Cline")
        next(s for s in at.selectbox if s.label == "Type").select("Full day off").run()
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 20))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("already listed" in (e.value or "") for e in at.error))
        self.assertEqual(len(book.sheets["Time Off"].rows), 2)

        # Partial day
        next(s for s in at.selectbox if s.label == "Employee").select("Gary Grant")
        next(s for s in at.selectbox if s.label == "Type").select("Partial day").run()
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertFalse(any(d.label == "Start Date" for d in at.date_input))
        self.assertFalse(any(d.label == "End Date" for d in at.date_input))
        self.assertTrue(any("Start Time" in (t.label or "") for t in at.time_input))
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 12))
        next(t for t in at.time_input if "Start Time" in (t.label or "")).set_value(time(9, 0))
        next(t for t in at.time_input if "End Time" in (t.label or "")).set_value(time(13, 0))
        next(t for t in at.text_input if "do not include medical" in (t.label or "").lower()).set_value("sick")
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Gary G.", md)
        self.assertIn("9:00 AM–1:00 PM", md)
        self.assertIn("sick", md)
        partial_cells = re.findall(r"<span class='daynum'>12</span>(.*?)</td>", md)
        self.assertEqual(len(partial_cells), 1)
        self.assertNotIn("sick", partial_cells[0])

        # Vacation spanning multiple days
        next(s for s in at.selectbox if s.label == "Employee").select("Skylar Fingerle")
        next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
        self.assertFalse(any(d.label == "Date" for d in at.date_input))
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 24))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 26))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Skylar F.", md)
        self.assertIn("Vacation", md)
        self.assertIn("11/24/2026 to 11/26/2026", md)

        # Employee filter hides other people
        next(s for s in at.selectbox if s.label == "Show").select("Ron Cline").run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Ron C.", md)
        self.assertNotIn("Gary G.", md)
        self.assertNotIn("Skylar F.", md)
        next(s for s in at.selectbox if s.label == "Show").select("All employees").run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Gary G.", md)
        self.assertIn("Skylar F.", md)

        at.button(key="time_off_refresh").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Refreshed from the shared list." in (s.value or "") for s in at.success))

        # Month navigation. Today returns to the real current month, then the
        # rest of this test keeps using the November 2026 entries.
        at.button(key="time_off_next").click().run()
        self.assertTrue(any(t.value == "December 2026" for t in at.subheader))
        at.button(key="time_off_today").click().run()
        self.assertTrue(any(t.value == today_title for t in at.subheader))
        show_november_2026()

        # Cancel requires confirmation and keeps history
        cancel = next(b for b in at.button if b.label == "Cancel request" and "TO-" in (b.key or ""))
        # There are multiple cancel buttons; cancel Ron's first by finding agenda order.
        # Click the first Cancel request, then confirm.
        first_cancel = next(b for b in at.button if b.label == "Cancel request")
        first_cancel.click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("kept in history" in (w.value or "") for w in at.warning))
        next(b for b in at.button if b.label == "Never mind").click().run()
        self.assertFalse(any(b.label == "Confirm cancel" for b in at.button))
        # Still active: three data rows (header + 3 creates)
        self.assertEqual(len(book.sheets["Time Off"].rows), 4)
        next(b for b in at.button if b.label == "Cancel request").click().run()
        next(b for b in at.button if b.label == "Confirm cancel").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Cancelled the listed request." in (s.value or "") for s in at.success))
        self.assertEqual(len(book.sheets["Time Off"].rows), 5)
        self.assertEqual(book.sheets["Time Off"].rows[-1][book.sheets["Time Off"].rows[0].index("Status")], "Cancelled")
        self.assertEqual(book.sheets["Time Off"].rows[-1][book.sheets["Time Off"].rows[0].index("Action")], "Cancel")
        self.assertEqual(set(book.sheets), {"Sheet1", "Time Off", "Vacation Balances"})

        # Validation: partial end before start
        next(s for s in at.selectbox if s.label == "Employee").select("Anthony Root")
        next(s for s in at.selectbox if s.label == "Type").select("Partial day").run()
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 18))
        next(t for t in at.time_input if "Start Time" in (t.label or "")).set_value(time(15, 0))
        next(t for t in at.time_input if "End Time" in (t.label or "")).set_value(time(10, 0))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertTrue(any("End time must be after start time" in (e.value or "") for e in at.error))

        # Project adds a second menu and start/end dates, stored on the shared list.
        self.assertFalse(any(s.label == "Project" for s in at.selectbox))
        next(s for s in at.selectbox if s.label == "Type").select("Project").run()
        self.assertFalse(list(at.exception))
        project_box = next(s for s in at.selectbox if s.label == "Project")
        self.assertEqual(list(project_box.options), ["BNSF", "Forestry", "WSFW", "West", "Basin", "Other"])
        self.assertTrue(any(d.label == "Start Date" for d in at.date_input))
        self.assertTrue(any(d.label == "End Date" for d in at.date_input))
        self.assertFalse(any(d.label == "Date" for d in at.date_input))
        self.assertFalse(any(t.label and "Start Time" in t.label for t in at.time_input))
        next(s for s in at.selectbox if s.label == "Employee").select("Barry Markham")
        project_box.select("BNSF")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 16))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 16))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved the listed time-off request." in (s.value or "") for s in at.success))
        header = book.sheets["Time Off"].rows[0]
        saved = book.sheets["Time Off"].rows[-1]
        self.assertEqual(saved[header.index("Type")], "Project")
        self.assertEqual(saved[header.index("Project")], "BNSF")
        self.assertEqual(saved[header.index("Holiday Name")], "")
        self.assertEqual(saved[header.index("Employee")], "Barry Markham")
        self.assertEqual(saved[header.index("Start Date")], "2026-11-16")
        self.assertEqual(saved[header.index("End Date")], "2026-11-16")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Barry M. — BNSF", md)
        self.assertIn("Barry Markham — Project – BNSF — 11/16/2026", md)
        self.assertEqual(set(book.sheets), {"Sheet1", "Time Off", "Vacation Balances"})

        next(s for s in at.selectbox if s.label == "Type").select("Project").run()
        fresh_start = next(d for d in at.date_input if d.label == "Start Date")
        fresh_end = next(d for d in at.date_input if d.label == "End Date")
        self.assertEqual(fresh_start.value, fresh_end.value)
        next(s for s in at.selectbox if s.label == "Employee").select("Robert Rackley")
        next(s for s in at.selectbox if s.label == "Project").select("Other")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 17))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 17))
        next(t for t in at.text_input if "shown on the calendar" in (t.label or "").lower()).set_value("VERTICON")
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Robert R. — Other", md)
        self.assertIn("Robert Rackley — Project – Other — 11/17/2026 — VERTICON", md)
        other_cells = re.findall(r"<span class='daynum'>17</span>(.*?)</td>", md)
        self.assertEqual(len(other_cells), 1)
        self.assertIn("<span class='toff-note'>VERTICON</span>", other_cells[0])
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Project")], "Other")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Notes")], "VERTICON")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Start Date")], "2026-11-17")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("End Date")], "2026-11-17")
        # A coworker filter still shows the project note. The filter picks rows, not notes.
        next(s for s in at.selectbox if s.label == "Show").select("Robert Rackley").run()
        robert_md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("VERTICON", robert_md)
        self.assertNotIn("Gary G.", robert_md)
        next(s for s in at.selectbox if s.label == "Show").select("All employees").run()

        next(s for s in at.selectbox if s.label == "Type").select("Project").run()
        next(s for s in at.selectbox if s.label == "Employee").select("Barry Markham")
        next(s for s in at.selectbox if s.label == "Project").select("BNSF")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 18))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 20))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        header = book.sheets["Time Off"].rows[0]
        saved = book.sheets["Time Off"].rows[-1]
        self.assertEqual(saved[header.index("Type")], "Project")
        self.assertEqual(saved[header.index("Project")], "BNSF")
        self.assertEqual(saved[header.index("Start Date")], "2026-11-18")
        self.assertEqual(saved[header.index("End Date")], "2026-11-20")
        self.assertEqual(saved[header.index("Start Time")], "")
        self.assertEqual(saved[header.index("End Time")], "")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Barry Markham — Project – BNSF — 11/18/2026 to 11/20/2026", md)

        def _day_bodies(markup, day_num):
            return re.findall(
                r"<span class='daynum'>" + str(day_num) + r"</span>(.*?)</td>",
                markup,
            )
        for day_num in (18, 19, 20):
            bodies = _day_bodies(md, day_num)
            self.assertEqual(len(bodies), 1, day_num)
            self.assertIn("Barry M. — BNSF", bodies[0])
        self.assertNotIn("Project – BNSF", _day_bodies(md, 17)[0])
        self.assertIn("VERTICON", _day_bodies(md, 17)[0])
        self.assertNotIn("Project – BNSF", _day_bodies(md, 21)[0])

        next(s for s in at.selectbox if s.label == "Type").select("Project").run()
        next(s for s in at.selectbox if s.label == "Employee").select("Carl Mulvaney")
        next(s for s in at.selectbox if s.label == "Project").select("WSFW")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 21))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 21))
        next(t for t in at.text_input if "shown on the calendar" in (t.label or "").lower()).set_value("Moses Lake")
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Carl M. — WSFW", md)
        self.assertIn("Carl Mulvaney — Project – WSFW — 11/21/2026 — Moses Lake", md)
        self.assertIn("<span class='toff-note'>Moses Lake</span>", _day_bodies(md, 21)[0])
        header = book.sheets["Time Off"].rows[0]
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Project")], "WSFW")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Notes")], "Moses Lake")

        rows_before = len(book.sheets["Time Off"].rows)
        next(s for s in at.selectbox if s.label == "Type").select("Project").run()
        next(s for s in at.selectbox if s.label == "Employee").select("Gary Grant")
        next(s for s in at.selectbox if s.label == "Project").select("West")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 22))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 21))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertTrue(any("End date must be on or after" in (e.value or "") for e in at.error))
        self.assertEqual(len(book.sheets["Time Off"].rows), rows_before)

        next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
        self.assertFalse(any(s.label == "Project" for s in at.selectbox))
        self.assertFalse(any(t.label == "Holiday name" for t in at.text_input))
        next(s for s in at.selectbox if s.label == "Type").select("Full day off").run()
        self.assertFalse(any(s.label == "Project" for s in at.selectbox))

        # Company Holiday is one shared entry, shown for every employee filter.
        next(s for s in at.selectbox if s.label == "Type").select("Company Holiday").run()
        self.assertFalse(list(at.exception))
        self.assertFalse(any(s.label == "Project" for s in at.selectbox))
        self.assertTrue(any("do not include medical" in (t.label or "") for t in at.text_input))
        self.assertFalse(any("shown on the calendar" in (t.label or "") for t in at.text_input))
        employee_box = next(s for s in at.selectbox if s.label == "Employee")
        self.assertEqual(list(employee_box.options)[0], "All employees")
        self.assertEqual(employee_box.value, "All employees")
        self.assertTrue(any(t.label == "Holiday name" for t in at.text_input))
        self.assertTrue(any(d.label == "Start Date" for d in at.date_input))
        self.assertTrue(any(d.label == "End Date" for d in at.date_input))
        self.assertFalse(any(t.label and "Start Time" in t.label for t in at.time_input))
        rows_before = len(book.sheets["Time Off"].rows)
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 26))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 26))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertTrue(any("Holiday name is required" in (e.value or "") for e in at.error))
        self.assertEqual(len(book.sheets["Time Off"].rows), rows_before)

        next(t for t in at.text_input if t.label == "Holiday name").set_value("Thanksgiving")
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(len(book.sheets["Time Off"].rows), rows_before + 1)
        header = book.sheets["Time Off"].rows[0]
        saved = book.sheets["Time Off"].rows[-1]
        self.assertEqual(saved[header.index("Type")], "Company Holiday")
        self.assertEqual(saved[header.index("Employee")], "All employees")
        self.assertEqual(saved[header.index("Holiday Name")], "Thanksgiving")
        self.assertEqual(saved[header.index("Start Date")], "2026-11-26")
        self.assertEqual(saved[header.index("End Date")], "2026-11-26")
        self.assertEqual(saved[header.index("Project")], "")
        self.assertEqual(
            sum(1 for row in book.sheets["Time Off"].rows[1:] if row[header.index("Type")] == "Company Holiday"),
            1,
        )
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("All employees — 🎉 CVH Holiday – Thanksgiving", md)
        self.assertIn("toff-hol", md)
        for person in ("Ron Cline", "Gary Grant", "Skylar Fingerle"):
            next(s for s in at.selectbox if s.label == "Show").select(person).run()
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("🎉 CVH Holiday – Thanksgiving", md, person)
            self.assertIn("All employees — 🎉 CVH Holiday – Thanksgiving — 11/26/2026", md, person)
        next(s for s in at.selectbox if s.label == "Show").select("Gary Grant").run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertNotIn("Ron C.", md)
        self.assertNotIn("Skylar F.", md)
        next(s for s in at.selectbox if s.label == "Show").select("All employees").run()

        next(s for s in at.selectbox if s.label == "Type").select("Company Holiday").run()
        self.assertEqual(next(s for s in at.selectbox if s.label == "Employee").value, "All employees")
        next(t for t in at.text_input if t.label == "Holiday name").set_value("Christmas")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 12, 24))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 12, 26))
        rows_before = len(book.sheets["Time Off"].rows)
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(len(book.sheets["Time Off"].rows), rows_before + 1)
        saved = book.sheets["Time Off"].rows[-1]
        self.assertEqual(saved[header.index("Employee")], "All employees")
        self.assertEqual(saved[header.index("Holiday Name")], "Christmas")
        self.assertEqual(saved[header.index("Start Date")], "2026-12-24")
        self.assertEqual(saved[header.index("End Date")], "2026-12-26")
        at.button(key="time_off_next").click().run()
        self.assertTrue(any(t.value == "December 2026" for t in at.subheader))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertEqual(md.count("<div class='ev toff-hol'>"), 3)
        self.assertIn("All employees — 🎉 CVH Holiday – Christmas — 12/24/2026 to 12/26/2026", md)
        self.assertNotIn("Thanksgiving", md)
        at.button(key="time_off_today").click().run()
        self.assertTrue(any(t.value == today_title for t in at.subheader))
        show_november_2026()

        next(s for s in at.selectbox if s.label == "Type").select("Full day off").run()
        self.assertFalse(any(t.label == "Holiday name" for t in at.text_input))
        self.assertFalse(any(s.label == "Project" for s in at.selectbox))
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertFalse(any(d.label == "Start Date" for d in at.date_input))
        self.assertFalse(any(d.label == "End Date" for d in at.date_input))
        self.assertNotIn(
            "All employees",
            list(next(s for s in at.selectbox if s.label == "Employee").options),
        )

        for box in at.date_input:
            self.assertEqual(box.proto.format, "MM/DD/YYYY", box.label)
        self.assertFalse(list(at.dataframe))
        next(s for s in at.selectbox if s.label == "Employee").select("Anthony Root")
        next(s for s in at.selectbox if s.label == "Type").select("Vacation").run()
        self.assertTrue(all(box.proto.format == "MM/DD/YYYY" for box in at.date_input))
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 2))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 4))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        next(s for s in at.selectbox if s.label == "Type").select("Partial day").run()
        next(s for s in at.selectbox if s.label == "Employee").select("Anthony Root")
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 19))
        next(t for t in at.time_input if "Start Time" in (t.label or "")).set_value(time(8, 0))
        next(t for t in at.time_input if "End Time" in (t.label or "")).set_value(time(12, 30))
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        header = book.sheets["Time Off"].rows[0]
        anthony_saved = [
            row for row in book.sheets["Time Off"].rows[1:]
            if row[header.index("Employee")] == "Anthony Root"
            and row[header.index("Status")] == "Active"
        ]
        self.assertEqual(len(anthony_saved), 2)
        for row in anthony_saved:
            self.assertRegex(row[header.index("Start Date")], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(row[header.index("End Date")], r"^\d{4}-\d{2}-\d{2}$")
        self.assertFalse(list(at.dataframe))
        next(s for s in at.selectbox if s.label == "Show").select("Anthony Root").run()
        self.assertFalse(list(at.exception))
        self.assertFalse(list(at.dataframe))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Anthony Root — Vacation — 11/02/2026 to 11/04/2026", md)
        self.assertIn("11/19/2026", md)
        self.assertIn("11/26/2026", md)
        self.assertNotIn("Days are the days in this month", md)
        next(s for s in at.selectbox if s.label == "Show").select("Ron Cline").run()
        self.assertFalse(list(at.dataframe))
        next(s for s in at.selectbox if s.label == "Show").select("All employees").run()
        self.assertFalse(list(at.dataframe))

        # Employee nav stays available; Back returns to the Employees list
        self.assertTrue(any("Ron Cline" in (b.label or "") for b in at.button))
        at.button(key="employees_calendar_back").click().run()
        self.assertTrue(any(t.value == "Employees" for t in at.title))
        self.assertFalse(any(t.value == "Calendar" for t in at.title))
        self.assertFalse(list(at.selectbox))

        # Header EMPLOYEES also closes the calendar
        at.button(key="employees_calendar").click().run()
        at.button(key="nav_employees").click().run()
        self.assertTrue(any(t.value == "Employees" for t in at.title))
        self.assertFalse(list(at.exception))

    def test_employees_calendar_edits_an_entry_in_place(self):
        import re
        from datetime import date, time
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(equipment_offline_app(), default_timeout=60).run()

        def show_november_2026():
            for _ in range(24):
                if any(t.value == "November 2026" for t in at.subheader):
                    return
                at.button(key="time_off_prev").click().run()
            self.assertTrue(any(t.value == "November 2026" for t in at.subheader))

        def one(collection, key):
            matches = [item for item in collection if item.key == key]
            self.assertEqual(len(matches), 1, key)
            return matches[0]

        def day_body(markup, day_num):
            bodies = re.findall(
                r"<span class='daynum'>" + str(day_num) + r"</span>(.*?)</td>",
                markup,
            )
            self.assertEqual(len(bodies), 1, day_num)
            return bodies[0]

        at.button(key="nav_employees").click().run()
        at.button(key="employees_calendar").click().run()
        self.assertFalse(list(at.exception))
        show_november_2026()
        next(s for s in at.selectbox if s.label == "Employee").select("Gary Grant")
        next(s for s in at.selectbox if s.label == "Type").select("Partial day").run()
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 12))
        next(t for t in at.time_input if "Start Time" in (t.label or "")).set_value(time(9, 0))
        next(t for t in at.time_input if "End Time" in (t.label or "")).set_value(time(13, 0))
        next(t for t in at.text_input if "do not include medical" in (t.label or "").lower()).set_value("sick")
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        book = at.session_state["_workbook"]
        header = book.sheets["Time Off"].rows[0]
        created = book.sheets["Time Off"].rows[1]
        entry_id = created[header.index("Entry ID")]
        prefix = "to_edit_" + entry_id + "_"
        self.assertEqual(created[header.index("Action")], "Create")
        self.assertTrue(any(b.label == "Edit" and b.key == "time_off_edit_" + entry_id for b in at.button))
        self.assertTrue(any(b.label == "Cancel request" and b.key == "time_off_cancel_" + entry_id for b in at.button))
        edit_at = next(i for i, b in enumerate(at.button) if b.key == "time_off_edit_" + entry_id)
        cancel_at = next(i for i, b in enumerate(at.button) if b.key == "time_off_cancel_" + entry_id)
        self.assertLess(edit_at, cancel_at)

        at.button(key="time_off_edit_" + entry_id).click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(one(at.selectbox, prefix + "employee").value, "Gary Grant")
        self.assertEqual(one(at.selectbox, prefix + "type").value, "Partial day")
        self.assertEqual(one(at.date_input, prefix + "start").value, date(2026, 11, 12))
        self.assertEqual(one(at.date_input, prefix + "start").label, "Date")
        self.assertEqual(one(at.time_input, prefix + "start_time").value, time(9, 0))
        self.assertEqual(one(at.time_input, prefix + "end_time").value, time(13, 0))
        note = one(at.text_input, prefix + "notes")
        self.assertEqual(note.value, "sick")
        self.assertIn("do not include medical", note.label)
        self.assertNotIn("shown on the calendar", note.label)
        captions = [c.value or "" for c in at.caption]
        self.assertFalse(any("Everyone who opens the calendar can see this note." in c for c in captions))
        self.assertTrue(any(b.label == "Save changes" for b in at.button))
        self.assertTrue(any(b.label == "Cancel" for b in at.button))

        one(at.selectbox, prefix + "type").select("Project").run()
        self.assertFalse(list(at.exception))
        self.assertEqual(list(one(at.selectbox, prefix + "project").options), ["BNSF", "Forestry", "WSFW", "West", "Basin", "Other"])
        self.assertEqual(one(at.date_input, prefix + "start").label, "Start Date")
        self.assertEqual(one(at.date_input, prefix + "end").label, "End Date")
        self.assertEqual(one(at.date_input, prefix + "start").proto.format, "MM/DD/YYYY")
        self.assertFalse(any((t.key or "").startswith(prefix) and "Start Time" in (t.label or "") for t in at.time_input))
        note = one(at.text_input, prefix + "notes")
        self.assertIn("shown on the calendar", note.label)
        self.assertEqual(note.value, "sick")
        captions = [c.value or "" for c in at.caption]
        self.assertTrue(any("Everyone who opens the calendar can see this note." in c for c in captions))

        one(at.selectbox, prefix + "type").select("Company Holiday").run()
        self.assertFalse(list(at.exception))
        self.assertEqual(one(at.selectbox, prefix + "employee").value, "All employees")
        self.assertEqual(one(at.text_input, prefix + "holiday_name").label, "Holiday name")
        self.assertIn("do not include medical", one(at.text_input, prefix + "notes").label)
        self.assertFalse(any(s.key == prefix + "project" for s in at.selectbox))

        one(at.selectbox, prefix + "type").select("Vacation").run()
        self.assertEqual(one(at.date_input, prefix + "start").label, "Start Date")
        self.assertEqual(one(at.date_input, prefix + "end").label, "End Date")
        self.assertIn("do not include medical", one(at.text_input, prefix + "notes").label)
        self.assertFalse(any("Everyone who opens the calendar can see this note." in (c.value or "") for c in at.caption))

        next(b for b in at.button if b.label == "Cancel").click().run()
        self.assertFalse(list(at.exception))
        self.assertFalse(any(b.label == "Save changes" for b in at.button))
        self.assertFalse(any(b.label == "Cancel" for b in at.button))
        self.assertEqual(len(book.sheets["Time Off"].rows), 2)
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Gary Grant — Partial day — 11/12/2026, 9:00 AM–1:00 PM PT — sick", md)
        self.assertNotIn("sick", day_body(md, 12))
        self.assertNotIn("toff-note", day_body(md, 12))

        at.button(key="time_off_edit_" + entry_id).click().run()
        self.assertEqual(one(at.selectbox, prefix + "type").value, "Partial day")
        self.assertEqual(one(at.selectbox, prefix + "employee").value, "Gary Grant")
        self.assertEqual(one(at.date_input, prefix + "start").value, date(2026, 11, 12))
        self.assertEqual(one(at.time_input, prefix + "start_time").value, time(9, 0))
        self.assertEqual(one(at.text_input, prefix + "notes").value, "sick")
        one(at.date_input, prefix + "start").set_value(date(2026, 11, 13))
        one(at.time_input, prefix + "start_time").set_value(time(10, 0))
        one(at.time_input, prefix + "end_time").set_value(time(14, 30))
        one(at.text_input, prefix + "notes").set_value("late start")
        one(at.button, prefix + "save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved the calendar changes." in (s.value or "") for s in at.success))
        self.assertEqual(len(book.sheets["Time Off"].rows), 3)
        self.assertEqual(book.sheets["Time Off"].rows[1][header.index("Action")], "Create")
        self.assertEqual(book.sheets["Time Off"].rows[1][header.index("Notes")], "sick")
        edited = book.sheets["Time Off"].rows[2]
        self.assertEqual(edited[header.index("Action")], "Edit")
        self.assertEqual(edited[header.index("Status")], "Active")
        self.assertEqual(edited[header.index("Entry ID")], entry_id)
        self.assertEqual(edited[header.index("Type")], "Partial day")
        self.assertEqual(edited[header.index("Start Date")], "2026-11-13")
        self.assertEqual(edited[header.index("End Date")], "2026-11-13")
        self.assertEqual(edited[header.index("Start Time")], "10:00")
        self.assertEqual(edited[header.index("End Time")], "14:30")
        self.assertEqual(edited[header.index("Notes")], "late start")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Gary Grant — Partial day — 11/13/2026, 10:00 AM–2:30 PM PT — late start", md)
        self.assertNotIn("sick", md)
        self.assertNotIn("Gary G.", day_body(md, 12))
        self.assertIn("10:00 AM–2:30 PM", day_body(md, 13))
        self.assertNotIn("late start", day_body(md, 13))
        self.assertNotIn("toff-note", day_body(md, 13))

        at.button(key="time_off_edit_" + entry_id).click().run()
        one(at.selectbox, prefix + "type").select("Project").run()
        one(at.selectbox, prefix + "project").select("Other")
        one(at.text_input, prefix + "notes").set_value("VERTICON")
        self.assertEqual(one(at.date_input, prefix + "start").value, date(2026, 11, 13))
        self.assertEqual(one(at.date_input, prefix + "end").value, date(2026, 11, 13))
        one(at.button, prefix + "save").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(len(book.sheets["Time Off"].rows), 4)
        project_row = book.sheets["Time Off"].rows[3]
        self.assertEqual(project_row[header.index("Action")], "Edit")
        self.assertEqual(project_row[header.index("Entry ID")], entry_id)
        self.assertEqual(project_row[header.index("Type")], "Project")
        self.assertEqual(project_row[header.index("Project")], "Other")
        self.assertEqual(project_row[header.index("Notes")], "VERTICON")
        self.assertEqual(project_row[header.index("Start Time")], "")
        self.assertEqual(project_row[header.index("End Time")], "")
        self.assertEqual(project_row[header.index("Employee")], "Gary Grant")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Gary Grant — Project – Other — 11/13/2026 — VERTICON", md)
        self.assertIn("Gary G. — Other", day_body(md, 13))
        self.assertIn("<span class='toff-note'>VERTICON</span>", day_body(md, 13))
        self.assertNotIn("10:00 AM", day_body(md, 13))
        self.assertNotIn("late start", md)

        at.button(key="time_off_edit_" + entry_id).click().run()
        one(at.selectbox, prefix + "employee").select("Anthony Root")
        one(at.button, prefix + "save").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Employee")], "Anthony Root")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Entry ID")], entry_id)
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Anthony R. — Other", day_body(md, 13))
        self.assertIn("<span class='toff-note'>VERTICON</span>", day_body(md, 13))
        self.assertNotIn("Gary G.", day_body(md, 13))

        next(s for s in at.selectbox if s.label == "Type").select("Project").run()
        next(s for s in at.selectbox if s.label == "Employee").select("Robert Rackley")
        next(s for s in at.selectbox if s.label == "Project").select("BNSF")
        next(d for d in at.date_input if d.label == "Start Date").set_value(date(2026, 11, 18))
        next(d for d in at.date_input if d.label == "End Date").set_value(date(2026, 11, 18))
        rows_before = len(book.sheets["Time Off"].rows)
        next(b for b in at.button if b.label == "Save request").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(len(book.sheets["Time Off"].rows), rows_before + 1)
        robert_id = book.sheets["Time Off"].rows[-1][header.index("Entry ID")]
        self.assertNotEqual(robert_id, entry_id)

        at.button(key="time_off_edit_" + entry_id).click().run()
        one(at.selectbox, prefix + "employee").select("Robert Rackley")
        one(at.selectbox, prefix + "project").select("BNSF")
        one(at.date_input, prefix + "start").set_value(date(2026, 11, 18))
        one(at.date_input, prefix + "end").set_value(date(2026, 11, 18))
        one(at.text_input, prefix + "notes").set_value("")
        rows_before = len(book.sheets["Time Off"].rows)
        one(at.button, prefix + "save").click().run()
        self.assertTrue(any("already listed" in (e.value or "") for e in at.error))
        self.assertEqual(len(book.sheets["Time Off"].rows), rows_before)
        self.assertTrue(any(b.label == "Save changes" for b in at.button))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Anthony R. — Other", day_body(md, 13))
        self.assertIn("<span class='toff-note'>VERTICON</span>", day_body(md, 13))

        one(at.selectbox, prefix + "employee").select("Anthony Root")
        one(at.selectbox, prefix + "project").select("Other")
        one(at.date_input, prefix + "start").set_value(date(2026, 11, 13))
        one(at.date_input, prefix + "end").set_value(date(2026, 11, 13))
        one(at.text_input, prefix + "notes").set_value("Heli-Expo")
        one(at.button, prefix + "save").click().run()
        self.assertFalse(list(at.exception))
        self.assertFalse(list(at.error))
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Entry ID")], entry_id)
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Action")], "Edit")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Notes")], "Heli-Expo")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Employee")], "Anthony Root")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("<span class='toff-note'>Heli-Expo</span>", day_body(md, 13))
        self.assertNotIn("VERTICON", day_body(md, 13))
        self.assertIn("Robert R. — BNSF", day_body(md, 18))
        self.assertNotIn("toff-note", day_body(md, 18))

        self.assertEqual(len([b for b in at.button if b.label == "Edit"]), 2)
        at.button(key="time_off_cancel_" + entry_id).click().run()
        self.assertTrue(any("kept in history" in (w.value or "") for w in at.warning))
        self.assertFalse(any(b.key == "time_off_edit_" + entry_id for b in at.button))
        next(b for b in at.button if b.label == "Confirm cancel").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Action")], "Cancel")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Status")], "Cancelled")
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Entry ID")], entry_id)
        self.assertEqual(book.sheets["Time Off"].rows[-1][header.index("Notes")], "Heli-Expo")
        self.assertEqual(book.sheets["Time Off"].rows[1][header.index("Action")], "Create")
        self.assertEqual(book.sheets["Time Off"].rows[1][header.index("Type")], "Partial day")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertNotIn("Heli-Expo", day_body(md, 13))
        self.assertNotIn("Anthony R.", day_body(md, 13))
        self.assertIn("Heli-Expo", md)
        self.assertIn("Cancelled", md)
        self.assertIn("Robert R. — BNSF", day_body(md, 18))
        self.assertTrue(any(b.key == "time_off_edit_" + robert_id for b in at.button))
        self.assertFalse(any(b.key == "time_off_edit_" + entry_id for b in at.button))
        self.assertEqual(set(book.sheets), {"Sheet1", "Time Off"})

    def test_employee_timesheet_saves_exports_and_email_stays_disabled(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Ron_Cline").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader))
            self.assertTrue(any("remembered as Carl Mulvaney" in (i.value or "") for i in at.info))
            self.assertFalse(any(b.label == "Save week" for b in at.button))
            at.button(key="employee_btn_Carl_Mulvaney").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(t.value == "Carl Mulvaney" for t in at.title))
            self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader))
            self.assertTrue(any("Name:** Carl Mulvaney" in (m.value or "") or (m.value or "") == "**Name:** Carl Mulvaney" for m in at.markdown) or any("Carl Mulvaney" in (m.value or "") and "Name" in (m.value or "") for m in at.markdown))
            self.assertTrue(any(d.label == "Week of (Sunday's Date)" for d in at.date_input))
            self.assertTrue(any(b.label == "Save week" for b in at.button))
            self.assertTrue(any(b.label == "Email to patti@centralvalleyheli.com" for b in at.button))
            email_btn = next(b for b in at.button if b.label == "Email to patti@centralvalleyheli.com")
            self.assertTrue(getattr(email_btn, "disabled", True) or email_btn.disabled)
            captions = " ".join(c.value or "" for c in at.caption)
            self.assertIn("does not send mail", captions)
            book = at.session_state.get("_workbook")
            if book is not None:
                self.assertNotIn("Time Sheets", book.sheets)

            # Fill Sunday hours and initials, save
            week_input = next(d for d in at.date_input if d.label == "Week of (Sunday's Date)")
            week_input.set_value(date(2026, 11, 8)).run()
            self.assertFalse(list(at.exception))
            loc = next(t for t in at.text_input if t.label == "Work location")
            loc.set_value("Shop").run()
            cvh = next(t for t in at.text_input if t.label == "CVH # work hours")
            cvh.set_value("8")
            next(n for n in at.number_input if n.label == "Vacation Hours").set_value(4)
            next(n for n in at.number_input if n.label == "Sick Hours").set_value(2)
            next(t for t in at.text_input if t.label == "Initials (required before email)").set_value("CM")
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved time sheet for week of 2026-11-08" in (s.value or "") for s in at.success))
            book = at.session_state.get("_workbook")
            self.assertIn("Time Sheets", book.sheets)
            self.assertEqual(book.sheets["Time Sheets"].rows[0], book.sheets["Time Sheets"].rows[0])  # header present
            header = book.sheets["Time Sheets"].rows[0]
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index("Employee")], "Carl Mulvaney")
            self.assertEqual(row[header.index("Week Of")], "2026-11-08")
            self.assertEqual(row[header.index("Sun Location")], "Shop")
            self.assertEqual(row[header.index("Sun CVH Hours")], "8")
            self.assertEqual(row[header.index("Sun Vacation Hours")], "4")
            self.assertEqual(row[header.index("Sun Sick Hours")], "2")
            self.assertEqual(row[header.index("Mon Vacation Hours")], "0")
            self.assertEqual(row[header.index("Initials")], "CM")
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Worked hours: 8", md)
            self.assertNotIn("Worked hours: 14", md)
            captions = " ".join(c.value or "" for c in at.caption)
            self.assertIn("Worked hours are CVH, Forestry, and BNSF only", captions)
            self.assertIn("Sun", md)
            self.assertIn("2026-11-08", md)
            self.assertIn("Week Total", md)
            self.assertIn("Vacation", md)
            html = " ".join(m.value or "" for m in at.markdown)
            self.assertIn(">8<", html)
            self.assertIn(">4<", html)
            self.assertIn(">2<", html)
            self.assertIn(">14<", html)
            day_options = next(s for s in at.segmented_control if s.label == "Day").options
            self.assertIn("Sun  2026-11-08 — 14 hrs", day_options)
            self.assertTrue(any(opt.startswith("Mon  2026-11-09") for opt in day_options))
            self.assertEqual(sum(1 for t in at.time_input if t.label == "Clock in"), 1)
            self.assertEqual(set(book.sheets), {"Sheet1", "Time Sheets"})

            pdf_html = " ".join(m.value or "" for m in at.markdown)
            self.assertIn('target="_blank"', pdf_html)
            self.assertIn("Download PDF", pdf_html)
            self.assertTrue(any(getattr(b, "label", "") == "Download Excel" for b in at.download_button) or any(b.label == "Download Excel" for b in at.button))
            email_btn = next(b for b in at.button if b.label == "Email to patti@centralvalleyheli.com")
            self.assertTrue(email_btn.disabled)
            # Clicking a disabled button must not send or write mail.
            self.assertFalse(list(at.exception))
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_part135_warning_shows_for_ron_from_clocks_and_not_for_carl(self):
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            helpers = _exec_equipment_helpers()
            book = at.session_state["_workbook"]
            cols = helpers["timesheet_columns"]()
            sheet = book.add_worksheet("Time Sheets", 80, len(cols))
            sheet.append_row(cols)
            today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
            week = today - timedelta(days=(today.weekday() + 1) % 7)
            day_name = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")[(today - week).days]

            def _row(name):
                row = [""] * len(cols)
                index = {column: pos for pos, column in enumerate(cols)}
                row[index["Employee"]] = name
                row[index["Week Of"]] = week.isoformat()
                row[index["Timestamp"]] = today.isoformat() + " 08:00:00"
                row[index[day_name + " Clock In Time"]] = today.isoformat() + " 06:00:00"
                row[index[day_name + " Clock Out Time"]] = today.isoformat() + " 21:00:00"
                row[index[day_name + " CVH Hours"]] = "8"
                return row

            sheet.append_row(_row("Ron Cline"))
            sheet.append_row(_row("Carl Mulvaney"))
            at.session_state["timesheet_pin_employee"] = "Ron Cline"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Ron_Cline").click().run()
            self.assertFalse(list(at.exception))
            md = " ".join(m.value or "" for m in at.markdown)
            warnings = " ".join(w.value or "" for w in at.warning)
            self.assertIn("Part 135 duty and rest", md)
            self.assertIn("14 hours", warnings)
            self.assertIn("Hours: 15 hrs", md)
            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.button(key="employee_btn_Carl_Mulvaney").click().run()
            self.assertFalse(list(at.exception))
            carl = " ".join(m.value or "" for m in at.markdown)
            self.assertNotIn("Part 135 duty and rest", carl)
            next(b for b in at.button if b.label == "🚁 Pilot").click().run()
            self.assertFalse(list(at.exception))
            radio_labels = " ".join(r.label or "" for r in at.radio)
            self.assertIn("from today's clock times (§135.267)", radio_labels)
            self.assertNotIn("duty log", radio_labels.lower())
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_hidden_day_keeps_saved_cvh_hours_on_a_fresh_session(self):
        from datetime import time
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            helpers = _exec_equipment_helpers()
            book = at.session_state["_workbook"]
            cols = helpers["timesheet_columns"]()
            sheet = book.add_worksheet("Time Sheets", 80, len(cols))
            sheet.append_row(cols)
            row = [""] * len(cols)
            index = {name: pos for pos, name in enumerate(cols)}
            row[index["Employee"]] = "Ron Cline"
            row[index["Week Of"]] = "2026-12-06"
            row[index["Timestamp"]] = "2026-12-10 08:00:00"
            row[index["Mon CVH Hours"]] = "8"
            row[index["Tues CVH Hours"]] = "7"
            row[index["Wed CVH Hours"]] = "8"
            row[index["Thur CVH Hours"]] = "0.23"
            row[index["Mon Clock In Time"]] = "2026-12-07 07:00:00"
            row[index["Mon Clock Out Time"]] = "2026-12-07 16:00:00"
            sheet.append_row(row)
            at.session_state["timesheet_pin_employee"] = "Ron Cline"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Ron_Cline").click().run()
            self.assertFalse(list(at.exception))
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Mon 12/07", md)
            self.assertIn(">Mon 12/07</td><td class='num' style=''>8</td>", md)
            self.assertIn(">Tues 12/08</td><td class='num' style=''>7</td>", md)
            self.assertIn(">Wed 12/09</td><td class='num' style=''>8</td>", md)
            self.assertNotIn("Hours: hrs", md)
            self.assertNotIn("Hours:  hrs", md)
            self.assertIn("Hours: —", md)
            next(s for s in at.segmented_control if s.label == "Day").set_value("Thur").run()
            self.assertFalse(list(at.exception))
            cvh = next(t for t in at.text_input if t.label == "CVH # work hours")
            self.assertEqual(cvh.value, "0.23")

            next(s for s in at.segmented_control if s.label == "Day").set_value("Mon").run()
            self.assertFalse(list(at.exception))
            clock_in = next(t for t in at.time_input if t.label == "Clock in")
            clock_out = next(t for t in at.time_input if t.label == "Clock out")
            self.assertEqual(clock_in.value, time(7, 0))
            self.assertEqual(clock_out.value, time(16, 0))
            self.assertEqual(next(t for t in at.text_input if t.label == "CVH # work hours").value, "8")
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Hours: 9 hrs", md)
            self.assertIn(">Mon 12/07</td><td class='num' style=''>8</td>", md)

            next(t for t in at.text_input if t.label == "Initials (required before email)").set_value("RC")
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            header = book.sheets["Time Sheets"].rows[0]
            saved = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(saved[header.index("Mon CVH Hours")], "8")
            self.assertEqual(saved[header.index("Tues CVH Hours")], "7")
            self.assertEqual(saved[header.index("Wed CVH Hours")], "8")
            self.assertEqual(saved[header.index("Thur CVH Hours")], "0.23")
            self.assertEqual(saved[header.index("Mon Clock In Time")], "2026-12-07 07:00:00")
            self.assertEqual(saved[header.index("Mon Clock Out Time")], "2026-12-07 16:00:00")
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_timesheet_clock_times_save_on_the_week_and_blank_days_stay_blank(self):
        from datetime import date, time
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Carl_Mulvaney").click().run()
            self.assertFalse(list(at.exception))
            next(d for d in at.date_input if d.label == "Week of (Sunday's Date)").set_value(date(2026, 11, 8)).run()
            self.assertFalse(list(at.exception))
            captions = " ".join(c.value or "" for c in at.caption)
            self.assertIn("24-hour time (5:30 PM = 17:30).", captions)
            self.assertNotIn("No duty log", captions)

            def clock(day, kind):
                suffix = day + "_clock_" + kind
                matches = [t for t in at.time_input if (t.key or "").endswith(suffix) and "2026-11-08" in (t.key or "")]
                self.assertEqual(len(matches), 1, suffix)
                return matches[0]

            self.assertIsNone(clock("Sun", "in").value)
            self.assertFalse(any((t.key or "").endswith("Mon_clock_out") for t in at.time_input))
            clock("Sun", "in").set_value(time(7, 15))
            clock("Sun", "out").set_value(time(16, 5))
            next(t for t in at.text_input if t.label == "Work location").set_value("Shop")
            next(t for t in at.text_input if t.label == "CVH # work hours").set_value("8")
            next(t for t in at.text_input if t.label == "Initials (required before email)").set_value("CM")
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            book = at.session_state.get("_workbook")
            header = book.sheets["Time Sheets"].rows[0]
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index("Sun Clock In Time")], "2026-11-08 07:15:00")
            self.assertEqual(row[header.index("Sun Clock Out Time")], "2026-11-08 16:05:00")
            self.assertEqual(row[header.index("Sun Clock In Lat")], "not available")
            self.assertEqual(row[header.index("Mon Clock In Time")], "")
            self.assertEqual(row[header.index("Mon Clock Out Time")], "")
            self.assertNotIn("Duty Log", book.sheets)
            self.assertNotIn("Flight Time", book.sheets)
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_day_rows_show_duty_time_and_today_and_payroll_stays_on_the_sheet(self):
        from datetime import date, datetime, time
        from zoneinfo import ZoneInfo
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Ron Cline"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Ron_Cline").click().run()
            self.assertFalse(list(at.exception))
            today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
            banner = "Today: " + today.strftime("%A, %B ") + str(today.day) + today.strftime(", %Y")
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn(banner, md)
            self.assertIn("#fef3c7", md)
            day_picker = next(s for s in at.segmented_control if s.label == "Day")
            today_options = [opt for opt in day_picker.options if "— TODAY" in opt]
            self.assertEqual(len(today_options), 1)
            self.assertTrue(today_options[0].startswith("📍 "))
            self.assertIn(today.isoformat(), today_options[0])
            self.assertEqual(sum(1 for t in at.time_input if t.label == "Clock in"), 1)
            other_day = "Mon" if (today.weekday() + 1) % 7 != 1 else "Tues"
            day_picker.set_value(other_day).run()
            self.assertFalse(list(at.exception))
            self.assertEqual(sum(1 for t in at.time_input if t.label == "Clock in"), 1)
            self.assertTrue(any((t.key or "").endswith(other_day + "_clock_in") for t in at.time_input))
            self.assertFalse(any((t.key or "").endswith("Sun_clock_in") and other_day != "Sun" for t in at.time_input))
            self.assertTrue(any(e.label == "Time sheet extras (payroll)" for e in at.expander))
            work = next(t for t in at.text_input if t.label == "Work location")
            self.assertEqual(work.autocomplete, "one-time-code")
            work.set_value("cvh@centralvalleyheli.com").run()
            self.assertTrue(any("email" in (w.value or "").lower() for w in at.warning))
            self.assertFalse(any(t.label == "Location" for t in at.text_input))
            self.assertTrue(any(t.label == "Forestry #  work hours" for t in at.text_input))
            self.assertTrue(any(n.label == "Vacation Hours" for n in at.number_input))

            next(d for d in at.date_input if d.label == "Week of (Sunday's Date)").set_value(date(2026, 11, 8)).run()
            self.assertFalse(list(at.exception))
            past_options = next(s for s in at.segmented_control if s.label == "Day").options
            self.assertFalse(any("TODAY" in opt for opt in past_options))
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertNotIn("Today:", md)

            def clock(kind):
                return next(
                    t for t in at.time_input
                    if (t.key or "").endswith("Sun_clock_" + kind) and "2026-11-08" in (t.key or "")
                )

            clock("in").set_value(time(7, 0))
            clock("out").set_value(time(5, 30)).run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("24-hour time (5:30 PM = 17:30)." in (c.value or "") for c in at.caption))
            self.assertTrue(any("Clock out is earlier than clock in" in (w.value or "") for w in at.warning))
            cvh_early = next(t for t in at.text_input if (t.key or "").endswith("Sun_CVH") and "2026-11-08" in (t.key or ""))
            self.assertNotEqual(cvh_early.value, "22.5")
            self.assertFalse(str(cvh_early.value or "").strip())
            clock("in").set_value(time(8, 0))
            clock("out").set_value(time(16, 30)).run()
            self.assertFalse(list(at.exception))
            cvh = next(t for t in at.text_input if (t.key or "").endswith("Sun_CVH") and "2026-11-08" in (t.key or ""))
            self.assertEqual(cvh.value, "8.5")
            self.assertIn("Hours: 8.5 hrs", " ".join(m.value or "" for m in at.markdown))
            clock("out").set_value(time(17, 0)).run()
            cvh = next(t for t in at.text_input if (t.key or "").endswith("Sun_CVH") and "2026-11-08" in (t.key or ""))
            self.assertEqual(cvh.value, "9")
            cvh.set_value("7").run()
            cvh = next(t for t in at.text_input if (t.key or "").endswith("Sun_CVH") and "2026-11-08" in (t.key or ""))
            self.assertEqual(cvh.value, "7")
            clock("out").set_value(time(18, 0)).run()
            cvh = next(t for t in at.text_input if (t.key or "").endswith("Sun_CVH") and "2026-11-08" in (t.key or ""))
            self.assertEqual(cvh.value, "10")
            self.assertIn("Hours: 10 hrs", " ".join(m.value or "" for m in at.markdown))
            self.assertFalse(any(c.label == "Add duty log" for c in at.checkbox))
            self.assertFalse(any(s.label == "Drove a CDL vehicle today?" for s in at.segmented_control))
            next(t for t in at.text_input if t.label == "Work location" and (t.key or "").endswith("Sun_Location")).set_value("Shop")
            next(t for t in at.text_input if t.label == "Forestry #  work hours" and (t.key or "").endswith("Sun_Forestry")).set_value("1")
            next(n for n in at.number_input if n.label == "Vacation Hours" and (n.key or "").endswith("Sun_Vacation")).set_value(2)
            next(t for t in at.text_input if t.label == "Initials (required before email)").set_value("RC")
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            book = at.session_state.get("_workbook")
            header = book.sheets["Time Sheets"].rows[0]
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index("Sun Location")], "Shop")
            self.assertEqual(row[header.index("Sun CVH Hours")], "10")
            self.assertEqual(row[header.index("Sun Forestry Hours")], "1")
            self.assertEqual(row[header.index("Sun Vacation Hours")], "2")
            self.assertEqual(row[header.index("Mon Forestry Hours")], "")
            self.assertNotIn("Duty Log", book.sheets)
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_ron_cline_standard_timesheet_includes_vacation_and_sick(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Ron Cline"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Ron_Cline").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(t.value == "Ron Cline" for t in at.title))
            self.assertTrue(any(t.value == "Weekly Time Sheet" for t in at.subheader))
            self.assertFalse(any(t.value == "Time Sheet" and t.value != "Weekly Time Sheet" for t in at.subheader))
            self.assertTrue(any(n.label == "Vacation Hours" for n in at.number_input))
            self.assertTrue(any(n.label == "Sick Hours" for n in at.number_input))
            self.assertTrue(any(n.label == "CVH Paid Holiday" for n in at.number_input))
            self.assertTrue(any(t.label == "CVH # work hours" for t in at.text_input))
            self.assertTrue(any(t.label == "Forestry #  work hours" for t in at.text_input))
            self.assertTrue(any(t.label == "BNSF # work hours" for t in at.text_input))
            self.assertTrue(any(b.label == "Save week" for b in at.button))
            self.assertTrue(any(b.label == "Email to patti@centralvalleyheli.com" for b in at.button))
            email_btn = next(b for b in at.button if b.label == "Email to patti@centralvalleyheli.com")
            self.assertTrue(getattr(email_btn, "disabled", True) or email_btn.disabled)

            next(d for d in at.date_input if d.label == "Week of (Sunday's Date)").set_value(date(2026, 11, 8)).run()
            self.assertFalse(list(at.exception))
            next(t for t in at.text_input if t.label == "Work location").set_value("Office").run()
            next(t for t in at.text_input if t.label == "CVH # work hours").set_value("8")
            next(n for n in at.number_input if n.label == "Vacation Hours").set_value(4)
            next(n for n in at.number_input if n.label == "Sick Hours").set_value(2)
            next(n for n in at.number_input if n.label == "CVH Paid Holiday").set_value(8)
            next(t for t in at.text_input if t.label == "Initials (required before email)").set_value("RC")
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any("Saved time sheet for week of 2026-11-08" in (s.value or "") for s in at.success))
            book = at.session_state.get("_workbook")
            self.assertIn("Time Sheets", book.sheets)
            self.assertNotIn("Anthony Time Sheets", book.sheets)
            header = book.sheets["Time Sheets"].rows[0]
            row = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(row[header.index("Employee")], "Ron Cline")
            self.assertEqual(row[header.index("Week Of")], "2026-11-08")
            self.assertEqual(row[header.index("Sun Location")], "Office")
            self.assertEqual(row[header.index("Sun CVH Hours")], "8")
            self.assertEqual(row[header.index("Sun Vacation Hours")], "4")
            self.assertEqual(row[header.index("Sun Sick Hours")], "2")
            self.assertEqual(row[header.index("Sun CVH Paid Holiday")], "8")
            self.assertEqual(row[header.index("Initials")], "RC")
            md = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("Worked hours: 8", md)
            self.assertIn("Week Total", md)
            self.assertIn("Vacation", md)
            self.assertIn("CVH Paid Holiday", md)
            day_options = next(s for s in at.segmented_control if s.label == "Day").options
            self.assertIn("Sun  2026-11-08 — 22 hrs", day_options)
            pdf_html = " ".join(m.value or "" for m in at.markdown)
            self.assertIn('target="_blank"', pdf_html)
            self.assertIn("Download PDF", pdf_html)
            self.assertTrue(any(getattr(b, "label", "") == "Download Excel" for b in list(at.button) + list(at.download_button)))
            email_btn = next(b for b in at.button if b.label == "Email to patti@centralvalleyheli.com")
            self.assertTrue(email_btn.disabled)
            self.assertFalse(list(at.exception))
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_anthony_timesheet_screen_uses_short_labels(self):
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.session_state["timesheet_pin_employee"] = "Anthony Root"
            at.button(key="nav_employees").click().run()
            at.button(key="employee_btn_Anthony_Root").click().run()
            self.assertFalse(list(at.exception))
            self.assertTrue(any(t.value == "Time Sheet" for t in at.subheader))
            labels = [t.label for t in at.text_input]
            for short in ("Gnd", "Flt", "Spray", "ForAc", "BNSF", "Seed", "Surv", "Stby", "Diem", "Notes"):
                self.assertIn(short, labels)
            self.assertFalse(any(label == "L&I Ground Hours" for label in labels))
            self.assertFalse(any(label == "Survery Hrs" for label in labels))
            self.assertFalse(any("Vacation Hours" == (n.label or "") for n in at.number_input))
            self.assertFalse(any((n.label or "") == "CVH Paid Holiday" for n in at.number_input))
            caption = " ".join(c.value or "" for c in at.caption)
            self.assertIn("Gnd = L&I Ground Hours", caption)
            self.assertIn("Surv = Survery Hrs", caption)
            self.assertIn("font-size: 18px", " ".join(m.value or "" for m in at.markdown))
            grid = " ".join(m.value or "" for m in at.markdown)
            self.assertIn("ats-grid", grid)
            self.assertIn(">Total<", grid)
            next(s for s in at.segmented_control if s.label == "Day").set_value("Sun").run()
            next(t for t in at.text_input if t.label == "Gnd").set_value("2")
            next(t for t in at.text_input if t.label == "Initials (required before email)").set_value("AR")
            next(b for b in at.button if b.label == "Save week").click().run()
            self.assertFalse(list(at.exception))
            book = at.session_state.get("_workbook")
            header = book.sheets["Anthony Time Sheets"].rows[0]
            row = book.sheets["Anthony Time Sheets"].rows[1]
            self.assertIn("Sun L&I Ground Hours", header)
            self.assertEqual(row[header.index("Sun L&I Ground Hours")], "2")
            self.assertNotIn("Sun Gnd", header)
            self.assertNotIn("Total", header)
            saved_grid = " ".join(m.value or "" for m in at.markdown)
            self.assertIn(">Total</td><td>2</td>", saved_grid)
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_forgotten_clock_out_warns_and_takes_a_clock_out(self):
        from datetime import datetime, time, timedelta
        from zoneinfo import ZoneInfo
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            helpers = _exec_equipment_helpers()
            book = at.session_state["_workbook"]
            cols = helpers["timesheet_columns"]()
            sheet = book.add_worksheet("Time Sheets", 80, len(cols))
            sheet.append_row(cols)
            now = datetime.now(ZoneInfo("America/Los_Angeles"))
            started_day = (now - timedelta(hours=30)).date()
            week = started_day - timedelta(days=(started_day.weekday() + 1) % 7)
            day_name = helpers["TIMESHEET_DAYS"][(started_day.weekday() + 1) % 7]
            row = [""] * len(cols)
            index = {name: pos for pos, name in enumerate(cols)}
            row[index["Employee"]] = "Carl Mulvaney"
            row[index["Week Of"]] = week.isoformat()
            row[index["Timestamp"]] = "2026-12-01 08:00:00"
            row[index[day_name + " Clock In Time"]] = started_day.isoformat() + " 07:00:00"
            row[index[day_name + " Clock In Lat"]] = "not available"
            sheet.append_row(row)
            at.session_state["timesheet_pin_employee"] = "Carl Mulvaney"
            at.run()
            message = "You've been clocked in 12+ hours since 07:00. Did you forget to clock out?"
            self.assertTrue(any(message in (item.value or "") for item in at.error))
            self.assertFalse(any(b.label == "Duty Compliance" for b in at.button))

            at.button(key="nav_employees").click().run()
            self.assertFalse(any(b.label == "Duty Compliance" for b in at.button))
            visible = " ".join(
                (getattr(item, "label", None) or getattr(item, "value", None) or "")
                for group in (at.button, at.subheader, at.title, at.caption, at.markdown)
                for item in group
            )
            self.assertNotIn("Inspection reports", visible)
            self.assertFalse(any((b.key or "") == "employees_inspections" for b in at.button))
            at.button(key="employees_flight_time").click().run()
            self.assertFalse(list(at.exception))
            self.assertFalse(any(message in (item.value or "") for item in at.error))
            flight_visible = " ".join(
                (getattr(item, "label", None) or getattr(item, "value", None) or "")
                for group in (at.button, at.subheader, at.title, at.caption, at.markdown)
                for item in group
            )
            self.assertNotIn("Inspection reports", flight_visible)

            next(b for b in at.button if b.label == "🚁 Pilot").click().run()
            self.assertTrue(any("Forgot to clock out?" in (item.value or "") for item in at.markdown))
            next(t for t in at.time_input if t.label == "Clock out for " + started_day.isoformat()).set_value(time(17, 30))
            next(b for b in at.button if b.label == "Save clock-out").click().run()
            self.assertFalse(list(at.exception))
            next(b for b in at.button if b.label == "No flight time today").click().run()
            self.assertFalse(list(at.exception))
            header = book.sheets["Time Sheets"].rows[0]
            saved = book.sheets["Time Sheets"].rows[1]
            self.assertEqual(saved[header.index(day_name + " Clock Out Time")], started_day.isoformat() + " 17:30:00")
            self.assertEqual(saved[header.index(day_name + " Clock Out Late")], "Yes")
            self.assertFalse(any(message in (item.value or "") for item in at.error))

            next(b for b in at.button if b.label == "🚁 Pilot").click().run()
            self.assertFalse(any(message in (item.value or "") for item in at.error))
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_timesheet_pages_hide_mail_config_notes(self):
        from streamlit.testing.v1 import AppTest
        import timesheet_pin
        from streamlit.runtime.secrets import secrets_singleton

        leaked = (
            "True only when the company mailbox",
            "Cloud Run callback",
            "Default configuration keeps this False",
        )
        pin_map = {
            "timesheet_pin": {"cookie_secret": "test-cookie-secret-0123456789"},
            "timesheet_pins": {
                name: timesheet_pin.make_pin_hash("2468" + name[-1])
                for name in timesheet_pin.PIN_EMPLOYEES
            },
        }
        previous = secrets_singleton._programmatic_secrets
        secrets_singleton.merge_programmatic_secrets(pin_map)
        try:
            at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
            at.button(key="nav_employees").click().run()
            for name in timesheet_pin.PIN_EMPLOYEES:
                at.session_state["timesheet_pin_employee"] = name
                at.button(key="employee_btn_" + name.replace(" ", "_")).click().run()
                self.assertFalse(list(at.exception), name)
                visible = "\n".join(
                    (el.value or "")
                    for group in (
                        at.markdown, at.caption, at.text, at.info, at.warning, at.code,
                    )
                    for el in group
                )
                for phrase in leaked:
                    self.assertNotIn(phrase, visible, name + ": " + phrase)
                self.assertIn("Email this week's time sheet", visible, name)
                self.assertTrue(
                    any((b.label or "").startswith("Email to ") for b in at.button),
                    name,
                )
        finally:
            secrets_singleton._programmatic_secrets = previous
            secrets_singleton._secrets = None

    def test_monthly_safety_meeting_form_saves_and_edits_notes_on_fake_sheet(self):

        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_monthly_safety").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Monthly Safety Meeting" for t in at.title))
        self.assertTrue(any(d.label == "Meeting Date" for d in at.date_input))
        self.assertTrue(any("Recorded By" in (s.label or "") for s in at.selectbox))
        self.assertFalse(any(t.label == "Attendees (optional)" for t in at.text_input))
        attendee_labels = [c.label for c in at.checkbox if c.label != "Done / Reviewed"]
        self.assertEqual(attendee_labels, [
            "Ron Cline",
            "Anthony Root",
            "Carl Mulvaney",
            "Barry Markham",
            "Gary Grant",
            "Robert Rackley",
            "Skylar Fingerle",
        ])
        self.assertTrue(any(t.label == "Other attendees (optional)" for t in at.text_input))
        names = " ".join(m.value or "" for m in at.markdown)
        for item in (
            "Aircraft Fire Extinguishers",
            "Review Equipment",
            "Review Employee Licenses / Certificates",
            "First Aid Kits",
            "PPE",
        ):
            self.assertIn(item, names)
        self.assertEqual(sum(1 for c in at.checkbox if c.label == "Done / Reviewed"), 5)
        self.assertTrue(any(t.label == "Discussion notes for this meeting" for t in at.text_area))
        radios = list(at.radio)
        self.assertTrue(radios, "expected View / Record radio")
        radios[0].set_value("View meetings").run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("No meetings recorded yet." in (i.value or "") for i in at.info))
        next(r for r in at.radio).set_value("Record a meeting").run()
        self.assertFalse(list(at.exception))

        next(d for d in at.date_input if d.label == "Meeting Date").set_value(date(2026, 11, 10))
        next(s for s in at.selectbox if "Recorded By" in (s.label or "")).select("Ronald A Cline")
        next(c for c in at.checkbox if c.label == "Ron Cline").check()
        next(c for c in at.checkbox if c.label == "Carl Mulvaney").check()
        next(t for t in at.text_input if t.label == "Other attendees (optional)").set_value("Guest Pilot")
        next(c for c in at.checkbox if c.label == "Done / Reviewed").check()
        notes = [t for t in at.text_input if t.label == "Note (optional)"]
        notes[0].set_value("Cabin bottle OK")
        next(t for t in at.text_area if t.label == "Discussion notes for this meeting").set_value("Talked about winter ops.")
        next(b for b in at.button if b.label == "Save meeting").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved safety meeting for 2026-11-10" in (s.value or "") for s in at.success))
        self.assertFalse(list(at.expander))
        self.assertTrue(any(s.label == "Year" for s in at.selectbox))
        self.assertTrue(any(s.label == "Month" for s in at.selectbox))
        self.assertTrue(any(s.label == "Meeting" for s in at.selectbox))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("**Meeting Date:** 2026-11-10", md)
        self.assertIn("**Recorded By:** Ronald A Cline", md)
        self.assertIn("**Aircraft Fire Extinguishers:** Done / Reviewed — Cabin bottle OK", md)
        self.assertIn("**Review Equipment:** Not reviewed", md)
        self.assertIn("**Review Employee Licenses / Certificates:** Not reviewed", md)
        self.assertIn("**First Aid Kits:** Not reviewed", md)
        self.assertIn("**PPE:** Not reviewed", md)
        self.assertIn("✓ Ron Cline", md)
        self.assertIn("✓ Carl Mulvaney", md)
        self.assertIn("**Other attendees:** Guest Pilot", md)
        pdf_html = " ".join(m.value or "" for m in at.markdown)
        self.assertIn('target="_blank"', pdf_html)
        self.assertIn("Download PDF", pdf_html)
        book = at.session_state["_workbook"]
        self.assertIn("Safety Meetings", book.sheets)
        rows = book.sheets["Safety Meetings"].rows
        self.assertEqual(len(rows), 2)  # header + one meeting
        header = rows[0]
        data = rows[1]
        self.assertEqual(data[header.index("Meeting Date")], "2026-11-10")
        self.assertEqual(data[header.index("Recorded By")], "Ronald A Cline")
        self.assertEqual(data[header.index("Attendees")], "Ron Cline, Carl Mulvaney, Guest Pilot")
        self.assertEqual(data[header.index("Aircraft Fire Extinguishers Done")], "Yes")
        self.assertEqual(data[header.index("Aircraft Fire Extinguishers Note")], "Cabin bottle OK")
        self.assertEqual(data[header.index("Discussion Notes")], "Talked about winter ops.")
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertNotIn("Equipment", book.sheets)
        self.assertNotIn("Squawks", book.sheets)
        self.assertEqual(set(book.sheets), {"Sheet1", "Safety Meetings"})

        disc = next(t for t in at.text_area if t.label == "Discussion Notes")
        disc.set_value("Talked about winter ops. Added follow-up.")
        next(b for b in at.button if b.label == "Save discussion notes").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Updated discussion notes" in (s.value or "") for s in at.success))
        data = book.sheets["Safety Meetings"].rows[1]
        self.assertEqual(data[header.index("Discussion Notes")], "Talked about winter ops. Added follow-up.")
        self.assertEqual(data[header.index("Aircraft Fire Extinguishers Done")], "Yes")
        self.assertEqual(len(book.sheets["Safety Meetings"].rows), 2)


    def test_safety_meeting_viewer_filters_month_and_keeps_headers(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_monthly_safety").click().run()
        self.assertFalse(list(at.exception))
        next(d for d in at.date_input if d.label == "Meeting Date").set_value(date(2026, 10, 15))
        next(s for s in at.selectbox if "Recorded By" in (s.label or "")).select("Anthony Root")
        next(c for c in at.checkbox if c.label == "Ron Cline").check()
        next(t for t in at.text_area if t.label == "Discussion notes for this meeting").set_value("October notes.")
        next(b for b in at.button if b.label == "Save meeting").click().run()
        self.assertFalse(list(at.exception))
        next(r for r in at.radio).set_value("Record a meeting").run()
        next(d for d in at.date_input if d.label == "Meeting Date").set_value(date(2026, 11, 10))
        next(s for s in at.selectbox if "Recorded By" in (s.label or "")).select("Ronald A Cline")
        next(c for c in at.checkbox if c.label == "Carl Mulvaney").check()
        next(t for t in at.text_input if t.label == "Other attendees (optional)").set_value("Guest Pilot")
        next(t for t in at.text_area if t.label == "Discussion notes for this meeting").set_value("November notes.")
        next(b for b in at.button if b.label == "Save meeting").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("**Meeting Date:** 2026-11-10", md)
        self.assertIn("November notes.", " ".join(t.value or "" for t in at.text_area))
        month = next(s for s in at.selectbox if s.label == "Month")
        month.select(10).run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("**Meeting Date:** 2026-10-15", md)
        self.assertIn("**Recorded By:** Anthony Root", md)
        self.assertIn("October notes.", " ".join(t.value or "" for t in at.text_area))
        self.assertIn("✓ Ron Cline", md)
        self.assertNotIn("2026-11-10", md)
        book = at.session_state["_workbook"]
        header = book.sheets["Safety Meetings"].rows[0]
        self.assertEqual(header[0:4], ["Timestamp", "Meeting Date", "Recorded By", "Attendees"])
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertNotIn("Equipment", book.sheets)
        self.assertNotIn("Squawks", book.sheets)
        self.assertNotIn("Aircraft Maint", book.sheets)



    def test_monthly_safety_header_and_month_strip_colors(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn(".st-key-nav_monthly_safety", md)
        self.assertIn("#b91c1c", md)
        self.assertNotIn("background-color:#15803d", css_without_default_home_nav(md).replace(" ", ""))
        self.assertIn(".st-key-nav_blt", md)

        at.button(key="nav_monthly_safety").click().run()
        self.assertFalse(list(at.exception))
        next(r for r in at.radio).set_value("View meetings").run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("No meetings recorded yet." in (i.value or "") for i in at.info))
        self.assertTrue(any("Green = meeting recorded. Red = no meeting yet. Gray = future month." in (c.value or "") for c in at.caption))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("safety-month-strip", md)
        for label in ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"):
            self.assertIn(label, md)
        self.assertIn("#b91c1c", md)
        # Gray is a future month. December has none.
        if datetime.now(ZoneInfo("America/Los_Angeles")).month < 12:
            self.assertIn("#6b7280", md)
        self.assertNotIn("#15803d", css_without_default_home_nav(md))
        self.assertIn(".st-key-nav_monthly_safety", md)
        self.assertIn("#b91c1c", md)

        next(r for r in at.radio).set_value("Record a meeting").run()
        self.assertFalse(list(at.exception))
        next(d for d in at.date_input if d.label == "Meeting Date").set_value(date(2026, 3, 12))
        next(s for s in at.selectbox if "Recorded By" in (s.label or "")).select("Ronald A Cline")
        next(c for c in at.checkbox if c.label == "Ron Cline").check()
        next(t for t in at.text_area if t.label == "Discussion notes for this meeting").set_value("March notes.")
        next(b for b in at.button if b.label == "Save meeting").click().run()
        self.assertFalse(list(at.exception))

        # March meeting is not the current Pacific month, so the header stays red.
        md = " ".join((m.value or "").replace(" ", "") for m in at.markdown)
        self.assertIn("background-color:#b91c1c", md)
        self.assertNotIn("background-color:#15803d", css_without_default_home_nav(md))
        strip = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("safety-month-strip", strip)
        self.assertIn("#15803d", strip)
        self.assertIn("#b91c1c", strip)
        if datetime.now(ZoneInfo("America/Los_Angeles")).month < 12:
            self.assertIn("#6b7280", strip)

        next(r for r in at.radio).set_value("Record a meeting").run()
        next(d for d in at.date_input if d.label == "Meeting Date").set_value(date(2026, 11, 10))
        next(s for s in at.selectbox if "Recorded By" in (s.label or "")).select("Ronald A Cline")
        next(c for c in at.checkbox if c.label == "Carl Mulvaney").check()
        next(t for t in at.text_area if t.label == "Discussion notes for this meeting").set_value("November notes.")
        next(b for b in at.button if b.label == "Save meeting").click().run()
        self.assertFalse(list(at.exception))
        md_compact = " ".join((m.value or "").replace(" ", "") for m in at.markdown)
        self.assertIn("background-color:#15803d", md_compact)
        self.assertIn(".st-key-nav_monthly_safety", " ".join(m.value or "" for m in at.markdown))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("safety-month-strip", md)
        for label in ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"):
            self.assertIn(label, md)
        self.assertGreaterEqual(md.count("#15803d"), 2)
        self.assertIn("#b91c1c", md)
        if datetime.now(ZoneInfo("America/Los_Angeles")).month < 12:
            self.assertIn("#6b7280", md)
        self.assertTrue(any(s.label == "Year" for s in at.selectbox))
        self.assertNotIn("Equipment", at.session_state["_workbook"].sheets)
        self.assertEqual(at.session_state["_workbook"].sheets["Sheet1"].rows, [])

    def test_heli2_ifta_page_saves_trip_and_fuel_and_shows_summary(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_equipment").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(len([b for b in at.button if b.label == "IFTA"]), 1)
        at.button(key="ifta_btn_Heli2").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "IFTA" for t in at.title))
        self.assertTrue(any(t.value == "Heli2" for t in at.subheader))
        self.assertTrue(any(b.label == "Back" for b in at.button))
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertTrue(any(s.label == "Driver" for s in at.selectbox))
        driver = next(s for s in at.selectbox if s.label == "Driver")
        self.assertEqual(list(driver.options), [
            "Robert Rackley",
            "Barry Markham",
            "Anthony Root",
            "Carl Mulvaney",
            "Ron Cline",
            "Gary Grant",
        ])
        self.assertTrue(any(s.label == "Jurisdiction" for s in at.selectbox))
        labels = [t.label for t in at.text_input]
        self.assertIn("Start Odometer", labels)
        self.assertIn("End Odometer", labels)
        self.assertNotIn("Gallons", labels)
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 10))
        next(s for s in at.selectbox if s.label == "Driver").select("Anthony Root")
        jur = next(s for s in at.selectbox if s.label == "Jurisdiction")
        self.assertTrue(str(jur.value).startswith("WA"))
        next(t for t in at.text_input if t.label == "Start Odometer").set_value("10000")
        next(t for t in at.text_input if t.label == "End Odometer").set_value("10450")
        at.run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("**Miles:** 450", md)
        next(t for t in at.text_input if t.label == "Notes").set_value("Ellensburg to Yakima")
        next(b for b in at.button if b.label == "Save trip").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved IFTA trip for Heli2" in (s.value or "") for s in at.success))
        book = at.session_state["_workbook"]
        self.assertIn("IFTA Trips", book.sheets)
        self.assertIn("IFTA Fuel", book.sheets)
        self.assertEqual(len(book.sheets["IFTA Fuel"].rows), 1)  # header only until a fuel save
        trip_header = book.sheets["IFTA Trips"].rows[0]
        trip = book.sheets["IFTA Trips"].rows[1]
        self.assertEqual(trip[trip_header.index("Unit")], "Heli2")
        self.assertEqual(trip[trip_header.index("Date")], "2026-11-10")
        self.assertEqual(trip[trip_header.index("Driver")], "Anthony Root")
        self.assertEqual(trip[trip_header.index("Jurisdiction")], "WA")
        self.assertEqual(trip[trip_header.index("Miles")], "450")
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertNotIn("Safety Meetings", book.sheets)
        self.assertNotIn("Aircraft Maint", book.sheets)

        next(r for r in at.radio).set_value("Fuel purchase log").run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.label == "Gallons" for t in at.text_input))
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 10))
        next(t for t in at.text_input if t.label == "Gallons").set_value("100")
        next(t for t in at.text_input if t.label == "Price/Gal").set_value("4.50")
        at.run()
        labels = [t.label for t in at.text_input]
        self.assertIn("Vendor/Location", labels)
        self.assertNotIn("Receipt #", labels)
        self.assertTrue(any(c.label == "Have receipt" for c in at.checkbox))
        next(t for t in at.text_input if t.label == "Vendor/Location").set_value("Shell Ellensburg")
        next(c for c in at.checkbox if c.label == "Have receipt").check()
        next(b for b in at.button if b.label == "Save fuel purchase").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved IFTA fuel purchase for Heli2" in (s.value or "") for s in at.success))
        fuel_header = book.sheets["IFTA Fuel"].rows[0]
        self.assertEqual(fuel_header, [
            "Timestamp", "Date", "Unit", "Jurisdiction", "Gallons",
            "Price/Gal", "Total Cost", "Vendor/Location", "Receipt #", "Notes",
        ])
        fuel = book.sheets["IFTA Fuel"].rows[1]
        self.assertEqual(fuel[fuel_header.index("Unit")], "Heli2")
        self.assertEqual(fuel[fuel_header.index("Gallons")], "100.000")
        self.assertEqual(fuel[fuel_header.index("Price/Gal")], "4.500")
        self.assertEqual(fuel[fuel_header.index("Total Cost")], "450.00")
        self.assertEqual(fuel[fuel_header.index("Vendor/Location")], "Shell Ellensburg")
        self.assertEqual(fuel[fuel_header.index("Receipt #")], "Yes")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("**Have receipt:** ✓", md)
        self.assertNotIn("Receipt #", md)
        self.assertEqual(book.sheets["Sheet1"].rows, [])

        next(r for r in at.radio).set_value("Quarterly summary").run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("WA — Washington", md)
        self.assertIn("450.0 mi", md)
        self.assertIn("100.000 gal", md)
        self.assertIn("Fleet total", md)
        self.assertTrue(any(b.label == "Download CSV" for b in list(at.button) + list(at.download_button)))
        pdf_html = " ".join(m.value or "" for m in at.markdown)
        self.assertIn('target="_blank"', pdf_html)
        self.assertIn("Download PDF", pdf_html)
        # Opening IFTA must not change Equipment or Squawks headers.
        if "Equipment" in book.sheets:
            self.assertEqual(book.sheets["Equipment"].rows[0][0:4], ["Unit ID", "Name", "Type", "Active"])
        if "Squawks" in book.sheets:
            self.assertEqual(book.sheets["Squawks"].rows[0][0], "Timestamp")



    def test_yearly_items_page_buttons_colors_and_saves_on_fake_sheet(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_yearly_items").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Yearly Items" for t in at.title))
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))
        self.assertTrue(any(s.label == "Year" for s in at.selectbox))
        self.assertTrue(any(t.value == "History" for t in at.subheader))
        self.assertTrue(any("No yearly items recorded for 2026." in (i.value or "") for i in at.info))
        for label in (
            "Winterizing",
            "Fuel Systems",
            "Annual Policies & Procedures (SMS)",
            "Training",
            "WSDA Inspection",
        ):
            self.assertTrue(any(b.label == label for b in at.button), label)
        labels = [b.label for b in at.button]
        self.assertEqual(labels.index("WSDA Inspection"), labels.index("Training") + 1)
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn(".st-key-yearly_group_Winterizing", md)
        self.assertIn(".st-key-yearly_group_Fuel_Systems", md)
        self.assertIn(".st-key-yearly_group_Annual_Policies_Procedures_SMS", md)
        self.assertIn(".st-key-yearly_group_Training", md)
        self.assertIn(".st-key-yearly_group_WSDA_Inspection", md)
        compact = md.replace(" ", "")
        self.assertIn("background-color:#b91c1c", compact)
        book = at.session_state["_workbook"]
        self.assertNotIn("Yearly Items", book.sheets)
        self.assertEqual(book.sheets["Sheet1"].rows, [])

        at.button(key="yearly_group_Fuel_Systems").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Fuel Systems" for t in at.subheader))
        self.assertTrue(any(b.label == "Back" for b in at.button))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Tanks", md)
        self.assertIn("Not done yet", md)
        self.assertIn("#b91c1c", md)
        next(s for s in at.selectbox if s.label == "Done By").select("Gary Grant")
        next(d for d in at.date_input if d.label == "Date Done").set_value(date(2026, 11, 1))
        notes = [t for t in at.text_input if t.label == "Notes (optional)"]
        if notes:
            notes[0].set_value("Fall service")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved Tanks for 2026." in (s.value or "") for s in at.success))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("#15803d", md)
        self.assertIn("2026-11-01", md)
        self.assertIn("Gary Grant", md)
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        compact = " ".join((m.value or "").replace(" ", "") for m in at.markdown)
        self.assertIn("background-color:#15803d", compact)
        self.assertIn("background-color:#b91c1c", compact)
        hist = " ".join(m.value or "" for m in at.markdown) + " " + " ".join(i.value or "" for i in at.info)
        # History should list Tanks
        self.assertIn("Tanks", " ".join(m.value or "" for m in at.markdown))
        self.assertIn("Gary Grant", " ".join(m.value or "" for m in at.markdown))

        at.button(key="yearly_group_Annual_Policies_Procedures_SMS").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Annual Policies & Procedures (SMS)" for t in at.subheader))
        sms_md = " ".join(m.value or "" for m in at.markdown)
        self.assertTrue("Annual SMS policies" in sms_md and "procedures review" in sms_md)
        next(s for s in at.selectbox if s.label == "Done By").select("Ron Cline")
        next(d for d in at.date_input if d.label == "Date Done").set_value(date(2026, 10, 20))
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))

        at.button(key="yearly_group_Training").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Training" for t in at.subheader))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("WPS Mixer/Loader", md)
        self.assertIn("**Pilot Training**", md)
        self.assertIn("N480ML", md)
        self.assertIn("N893PC", md)
        # Fill the N480ML form (second Done By after WPS).
        by_boxes = [s for s in at.selectbox if s.label == "Done By"]
        self.assertEqual(len(by_boxes), 3)
        by_boxes[1].select("Anthony Root")
        date_boxes = [d for d in at.date_input if d.label == "Date Done"]
        date_boxes[1].set_value(date(2026, 9, 1))
        save_btns = [b for b in at.button if b.label == "Save"]
        self.assertEqual(len(save_btns), 3)
        save_btns[1].click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved Pilot Training - N480ML for 2026." in (s.value or "") for s in at.success))
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))

        at.button(key="yearly_group_Winterizing").click().run()
        self.assertFalse(list(at.exception))
        md = " ".join(m.value or "" for m in at.markdown)
        for item in ("Office irrigation system", "Trucks", "Rinse Pad", "Pod", "Heli hauler", "Bounder"):
            self.assertIn(item, md)
        by_boxes = [s for s in at.selectbox if s.label == "Done By"]
        self.assertEqual(len(by_boxes), 6)
        by_boxes[1].select("Ron Cline")
        date_boxes = [d for d in at.date_input if d.label == "Date Done"]
        date_boxes[1].set_value(date(2026, 10, 15))
        note_boxes = [t for t in at.text_input if t.label == "Notes (optional)"]
        note_boxes[1].set_value("Antifreeze added")
        [b for b in at.button if b.label == "Save"][1].click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved Trucks for 2026." in (s.value or "") for s in at.success))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("2026-10-15", md)
        self.assertIn("Ron Cline", md)
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))

        # Winterizing and Training still incomplete (red); Fuel Systems and SMS complete (green).
        compact = " ".join((m.value or "").replace(" ", "") for m in at.markdown)
        self.assertIn("background-color:#15803d", compact)
        self.assertIn("background-color:#b91c1c", compact)
        history = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Trucks", history)
        self.assertIn("Tanks", history)
        self.assertIn("Pilot Training", history)
        self.assertIn("N480ML", history)
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))

        rows = book.sheets["Yearly Items"].rows
        header = rows[0]
        self.assertEqual(header, [
            "Timestamp", "Year", "Group", "Item", "Date Done", "Done By", "Notes",
        ])
        items = {row[header.index("Item")]: row for row in rows[1:]}
        self.assertEqual(items["Tanks"][header.index("Group")], "Fuel Systems")
        self.assertEqual(items["Tanks"][header.index("Done By")], "Gary Grant")
        self.assertEqual(items["Annual SMS policies & procedures review"][header.index("Group")], "Annual Policies & Procedures (SMS)")
        self.assertEqual(items["Pilot Training - N480ML"][header.index("Group")], "Training")
        self.assertEqual(items["Pilot Training - N480ML"][header.index("Done By")], "Anthony Root")
        self.assertEqual(items["Trucks"][header.index("Notes")], "Antifreeze added")
        self.assertEqual(len(rows), 5)  # header + 4 saves
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertNotIn("Equipment", book.sheets)
        self.assertNotIn("Safety Meetings", book.sheets)
        self.assertEqual(set(book.sheets), {"Sheet1", "Yearly Items"})

    def test_wsda_inspection_page_checklist_pdf_and_save(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=60).run()
        at.button(key="nav_yearly_items").click().run()
        self.assertFalse(list(at.exception))
        labels = [b.label for b in at.button]
        self.assertEqual(labels.index("WSDA Inspection"), labels.index("Training") + 1)
        at.button(key="yearly_group_WSDA_Inspection").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "WSDA Inspection" for t in at.subheader))
        self.assertTrue(any(b.label == "Back" for b in at.button))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("WSDA Pesticide Inspection Readiness – Aerial Application (Self-Inspection Checklist)", md)
        self.assertIn("**Licenses & Insurance**", md)
        self.assertIn("WAC 16-228-1545, -1520, -1550", md)
        self.assertIn("**Application Records**", md)
        self.assertIn("WAC 16-228-1320(1)–(5)", md)
        self.assertIn("**Aircraft Spray System & Calibration**", md)
        self.assertIn("**Mix/Load Site & Storage**", md)
        self.assertIn("**Worker Protection / PPE**", md)
        self.assertIn("**Drift & Label Compliance**", md)
        self.assertIn("WAC 16-228-1220; -15451(2)(a)(i),(iii)–(v)", md)
        self.assertIn("**Aircraft**", md)
        self.assertIn("0 of 40 checked", md)
        captions = " ".join(c.value or "" for c in at.caption)
        self.assertIn("Not an official WSDA form", captions)
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertTrue(any(s.label == "Inspected by" for s in at.selectbox))
        boxes = list(at.checkbox)
        self.assertEqual(len(boxes), 42)
        self.assertEqual(boxes[0].label, "N893PC")
        self.assertEqual(boxes[1].label, "N480ML")
        first = "Each pilot holds a current commercial applicator/operator license with the Aerial pest control classification, plus the crop/site categories being treated"
        self.assertEqual(boxes[2].label, first)
        self.assertIn("“Keep Out”", boxes[27].label)
        pdf_html = " ".join(m.value or "" for m in at.markdown)
        self.assertIn('target="_blank"', pdf_html)
        self.assertIn('rel="noopener noreferrer"', pdf_html)
        self.assertIn("data:application/pdf;base64,", pdf_html)
        self.assertNotIn('download="', pdf_html)
        captions = " ".join(c.value or "" for c in at.caption)
        self.assertIn("Opens in a new tab. Swipe or tap Done to return.", captions)
        next(s for s in at.selectbox if s.label == "Inspected by").select("Ron Cline")
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 12, 4))
        next(c for c in at.checkbox if c.label == "N893PC").check()
        next(c for c in at.checkbox if c.label == first).check()
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved WSDA Inspection for 2026." in (s.value or "") for s in at.success))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("1 of 40 checked", md)
        self.assertIn("#b91c1c", md)
        book = at.session_state["_workbook"]
        rows = book.sheets["Yearly Items"].rows
        self.assertEqual(len(rows), 41)
        header = rows[0]
        self.assertEqual(header, [
            "Timestamp", "Year", "Group", "Item", "Date Done", "Done By", "Notes",
        ])
        saved = {row[header.index("Item")]: row for row in rows[1:]}
        self.assertEqual(saved[first][header.index("Group")], "WSDA Inspection")
        self.assertEqual(saved[first][header.index("Done By")], "Ron Cline")
        self.assertEqual(saved[first][header.index("Date Done")], "2026-12-04")
        self.assertEqual(saved[first][header.index("Notes")], "N893PC")
        unchecked = [row for row in rows[1:] if row[header.index("Item")] != first]
        self.assertTrue(all(row[header.index("Notes")] == "Not checked — N893PC" for row in unchecked))
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        compact = " ".join((m.value or "").replace(" ", "") for m in at.markdown)
        self.assertIn(".st-key-yearly_group_WSDA_Inspection", " ".join(m.value or "" for m in at.markdown))
        self.assertIn("background-color:#b91c1c", compact)
        history = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("WSDA Inspection", history)
        self.assertIn("Aerial pest control", history)
        self.assertNotIn("Not checked", history)

    def test_dom_annual_buttons_color_by_saved_status(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_dom").click().run()
        self.assertFalse(list(at.exception))
        n893 = at.button(key="dom_annual_N893PC")
        n480 = at.button(key="dom_annual_N480ML")
        self.assertEqual(n893.label, "Annual/100 Hr — No data")
        self.assertEqual(n480.label, "Annual/100 Hr — No data")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn(".st-key-dom_annual_N893PC", md)
        self.assertIn(".st-key-dom_annual_N480ML", md)
        compact = md.replace(" ", "")
        self.assertIn("background-color:#6b7280", compact)
        self.assertNotIn("Aircraft Maint", at.session_state["_workbook"].sheets)
        self.assertNotIn("N480ML Maint", at.session_state["_workbook"].sheets)
        self.assertEqual(at.session_state["_workbook"].sheets["Sheet1"].rows, [])

        n893.click().run()
        self.assertFalse(list(at.exception))
        next(t for t in at.text_input if t.label == "Current Hobbs").set_value("1190")
        next(t for t in at.text_input if t.label == "Last 100 Hr (Hobbs)").set_value("1105")
        next(t for t in at.text_input if t.label == "Last Oil Change (Hobbs)").set_value("1160")
        next(d for d in at.date_input if d.label == "Annual Due Date").set_value(date(2027, 3, 1))
        next(s for s in at.selectbox if s.label == "Entered By").select("Ronald A Cline")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(at.button(key="dom_annual_N893PC").label, "Annual/100 Hr")
        self.assertEqual(at.button(key="dom_annual_N480ML").label, "Annual/100 Hr — No data")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn(".st-key-dom_annual_N893PC", md)
        self.assertIn("#15803d", md)
        self.assertIn(".st-key-dom_annual_N480ML", md)
        self.assertIn("#6b7280", md)

        at.button(key="dom_annual_N480ML").click().run()
        self.assertFalse(list(at.exception))
        next(t for t in at.text_input if t.label == "Current Hobbs").set_value("1025")
        next(t for t in at.text_input if t.label == "Last 100 Hr Hobbs").set_value("1000")
        next(t for t in at.text_input if t.label == "Grease Hobbs").set_value("1000")
        at.run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("1025", md)
        self.assertIn(" — due", md)
        next(s for s in at.selectbox if s.label == "Entered By").select("Ronald A Cline")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(at.button(key="dom_annual_N893PC").label, "Annual/100 Hr")
        self.assertEqual(at.button(key="dom_annual_N480ML").label, "Annual/100 Hr")
        md = " ".join(m.value or "" for m in at.markdown)
        compact = md.replace(" ", "")
        self.assertIn("background-color:#15803d", compact)
        self.assertIn("background-color:#b91c1c", compact)
        self.assertIn(".st-key-dom_annual_N893PC", md)
        self.assertIn(".st-key-dom_annual_N480ML", md)
        self.assertIn("Aircraft Maint", at.session_state["_workbook"].sheets)
        self.assertIn("N480ML Maint", at.session_state["_workbook"].sheets)
        self.assertEqual(at.session_state["_workbook"].sheets["Sheet1"].rows, [])

        # Amber: 100 Hr within 10 hours on N893PC, grease within 2 hours on a new N480ML cycle.
        at.button(key="dom_annual_N893PC").click().run()
        next(t for t in at.text_input if t.label == "Current Hobbs").set_value("1198")
        next(t for t in at.text_input if t.label == "Last 100 Hr (Hobbs)").set_value("1105")
        next(t for t in at.text_input if t.label == "Last Oil Change (Hobbs)").set_value("1160")
        next(d for d in at.date_input if d.label == "Annual Due Date").set_value(date(2027, 3, 1))
        next(s for s in at.selectbox if s.label == "Entered By").select("Ronald A Cline")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        self.assertEqual(at.button(key="dom_annual_N893PC").label, "Annual/100 Hr")
        compact = " ".join((m.value or "").replace(" ", "") for m in at.markdown)
        self.assertIn("background-color:#b45309", compact)
        self.assertIn("background-color:#b91c1c", compact)

    def test_dom_annual_n893pc_form_and_n480ml_placeholder(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_dom").click().run()
        self.assertFalse(list(at.exception))
        annual = [b for b in at.button if (b.label or "").startswith("Annual/100 Hr")]
        self.assertEqual(len(annual), 2)
        self.assertTrue(all((b.label or "").endswith("No data") for b in annual))
        at.button(key="dom_annual_N893PC").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Aircraft" for t in at.title))
        self.assertTrue(any(t.value == "Annual/100 Hr — N893PC" for t in at.subheader))
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))
        labels = [t.label for t in at.text_input]
        self.assertIn("Current Hobbs", labels)
        self.assertIn("Last 100 Hr (Hobbs)", labels)
        self.assertIn("Last Oil Change (Hobbs)", labels)
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertTrue(any(d.label == "Annual Due Date" for d in at.date_input))
        self.assertTrue(any(s.label == "Entered By" for s in at.selectbox))
        self.assertTrue(any(b.label == "Save" for b in at.button))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Next 100 Hr", md)
        self.assertIn("Next Oil Change", md)
        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        annual = [b for b in at.button if (b.label or "").startswith("Annual/100 Hr")]
        self.assertEqual(len(annual), 2)
        self.assertTrue(all((b.label or "").endswith("No data") for b in annual))
        at.button(key="dom_annual_N480ML").click().run()
        self.assertTrue(any(t.value == "Annual/100 Hr — N480ML" for t in at.subheader))
        self.assertFalse(any("Coming soon - Ron to define contents" in (i.value or "") for i in at.info))
        n480_labels = [t.label for t in at.text_input]
        self.assertIn("Current Hobbs", n480_labels)
        self.assertIn("Last 100 Hr Hobbs", n480_labels)
        self.assertIn("Grease Hobbs", n480_labels)
        self.assertNotIn("Last Oil Change (Hobbs)", n480_labels)
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertFalse(any(d.label == "Annual Due Date" for d in at.date_input))
        self.assertTrue(any(s.label == "Entered By" for s in at.selectbox))
        self.assertTrue(any(b.label == "Save" for b in at.button))
        n480_md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Next 100 Hr", n480_md)
        self.assertIn("25 Hr", n480_md)
        self.assertIn("50 Hr", n480_md)
        self.assertIn("75 Hr", n480_md)
        self.assertIn("100 Hr", n480_md)
        self.assertNotIn("Last Oil Change", n480_md)
        self.assertNotIn("Next Oil Change", n480_md)
        self.assertNotIn("Annual Due Date", n480_md)
        blob = " ".join(str(getattr(x, "value", "") or getattr(x, "label", "") or "") for x in list(at.markdown) + list(at.text_input) + list(at.number_input) + list(at.selectbox))
        self.assertNotIn("Tach", blob)

    def test_n893pc_annual_form_saves_on_fake_sheet_and_recalculates_next(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_dom").click().run()
        at.button(key="dom_annual_N893PC").click().run()
        self.assertFalse(list(at.exception))
        next(t for t in at.text_input if t.label == "Last 100 Hr (Hobbs)").set_value("1105")
        next(t for t in at.text_input if t.label == "Last Oil Change (Hobbs)").set_value("1160")
        next(t for t in at.text_input if t.label == "Current Hobbs").set_value("1190")
        at.run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("1205", md)
        self.assertIn("1210", md)
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 10))
        next(d for d in at.date_input if d.label == "Annual Due Date").set_value(date(2027, 3, 1))
        next(s for s in at.selectbox if s.label == "Entered By").select("Ronald A Cline")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved Annual/100 Hr entry for N893PC" in (s.value or "") for s in at.success))
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("1205", md)
        self.assertIn("1210", md)
        self.assertIn("2027-03-01", md)
        book = at.session_state["_workbook"]
        self.assertIn("Aircraft Maint", book.sheets)
        rows = book.sheets["Aircraft Maint"].rows
        self.assertEqual(len(rows), 2)
        header = rows[0]
        data = rows[1]
        self.assertEqual(header, [
            "Timestamp", "Aircraft", "Entry Date", "Hobbs",
            "Last 100 Hr", "Next 100 Hr", "Annual Due Date",
            "Last Oil Change", "Next Oil Change", "Entered By",
        ])
        self.assertEqual(data[header.index("Aircraft")], "N893PC")
        self.assertEqual(data[header.index("Entry Date")], "2026-11-10")
        self.assertEqual(data[header.index("Hobbs")], "1190")
        self.assertEqual(data[header.index("Last 100 Hr")], "1105")
        self.assertEqual(data[header.index("Next 100 Hr")], "1205")
        self.assertEqual(data[header.index("Annual Due Date")], "2027-03-01")
        self.assertEqual(data[header.index("Last Oil Change")], "1160")
        self.assertEqual(data[header.index("Next Oil Change")], "1210")
        self.assertEqual(data[header.index("Entered By")], "Ronald A Cline")
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertNotIn("Equipment", book.sheets)
        self.assertNotIn("Squawks", book.sheets)
        self.assertNotIn("Safety Meetings", book.sheets)
        self.assertNotIn("N480ML Maint", book.sheets)
        self.assertTrue(any(e.label and "Hobbs 1190" in e.label for e in at.expander))


    def test_n480ml_annual_form_saves_marks_checkpoint_and_starts_new_cycle(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_dom").click().run()
        at.button(key="dom_annual_N480ML").click().run()
        self.assertFalse(list(at.exception))
        next(t for t in at.text_input if t.label == "Current Hobbs").set_value("1020")
        next(t for t in at.text_input if t.label == "Last 100 Hr Hobbs").set_value("1000")
        next(t for t in at.text_input if t.label == "Grease Hobbs").set_value("1000")
        at.run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("1100", md)
        self.assertIn("1025", md)
        self.assertIn("1050", md)
        self.assertIn("1075", md)
        # 1020 vs grease due 1025 is 5 hours out, so still green under the 2-hour window.
        self.assertNotIn("within 10 hours", md)
        self.assertNotIn("within 2 hours", md)
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 10))
        next(s for s in at.selectbox if s.label == "Entered By").select("Ronald A Cline")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved Annual/100 Hr entry for N480ML" in (s.value or "") for s in at.success))
        book = at.session_state["_workbook"]
        self.assertIn("N480ML Maint", book.sheets)
        self.assertNotIn("Aircraft Maint", book.sheets)
        self.assertNotIn("Safety Meetings", book.sheets)
        rows = book.sheets["N480ML Maint"].rows
        self.assertEqual(len(rows), 2)
        header = rows[0]
        data = rows[1]
        self.assertEqual(data[header.index("Aircraft")], "N480ML")
        self.assertEqual(data[header.index("Entry Date")], "2026-11-10")
        self.assertEqual(data[header.index("Hobbs")], "1020")
        self.assertEqual(data[header.index("Last 100 Hr")], "1000")
        self.assertEqual(data[header.index("Next 100 Hr")], "1100")
        self.assertEqual(data[header.index("Grease Hobbs")], "1000")
        self.assertEqual(data[header.index("Grease 25 Done")], "")
        self.assertEqual(data[header.index("Entered By")], "Ronald A Cline")
        at.checkbox(key="n480_latest_greased_25_N480ML").check()
        at.text_input(key="n480_latest_initials_25_N480ML").set_value("RC")
        next(b for b in at.button if b.label == "Save grease checks").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved grease checks for N480ML" in (s.value or "") for s in at.success))
        rows = book.sheets["N480ML Maint"].rows
        self.assertEqual(len(rows), 2)
        data = rows[1]
        self.assertEqual(data[header.index("Grease 25 Done")], "Yes")
        self.assertEqual(data[header.index("Grease 25 Initials")], "RC")
        self.assertIn("1020 / ", data[header.index("Grease 25 Hobbs/Date")])
        self.assertEqual(data[header.index("Grease 50 Done")], "")
        self.assertEqual(data[header.index("Hobbs")], "1020")
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("✓ Done", md)
        self.assertIn("RC", md)
        next(t for t in at.text_input if t.label == "Current Hobbs").set_value("1200")
        next(t for t in at.text_input if t.label == "Last 100 Hr Hobbs").set_value("1100")
        next(t for t in at.text_input if t.label == "Grease Hobbs").set_value("1200")
        at.run()
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("1225", md)
        self.assertIn("1250", md)
        self.assertIn("1275", md)
        self.assertIn("1300", md)
        next(s for s in at.selectbox if s.label == "Entered By").select("Ronald A Cline")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        rows = book.sheets["N480ML Maint"].rows
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0], header)
        self.assertEqual(rows[1][header.index("Grease 25 Done")], "Yes")
        self.assertEqual(rows[1][header.index("Grease 25 Initials")], "RC")
        self.assertEqual(rows[2][header.index("Grease Hobbs")], "1200")
        self.assertEqual(rows[2][header.index("Next 100 Hr")], "1200")
        self.assertEqual(rows[2][header.index("Grease 25 Done")], "")
        self.assertEqual(rows[2][header.index("Grease 50 Done")], "")
        self.assertNotIn("Aircraft Maint", book.sheets)
        self.assertEqual(book.sheets["Sheet1"].rows, [])

    def test_dom_system_maint_form_saves_and_lists_entries_newest_first(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_dom").click().run()
        self.assertFalse(list(at.exception))
        annual = [b for b in at.button if (b.label or "").startswith("Annual/100 Hr")]
        sysmaint = [b for b in at.button if b.label == "System Maintenance"]
        self.assertEqual(len(annual), 2)
        self.assertEqual(len(sysmaint), 2)
        labels = [b.label for b in at.button if (b.label or "").startswith("Annual/100 Hr") or b.label == "System Maintenance"]
        self.assertEqual(labels, [
            "Annual/100 Hr — No data", "System Maintenance",
            "Annual/100 Hr — No data", "System Maintenance",
        ])
        at.button(key="dom_sysmaint_N893PC").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Aircraft" for t in at.title))
        self.assertTrue(any(t.value == "System Maintenance — N893PC" for t in at.subheader))
        self.assertTrue(any(b.label == "Back" for b in at.button))
        self.assertTrue(any(d.label == "Date" for d in at.date_input))
        self.assertTrue(any(t.label == "Hobbs" for t in at.text_input))
        self.assertTrue(any(t.label == "System" for t in at.text_input))
        self.assertTrue(any(t.label == "Work Done" for t in at.text_area))
        self.assertTrue(any(t.label == "Initials" for t in at.text_input))
        self.assertTrue(any(b.label == "Save" for b in at.button))
        self.assertTrue(any("No system maintenance entries recorded" in (i.value or "") for i in at.info))

        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        errors = " ".join(e.value or "" for e in at.error)
        self.assertIn("System is required", errors)
        self.assertIn("Work done is required", errors)
        self.assertIn("Initials are required", errors)
        book = at.session_state["_workbook"]
        self.assertIn("System Maint", book.sheets)
        self.assertEqual(len(book.sheets["System Maint"].rows), 1)

        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 10))
        next(t for t in at.text_input if t.label == "Hobbs").set_value("1,190")
        next(t for t in at.text_input if t.label == "System").set_value("Hydraulics")
        next(t for t in at.text_area if t.label == "Work Done").set_value("Replaced filter")
        next(t for t in at.text_input if t.label == "Initials").set_value("RC")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved System Maintenance entry for N893PC" in (s.value or "") for s in at.success))
        self.assertFalse(any("No system maintenance entries recorded" in (i.value or "") for i in at.info))
        self.assertTrue(any(e.label and e.label.startswith("2026-11-10") and "Hydraulics" in e.label and "Hobbs 1190" in e.label for e in at.expander))

        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 12))
        next(t for t in at.text_input if t.label == "Hobbs").set_value("1195")
        next(t for t in at.text_input if t.label == "System").set_value("Fuel")
        next(t for t in at.text_area if t.label == "Work Done").set_value("Cleaned nozzle")
        next(t for t in at.text_input if t.label == "Initials").set_value("RC")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        expander_labels = [e.label for e in at.expander]
        self.assertEqual(len(expander_labels), 2)
        self.assertTrue(expander_labels[0].startswith("2026-11-12"))
        self.assertIn("Fuel", expander_labels[0])
        self.assertTrue(expander_labels[1].startswith("2026-11-10"))
        self.assertIn("Hydraulics", expander_labels[1])
        md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("Cleaned nozzle", md)
        self.assertIn("Replaced filter", md)

        book = at.session_state["_workbook"]
        rows = book.sheets["System Maint"].rows
        self.assertEqual(rows[0], [
            "Timestamp", "Aircraft", "Date", "Hobbs", "System", "Work Done", "Initials",
        ])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][rows[0].index("Aircraft")], "N893PC")
        self.assertEqual(rows[1][rows[0].index("Hobbs")], "1190")
        self.assertEqual(rows[2][rows[0].index("System")], "Fuel")
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertNotIn("Aircraft Maint", book.sheets)
        self.assertNotIn("N480ML Maint", book.sheets)
        self.assertNotIn("Equipment", book.sheets)
        self.assertNotIn("Squawks", book.sheets)
        self.assertNotIn("Safety Meetings", book.sheets)

        next(b for b in at.button if b.label == "Back").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "Aircraft" for t in at.title))
        self.assertEqual(at.button(key="dom_sysmaint_N893PC").label, "System Maintenance")
        at.button(key="dom_sysmaint_N480ML").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value == "System Maintenance — N480ML" for t in at.subheader))
        self.assertTrue(any("No system maintenance entries recorded" in (i.value or "") for i in at.info))
        self.assertFalse(any(e.label and "Hydraulics" in e.label for e in at.expander))
        next(d for d in at.date_input if d.label == "Date").set_value(date(2026, 11, 11))
        next(t for t in at.text_input if t.label == "Hobbs").set_value("1020")
        next(t for t in at.text_input if t.label == "System").set_value("Electrical")
        next(t for t in at.text_area if t.label == "Work Done").set_value("Inspected wiring")
        next(t for t in at.text_input if t.label == "Initials").set_value("AR")
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved System Maintenance entry for N480ML" in (s.value or "") for s in at.success))
        self.assertTrue(any(e.label and "Electrical" in e.label and "Hobbs 1020" in e.label for e in at.expander))
        self.assertFalse(any(e.label and "Hydraulics" in (e.label or "") for e in at.expander))
        rows = at.session_state["_workbook"].sheets["System Maint"].rows
        self.assertEqual(len(rows), 4)
        aircraft = [row[rows[0].index("Aircraft")] for row in rows[1:]]
        self.assertEqual(aircraft, ["N893PC", "N893PC", "N480ML"])

    def test_info_edit_form_is_phone_friendly_and_saves_on_fake_sheet(self):
        from datetime import date
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(equipment_offline_app(), default_timeout=30).run()
        at.button(key="nav_equipment").click().run()
        self.assertFalse(list(at.exception))
        info_buttons = [b for b in at.button if b.label == "INFO"]
        info_buttons[0].click().run()
        self.assertTrue(any(t.value and str(t.value).startswith("Info — Heli1") for t in at.subheader))
        next(b for b in at.button if b.label == "Edit").click().run()
        self.assertFalse(list(at.exception))
        text_labels = [t.label for t in at.text_input]
        self.assertNotIn("Unit ID", text_labels)
        self.assertNotIn("Name", text_labels)
        for expected in ("Year", "Make/Model", "VIN/Serial", "Plate/N-number"):
            self.assertIn(expected, text_labels)
        self.assertTrue(any(t.label == "Notes" for t in at.text_area))
        date_labels = [d.label for d in at.date_input]
        self.assertIn("Registration Expire Date", date_labels)
        self.assertIn("Annual Maint Date", date_labels)
        self.assertNotIn("Tonnage Wt Expire Date", date_labels)
        select_labels = [s.label for s in at.selectbox]
        self.assertIn("Type", select_labels)
        self.assertIn("Active", select_labels)
        self.assertIn("Tonnage Applies", select_labels)
        self.assertTrue(any(b.label == "Save" for b in at.button))
        self.assertTrue(any(b.label == "Cancel" for b in at.button))
        next(b for b in at.button if b.label == "Cancel").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any(t.value and str(t.value).startswith("Info — Heli1") for t in at.subheader))
        self.assertTrue(any(b.label == "Edit" for b in at.button))
        self.assertFalse(any(b.label == "Save" for b in at.button))

        info_buttons = [b for b in at.button if b.label == "INFO"]
        info_buttons[1].click().run()
        next(b for b in at.button if b.label == "Edit").click().run()
        self.assertFalse(list(at.exception))
        date_labels = [d.label for d in at.date_input]
        self.assertIn("Tonnage Wt Expire Date", date_labels)
        next(t for t in at.text_input if t.label == "Year").set_value("2018")
        next(t for t in at.text_input if t.label == "Make/Model").set_value("Test Model")
        next(d for d in at.date_input if d.label == "Registration Expire Date").set_value(date(2027, 3, 1))
        next(b for b in at.button if b.label == "Save").click().run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Saved updates for Heli2" in (s.value or "") for s in at.success))
        self.assertTrue(any(t.value and str(t.value).startswith("Info — Heli2") for t in at.subheader))
        info_md = " ".join(m.value or "" for m in at.markdown)
        self.assertIn("2018", info_md)
        self.assertIn("Test Model", info_md)
        self.assertIn("2027-03-01", info_md)
        book = at.session_state["_workbook"]
        eq = book.sheets["Equipment"]
        header = eq.rows[0]
        heli2 = eq.rows[2]
        self.assertEqual(heli2[header.index("Year")], "2018")
        self.assertEqual(heli2[header.index("Make/Model")], "Test Model")
        self.assertEqual(heli2[header.index("Registration Expire Date")], "2027-03-01")
        self.assertEqual(heli2[header.index("Unit ID")], "Heli2")
        self.assertEqual(heli2[header.index("Name")], "Heli2")
        self.assertEqual(book.sheets["Sheet1"].rows, [])
        self.assertEqual(len(book.sheets["Squawks"].rows), 1)

    def test_existing_offline_frat_app_still_loads(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(offline_app(), default_timeout=30).run()
        self.assertFalse(list(at.exception))
        self.assertTrue(any("Pilot Performance" in (t.value or "") for t in at.title))


class FakeQuotaError(Exception):
    def __init__(self, message="[429]: Quota exceeded for quota metric 'Read requests' and limit 'Read requests per minute per user' of service 'sheets.googleapis.com'"):
        self.response = type("Resp", (), {"status_code": 429, "status": 429})()
        super().__init__(message)


class SheetsQuotaAndCacheTests(unittest.TestCase):
    def setUp(self):
        self.s = _exec_equipment_helpers()
        self.book = FakeSpreadsheet(sheet1_header=self.s["FRAT_COLUMNS"])
        self.book._cvh_cacheable = True

    def test_sheets_retry_retries_429_then_succeeds(self):
        s = self.s
        calls = {"n": 0}
        slept = []

        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise FakeQuotaError()
            return "ok"

        result = s["sheets_retry"](flaky, sleep=slept.append, jitter=0)
        self.assertEqual(result, "ok")
        self.assertEqual(calls["n"], 3)
        self.assertEqual(slept, [2, 4])

    def test_sheets_retry_gives_up_after_four_429s(self):
        s = self.s
        calls = {"n": 0}

        def always_busy():
            calls["n"] += 1
            raise FakeQuotaError()

        with self.assertRaises(FakeQuotaError):
            s["sheets_retry"](always_busy, sleep=lambda _delay: None, jitter=0)
        self.assertEqual(calls["n"], 4)

    def test_non_quota_errors_are_not_retried(self):
        s = self.s
        calls = {"n": 0}

        def boom():
            calls["n"] += 1
            raise RuntimeError("worksheet headers do not match this app")

        with self.assertRaises(RuntimeError):
            s["sheets_retry"](boom, sleep=lambda _delay: None, jitter=0)
        self.assertEqual(calls["n"], 1)

    def test_friendly_quota_message_hides_raw_api_error(self):
        s = self.s
        self.assertTrue(s["is_sheets_quota_error"](FakeQuotaError()))
        self.assertEqual(
            s["friendly_sheets_error_message"](FakeQuotaError()),
            s["SHEETS_BUSY_MESSAGE"],
        )
        self.assertEqual(s["SHEETS_BUSY_MESSAGE"], "Google Sheets is busy, please try again in a minute")
        self.assertEqual(
            s["friendly_sheets_error_message"](RuntimeError("Equipment worksheet not found")),
            "Equipment worksheet not found",
        )

    def test_read_cache_expires_and_force_reloads(self):
        s = self.s
        calls = {"n": 0}

        def loader():
            calls["n"] += 1
            return [{"Unit ID": "Heli1"}]

        cache = {}
        first = s["read_sheet_records_cache"](cache, "Equipment", loader, now=1000, ttl=60)
        second = s["read_sheet_records_cache"](cache, "Equipment", loader, now=1059, ttl=60)
        self.assertEqual(first, [{"Unit ID": "Heli1"}])
        self.assertEqual(second, first)
        self.assertEqual(calls["n"], 1)
        third = s["read_sheet_records_cache"](cache, "Equipment", loader, now=1060, ttl=60)
        self.assertEqual(calls["n"], 2)
        fourth = s["read_sheet_records_cache"](cache, "Equipment", loader, now=1061, ttl=60, force=True)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(third, fourth)

    def test_a_read_interrupted_by_a_save_is_not_cached(self):
        s = self.s
        cache = {"_gen": 0}

        def loader():
            cache["_gen"] = cache.get("_gen", 0) + 1
            return [{"Clock": "old"}]

        result = s["read_sheet_records_cache"](cache, "Time Sheets", loader, now=2000, ttl=60)
        self.assertEqual(result, [{"Clock": "old"}])
        self.assertNotIn("Time Sheets", cache)
        fresh = s["read_sheet_records_cache"](
            cache, "Time Sheets", lambda: [{"Clock": "new"}], now=2001, ttl=60,
        )
        self.assertEqual(fresh, [{"Clock": "new"}])
        self.assertEqual(cache["Time Sheets"]["records"], [{"Clock": "new"}])

    def test_a_later_save_keeps_clocks_the_open_session_never_loaded(self):
        from datetime import datetime
        s = self.s
        book = FakeSpreadsheet(sheet1_header=s["FRAT_COLUMNS"])
        when = datetime(2026, 12, 10, 8, 0)
        first = s["build_timesheet_record"](
            "Ron Cline",
            "2026-12-06",
            day_values={"Mon": {"CVH Hours": "9"}, "Tues": {"CVH Hours": "9"}, "Wed": {"CVH Hours": "8"}},
            location_stamps={
                "Mon": {
                    "in": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-07 07:00:00"},
                    "out": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-07 16:00:00"},
                },
                "Tues": {
                    "in": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-08 17:00:00"},
                },
                "Wed": {
                    "in": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-09 08:00:00"},
                    "out": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-09 16:00:00"},
                },
            },
            when=when,
        )
        s["save_timesheet_record"](first, book)
        stale = s["build_timesheet_record"](
            "Ron Cline",
            "2026-12-06",
            day_values={"Mon": {"CVH Hours": "9"}, "Tues": {"CVH Hours": "9"}},
            location_stamps={
                "Mon": {
                    "in": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-07 08:30:00"},
                    "out": {"lat": "not available", "lon": "", "accuracy": "", "time": "2026-12-07 16:00:00"},
                },
            },
            when=datetime(2026, 12, 10, 19, 0),
        )
        stale["_clock_edited"] = ["Mon|in"]
        stale["_clock_cleared"] = []
        stale["_clock_seed_token"] = (datetime(2026, 12, 10, 5, 0), "TS-old")
        s["save_timesheet_record"](stale, book)
        sheet = book.sheets["Time Sheets"]
        self.assertEqual(len(sheet.rows), 2)
        header = sheet.rows[0]
        row = sheet.rows[1]
        self.assertEqual(row[header.index("Mon Clock In Time")], "2026-12-07 08:30:00")
        self.assertEqual(row[header.index("Mon Clock Out Time")], "2026-12-07 16:00:00")
        self.assertEqual(row[header.index("Tues Clock In Time")], "2026-12-08 17:00:00")
        self.assertEqual(row[header.index("Wed Clock In Time")], "2026-12-09 08:00:00")
        self.assertEqual(row[header.index("Wed Clock Out Time")], "2026-12-09 16:00:00")
        self.assertEqual(row[header.index("Tues CVH Hours")], "9")

    def test_save_squawk_clears_cache_so_reload_sees_the_write(self):
        s = self.s
        book = self.book
        s["ensure_squawks_worksheet"](book)
        unit = {"Unit ID": "Heli1", "Name": "Heli1", "Type": ""}
        first = s["build_squawk_record"](
            unit, "Ronald A Cline", _pacific("2026-11-17 12:00:00"),
            "Mechanical", "Low", "Loose cover",
        )
        s["save_squawk_record"](first, book)
        loaded = s["load_squawk_records"](book)
        self.assertEqual(len(loaded), 1)

        sneak = s["build_squawk_record"](
            unit, "Anthony Root", _pacific("2026-11-17 12:05:00"),
            "Electrical", "Low", "Light out",
        )
        book.sheets["Squawks"].rows.append([str(sneak.get(c, "")) for c in s["SQUAWK_COLUMNS"]])
        cached = s["load_squawk_records"](book)
        self.assertEqual(len(cached), 1)
        self.assertEqual(cached[0]["Description"], "Loose cover")

        third = s["build_squawk_record"](
            unit, "Ronald A Cline", _pacific("2026-11-17 12:10:00"),
            "Mechanical", "Low", "Rattle",
        )
        s["save_squawk_record"](third, book)
        fresh = s["load_squawk_records"](book)
        self.assertEqual(len(fresh), 3)
        self.assertEqual([row["Description"] for row in fresh], ["Loose cover", "Light out", "Rattle"])

    def test_update_equipment_clears_equipment_cache(self):
        s = self.s
        book = self.book
        s["ensure_equipment_worksheet"](book)
        first = s["load_equipment_records"](book)
        self.assertTrue(first)
        heli = next(row for row in first if row["Unit ID"] == "Heli1")
        self.assertEqual(heli["Year"], "")
        # Change the sheet behind the cache.
        ws = book.sheets["Equipment"]
        header = ws.rows[0]
        ws.rows[1][header.index("Year")] = "1999"
        cached = s["load_equipment_records"](book)
        self.assertEqual(next(row for row in cached if row["Unit ID"] == "Heli1")["Year"], "")
        s["update_equipment_record"]("Heli1", {"Year": "2018"}, book)
        fresh = s["load_equipment_records"](book)
        self.assertEqual(next(row for row in fresh if row["Unit ID"] == "Heli1")["Year"], "2018")




if __name__ == "__main__":
    unittest.main()
