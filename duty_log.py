"""Clock times on the weekly time sheet.

Same-day hours, the 24-hour clock warning, and a flag when a clock-in has
been open for 12 hours. Duty Log rows stay on the Google Sheet and are not
read or written here.
"""

from __future__ import annotations

from datetime import datetime, date, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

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
