"""Clock times on the weekly time sheet.

Same-day hours, the 24-hour clock warning, and a flag when a clock-in has
been open for 12 hours. Duty Log rows stay on the Google Sheet and are not
read or written here.
"""

from __future__ import annotations

from datetime import datetime, date, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

import flight_time

PACIFIC = ZoneInfo("America/Los_Angeles")

# Part 135 duty and rest. Skylar Fingerle and Carl Mulvaney log flight time and are not on this list.
PART135_PILOTS = ["Ron Cline", "Anthony Root"]
COMMERCIAL_PARTS = ("135", "137")
FLIGHT_24H_LIMIT = Decimal("8")
QUARTER_FLIGHT_LIMIT = Decimal("500")
YEAR_FLIGHT_LIMIT = Decimal("1400")
QUARTER_REST_PERIODS = 13
MIN_OFF_DUTY_HOURS = Decimal("10")
MAX_DUTY_WINDOW_HOURS = Decimal("14")

CLOCK_24H_CAPTION = "24-hour time (5:30 PM = 17:30)."
CLOCK_ORDER_WARNING = "Clock out is earlier than clock in. Times are 24-hour, so 5:30 PM is 17:30."
FORGOTTEN_CLOCK_HOURS = 12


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


def clocks_out_before_in(clock_in, clock_out):
    """True when both times are present and clock-out is earlier the same day."""
    start = clock_minutes(clock_in)
    end = clock_minutes(clock_out)
    if start is None or end is None:
        return False
    return end < start


def period_hours(on_duty, off_duty):
    """Hours between two clock times. An earlier end is the next morning."""
    start = clock_minutes(on_duty)
    end = clock_minutes(off_duty)
    if start is None or end is None:
        raise ValueError("Enter both an on-duty time and an off-duty time.")
    if end < start:
        end += 24 * 60
    return Decimal(end - start) / Decimal(60)


def same_day_hours(clock_in, clock_out):
    """Hours from clock-in to clock-out. None when a time is missing or clock-out is earlier."""
    if clock_in in (None, "") or clock_out in (None, ""):
        return None
    if clocks_out_before_in(clock_in, clock_out):
        return None
    if clock_minutes(clock_in) is None or clock_minutes(clock_out) is None:
        return None
    return period_hours(clock_in, clock_out)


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


def _cvh_number(value):
    text = str(value or "").strip().replace(",", "")
    if not text:
        return None
    try:
        number = Decimal(text)
    except Exception:
        return None
    if number <= 0:
        return None
    return number


def cvh_hours_from_rows(records):
    """CVH hours by employee and calendar day, from the latest row of each week."""
    days = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
    found = {}
    for record in latest_timesheet_rows(records):
        employee = " ".join(str(record.get("Employee") or "").split())
        week = _parse_date(record.get("Week Of"))
        if not employee or week is None:
            continue
        for index, day in enumerate(days):
            number = _cvh_number(record.get(day + " CVH Hours"))
            if number is None:
                continue
            found[(employee, week + timedelta(days=index))] = number
    return found


def _clock_face(value):
    text = str(value or "").strip()
    if len(text) >= 16 and text[10] == " ":
        return format_clock(text[11:16])
    return format_clock(text)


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


def _stamp_time(stamp):
    parsed = _parse_stamp((stamp or {}).get("time") if isinstance(stamp, dict) else "")
    if parsed is None:
        return None
    return parsed.time().replace(second=0, microsecond=0)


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


def is_part135_pilot(name):
    return " ".join(str(name or "").split()) in PART135_PILOTS


def format_hours(value):
    number = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{number:.2f}"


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


