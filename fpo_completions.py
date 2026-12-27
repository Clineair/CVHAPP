"""Row format for FPO "Job Completed" emails.

An outside routine reads mail from help@agrismartis.com with the subject
"Job Completed by Central Valley Helicopters" and appends one row to the
FPO_Completions tab. This module does not open a spreadsheet and does not
read secrets. The app processes rows whose status is new.

Header, in this order:

    received_at, email_message_id, job_number, application_date, products,
    acres_applied, county, state, township, legal_description, status, note

The spreadsheet is the one the app already uses for FRAT and inventory:
the secret frat_sheet_id, or the sheet named in frat_sheet_name, otherwise
the spreadsheet named CVH FRAT Log.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

SHEET_TITLE = "FPO_Completions"
SOURCE = "FPO email"
ACRES_TOLERANCE = Decimal("1")

COLUMNS = (
    "received_at",
    "email_message_id",
    "job_number",
    "application_date",
    "products",
    "acres_applied",
    "county",
    "state",
    "township",
    "legal_description",
    "status",
    "note",
)

STATUS_NEW = "new"
STATUS_PROCESSED = "processed"
STATUS_UNMATCHED = "unmatched"
STATUS_MISMATCH = "mismatch"


def _cell(value):
    if value is None:
        return ""
    return str(value).strip()


def completion_row(
    message_id,
    job_number,
    application_date,
    products="",
    acres_applied="",
    county="",
    state="",
    township="",
    legal_description="",
    received_at=None,
):
    """One new row for the outside routine to append. Status starts as new."""
    when = received_at or datetime.now(PACIFIC)
    if isinstance(when, datetime):
        if when.tzinfo is None:
            when = when.replace(tzinfo=PACIFIC)
        else:
            when = when.astimezone(PACIFIC)
        received = when.isoformat(timespec="seconds")
    else:
        received = _cell(when)
    return {
        "received_at": received,
        "email_message_id": _cell(message_id),
        "job_number": _cell(job_number),
        "application_date": _cell(application_date),
        "products": _cell(products),
        "acres_applied": _cell(acres_applied),
        "county": _cell(county),
        "state": _cell(state),
        "township": _cell(township),
        "legal_description": _cell(legal_description),
        "status": STATUS_NEW,
        "note": "",
    }


def row_values(record):
    """Values in header order, ready for append_row."""
    return [str((record or {}).get(column, "") or "") for column in COLUMNS]


def parse_acres(value):
    text = _cell(value).replace(",", "")
    if not text:
        return None
    try:
        return Decimal(text)
    except Exception:
        return None


def parse_application_date(value):
    """ISO date, M/D/YYYY, or 'December 14, 2026'."""
    if isinstance(value, datetime):
        return value.date()
    text = _cell(value)
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(text[:10] if fmt == "%Y-%m-%d" else text, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.strptime(text, "%B %d, %Y").date()
    except ValueError:
        return None


def application_when(value):
    day = parse_application_date(value)
    if day is None:
        return None
    return datetime(day.year, day.month, day.day, 12, 0, tzinfo=PACIFIC)


def acres_mismatch(planned, applied, tolerance=ACRES_TOLERANCE):
    """True when applied acres are missing or more than 1 acre off the plan."""
    planned_d = parse_acres(planned)
    applied_d = parse_acres(applied)
    if planned_d is None or applied_d is None:
        return True
    return abs(planned_d - applied_d) > Decimal(str(tolerance))


def acres_short(planned, sprayed, tolerance=ACRES_TOLERANCE):
    """True when sprayed acres are more than 1 acre below the plan."""
    planned_d = parse_acres(planned)
    sprayed_d = parse_acres(sprayed) or Decimal(0)
    if planned_d is None:
        return False
    return planned_d - sprayed_d > Decimal(str(tolerance))


def acres_over(planned, sprayed, tolerance=ACRES_TOLERANCE):
    """True when sprayed acres are more than 1 acre above the plan."""
    planned_d = parse_acres(planned)
    sprayed_d = parse_acres(sprayed) or Decimal(0)
    if planned_d is None:
        return False
    return sprayed_d - planned_d > Decimal(str(tolerance))


def acres_complete(planned, sprayed, tolerance=ACRES_TOLERANCE):
    """True when cumulative sprayed acres reach the plan within 1 acre, or above."""
    planned_d = parse_acres(planned)
    sprayed_d = parse_acres(sprayed) or Decimal(0)
    if sprayed_d <= 0:
        return False
    if planned_d is None or planned_d <= 0:
        return True
    return not acres_short(planned_d, sprayed_d, tolerance)


def remaining_planned_acres(planned, sprayed):
    planned_d = parse_acres(planned)
    sprayed_d = parse_acres(sprayed) or Decimal(0)
    if planned_d is None:
        return None
    left = planned_d - sprayed_d
    return left if left > 0 else Decimal(0)


def _pair(record):
    return (_cell(record.get("job_number")), _cell(record.get("email_message_id")))


def _is_new(record):
    return _cell(record.get("status")).casefold() in ("", STATUS_NEW)


def _acres_text(value):
    parsed = parse_acres(value)
    if parsed is None:
        return _cell(value) or "blank"
    text = format(parsed.quantize(Decimal("0.001")), "f").rstrip("0").rstrip(".")
    return text or "0"


def plan_completion_actions(records, jobs, sprayed_acres=None, cancelled_job_numbers=None):
    """Decide each new row. Does not write. Safe to run again.

    A job number plus message id is processed once. Each new email deducts
    that email's acres_applied. A later email for the same job with a
    different message id adds another pass.
    """
    jobs_by_number = {}
    for job in jobs or []:
        number = _cell(job.get("job_number"))
        if number and number not in jobs_by_number:
            jobs_by_number[number] = job
    cumulative = {}
    for number, acres in (sprayed_acres or {}).items():
        key = _cell(number)
        if not key:
            continue
        parsed = parse_acres(acres)
        cumulative[key] = parsed if parsed is not None else Decimal(0)
    cancelled = {_cell(number) for number in (cancelled_job_numbers or set()) if _cell(number)}
    seen = set()
    actions = []
    for index, record in enumerate(records or []):
        if not record:
            continue
        pair = _pair(record)
        if not _is_new(record):
            if pair[0] and pair[1]:
                seen.add(pair)
            continue
        number, message_id = pair
        if not number or not message_id:
            actions.append({
                "index": index,
                "status": STATUS_UNMATCHED,
                "note": "Missing job number or email message id.",
                "spray": False,
            })
            continue
        if pair in seen:
            actions.append({
                "index": index,
                "status": STATUS_PROCESSED,
                "note": "Duplicate of an earlier row for this job and message. Not processed again.",
                "spray": False,
            })
            continue
        seen.add(pair)
        job = jobs_by_number.get(number)
        if job is None:
            actions.append({
                "index": index,
                "status": STATUS_UNMATCHED,
                "note": "No loaded job with this FPO job number.",
                "spray": False,
            })
            continue
        if number in cancelled:
            actions.append({
                "index": index,
                "status": STATUS_MISMATCH,
                "note": "Job is cancelled. No usage was written.",
                "spray": False,
            })
            continue
        planned = _cell(job.get("acres"))
        applied_raw = _cell(record.get("acres_applied"))
        applied = parse_acres(applied_raw)
        already = cumulative.get(number, Decimal(0))
        already_complete = acres_complete(planned, already)
        remaining = remaining_planned_acres(planned, already)
        fallback = False
        if applied is None:
            if remaining is not None and remaining > 0:
                applied = remaining
                fallback = True
            elif parse_acres(planned) is None and already <= 0:
                applied = None
                fallback = True
            else:
                actions.append({
                    "index": index,
                    "status": STATUS_MISMATCH,
                    "note": (
                        "Acres applied "
                        + (applied_raw or "blank")
                        + " could not be read, and no planned acres remain. No usage was written."
                    ),
                    "spray": False,
                    "job": job,
                })
                continue
        elif applied <= 0:
            actions.append({
                "index": index,
                "status": STATUS_MISMATCH,
                "note": "Acres applied " + _acres_text(applied) + " is not a positive amount. No usage was written.",
                "spray": False,
                "job": job,
            })
            continue
        if applied is None:
            actions.append({
                "index": index,
                "status": STATUS_MISMATCH,
                "note": "Acres applied is blank and the job has no planned acres. No usage was written.",
                "spray": False,
                "job": job,
            })
            continue
        after = already + applied
        notes = []
        status = STATUS_PROCESSED
        if fallback:
            status = STATUS_MISMATCH
            notes.append(
                "Acres applied "
                + (applied_raw or "blank")
                + " could not be read. Used remaining planned acres "
                + _acres_text(applied)
                + "."
            )
        if already_complete:
            status = STATUS_MISMATCH
            notes.append(
                "Job was already complete at "
                + _acres_text(already)
                + " of "
                + (planned or "blank")
                + " acres. Applied this additional pass of "
                + _acres_text(applied)
                + " acres."
            )
        if acres_short(planned, after):
            left = remaining_planned_acres(planned, after) or Decimal(0)
            notes.append(
                "Partial: "
                + _acres_text(after)
                + " / "
                + (planned or "blank")
                + " ac sprayed · "
                + _acres_text(left)
                + " ac left."
            )
        elif acres_over(planned, after):
            status = STATUS_MISMATCH
            over = after - (parse_acres(planned) or Decimal(0))
            notes.append(
                "Overage: "
                + _acres_text(after)
                + " / "
                + (planned or "blank")
                + " ac sprayed · "
                + _acres_text(over)
                + " ac over. Deducted the applied acres."
            )
        actions.append({
            "index": index,
            "status": status,
            "note": " ".join(notes),
            "spray": True,
            "job": job,
            "acres": applied,
            "when": application_when(record.get("application_date")),
            "partial": acres_short(planned, after),
            "overage": acres_over(planned, after),
        })
        cumulative[number] = after
    return actions
