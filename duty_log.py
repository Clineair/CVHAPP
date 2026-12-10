"""DOT duty time for short-haul drivers and Part 135 pilots.

Duty Log rows are append-only. A correction is a new row that points at the
original. Clock-out warnings are advisory and never stop the clock-out.

Part 135 limits apply only to PART135_PILOTS. Carl Mulvaney still logs Flight
Time and is not checked against 135.267.
"""

from __future__ import annotations

import csv
import io
import math
import uuid
from datetime import datetime, date, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

import flight_time

PACIFIC = ZoneInfo("America/Los_Angeles")

# Part 135 duty and rest checks. Carl Mulvaney is a Flight Time pilot and is not on this list.
PART135_PILOTS = ["Ron Cline", "Anthony Root"]

# FMCSA short-haul cycle. "70/8" or "60/7". CVH works 7 days in season, so 70/8 is the default.
DUTY_CYCLE = "70/8"

# Approximate point for 891 Prater Rd, Ellensburg, WA. Straight-line air miles use this base.
BASE_LAT = 46.996
BASE_LON = -120.548
BASE_LABEL = "891 Prater Rd, Ellensburg, WA"
SHORT_HAUL_MILES = 150

DUTY_TRUCKS = (
    "Heli2",
    "Heli3",
    "Heli4",
    "PW + Helitrailer",
    "PW + HH",
    "PW + R44 trailer",
    "RAM + trailer",
    "F350 + trailer",
    "Other",
)
CDL_QUESTION = "Drove a CDL vehicle today?"
CDL_CAPTION = "Batch truck or truck + trailer combination needing a CDL. Pick No if you didn't."
CERTIFICATION_TEXT = "I certify these entries are true and correct"
COMMERCIAL_PARTS = ("135", "137")
FLIGHT_24H_LIMIT = Decimal("8")
QUARTER_FLIGHT_LIMIT = Decimal("500")
YEAR_FLIGHT_LIMIT = Decimal("1400")
QUARTER_REST_PERIODS = 13
MIN_OFF_DUTY_HOURS = Decimal("10")
MAX_DUTY_WINDOW_HOURS = Decimal("14")
EARTH_RADIUS_MILES = 3958.8

DUTY_SHEET = "Duty Log"
DUTY_COLUMNS = (
    "Entry ID",
    "Created At",
    "Employee",
    "Date",
    "On Duty",
    "Off Duty",
    "Total On Duty Hours",
    "Drove CMV",
    "Truck",
    "Air Miles",
    "Clock In Lat",
    "Clock In Lon",
    "Clock Out Lat",
    "Clock Out Lon",
    "Notes",
    "Certification",
    "Certified Name",
    "Certified At",
    "Corrects",
    "Record Kind",
)

RETENTION_NOTE = (
    "Driver records are kept at least 6 months. Pilot records are kept at least 12 months. "
    "This app does not delete them."
)


def is_part135_pilot(name):
    return " ".join(str(name or "").split()) in PART135_PILOTS


def format_trucks(trucks):
    """One Truck cell. Several vehicles are joined with a comma and a space."""
    if trucks is None:
        return ""
    if isinstance(trucks, str):
        parts = [part.strip() for part in trucks.split(",")]
    else:
        parts = [str(part).strip() for part in trucks]
    chosen = []
    for part in parts:
        if part and part not in chosen:
            chosen.append(part)
    return ", ".join(chosen)


def truck_selection(value):
    """Vehicles already stored on a row, in list order, skipping unknown names."""
    return [part for part in format_trucks(value).split(", ") if part in DUTY_TRUCKS]


def format_timestamp(when=None):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def format_clock(value):
    if isinstance(value, time):
        return value.strftime("%H:%M")
    text = str(value or "").strip()
    if not text:
        return ""
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return text


def format_hours(value):
    number = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{number:.2f}"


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


def _parse_stamp(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        day = _parse_date(text)
        if day is None:
            return None
        parsed = datetime(day.year, day.month, day.day, 12, 0, 0)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PACIFIC)
    return parsed


def clock_to_time(value):
    """A time-of-day from HH:MM or a datetime.time. None when blank."""
    if isinstance(value, time):
        return value.replace(second=0, microsecond=0)
    text = format_clock(value)
    if not text or ":" not in text:
        return None
    hour, minute = text.split(":", 1)
    try:
        return time(int(hour), int(minute[:2]))
    except ValueError:
        return None


def clock_minutes(value):
    text = format_clock(value)
    if not text or ":" not in text:
        return None
    hour, minute = text.split(":", 1)
    try:
        return int(hour) * 60 + int(minute)
    except ValueError:
        return None


CLOCK_24H_CAPTION = "24-hour time (5:30 PM = 17:30)."
CLOCK_ORDER_WARNING = "Clock out is earlier than clock in. Times are 24-hour, so 5:30 PM is 17:30."


def clocks_out_before_in(clock_in, clock_out):
    """True when both times are present and clock-out is earlier the same day."""
    start = clock_minutes(clock_in)
    end = clock_minutes(clock_out)
    if start is None or end is None:
        return False
    return end < start


def same_day_hours(clock_in, clock_out):
    """Hours from clock-in to clock-out. None when a time is missing or clock-out is earlier."""
    if clock_in in (None, "") or clock_out in (None, ""):
        return None
    if clocks_out_before_in(clock_in, clock_out):
        return None
    if clock_minutes(clock_in) is None or clock_minutes(clock_out) is None:
        return None
    return period_hours(clock_in, clock_out)