def rest_before_hours(records, day, first_on):
    """Hours from the previous clock-out to this clock-in. None when there is no earlier day."""
    start = _as_datetime(day, first_on)
    if start is None:
        return None
    previous_end = None
    for _begin, end, _record in _intervals(records):
        if end <= start and (previous_end is None or end > previous_end):
            previous_end = end
    if previous_end is None:
        return None
    return Decimal(str((start - previous_end).total_seconds())) / Decimal(3600)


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
    """Gaps of at least 24 hours between clock-based duty periods in the range."""
    intervals = []
    for start, end, record in _intervals(records):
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


def commercial_flight_hours(flights, start, end, pilot=""):
    """Part 135 and Part 137 hours with a clock-out inside the window."""
    total = Decimal(0)
    wanted = " ".join(str(pilot or "").split())
    for record in flight_time.current_flights(flights or []):
        if wanted and " ".join(str(record.get("Pilot") or "").split()) != wanted:
            continue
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


def duty_rows_from_marks(marks, now=None):
    """Clock in and clock out become duty on and off. An open clock-in today runs until now.

    A clock-out earlier than clock-in is not turned into an overnight duty day.
    """
    now = now or datetime.now(PACIFIC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PACIFIC)
    else:
        now = now.astimezone(PACIFIC)
    rows = []
    for mark in marks or []:
        on = _clock_face(mark.get("clock_in"))
        off = _clock_face(mark.get("clock_out")) if str(mark.get("clock_out") or "").strip() else ""
        if not on:
            continue
        day = mark.get("date")
        day = day.date() if isinstance(day, datetime) else day
        if not hasattr(day, "isoformat"):
            day = _parse_date(day)
        if day is None:
            continue
        off_for_hours = off
        if not off and day == now.date():
            off_for_hours = format_clock(now.time())
        if off and clocks_out_before_in(on, off):
            hours = None
        else:
            hours = same_day_hours(on, off_for_hours) if off_for_hours else None
        rows.append({
            "Employee": " ".join(str(mark.get("employee") or "").split()),
            "Date": day.isoformat(),
            "On Duty": on,
            "Off Duty": off_for_hours or "",
            "Total On Duty Hours": format_hours(hours) if hours is not None else "",
            "Still In": not bool(off),
        })
    return rows


def subtract_intervals(periods, holes):
    """Duty pieces with rest punched out. Rest is not duty."""
    pieces = [(start, end) for start, end in periods or [] if end > start]
    for hole_start, hole_end in holes or []:
        if hole_end <= hole_start:
            continue
        nxt = []
        for start, end in pieces:
            if hole_end <= start or hole_start >= end:
                nxt.append((start, end))
                continue
            if start < hole_start:
                nxt.append((start, min(end, hole_start)))
            if hole_end < end:
                nxt.append((max(start, hole_end), end))
        pieces = [(start, end) for start, end in nxt if end > start]
    pieces.sort(key=lambda item: item[0])
    return pieces


def _overlap_hours(periods, day):
    start = datetime(day.year, day.month, day.day, tzinfo=PACIFIC)
    end = start + timedelta(days=1)
    total = Decimal(0)
    for begin, finish in periods or []:
        lo = max(begin, start)
        hi = min(finish, end)
        if hi > lo:
            total += Decimal(str(round((hi - lo).total_seconds()))) / Decimal(3600)
    return total


def periods_from_marks(marks, name, now=None):
    """Clock in/out as timed periods. A clock-out at or before clock-in ends the next day.

    A clock-in with no clock-out counts only when that day is today, and it ends at now.
    """
    name = " ".join(str(name or "").split())
    now = now or datetime.now(PACIFIC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PACIFIC)
    else:
        now = now.astimezone(PACIFIC)
    periods = []
    for mark in marks or []:
        if " ".join(str(mark.get("employee") or "").split()) != name:
            continue
        day = mark.get("date")
        if isinstance(day, datetime):
            day = day.date()
        elif not hasattr(day, "isoformat"):
            day = _parse_date(day)
        if day is None:
            continue
        on = _clock_face(mark.get("clock_in"))
        off = _clock_face(mark.get("clock_out")) if str(mark.get("clock_out") or "").strip() else ""
        if not on:
            continue
        start = _as_datetime(day, on)
        if start is None:
            continue
        if not off:
            if day == now.date():
                end = now
            else:
                continue
        else:
            end = _as_datetime(day, off)
            if end is None:
                continue
            if end <= start:
                end += timedelta(days=1)
        if end > start:
            periods.append((start, end))
    periods.sort(key=lambda item: item[0])
    return periods


