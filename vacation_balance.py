"""Vacation-day allowances and the days still left after the Employee Calendar.

Starting allowances live on the Vacation Balances tab so Ron or Patti can
change them without a code change. Remaining days are not stored. They are
the allowance minus active Vacation entries on the Time Off calendar.

Counting
- Weekdays only (Monday–Friday).
- Skip a date covered by an active Company Holiday for that employee
  (a holiday saved as All employees applies to everyone).
- The latest row for an Entry ID wins, same as the calendar. A cancelled
  entry stops counting. An edit replaces the earlier dates.

Periods
- 2026 allowance: weekdays from January 1, 2026 through January 3, 2027.
  The numbers Ron gave are starting totals. Vacation already on the calendar
  anywhere in that window is subtracted. It is not limited to December 18
  onward.
- 2027 allowance: weekdays from January 4, 2027 onward.
- A request that crosses January 3 and January 4 is split by date.

Going past the allowance warns the person and still allows the save.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

SHEET_TITLE = "Vacation Balances"
PERIOD_2026 = "2026"
PERIOD_2027 = "2027"
PERIOD_2026_START = date(2026, 1, 1)
PERIOD_2026_END = date(2027, 1, 3)
PERIOD_2027_START = date(2027, 1, 4)
PERIOD_2027_RESET = PERIOD_2027_START

EMPLOYEES = (
    "Ron Cline",
    "Carl Mulvaney",
    "Anthony Root",
    "Barry Markham",
    "Robert Rackley",
    "Gary Grant",
    "Skylar Fingerle",
)

# Starting days for January 1, 2026 through January 3, 2027.
ALLOWANCE_2026 = {
    "Ron Cline": 0,
    "Carl Mulvaney": 20,
    "Anthony Root": 0,
    "Barry Markham": 15,
    "Robert Rackley": 15,
    "Gary Grant": 5,
    "Skylar Fingerle": 0,
}
# Starting days from January 4, 2027 onward.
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
HEADER_2026 = "2026 allowance (Jan 1, 2026 – Jan 3, 2027)"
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


def default_allowance(employee, period):
    table = ALLOWANCE_2026 if period == PERIOD_2026 else ALLOWANCE_2027
    return int(table.get(canonical_employee(employee), 0))


def default_allowances():
    """Built-in starting allowances, used when the sheet is missing or blank."""
    return {
        employee: {
            PERIOD_2026: ALLOWANCE_2026[employee],
            PERIOD_2027: ALLOWANCE_2027[employee],
        }
        for employee in EMPLOYEES
    }


def period_for_date(day):
    """'2026', '2027', or None when the date is before the tracked window."""
    if day is None:
        return None
    if PERIOD_2026_START <= day <= PERIOD_2026_END:
        return PERIOD_2026
    if day >= PERIOD_2027_START:
        return PERIOD_2027
    return None


def current_period(today):
    """The allowance period that applies on today. Before the reset, that is 2026."""
    if today is None or today < PERIOD_2027_START:
        return PERIOD_2026
    return PERIOD_2027


def period_label(period):
    if period == PERIOD_2026:
        return "January 1, 2026 – January 3, 2027"
    return "January 4, 2027 onward"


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
    """Weekdays in the range, by period, skipping company-holiday dates.

    Returns sets of dates so a day covered twice is still one vacation day.
    """
    counted = {PERIOD_2026: set(), PERIOD_2027: set()}
    start = _parse_date(start)
    end = _parse_date(end) or start
    if start is None or end is None or end < start:
        return counted
    holidays = holiday_dates or set()
    for day in _each_day(start, end):
        if not _is_weekday(day) or day in holidays:
            continue
        period = period_for_date(day)
        if period:
            counted[period].add(day)
    return counted


def scheduled_days(employee, records, ignore_entry_id=None):
    """Active vacation weekdays for one employee, split by period.

    ignore_entry_id drops that entry so an edit preview does not count the
    request's old dates and its new dates at the same time.
    """
    skip = _text(ignore_entry_id)
    holidays = company_holiday_dates(employee, records)
    counted = {PERIOD_2026: set(), PERIOD_2027: set()}
    for record in active_records(records):
        if skip and _text(record.get("Entry ID")) == skip:
            continue
        if not _vacation_for_employee(record, employee):
            continue
        start, end = _span(record)
        if start is None:
            continue
        part = count_range_days(start, end, holidays)
        for period in counted:
            counted[period].update(part[period])
    return counted


def _person_allowance(allowances, employee):
    employee = canonical_employee(employee)
    person = {}
    if isinstance(allowances, dict):
        person = allowances.get(employee) or {}
    if not isinstance(person, dict):
        person = {}
    resolved = {}
    for period in (PERIOD_2026, PERIOD_2027):
        if period in person and person[period] is not None:
            resolved[period] = int(person[period])
        else:
            resolved[period] = default_allowance(employee, period)
    return resolved


def balance_summary(employee, allowances, records, ignore_entry_id=None):
    """Allowance, scheduled days, and remaining days for both periods."""
    employee = canonical_employee(employee)
    allowance = _person_allowance(allowances, employee)
    used = scheduled_days(employee, records, ignore_entry_id=ignore_entry_id)
    summary = {}
    for period in (PERIOD_2026, PERIOD_2027):
        scheduled = len(used[period])
        allowed = allowance[period]
        summary[period] = {
            "allowance": allowed,
            "scheduled": scheduled,
            "remaining": allowed - scheduled,
            "dates": set(used[period]),
        }
    return summary


def _periods_touched(start, end):
    start = _parse_date(start)
    end = _parse_date(end) or start
    if start is None or end is None or end < start:
        return []
    touched = []
    if not (end < PERIOD_2026_START or start > PERIOD_2026_END):
        touched.append(PERIOD_2026)
    if end >= PERIOD_2027_START:
        touched.append(PERIOD_2027)
    return touched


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
    touched = _periods_touched(start_day, end_day)
    if not touched:
        return {
            "lines": [
                "These dates are before January 1, 2026, so they do not change the vacation balance."
            ],
            "warning": "",
            "blocks_save": False,
        }
    summary = balance_summary(
        employee, allowances, records, ignore_entry_id=ignore_entry_id,
    )
    holidays = company_holiday_dates(employee, records)
    proposed = count_range_days(start_day, end_day, holidays)
    editing = bool(_text(ignore_entry_id))
    lines = []
    warnings = []
    for period in touched:
        current = summary[period]
        proposed_days = proposed[period]
        already = proposed_days & current["dates"]
        after_dates = current["dates"] | proposed_days
        after = current["allowance"] - len(after_dates)
        if editing:
            lead = (
                "Not counting this entry, " + employee + " has "
                + str(current["remaining"]) + " of " + str(current["allowance"])
                + " vacation days left for " + period_label(period)
                + " (" + str(current["scheduled"]) + " scheduled on other requests)."
            )
        else:
            lead = (
                employee + " has " + str(current["remaining"]) + " of "
                + str(current["allowance"]) + " vacation days left for "
                + period_label(period) + " (" + str(current["scheduled"]) + " scheduled)."
            )
        lines.append(lead)
        lines.append(_range_sentence(len(proposed_days), len(already)))
        lines.append(
            "After saving: " + str(after) + " of " + str(current["allowance"]) + " remaining."
        )
        if proposed_days and after < 0:
            warnings.append(
                "This uses more vacation days than " + employee + " has left for "
                + period_label(period) + " (" + str(len(proposed_days))
                + " days in this request, " + str(current["allowance"])
                + " allowed, " + str(after) + " after saving). You can still save this request."
            )
    return {
        "lines": lines,
        "warning": "\n".join(warnings),
        "blocks_save": False,
    }


def timesheet_banner(employee, allowances, records, today):
    """Text for the timesheet callout and whether the current balance is past zero.

    Before January 4, 2027 the callout also says what the balance resets to.
    If 2027 vacation is already on the calendar, it shows those remaining days too.
    """
    employee = canonical_employee(employee)
    today = _parse_date(today) or PERIOD_2026_START
    summary = balance_summary(employee, allowances, records)
    period = current_period(today)
    current = summary[period]
    scheduled_bit = " (" + str(current["scheduled"]) + " scheduled)"
    lines = [
        "Vacation days remaining: " + str(current["remaining"]) + " of "
        + str(current["allowance"]) + scheduled_bit + " for " + period_label(period) + "."
    ]
    over = current["remaining"] < 0
    if today < PERIOD_2027_START:
        reset = summary[PERIOD_2027]
        if reset["scheduled"]:
            lines.append(
                "On January 4, 2027 this resets to " + str(reset["allowance"])
                + " days. " + str(reset["scheduled"]) + " already scheduled, so "
                + str(reset["remaining"]) + " of " + str(reset["allowance"])
                + " will remain."
            )
            if reset["remaining"] < 0:
                over = True
        else:
            lines.append(
                "On January 4, 2027 this resets to " + str(reset["allowance"]) + " days."
            )
    return {"text": "\n".join(lines), "over": over}


def seed_rows():
    """Human-readable Vacation Balances tab. The Employee row is the header."""
    rows = [
        ["Vacation Balances"],
        ["Edit the day numbers in the table. Leave the Employee header as Employee."],
        ["2026 allowance counts Monday–Friday from January 1, 2026 through January 3, 2027, skipping Company Holidays."],
        ["2027 allowance counts Monday–Friday from January 4, 2027 onward, skipping Company Holidays."],
        ["Scheduled Vacation on the Employee Calendar is subtracted automatically. Saving a request that goes past the allowance is still allowed."],
        [HEADER_EMPLOYEE, HEADER_2026, HEADER_2027],
    ]
    for employee in EMPLOYEES:
        rows.append([employee, ALLOWANCE_2026[employee], ALLOWANCE_2027[employee]])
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
    """Read allowances from sheet values. Missing people keep the built-in defaults.

    A blank cell keeps that person's default. A non-number keeps the default.
    A number, including 0, replaces the default. Names that are not on the
    roster are kept when a number is present.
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
        entry = {
            PERIOD_2026: default_allowance(name, PERIOD_2026),
            PERIOD_2027: default_allowance(name, PERIOD_2027),
        }
        if column_2026 is not None and column_2026 < len(row) and _text(row[column_2026]) != "":
            entry[PERIOD_2026] = parse_day_count(row[column_2026], entry[PERIOD_2026])
        if column_2027 is not None and column_2027 < len(row) and _text(row[column_2027]) != "":
            entry[PERIOD_2027] = parse_day_count(row[column_2027], entry[PERIOD_2027])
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