def period_hours(on_duty, off_duty):
    """Hours from on-duty to off-duty. An earlier off time is the next morning."""
    start = clock_minutes(on_duty)
    end = clock_minutes(off_duty)
    if start is None or end is None:
        raise ValueError("Enter both an on-duty time and an off-duty time.")
    if end < start:
        end += 24 * 60
    return Decimal(end - start) / Decimal(60)


def duty_window_hours(periods):
    """Hours from the first on-duty to the last release, including breaks."""
    starts = []
    ends = []
    for period in periods or []:
        start = clock_minutes(period.get("on"))
        end = clock_minutes(period.get("off"))
        if start is None or end is None:
            continue
        if end < start:
            end += 24 * 60
        starts.append(start)
        ends.append(end)
    if not starts:
        return Decimal(0)
    return Decimal(max(ends) - min(starts)) / Decimal(60)


def _coord(value):
    text = str(value or "").strip()
    if not text or text.lower() == "not available":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def air_miles(lat1, lon1, lat2, lon2):
    """Straight-line statute miles between two points."""
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    d_phi = math.radians(float(lat2) - float(lat1))
    d_lon = math.radians(float(lon2) - float(lon1))
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lon / 2) ** 2
    return EARTH_RADIUS_MILES * 2 * math.asin(math.sqrt(a))


def miles_from_base(lat, lon):
    if lat is None or lon is None:
        return None
    return air_miles(BASE_LAT, BASE_LON, lat, lon)


def farthest_air_miles(clock_in, clock_out):
    """Miles from base to each GPS point, and the farther of the two."""
    points = []
    for stamp, label in ((clock_in, "Clock-in"), (clock_out, "Clock-out")):
        if not isinstance(stamp, dict):
            points.append((label, None))
            continue
        miles = miles_from_base(_coord(stamp.get("lat")), _coord(stamp.get("lon")))
        points.append((label, miles))
    known = [miles for _label, miles in points if miles is not None]
    farthest = max(known) if known else None
    return points, farthest


def _root_id(record, by_id):
    seen = set()
    current = record
    while current and str(current.get("Corrects") or "").strip():
        entry_id = str(current.get("Entry ID") or "")
        if entry_id in seen:
            break
        seen.add(entry_id)
        parent_id = str(current.get("Corrects") or "").strip()
        parent = by_id.get(parent_id)
        if parent is None:
            return parent_id
        current = parent
    return str((current or record).get("Entry ID") or "")


def current_records(records):
    """Latest row in each correction chain. Older rows stay on the sheet."""
    by_id = {str(record.get("Entry ID") or ""): record for record in records or [] if record.get("Entry ID")}
    groups = {}
    for record in records or []:
        groups.setdefault(_root_id(record, by_id), []).append(record)
    chosen = []
    for group in groups.values():
        group.sort(key=lambda record: str(record.get("Created At") or ""))
        chosen.append(group[-1])
    return chosen