def duty_hours_on_day(day, periods, worked_hours=None, rest_intervals=None):
    """Duty hours for one calendar day.

    A clock span on that day is the time-sheet time, with rest already removed
    from periods. With no clock pair, CVH plus Forestry and BNSF is the time,
    minus rest that falls on this calendar day. Rest that crosses midnight is
    split at midnight by the overlap. Returns (hours or None, "clock" or "hours").
    """
    if isinstance(day, datetime):
        day = day.date()
    clock_hours = _overlap_hours(periods, day)
    if clock_hours > 0:
        return clock_hours, "clock"
    if worked_hours is None:
        return None, ""
    try:
        gross = Decimal(str(worked_hours))
    except Exception:
        return None, ""
    if gross <= 0:
        return None, ""
    rest = _overlap_hours(rest_intervals, day) if rest_intervals else Decimal(0)
    net = gross - rest
    if net <= 0:
        return None, ""
    return net, "hours"


WORKED_HOUR_FIELDS = ("CVH Hours", "Forestry Hours", "BNSF Hours")


def worked_hours_from_rows(records):
    """CVH + Forestry + BNSF by employee and calendar day, from the latest week row."""
    days = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
    found = {}
    for record in latest_timesheet_rows(records):
        employee = " ".join(str(record.get("Employee") or "").split())
        week = _parse_date(record.get("Week Of"))
        if not employee or week is None:
            continue
        for index, day_name in enumerate(days):
            total = Decimal(0)
            saw = False
            for field in WORKED_HOUR_FIELDS:
                number = _cvh_number(record.get(day_name + " " + field))
                if number is None:
                    continue
                total += number
                saw = True
            if saw and total > 0:
                found[(employee, week + timedelta(days=index))] = total
    return found


def read_worked_hours(spreadsheet):
    """Worked hours from the weekly sheets. Does not create or change any tab."""
    return worked_hours_from_rows(_timesheet_tab_records(spreadsheet))


def late_clock_out_error(clock_in, clock_out, now):
    """Blank when the entered stop time is after clock-in and not in the future."""
    if clock_in is None or clock_out is None or now is None:
        return "Enter the time you stopped."
    if clock_out <= clock_in:
        return "Clock-out has to be after clock-in."
    if clock_out > now:
        return "Clock-out can't be in the future."
    return ""


