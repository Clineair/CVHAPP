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


def _pair(record):
    return (_cell(record.get("job_number")), _cell(record.get("email_message_id")))


def _is_new(record):
    return _cell(record.get("status")).casefold() in ("", STATUS_NEW)


def plan_completion_actions(records, jobs, sprayed_job_numbers):
    """Decide each new row. Does not write. Safe to run again.

    A job number plus message id is processed once. A job that already has
    an active spray is not sprayed again.
    """
    jobs_by_number = {}
    for job in jobs or []:
        number = _cell(job.get("job_number"))
        if number and number not in jobs_by_number:
            jobs_by_number[number] = job
    sprayed = {str(number).strip() for number in (sprayed_job_numbers or set()) if str(number).strip()}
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
        planned = _cell(job.get("acres"))
        applied = _cell(record.get("acres_applied"))
        off = acres_mismatch(planned, applied)
        if number in sprayed:
            note = "Already completed. No second usage was written."
            if off:
                note = (
                    "Already completed. Acres applied "
                    + (applied or "blank")
                    + " vs planned "
                    + (planned or "blank")
                    + ". No second usage was written."
                )
            actions.append({
                "index": index,
                "status": STATUS_MISMATCH if off else STATUS_PROCESSED,
                "note": note,
                "spray": False,
            })
            continue
        note = ""
        status = STATUS_PROCESSED
        if off:
            status = STATUS_MISMATCH
            note = (
                "Acres applied "
                + (applied or "blank")
                + " differs from planned "
                + (planned or "blank")
                + " by more than 1 acre. Marked complete with the planned amounts."
            )
        actions.append({
            "index": index,
            "status": status,
            "note": note,
            "spray": True,
            "job": job,
            "acres": planned,
            "when": application_when(record.get("application_date")),
        })
        sprayed.add(number)
    return actions