def _as_datetime(day, clock_value):
    minutes = clock_minutes(clock_value)
    if day is None or minutes is None:
        return None
    extra, minutes = divmod(minutes, 24 * 60)
    return datetime(day.year, day.month, day.day, minutes // 60, minutes % 60, tzinfo=PACIFIC) + timedelta(days=extra)


def _intervals(records):
    intervals = []
    for record in records or []:
        day = _parse_date(record.get("Date"))
        start = _as_datetime(day, record.get("On Duty"))
        end = _as_datetime(day, record.get("Off Duty"))
        if start is None or end is None:
            continue
        if end < start:
            end += timedelta(days=1)
        intervals.append((start, end, record))
    intervals.sort(key=lambda item: item[0])
    return intervals


def on_duty_hours_between(records, start_day, end_day):
    total = Decimal(0)
    for record in current_records(records):
        day = _parse_date(record.get("Date"))
        if day is None or day < start_day or day > end_day:
            continue
        try:
            total += Decimal(str(record.get("Total On Duty Hours") or "0"))
        except Exception:
            continue
    return total


def rest_before_hours(records, day, first_on):
    """Hours from the previous release to this first on-duty. None if there is no earlier duty."""
    start = _as_datetime(day, first_on)
    if start is None:
        return None
    previous_end = None
    for _begin, end, _record in _intervals(current_records(records)):
        if end <= start and (previous_end is None or end > previous_end):
            previous_end = end
    if previous_end is None:
        return None
    return Decimal(str((start - previous_end).total_seconds())) / Decimal(3600)


def distinct_duty_dates(records, start_day, end_day):
    found = set()
    for record in current_records(records):
        day = _parse_date(record.get("Date"))
        if day is not None and start_day <= day <= end_day:
            found.add(day)
    return found


def quarter_bounds(day):
    quarter = (day.month - 1) // 3
    start_month = quarter * 3 + 1
    start = date(day.year, start_month, 1)
    if start_month == 10:
        end = date(day.year, 12, 31)
    else:
        end = date(day.year, start_month + 3, 1) - timedelta(days=1)
    return start, end


def rest_periods_24h(records, start_day, end_day):
    """Count gaps of at least 24 hours between duty periods in the range."""
    intervals = []
    for start, end, record in _intervals(current_records(records)):
        day = _parse_date(record.get("Date"))
        if day is None or day < start_day or day > end_day:
            continue
        intervals.append((start, end))
    count = 0
    for index in range(1, len(intervals)):
        gap = intervals[index][0] - intervals[index - 1][1]
        if gap >= timedelta(hours=24):
            count += 1
    return count


def commercial_flight_hours(flights, start, end):
    """Part 135 and Part 137 hours with a clock-out inside the window."""
    total = Decimal(0)
    for record in flight_time.current_flights(flights or []):
        part = str(record.get("FAR Part") or "").strip()
        if part not in COMMERCIAL_PARTS:
            continue
        stamp = _parse_stamp(record.get("Clock Out")) or _parse_stamp(record.get("Date"))
        if stamp is None:
            continue
        if start is not None and stamp < start:
            continue
        if end is not None and stamp > end:
            continue
        try:
            total += Decimal(str(record.get("Hours") or "0"))
        except Exception:
            continue
    return total


def cycle_choice(cycle=None):
    choice = str(cycle or DUTY_CYCLE).strip()
    if choice == "60/7":
        return Decimal(60), 7
    return Decimal(70), 8


def fmcsa_warnings(employee, day, periods, history, drove_cmv, clock_in=None, clock_out=None, cycle=None):
    """Advisory short-haul notes. history already includes any unsaved periods. They do not stop clock-out."""
    messages = []
    points, farthest = farthest_air_miles(clock_in, clock_out)
    for label, miles in points:
        if miles is None:
            messages.append(("info", label + " location was not available, so air miles from " + BASE_LABEL + " were not calculated."))
            continue
        if Decimal(str(miles)) > Decimal(SHORT_HAUL_MILES):
            messages.append((
                "warn",
                label + " is " + format_hours(miles) + " air miles from " + BASE_LABEL
                + ". That is outside the 150 air-mile short-haul exception. A logbook or ELD is needed today.",
            ))
    window = duty_window_hours(periods)
    if window > MAX_DUTY_WINDOW_HOURS:
        messages.append((
            "warn",
            "Released more than 14 hours after first on-duty (" + format_hours(window) + " hours).",
        ))
    first_on = None
    for period in periods or []:
        if clock_minutes(period.get("on")) is not None:
            if first_on is None or clock_minutes(period.get("on")) < clock_minutes(first_on):
                first_on = period.get("on")
    rest = rest_before_hours(history, day, first_on) if first_on else None
    if rest is not None and rest < MIN_OFF_DUTY_HOURS:
        messages.append((
            "warn",
            "Less than 10 consecutive hours off before this shift (" + format_hours(rest) + " hours).",
        ))
    seven = on_duty_hours_between(history, day - timedelta(days=6), day)
    eight = on_duty_hours_between(history, day - timedelta(days=7), day)
    limit, length = cycle_choice(cycle)
    messages.append((
        "info",
        "On duty " + format_hours(seven) + " hours in 7 days and " + format_hours(eight)
        + " hours in 8 days. The limit in use is " + format_hours(limit) + " hours in " + str(length) + " days.",
    ))
    if length == 7 and seven > limit:
        messages.append(("warn", "Over the 60-hour / 7-day limit."))
    if length == 8 and eight > limit:
        messages.append(("warn", "Over the 70-hour / 8-day limit."))
    prior = distinct_duty_dates(history, day - timedelta(days=7), day - timedelta(days=1))
    if len(prior) < 7:
        messages.append((
            "info",
            "First-time or intermittent drivers must have the prior 7 days of on-duty hours. "
            + str(len(prior)) + " of those days are on the Duty Log.",
        ))
    if str(drove_cmv or "").strip().upper() != "Y":
        messages.append(("info", "Short-haul driving limits apply on days a batch truck is driven."))
    return messages, farthest


def _draft_rows(employee, day, periods):
    rows = []
    for period in periods or []:
        try:
            hours = period_hours(period.get("on"), period.get("off"))
        except ValueError:
            continue
        rows.append({
            "Entry ID": "draft-" + str(len(rows) + 1),
            "Employee": employee,
            "Date": day.isoformat(),
            "On Duty": format_clock(period.get("on")),
            "Off Duty": format_clock(period.get("off")),
            "Total On Duty Hours": format_hours(hours),
            "Created At": "",
        })
    return rows


def part135_warnings(employee, when, duty_records, flights):
    """135.267 checks for Ron Cline and Anthony Root only. Commercial hours are 135 and 137."""
    if not is_part135_pilot(employee):
        return []
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    messages = []
    day = when.date()
    last_24 = commercial_flight_hours(flights, when - timedelta(hours=24), when)
    messages.append((
        "info",
        "Commercial flying (Part 135 and Part 137) in the last 24 hours: " + format_hours(last_24)
        + " hours. One-pilot limit is 8.",
    ))
    if last_24 > FLIGHT_24H_LIMIT:
        messages.append(("warn", "Over 8 commercial flight hours in the last 24 hours."))
    start, end = quarter_bounds(day)
    quarter_start = datetime(start.year, start.month, start.day, tzinfo=PACIFIC)
    quarter_end = datetime(end.year, end.month, end.day, 23, 59, 59, tzinfo=PACIFIC)
    quarter_hours = commercial_flight_hours(flights, quarter_start, quarter_end)
    messages.append((
        "info",
        "Commercial flying (Part 135 and Part 137) this calendar quarter: " + format_hours(quarter_hours)
        + " hours. Limit is 500.",
    ))
    if quarter_hours > QUARTER_FLIGHT_LIMIT:
        messages.append(("warn", "Over 500 commercial flight hours this calendar quarter."))
    year_start = datetime(day.year, 1, 1, tzinfo=PACIFIC)
    year_end = datetime(day.year, 12, 31, 23, 59, 59, tzinfo=PACIFIC)
    year_hours = commercial_flight_hours(flights, year_start, year_end)
    messages.append((
        "info",
        "Commercial flying (Part 135 and Part 137) this calendar year: " + format_hours(year_hours)
        + " hours. Limit is 1400.",
    ))
    if year_hours > YEAR_FLIGHT_LIMIT:
        messages.append(("warn", "Over 1400 commercial flight hours this calendar year."))
    mine = [record for record in duty_records or [] if str(record.get("Employee") or "").strip() == employee]
    rests = rest_periods_24h(mine, start, end)
    messages.append((
        "info",
        str(rests) + " rest periods of at least 24 hours this calendar quarter. 13 are required.",
    ))
    if rests < QUARTER_REST_PERIODS:
        messages.append(("warn", "Fewer than 13 rest periods of 24 hours this calendar quarter."))
    return messages


def build_duty_record(
    employee, entry_date, on_duty, off_duty, drove_cmv, truck="", notes="",
    clock_in=None, clock_out=None, certified_name="", corrects="", when=None,
):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    day = _parse_date(entry_date)
    if day is None:
        raise ValueError("Duty date is missing.")
    hours = period_hours(on_duty, off_duty)
    drove = "Y" if str(drove_cmv or "").strip().upper() in ("Y", "YES") else "N"
    truck_name = format_trucks(truck) if drove == "Y" else ""
    if drove == "Y":
        chosen = [part for part in truck_name.split(", ") if part]
        if not chosen or any(part not in DUTY_TRUCKS for part in chosen):
            raise ValueError("Pick at least one CDL vehicle.")
    name = " ".join(str(certified_name or "").split())
    if not name:
        raise ValueError("Type your name to certify the entries.")
    _points, farthest = farthest_air_miles(clock_in, clock_out)
    return {
        "Entry ID": "DUTY-" + uuid.uuid4().hex[:12],
        "Created At": format_timestamp(when),
        "Employee": " ".join(str(employee or "").split()),
        "Date": day.isoformat(),
        "On Duty": format_clock(on_duty),
        "Off Duty": format_clock(off_duty),
        "Total On Duty Hours": format_hours(hours),
        "Drove CMV": drove,
        "Truck": truck_name,
        "Air Miles": "" if farthest is None else format_hours(farthest),
        "Clock In Lat": "" if not isinstance(clock_in, dict) else str(clock_in.get("lat") or ""),
        "Clock In Lon": "" if not isinstance(clock_in, dict) else str(clock_in.get("lon") or ""),
        "Clock Out Lat": "" if not isinstance(clock_out, dict) else str(clock_out.get("lat") or ""),
        "Clock Out Lon": "" if not isinstance(clock_out, dict) else str(clock_out.get("lon") or ""),
        "Notes": str(notes or "").strip(),
        "Certification": CERTIFICATION_TEXT,
        "Certified Name": name,
        "Certified At": format_timestamp(when),
        "Corrects": str(corrects or "").strip(),
        "Record Kind": "Edit" if str(corrects or "").strip() else "Original",
    }


def duty_rows_from_periods(employee, entry_date, periods, drove_cmv, truck, notes, clock_in, clock_out, certified_name, when=None, corrects=""):
    rows = []
    for period in periods or []:
        on_duty = format_clock(period.get("on"))
        off_duty = format_clock(period.get("off"))
        if not on_duty and not off_duty:
            continue
        rows.append(build_duty_record(
            employee, entry_date, on_duty, off_duty, drove_cmv, truck, notes,
            clock_in, clock_out, certified_name, corrects=corrects, when=when,
        ))
    if not rows:
        raise ValueError("Enter at least one on-duty and off-duty time.")
    return rows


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


def ensure_duty_worksheet(spreadsheet):
    ws = _worksheet(spreadsheet, DUTY_SHEET)
    if ws is None:
        ws = spreadsheet.add_worksheet(title=DUTY_SHEET, rows=1000, cols=max(len(DUTY_COLUMNS), 8))
        ws.append_row(list(DUTY_COLUMNS), value_input_option="RAW")
        return ws
    header = _header_cells(ws)
    if not any(header):
        ws.append_row(list(DUTY_COLUMNS), value_input_option="RAW")
    return ws


def save_duty_rows(records, spreadsheet):
    """Append every period. Existing Duty Log rows are not changed."""
    if not records:
        return []
    ws = ensure_duty_worksheet(spreadsheet)
    header = _header_cells(ws) or list(DUTY_COLUMNS)
    _append_rows(ws, [[record.get(column, "") for column in header] for record in records])
    return list(records)


def load_duty_records(spreadsheet):
    ws = _worksheet(spreadsheet, DUTY_SHEET)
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
        record = {column: "" for column in DUTY_COLUMNS}
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return records


def filter_duty(records, employee="", start=None, end=None, current_only=False):
    wanted = " ".join(str(employee or "").split())
    start_day = _parse_date(start)
    end_day = _parse_date(end)
    source = current_records(records) if current_only else list(records or [])
    chosen = []
    for record in source:
        if wanted and wanted != "All" and str(record.get("Employee") or "").strip() != wanted:
            continue
        day = _parse_date(record.get("Date"))
        if start_day and (day is None or day < start_day):
            continue
        if end_day and (day is None or day > end_day):
            continue
        chosen.append(record)
    chosen.sort(key=lambda record: (str(record.get("Date") or ""), str(record.get("On Duty") or ""), str(record.get("Created At") or "")))
    return chosen


def _timesheet_row_key(record):
    """Newest time-sheet row wins. Older duplicates of a week are left on the sheet."""
    stamp = str((record or {}).get("Timestamp") or "").strip()
    stamp_dt = datetime.min
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
        try:
            stamp_dt = datetime.strptime(stamp, fmt)
            break
        except ValueError:
            continue
    return (stamp_dt, str((record or {}).get("Entry ID") or ""))


def latest_timesheet_rows(records):
    """One row per employee and week. A later Timestamp replaces the earlier row."""
    chosen = {}
    for record in records or []:
        employee = " ".join(str(record.get("Employee") or "").split())
        week = _parse_date(record.get("Week Of"))
        if not employee or week is None:
            continue
        key = (employee, week.isoformat())
        current = chosen.get(key)
        if current is None or _timesheet_row_key(record) >= _timesheet_row_key(current):
            chosen[key] = record
    return list(chosen.values())


def clock_marks_from_rows(records):
    """Days on a time sheet that have a clock-in or clock-out time."""
    days = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
    marks = []
    for record in latest_timesheet_rows(records):
        employee = " ".join(str(record.get("Employee") or "").split())
        week = _parse_date(record.get("Week Of"))
        if not employee or week is None:
            continue
        for index, day in enumerate(days):
            clock_in = str(record.get(day + " Clock In Time") or "").strip()
            clock_out = str(record.get(day + " Clock Out Time") or "").strip()
            if not clock_in and not clock_out:
                continue
            marks.append({
                "employee": employee,
                "date": week + timedelta(days=index),
                "clock_in": clock_in,
                "clock_out": clock_out,
            })
    return marks


def load_timesheet_clock_marks(spreadsheet):
    """Clock times from the weekly sheets. A missing tab is an empty list."""
    if spreadsheet is None:
        return []
    marks = []
    for title in ("Time Sheets", "Anthony Time Sheets"):
        try:
            ws = spreadsheet.worksheet(title)
        except Exception as exc:
            if exc.__class__.__name__ == "WorksheetNotFound":
                continue
            raise
        values = ws.get_all_values() if hasattr(ws, "get_all_values") else []
        if not values:
            continue
        header = [str(cell).strip() for cell in values[0]]
        records = []
        for row in values[1:]:
            if not any(str(cell).strip() for cell in row):
                continue
            records.append({
                name: (str(row[index]).strip() if index < len(row) else "")
                for index, name in enumerate(header) if name
            })
        marks.extend(clock_marks_from_rows(records))
    return marks


def countable_duty_records(records):
    """Latest duty rows whose clock-out is not earlier than clock-in."""
    chosen = []
    for record in current_records(records):
        if clocks_out_before_in(record.get("On Duty"), record.get("Off Duty")):
            continue
        chosen.append(record)
    return chosen


FORGOTTEN_CLOCK_HOURS = 12


def _clock_face(value):
    text = str(value or "").strip()
    if len(text) >= 16 and text[10] == " ":
        return format_clock(text[11:16])
    return format_clock(text)


def forgotten_from_marks(marks, now=None):
    """Open clock-ins already parsed from a time sheet."""
    rows = []
    for mark in marks or []:
        day = mark.get("date")
        if day is None or not hasattr(day, "isoformat"):
            continue
        rows.append({
            "Employee": mark.get("employee"),
            "Week Of": day.isoformat(),
            "Sun Clock In Time": mark.get("clock_in") or "",
            "Sun Clock Out Time": mark.get("clock_out") or "",
        })
    return forgotten_clock_outs(rows, now=now)


def forgotten_clock_outs(records, now=None):
    """Clock-in with no clock-out, open for 12 hours or more in Pacific time."""
    now = now or datetime.now(PACIFIC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PACIFIC)
    else:
        now = now.astimezone(PACIFIC)
    found = []
    for mark in clock_marks_from_rows(records):
        if str(mark.get("clock_out") or "").strip():
            continue
        started = _parse_stamp(mark.get("clock_in"))
        if started is None or now - started < timedelta(hours=FORGOTTEN_CLOCK_HOURS):
            continue
        face = _clock_face(mark.get("clock_in"))
        found.append({
            "employee": mark["employee"],
            "date": mark["date"],
            "clock_in": face,
            "message": "You've been clocked in 12+ hours since " + face + ". Did you forget to clock out?",
        })
    return found


def duty_csv(records, notes):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(list(DUTY_COLUMNS))
    for record in records or []:
        writer.writerow([record.get(column, "") for column in DUTY_COLUMNS])
    writer.writerow([])
    for note in notes or []:
        writer.writerow([note])
    writer.writerow([RETENTION_NOTE])
    return buffer.getvalue()


MISSING_CLOCK_IN_NOTE = "No clock-in was found for today. Enter the on-duty and off-duty times."


def clocks_differ_from_stamps(clock_on, clock_off, stamp_on, stamp_off):
    """True when a clock field was set to a time that is not already on that stamp."""
    def changed(clock, stamp):
        if clock in (None, ""):
            return False
        stamp_time = _stamp_time(stamp) if isinstance(stamp, dict) else None
        return format_clock(clock) != format_clock(stamp_time)
    return changed(clock_on, stamp_on) or changed(clock_off, stamp_off)


def updated_clock_stamp(existing, day_date, clock_value):
    """New stamp time on that date. GPS stays. A missing stamp is marked not available."""
    if clock_value in (None, ""):
        return existing if isinstance(existing, dict) else None
    if hasattr(clock_value, "strftime"):
        clock_text = clock_value.strftime("%H:%M:%S")
    else:
        clock_text = str(clock_value).strip()
        if len(clock_text) == 5:
            clock_text += ":00"
    when = day_date.isoformat() + " " + clock_text
    if isinstance(existing, dict):
        updated = dict(existing)
        updated["time"] = when
        return updated
    return {"lat": "not available", "lon": "", "accuracy": "", "time": when}


def duty_edit_if_changed(current, on_duty, off_duty, drove_cmv, truck, notes, when=None):
    """Correction row when a saved duty period was edited. None when nothing changed."""
    drove = "Y" if str(drove_cmv or "").strip().upper() in ("Y", "YES") else "N"
    truck_name = format_trucks(truck) if drove == "Y" else ""
    same = (
        format_clock(current.get("On Duty")) == format_clock(on_duty)
        and format_clock(current.get("Off Duty")) == format_clock(off_duty)
        and str(current.get("Drove CMV") or "") == drove
        and str(current.get("Truck") or "") == truck_name
        and str(current.get("Notes") or "").strip() == str(notes or "").strip()
    )
    if same:
        return None
    clock_in = {"lat": current.get("Clock In Lat") or "", "lon": current.get("Clock In Lon") or ""}
    clock_out = {"lat": current.get("Clock Out Lat") or "", "lon": current.get("Clock Out Lon") or ""}
    return build_duty_record(
        current.get("Employee"), current.get("Date"), on_duty, off_duty, drove, truck_name,
        notes, clock_in, clock_out, current.get("Certified Name") or current.get("Employee"),
        corrects=current.get("Entry ID"), when=when,
    )


def corrections_for_day(current_rows, edits, sync_clocks, clock_on, clock_off, when=None):
    """Correction rows for one day. Clock times replace the first on-duty and last off-duty when asked."""
    ordered = sorted(current_rows or [], key=lambda record: str(record.get("On Duty") or ""))
    by_id = {str(item.get("entry_id") or ""): item for item in edits or []}
    rows = []
    for index, record in enumerate(ordered):
        edit = by_id.get(str(record.get("Entry ID") or ""), {})
        on_duty = edit.get("on", record.get("On Duty"))
        off_duty = edit.get("off", record.get("Off Duty"))
        if sync_clocks and clock_on not in (None, "") and index == 0:
            on_duty = clock_on
        if sync_clocks and clock_off not in (None, "") and index == len(ordered) - 1:
            off_duty = clock_off
        changed = duty_edit_if_changed(
            record, on_duty, off_duty,
            edit.get("drove", record.get("Drove CMV")),
            edit.get("truck", record.get("Truck")),
            edit.get("notes", record.get("Notes")),
            when=when,
        )
        if changed is not None:
            rows.append(changed)
    return rows


def pending_key(employee, week):
    week_text = week.isoformat() if hasattr(week, "isoformat") else str(week or "")
    return "duty_log_pending_" + " ".join(str(employee or "").split()) + "_" + week_text


def _stamp_time(stamp):
    parsed = _parse_stamp((stamp or {}).get("time") if isinstance(stamp, dict) else "")
    if parsed is None:
        return None
    return parsed.time().replace(second=0, microsecond=0)


def period_from_stamps(clock_in, clock_out, now=None):
    """On-duty from the clock-in stamp. Off-duty from the clock-out stamp, or now."""
    now = now or datetime.now(PACIFIC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PACIFIC)
    else:
        now = now.astimezone(PACIFIC)
    on_duty = _stamp_time(clock_in)
    stamped_off = _stamp_time(clock_out)
    off_duty = stamped_off or now.time().replace(second=0, microsecond=0)
    out_before_in = clocks_out_before_in(on_duty, stamped_off)
    return {
        "on": on_duty,
        "off": off_duty,
        "on_text": format_clock(on_duty) if on_duty else "",
        "off_text": format_clock(off_duty) if off_duty else "",
        "missing_clock_in": on_duty is None,
        "out_before_in": out_before_in,
    }


def render_clock_out_step(employee, entry_date, clock_in, clock_out, spreadsheet_fn, key_prefix):
    """Truck and certification only. Times come from the time sheet. Returns rows to save, or None."""
    import streamlit as st

    filled = period_from_stamps(clock_in, clock_out)
    st.markdown("**Duty log**")
    if filled["out_before_in"]:
        st.warning(CLOCK_ORDER_WARNING)
    if filled["missing_clock_in"]:
        st.warning(MISSING_CLOCK_IN_NOTE)
    elif not filled["out_before_in"]:
        st.markdown("On duty " + filled["on_text"])
        st.markdown("Off duty " + filled["off_text"])
        st.caption("Taken from today's clock-in and clock-out. You do not type these again.")
    st.caption(CLOCK_24H_CAPTION)
    drove = st.segmented_control(
        CDL_QUESTION,
        ["Yes", "No"],
        key=key_prefix + "duty_cmv",
        required=False,
        wrap=True,
    )
    st.caption(CDL_CAPTION)
    truck = ""
    if drove == "Yes":
        truck = st.segmented_control(
            "Vehicle",
            list(DUTY_TRUCKS),
            key=key_prefix + "duty_truck",
            selection_mode="multi",
            required=False,
            wrap=True,
        )
    edit_key = key_prefix + "duty_edit"
    use_manual = filled["missing_clock_in"] or filled["out_before_in"] or bool(st.session_state.get(edit_key))
    with st.expander("Edit / add another shift", expanded=use_manual):
        if not use_manual and st.button("Edit these times", key=key_prefix + "duty_edit_btn", use_container_width=True):
            st.session_state[edit_key] = True
            st.rerun()
        manual_periods = []
        if use_manual:
            count_key = key_prefix + "duty_periods"
            count = int(st.session_state.get(count_key) or 1)
            for index in range(count):
                st.markdown("Shift " + str(index + 1))
                on_key = key_prefix + "duty_on_" + str(index)
                off_key = key_prefix + "duty_off_" + str(index)
                if on_key not in st.session_state and filled["on"] is not None:
                    st.session_state[on_key] = filled["on"]
                if off_key not in st.session_state and filled["off"] is not None and not filled["out_before_in"]:
                    st.session_state[off_key] = filled["off"]
                manual_periods.append({
                    "on": st.time_input("On duty", key=on_key),
                    "off": st.time_input("Off duty", key=off_key),
                })
            if st.button("Add another shift", key=key_prefix + "duty_add", use_container_width=True):
                st.session_state[count_key] = count + 1
                st.rerun()
            notes = st.text_area("Notes", key=key_prefix + "duty_notes")
        else:
            notes = ""
    st.caption(CERTIFICATION_TEXT)
    if key_prefix + "duty_name" not in st.session_state:
        st.session_state[key_prefix + "duty_name"] = employee
    certified = st.text_input("Certified name", key=key_prefix + "duty_name")
    confirmed = st.checkbox("I confirm these entries are true and correct", key=key_prefix + "duty_confirm")
    periods = manual_periods if use_manual else [{"on": filled["on"], "off": filled["off"]}]
    history, flights = _load_history(spreadsheet_fn)
    mine = [record for record in history if str(record.get("Employee") or "").strip() == employee]
    try:
        draft = [{"on": format_clock(item.get("on")), "off": format_clock(item.get("off"))} for item in periods]
        combined = mine + _draft_rows(employee, entry_date, draft)
        fmcsa, _farthest = fmcsa_warnings(
            employee, entry_date, draft, combined, "Y" if drove == "Yes" else "N", clock_in, clock_out,
        )
    except Exception:
        fmcsa = []
    pilot_notes = part135_warnings(employee, datetime.now(PACIFIC), history, _flights_for(flights, employee))
    for level, message in list(fmcsa) + list(pilot_notes):
        if level == "warn":
            st.warning(message)
        else:
            st.caption(message)
    if not st.button("Clock out", key=key_prefix + "duty_finish", type="primary", use_container_width=True):
        return None
    if filled["out_before_in"] and any(clocks_out_before_in(item.get("on"), item.get("off")) for item in periods):
        st.error(CLOCK_ORDER_WARNING)
        return None
    if drove not in ("Yes", "No"):
        st.error("Answer whether you drove a CDL vehicle.")
        return None
    if not confirmed:
        st.error("Confirm the entries are true and correct.")
        return None
    try:
        return duty_rows_from_periods(
            employee, entry_date, periods, "Y" if drove == "Yes" else "N", truck or "",
            notes, clock_in, clock_out, certified,
        )
    except Exception as exc:
        st.error(str(exc)[:240])
        return None


def _flights_for(flights, employee):
    return [record for record in flights or [] if str(record.get("Pilot") or "").strip() == employee]


def _load_history(spreadsheet_fn):
    try:
        spreadsheet = spreadsheet_fn()
    except Exception:
        return [], []
    if spreadsheet is None:
        return [], []
    try:
        duty = load_duty_records(spreadsheet)
    except Exception:
        duty = []
    try:
        flights = flight_time.load_flight_records(spreadsheet)
    except Exception:
        flights = []
    return duty, flights


def render_compliance(spreadsheet_fn, employees):
    """Daily duty rows, rolling totals, warnings, and an inspector export."""
    import streamlit as st

    st.subheader("Duty Compliance")
    st.caption(RETENTION_NOTE)
    duty, flights = _load_history(spreadsheet_fn)
    names = ["All"] + [name for name in employees or [] if name]
    employee = st.segmented_control(
        "Employee",
        names,
        default="All",
        key="duty_employee",
        required=False,
        wrap=True,
    )
    today = datetime.now(PACIFIC).date()
    if "duty_from" not in st.session_state:
        st.session_state["duty_from"] = today - timedelta(days=7)
    if "duty_through" not in st.session_state:
        st.session_state["duty_through"] = today
    start_col, end_col = st.columns(2)
    with start_col:
        start = st.date_input("From", key="duty_from")
    with end_col:
        end = st.date_input("Through", key="duty_through")
    shown = filter_duty(duty, employee or "", start, end, current_only=False)
    current = filter_duty(duty, employee or "", start, end, current_only=True)
    try:
        clock_marks = load_timesheet_clock_marks(spreadsheet_fn())
    except Exception:
        clock_marks = []
    open_shifts = forgotten_from_marks(clock_marks)
    if open_shifts:
        st.markdown("**Open clock-ins**")
        for shift in open_shifts:
            st.error(shift["employee"] + " — " + shift["message"] + " (" + shift["date"].isoformat() + ")")
    if not shown:
        st.info("No duty records in that range.")
    else:
        st.markdown("**Daily records**")
        for record in shown:
            kind = record.get("Record Kind") or "Original"
            label = kind
            if record.get("Corrects"):
                label += " of " + record.get("Corrects")
            wrapped = clocks_out_before_in(record.get("On Duty"), record.get("Off Duty"))
            hours_text = "not counted" if wrapped else str(record.get("Total On Duty Hours") or "")
            st.markdown(
                str(record.get("Date") or "") + " " + str(record.get("Employee") or "")
                + " " + str(record.get("On Duty") or "") + "–" + str(record.get("Off Duty") or "")
                + " (" + hours_text + " h) "
                + label
                + (" · " + (format_trucks(record.get("Truck")) or "CDL vehicle") if record.get("Drove CMV") == "Y" else " · no CDL vehicle")
                + (" · " + CLOCK_ORDER_WARNING if wrapped else "")
            )
    people = [employee] if employee and employee != "All" else [
        name for name in names if name != "All"
    ]
    summary = []
    as_of = _parse_date(end) or today
    for name in people:
        mine = [record for record in duty if str(record.get("Employee") or "").strip() == name]
        countable = countable_duty_records(mine)
        seven = on_duty_hours_between(countable, as_of - timedelta(days=6), as_of)
        eight = on_duty_hours_between(countable, as_of - timedelta(days=7), as_of)
        line = name + ": " + format_hours(seven) + " h in 7 days, " + format_hours(eight) + " h in 8 days"
        summary.append(line)
        st.markdown(line)
        if employee and employee != "All":
            periods = [
                {"on": record.get("On Duty"), "off": record.get("Off Duty")}
                for record in countable_duty_records(mine)
                if _parse_date(record.get("Date")) == as_of
            ]
            drove_today = "Y" if any(record.get("Drove CMV") == "Y" and _parse_date(record.get("Date")) == as_of for record in current_records(mine)) else "N"
            messages, _miles = fmcsa_warnings(name, as_of, periods, countable, drove_today)
            pilot_messages = part135_warnings(
                name,
                datetime(as_of.year, as_of.month, as_of.day, 23, 59, tzinfo=PACIFIC),
                countable,
                _flights_for(flights, name),
            )
            for level, message in messages + pilot_messages:
                if level == "warn":
                    st.warning(message)
                else:
                    st.caption(message)
                summary.append(message)
    wanted = None if not employee or employee == "All" else employee
    covered = {
        (str(record.get("Employee") or "").strip(), _parse_date(record.get("Date")))
        for record in current_records(duty)
    }
    for mark in clock_marks:
        if wanted and mark["employee"] != wanted:
            continue
        day = mark.get("date")
        if day is None or (start and day < start) or (end and day > end):
            continue
        if (mark["employee"], day) in covered:
            continue
        if not str(mark.get("clock_in") or "").strip() and not str(mark.get("clock_out") or "").strip():
            continue
        note = mark["employee"] + " " + day.isoformat() + ": Missing duty log. Clock times are on the time sheet."
        st.error(note)
        summary.append(note)
    for shift in open_shifts:
        if wanted and shift["employee"] != wanted:
            continue
        if (start and shift["date"] < start) or (end and shift["date"] > end):
            continue
        summary.append(shift["employee"] + " " + shift["date"].isoformat() + ": " + shift["message"])
    export_rows = []
    for record in current:
        row = dict(record)
        if clocks_out_before_in(row.get("On Duty"), row.get("Off Duty")):
            row["Total On Duty Hours"] = ""
            row["Notes"] = (str(row.get("Notes") or "") + " " + CLOCK_ORDER_WARNING).strip()
        export_rows.append(row)
    summary.append(RETENTION_NOTE)
    st.download_button(
        "Download CSV",
        data=duty_csv(export_rows, summary),
        file_name="duty-log.csv",
        mime="text/csv",
        key="duty_csv",
        use_container_width=True,
    )
    st.caption("Print this page from the browser for an inspector. " + RETENTION_NOTE)
    with st.expander("Correct a record"):
        st.caption("Saving a correction adds a new row. The original row stays.")
        entry_id = st.text_input("Entry ID to correct", key="duty_correct_id")
        on_value = st.time_input("Corrected on duty", key="duty_correct_on")
        off_value = st.time_input("Corrected off duty", key="duty_correct_off")
        drove = st.segmented_control(
            CDL_QUESTION,
            ["Yes", "No"],
            key="duty_correct_cmv",
            required=False,
            wrap=True,
        )
        st.caption(CDL_CAPTION)
        truck = ""
        if drove == "Yes":
            truck = st.segmented_control(
                "Vehicle",
                list(DUTY_TRUCKS),
                key="duty_correct_truck",
                selection_mode="multi",
                required=False,
                wrap=True,
            )
        notes = st.text_area("Correction notes", key="duty_correct_notes")
        name = st.text_input("Certified name", key="duty_correct_name")
        if st.button("Save correction", key="duty_correct_save", use_container_width=True):
            original = next((record for record in duty if record.get("Entry ID") == str(entry_id or "").strip()), None)
            if original is None:
                st.error("That entry id is not on the Duty Log.")
            else:
                try:
                    corrected = build_duty_record(
                        original.get("Employee"), original.get("Date"), on_value, off_value,
                        "Y" if drove == "Yes" else "N", truck or "", notes, None, None, name,
                        corrects=original.get("Entry ID"),
                    )
                    save_duty_rows([corrected], spreadsheet_fn())
                except Exception as exc:
                    st.error(str(exc)[:240])
                else:
                    st.success("Correction saved as a new row.")