def part135_warnings(employee, when, duty_rows, flights, rests=None, worked_hours=None):
    """135.267 for Ron Cline and Anthony Root, from time-sheet time minus rest."""
    if not is_part135_pilot(employee):
        return []
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    employee = " ".join(str(employee or "").split())
    day = when.date()
    mine = [
        record for record in duty_rows or []
        if " ".join(str(record.get("Employee") or "").split()) == employee
    ]
    import rest_log
    holes = rest_log.intervals_for(rests, employee)
    clock_periods = [(start, end) for start, end, _record in _intervals(mine)]
    duty_periods = subtract_intervals(clock_periods, holes) if holes else clock_periods
    messages = []
    if holes or worked_hours:
        span, _source = duty_hours_on_day(day, duty_periods, (worked_hours or {}).get(day), holes)
        if span is not None and span > MAX_DUTY_WINDOW_HOURS:
            messages.append((
                "warn",
                "Duty day is over 14 hours (" + format_hours(span) + " hours).",
            ))
        starts_today = [start for start, _end in duty_periods if start.date() == day]
        if starts_today:
            first = min(starts_today)
            previous = None
            for _start, end in duty_periods:
                if end <= first and (previous is None or end > previous):
                    previous = end
            if previous is not None:
                rest = Decimal(str(round((first - previous).total_seconds()))) / Decimal(3600)
                if rest < MIN_OFF_DUTY_HOURS:
                    messages.append((
                        "warn",
                        "Less than 10 consecutive hours off before this shift (" + format_hours(rest) + " hours).",
                    ))
    else:
        for record in mine:
            if _parse_date(record.get("Date")) != day:
                continue
            span = same_day_hours(record.get("On Duty"), record.get("Off Duty"))
            if span is not None and span > MAX_DUTY_WINDOW_HOURS:
                messages.append((
                    "warn",
                    "Duty day is over 14 hours (" + format_hours(span)
                    + " hours) from clock in to clock out.",
                ))
        first_on = None
        for record in mine:
            if _parse_date(record.get("Date")) != day:
                continue
            if clock_minutes(record.get("On Duty")) is None:
                continue
            if first_on is None or clock_minutes(record.get("On Duty")) < clock_minutes(first_on):
                first_on = record.get("On Duty")
        rest = rest_before_hours(mine, day, first_on) if first_on else None
        if rest is not None and rest < MIN_OFF_DUTY_HOURS:
            messages.append((
                "warn",
                "Less than 10 consecutive hours off before this shift (" + format_hours(rest) + " hours).",
            ))
    last_24 = commercial_flight_hours(flights, when - timedelta(hours=24), when, employee)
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
    quarter_hours = commercial_flight_hours(flights, quarter_start, quarter_end, employee)
    messages.append((
        "info",
        "Commercial flying (Part 135 and Part 137) this calendar quarter: " + format_hours(quarter_hours)
        + " hours. Limit is 500.",
    ))
    if quarter_hours > QUARTER_FLIGHT_LIMIT:
        messages.append(("warn", "Over 500 commercial flight hours this calendar quarter."))
    year_start = datetime(day.year, 1, 1, tzinfo=PACIFIC)
    year_end = datetime(day.year, 12, 31, 23, 59, 59, tzinfo=PACIFIC)
    year_hours = commercial_flight_hours(flights, year_start, year_end, employee)
    messages.append((
        "info",
        "Commercial flying (Part 135 and Part 137) this calendar year: " + format_hours(year_hours)
        + " hours. Limit is 1400.",
    ))
    if year_hours > YEAR_FLIGHT_LIMIT:
        messages.append(("warn", "Over 1400 commercial flight hours this calendar year."))
    if holes:
        period_count, counted_gaps = _rest_period_gaps(duty_periods, start, end)
        period_count += _logged_rest_periods(holes, start, end, counted_gaps)
    else:
        period_count = rest_periods_24h(mine, start, end)
    messages.append((
        "info",
        str(period_count) + " rest periods of at least 24 hours this calendar quarter. 13 are required.",
    ))
    if period_count < QUARTER_REST_PERIODS:
        messages.append(("warn", "Fewer than 13 rest periods of 24 hours this calendar quarter."))
    return messages


def _rest_period_gaps(periods, start_day, end_day):
    """Gaps of at least 24 hours between duty pieces that touch the quarter."""
    ordered = sorted((start, end) for start, end in periods or [] if end > start)
    count = 0
    gaps = []
    for index in range(1, len(ordered)):
        gap_start = ordered[index - 1][1]
        gap_end = ordered[index][0]
        if gap_end - gap_start < timedelta(hours=24):
            continue
        if gap_end.date() < start_day or gap_start.date() > end_day:
            continue
        count += 1
        gaps.append((gap_start, gap_end))
    return count, gaps


