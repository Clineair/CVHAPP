"""Vacation-day allowances and the days still left after the Employee Calendar.

CVHAPP vacation calculation starts January 4, 2027. Dates before that are
not subtracted and do not create an over-balance warning. Starting allowances
live on the Vacation Balances tab so Ron or Patti can change the 2027
full-year number without a code change. Remaining days are not stored. They
are the 2027 allowance minus active Vacation entries on or after January 4.

Counting
- Weekdays only (Monday–Friday).
- Skip a date covered by an active Company Holiday for that employee
  (a holiday saved as All employees applies to everyone).
- The latest row for an Entry ID wins, same as the calendar. A cancelled
  entry stops counting. An edit replaces the earlier dates.
- A request that crosses January 3 and January 4 counts only the weekdays
  on or after January 4.

Going past the 2027 allowance warns the person and still allows the save.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

SHEET_TITLE = "Vacation Balances"
PERIOD_2027 = "2027"
PERIOD_2027_START = date(2027, 1, 4)
PERIOD_2027_RESET = PERIOD_2027_START
CALCULATION_START_NOTE = "CVHAPP vacation calculation starts January 4, 2027."

EMPLOYEES = (
    "Ron Cline",
    "Carl Mulvaney",
    "Anthony Root",
    "Barry Markham",
    "Robert Rackley",
    "Gary Grant",
    "Skylar Fingerle",
)

# Full-year days from January 4, 2027 onward.
ALLOWANCE_2027 = {
    "Ron Cline": 0,
    "Carl Mulvaney": 20,
    "Anthony Root": 0,
    "Barry Markham": 15,
    "Robert Rackley": 15,
    "Gary Grant": 5,
    "Skylar Fingerle": 10,
}

HEADER_EMPLOYEE = "Employee"
HEADER_2027 = "2027 allowance (from Jan 4, 2027)"

TYPE_VACATION = "Vacation"
TYPE_HOLIDAY = "Company Holiday"
ALL_EMPLOYEES = "All employees"
STATUS_ACTIVE = "Active"
ACTION_CANCEL = "Cancel"

_TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
)


def _text(value):
    return str(value or "").strip()


def _name(value):
    return " ".join(_text(value).split())


def canonical_employee(name):
    """Match a typed name to the roster, ignoring case and extra spaces."""
    folded = _name(name).casefold()
    if not folded:
        return ""
    for employee in EMPLOYEES:
        if employee.casefold() == folded:
            return employee
    return _name(name)


def default_allowance(employee):
    return int(ALLOWANCE_2027.get(canonical_employee(employee), 0))


def default_allowances():
    """Built-in 2027 allowances, used when the sheet is missing or blank."""
    return {
        employee: {PERIOD_2027: ALLOWANCE_2027[employee]}
        for employee in EMPLOYEES
    }


def period_for_date(day):
    """'2027' on or after January 4, 2027. Earlier dates are not tracked."""
    if day is None or day < PERIOD_2027_START:
        return None
    return PERIOD_2027


def calculation_has_started(today):
    """True on and after January 4, 2027."""
    today = _parse_date(today)
    return today is not None and today >= PERIOD_2027_START


def period_label(period=None):
    return "January 4, 2027 onward"


def _day_label(count):
    return str(count) + (" day" if int(count) == 1 else " days")


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    normalized = text.replace(".", "/").replace("-", "/")
    for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(normalized, fmt).date()
        except ValueError:
            continue
    return None


def _parse_timestamp(value):
    text = _text(value)
    if not text:
        return datetime.min
    for fmt in _TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return datetime.min


def _is_active(record):
    status = _text((record or {}).get("Status"))
    if status:
        return status == STATUS_ACTIVE
    return _text((record or {}).get("Action")) != ACTION_CANCEL


def _sort_key(record):
    start = _parse_date((record or {}).get("Start Date"))
    start_dt = datetime(start.year, start.month, start.day) if start is not None else datetime.min
    return (_parse_timestamp((record or {}).get("Timestamp")), start_dt, _text((record or {}).get("Entry ID")))


def active_records(records):
    """Latest row per Entry ID, keeping only rows that are still active."""
    latest = {}
    for record in records or []:
        entry_id = _text((record or {}).get("Entry ID"))
        if not entry_id:
            continue
        previous = latest.get(entry_id)
        if previous is None or _sort_key(record) >= _sort_key(previous):
            latest[entry_id] = record
    return [record for record in latest.values() if _is_active(record)]


def _span(record):
    start = _parse_date((record or {}).get("Start Date"))
    end = _parse_date((record or {}).get("End Date")) or start
    if start is None or end is None or end < start:
        return None, None
    return start, end


def _each_day(start, end):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def _is_weekday(day):
    return day.weekday() < 5


def _holiday_applies(record, employee):
    if _text((record or {}).get("Type")) != TYPE_HOLIDAY:
        return False
    who = _name((record or {}).get("Employee"))
    if who == ALL_EMPLOYEES:
        return True
    return canonical_employee(who) == canonical_employee(employee)


def company_holiday_dates(employee, records):
    """Weekday-or-not dates covered by an active Company Holiday for this person."""
    days = set()
    for record in active_records(records):
        if not _holiday_applies(record, employee):
            continue
        start, end = _span(record)
        if start is None:
            continue
        days.update(_each_day(start, end))
    return days


def _vacation_for_employee(record, employee):
    if _text((record or {}).get("Type")) != TYPE_VACATION:
        return False
    return canonical_employee((record or {}).get("Employee")) == canonical_employee(employee)


def count_range_days(start, end, holiday_dates=None):
    """Weekdays on or after January 4, 2027, skipping company-holiday dates.

    Returns a set of dates so a day covered twice is still one vacation day.
    Dates before January 4, 2027 are omitted.
    """
    counted = set()
    start = _parse_date(start)
    end = _parse_date(end) or start
    if start is None or end is None or end < start:
        return counted
    holidays = holiday_dates or set()
    for day in _each_day(start, end):
        if day < PERIOD_2027_START or not _is_weekday(day) or day in holidays:
            continue
        counted.add(day)
    return counted


def scheduled_days(employee, records, ignore_entry_id=None):
    """Active vacation weekdays on or after January 4, 2027.

    ignore_entry_id drops that entry so an edit preview does not count the
    request's old dates and its new dates at the same time.
    """
    skip = _text(ignore_entry_id)
    holidays = company_holiday_dates(employee, records)
    counted = set()
    for record in active_records(records):
        if skip and _text(record.get("Entry ID")) == skip:
            continue
        if not _vacation_for_employee(record, employee):
            continue
        start, end = _span(record)
        if start is None:
            continue
        counted.update(count_range_days(start, end, holidays))
    return counted


def _person_allowance(allowances, employee):
    employee = canonical_employee(employee)
    person = {}
    if isinstance(allowances, dict):
        raw = allowances.get(employee) or {}
        if isinstance(raw, dict):
            person = raw
    if PERIOD_2027 in person and person[PERIOD_2027] is not None:
        return int(person[PERIOD_2027])
    return default_allowance(employee)


def balance_summary(employee, allowances, records, ignore_entry_id=None):
    """2027 allowance, scheduled days, and remaining days."""
    employee = canonical_employee(employee)
    allowed = _person_allowance(allowances, employee)
    used = scheduled_days(employee, records, ignore_entry_id=ignore_entry_id)
    scheduled = len(used)
    return {
        PERIOD_2027: {
            "allowance": allowed,
            "scheduled": scheduled,
            "remaining": allowed - scheduled,
            "dates": set(used),
        }
    }


def _range_includes_calculation(start, end):
    start = _parse_date(start)
    end = _parse_date(end) or start
    if start is None or end is None or end < start:
        return False
    return end >= PERIOD_2027_START


def _range_sentence(range_days, already_scheduled):
    sentence = "This date range uses " + str(range_days) + " vacation day"
    if range_days != 1:
        sentence += "s"
    sentence += "."
    if already_scheduled:
        sentence = (
            "This date range uses " + str(range_days) + " vacation day"
            + ("" if range_days == 1 else "s")
            + " (" + str(already_scheduled) + " already scheduled on other requests)."
        )
    return sentence


def form_preview(employee, allowances, records, start, end, ignore_entry_id=None):
    """Balance lines for the Add / Edit form, plus a warning that does not block save.

    When ignore_entry_id is set, that entry's current dates are left out of
    the scheduled total so the after-saving number is the true post-edit balance.
    """
    employee = canonical_employee(employee)
    start_day = _parse_date(start)
    end_day = _parse_date(end) or start_day
    if start_day is None or end_day is None:
        return {
            "lines": ["Choose a start and end date to see how many vacation days this uses."],
            "warning": "",
            "blocks_save": False,
        }
    if end_day < start_day:
        return {
            "lines": ["End date must be on or after the start date."],
            "warning": "",
            "blocks_save": False,
        }
    if not _range_includes_calculation(start_day, end_day):
        return {
            "lines": [CALCULATION_START_NOTE],
            "warning": "",
            "blocks_save": False,
        }
    summary = balance_summary(
        employee, allowances, records, ignore_entry_id=ignore_entry_id,
    )
    holidays = company_holiday_dates(employee, records)
    proposed_days = count_range_days(start_day, end_day, holidays)
    current = summary[PERIOD_2027]
    already = proposed_days & current["dates"]
    after_dates = current["dates"] | proposed_days
    after = current["allowance"] - len(after_dates)
    editing = bool(_text(ignore_entry_id))
    if editing:
        lead = (
            "Not counting this entry, " + employee + " has "
            + str(current["remaining"]) + " of " + str(current["allowance"])
            + " vacation days left for " + period_label()
            + " (" + str(current["scheduled"]) + " scheduled on other requests)."
        )
    else:
        lead = (
            employee + " has " + str(current["remaining"]) + " of "
            + str(current["allowance"]) + " vacation days left for "
            + period_label() + " (" + str(current["scheduled"]) + " scheduled)."
        )
    lines = [
        lead,
        _range_sentence(len(proposed_days), len(already)),
        "After saving: " + str(after) + " of " + str(current["allowance"]) + " remaining.",
    ]
    warning = ""
    if proposed_days and after < 0:
        warning = (
            "This uses more vacation days than " + employee + " has left for "
            + period_label() + " (" + str(len(proposed_days))
            + " days in this request, " + str(current["allowance"])
            + " allowed, " + str(after) + " after saving). You can still save this request."
        )
    return {"lines": lines, "warning": warning, "blocks_save": False}


def timesheet_banner(employee, allowances, records, today):
    """Text for the timesheet callout and whether the 2027 balance is past zero.

    Before January 4, 2027 the callout says calculation starts that day and
    names the full-year allowance. It does not show a 2026 remaining count.
    If 2027 vacation is already scheduled, it also says how many days remain.
    On and after January 4, 2027 it shows remaining of the 2027 allowance.
    """
    employee = canonical_employee(employee)
    today = _parse_date(today) or date(2026, 12, 18)
    summary = balance_summary(employee, allowances, records)[PERIOD_2027]
    if not calculation_has_started(today):
        line = (
            "CVHAPP vacation calculation starts January 4, 2027 (resets to full year: "
            + _day_label(summary["allowance"]) + ")."
        )
        if summary["scheduled"]:
            line += (
                " " + str(summary["scheduled"]) + " already scheduled for 2027, so "
                + str(summary["remaining"]) + " of " + str(summary["allowance"])
                + " will remain."
            )
        return {"text": line, "over": False}
    text = (
        "Vacation days remaining: " + str(summary["remaining"]) + " of "
        + str(summary["allowance"]) + " (" + str(summary["scheduled"]) + " scheduled) for "
        + period_label() + "."
    )
    return {"text": text, "over": summary["remaining"] < 0}


def seed_rows():
    """Human-readable Vacation Balances tab. The Employee row is the header.

    New tabs store the January 4, 2027 full-year allowance only. An existing
    tab that still has a 2026 column is left alone.
    """
    rows = [
        ["Vacation Balances"],
        ["Edit the day numbers in the table. Leave the Employee header as Employee."],
        ["CVHAPP vacation calculation starts January 4, 2027. This column is the full-year allowance from that date."],
        ["Counted days are Monday–Friday, skipping Company Holidays. Vacation before January 4, 2027 is not subtracted."],
        ["Scheduled Vacation on or after January 4, 2027 is subtracted automatically. Saving a request past the allowance is still allowed."],
        [HEADER_EMPLOYEE, HEADER_2027],
    ]
    for employee in EMPLOYEES:
        rows.append([employee, ALLOWANCE_2027[employee]])
    return rows


def header_index(values):
    """Row whose first cell is Employee, so notes can sit above the table."""
    for index, row in enumerate(values or []):
        if row and _text(row[0]).lower() == "employee":
            return index
    return None


def seed_rows_if_needed(values):
    """Seed rows to append, or an empty list when the table header is already there."""
    if header_index(values) is None:
        return seed_rows()
    return []


def parse_day_count(value, default):
    """Whole-day number, or default when the cell is blank or not a whole number."""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value == int(value):
            return int(value)
        return default
    text = _text(value).replace(",", "")
    if not text:
        return default
    lowered = text.lower()
    for suffix in ("vacation days", "vacation day", "days", "day"):
        if lowered.endswith(suffix):
            lowered = lowered[: -len(suffix)].strip()
            break
    if re.fullmatch(r"-?\d+", lowered):
        return int(lowered)
    if re.fullmatch(r"-?\d+\.0+", lowered):
        return int(float(lowered))
    return default


def _period_columns(header):
    column_2026 = None
    column_2027 = None
    for index, cell in enumerate(header or []):
        text = _text(cell)
        if column_2026 is None and "2026" in text:
            column_2026 = index
        elif column_2027 is None and "2027" in text:
            column_2027 = index
    return column_2026, column_2027


def parse_allowances(values):
    """Read the 2027 allowance. Missing people keep the built-in defaults.

    A blank cell keeps that person's default. A non-number keeps the default.
    A number, including 0, replaces the default. A 2026 column on an older
    tab is read and ignored by the balance math, so an existing header does
    not have to be rewritten. Names that are not on the roster are kept when
    a number is present.
    """
    parsed = default_allowances()
    index = header_index(values)
    if index is None:
        return parsed
    header = values[index]
    column_2026, column_2027 = _period_columns(header)
    if column_2026 is None and column_2027 is None:
        return parsed
    for row in values[index + 1:]:
        if not row or not any(_text(cell) for cell in row):
            continue
        name = canonical_employee(row[0])
        if not name or name.lower() == "employee":
            continue
        entry = {PERIOD_2027: default_allowance(name)}
        if column_2027 is not None and column_2027 < len(row) and _text(row[column_2027]) != "":
            entry[PERIOD_2027] = parse_day_count(row[column_2027], entry[PERIOD_2027])
        if column_2026 is not None and column_2026 < len(row) and _text(row[column_2026]) != "":
            parsed_2026 = parse_day_count(row[column_2026], None)
            if parsed_2026 is not None:
                entry["2026"] = parsed_2026
        parsed[name] = entry
    return parsed


def allowances_from_sheet_values(values):
    """Parse a sheet, or the built-in defaults when the values cannot be read."""
    try:
        if not values:
            return default_allowances()
        return parse_allowances(values)
    except Exception:
        return default_allowances()