def _logged_rest_periods(holes, start_day, end_day, counted_gaps):
    """A logged rest of 24 hours counts once, unless the clock gap already counted it."""
    extra = 0
    window_start = datetime(start_day.year, start_day.month, start_day.day, tzinfo=PACIFIC)
    window_end = datetime(end_day.year, end_day.month, end_day.day, 23, 59, tzinfo=PACIFIC)
    for start, end in holes or []:
        if end - start < timedelta(hours=24):
            continue
        if end < window_start or start > window_end:
            continue
        if any(start >= gap_start and end <= gap_end for gap_start, gap_end in counted_gaps):
            continue
        extra += 1
    return extra


def read_clock_marks(spreadsheet):
    """Clock times from the weekly sheets. Does not create or change any tab."""
    return clock_marks_from_rows(_timesheet_tab_records(spreadsheet))


def _timesheet_tab_records(spreadsheet):
    """Rows from both weekly sheets. A missing tab is skipped. Does not create one."""
    if spreadsheet is None:
        return []
    found = []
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
        for row in values[1:]:
            if not any(str(cell).strip() for cell in row):
                continue
            found.append({
                name: (str(row[index]).strip() if index < len(row) else "")
                for index, name in enumerate(header) if name
            })
    return found


def read_cvh_hours(spreadsheet):
    """CVH hours from the weekly sheets. Does not create or change any tab."""
    return cvh_hours_from_rows(_timesheet_tab_records(spreadsheet))


def _clock_sheet_title(employee):
    if " ".join(str(employee or "").split()) == "Anthony Root":
        return "Anthony Time Sheets"
    return "Time Sheets"


def write_clock_times(spreadsheet, employee, day, clock_in=None, clock_out=None):
    """Write one day's clock times onto the existing week row.

    Other days are not rewritten. Returns False when that week has no row yet,
    or when neither time was provided. Does not create a row.
    """
    if spreadsheet is None or day is None:
        return False
    if isinstance(day, datetime):
        day = day.date()
    if not hasattr(day, "isoformat"):
        return False
    employee = " ".join(str(employee or "").split())
    week = day - timedelta(days=(day.weekday() + 1) % 7)
    labels = ("Sun", "Mon", "Tues", "Wed", "Thur", "Fri", "Sat")
    label = labels[(day - week).days]
    updates = {}
    if clock_in not in (None, ""):
        face = format_clock(clock_in)
        if face:
            updates[label + " Clock In Time"] = day.isoformat() + " " + face + ":00"
    if clock_out not in (None, ""):
        face = format_clock(clock_out)
        if face:
            updates[label + " Clock Out Time"] = day.isoformat() + " " + face + ":00"
    if not updates:
        return False
    try:
        ws = spreadsheet.worksheet(_clock_sheet_title(employee))
    except Exception as exc:
        if exc.__class__.__name__ == "WorksheetNotFound":
            return False
        raise
    values = ws.get_all_values() if hasattr(ws, "get_all_values") else []
    if not values:
        return False
    header = [str(cell).strip() for cell in values[0]]
    if "Employee" not in header or "Week Of" not in header:
        return False
    emp_col = header.index("Employee")
    week_col = header.index("Week Of")
    week_text = week.isoformat()
    best = None
    for number, row in enumerate(values[1:], start=2):
        padded = list(row) + [""] * (len(header) - len(row))
        if " ".join(str(padded[emp_col]).split()) != employee:
            continue
        stored_week = _parse_date(padded[week_col])
        if stored_week is None or stored_week.isoformat() != week_text:
            continue
        key = (_timesheet_row_key({
            "Timestamp": padded[header.index("Timestamp")] if "Timestamp" in header else "",
            "Entry ID": padded[header.index("Entry ID")] if "Entry ID" in header else "",
        }), number)
        if best is None or key > best[0]:
            best = (key, number)
    if best is None or not hasattr(ws, "update_cell"):
        return False
    for column, value in updates.items():
        if column not in header:
            return False
        ws.update_cell(best[1], header.index(column) + 1, value)
    return True
