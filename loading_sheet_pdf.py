"""Read an AgriSmart FPO Loading Sheets PDF into batch-sheet jobs.

FPO's batch page has a Loading Sheets download. That PDF is text, not a scan.
Page 1 is the Master Loading Sheet. Each later page is one job. Job pages are
the source. The master page is only a cross-check.

Addresses and phone numbers are not kept. The parser never needs them.
"""

from __future__ import annotations

import io
import re

import fpo_client

_MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)
_DATE = re.compile(
    r"\b(" + "|".join(_MONTHS) + r")\.?\s+0*(\d{1,2})\b",
    re.IGNORECASE,
)
_UNIT = (
    r"(?:flozs?|fl\.?\s*ozs?|ounces?|oz|pints?|pts?|quarts?|qts?|"
    r"gallons?|gals?|lbs?|pounds?)"
)
_RATE_UNIT = re.compile(
    rf"(\d+(?:\.\d+)?)\s+({_UNIT})\b",
    re.IGNORECASE,
)
_SKIP_PRODUCT = {
    "product", "products", "rate", "rate per acre", "acres", "total",
    "total volume", "gallons", "water", "carrier", "provided", "provided by",
    "product(s)", "product(s) provided by", "product(s) provided by customer",
}


def parse_loading_sheet_pdf(data):
    """Bytes of a Loading Sheets PDF. Job pages win. Master is a cross-check."""
    return parse_loading_sheet_pages(pages_from_pdf(data))


def pages_from_pdf(data):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return [(page.extract_text() or "") for page in reader.pages]


def parse_loading_sheet_pages(pages):
    """One string per page, in order. Returns batch number, GPA, jobs, warnings."""
    master = None
    jobs = []
    for page in pages or []:
        text = page or ""
        if _is_master(text):
            master = _parse_master(text)
            continue
        if _is_job_page(text):
            job = _parse_job_page(text)
            if job.get("job_number"):
                jobs.append(job)
    warnings = _cross_check(master, jobs)
    batch_number = ""
    batch_gpa = ""
    if master:
        batch_number = master.get("batch_number") or ""
        batch_gpa = master.get("gpa") or ""
    if not batch_number:
        for job in jobs:
            if job.get("batch_number"):
                batch_number = job["batch_number"]
                break
    if not batch_gpa:
        for job in jobs:
            if job.get("gpa"):
                batch_gpa = job["gpa"]
                break
    for job in jobs:
        if not job.get("gpa") and batch_gpa:
            job["gpa"] = batch_gpa
    return {
        "batch_number": batch_number,
        "batch_gpa": batch_gpa,
        "jobs": jobs,
        "warnings": warnings,
    }


def _is_master(text):
    return "master loading sheet" in (text or "").casefold()


def _is_job_page(text):
    return re.search(r"Job\s*#\s*:\s*\d+", text or "", re.IGNORECASE) is not None


def _parse_master(text):
    batch = re.search(r"Batch\s*#\s*:?\s*(\d+)", text, re.IGNORECASE)
    gpa = re.search(r"GPA\s*:\s*([\d.]+)", text, re.IGNORECASE)
    jobs = {}
    for match in re.finditer(
        r"\b(\d{6,8})\b(?:\s+\d+)?\s+(\d+(?:\.\d+)?)\s+[\d,]+\.\d+",
        text,
    ):
        jobs[match.group(1)] = _number(match.group(2))
    if not jobs:
        for number in re.findall(r"\b(\d{6,8})\b", text):
            jobs.setdefault(number, "")
    return {
        "batch_number": batch.group(1) if batch else "",
        "gpa": _number(gpa.group(1)) if gpa else "",
        "jobs": jobs,
    }


def _parse_job_page(text):
    job_number = _first(r"Job\s*#\s*:\s*(\d+)", text)
    batch_number = _first(r"Batch\s*#\s*:\s*(\d+)", text)
    acres = _number(_first(r"Acres\s*:\s*([\d,]+\.?\d*)", text))
    gpa = _number(_first(r"GPA\s*:\s*([\d.]+)", text))
    crop, pest = _crop_pest(text)
    fields = _line_value(r"Field\s*name\(s\)\s*:\s*(.+)", text)
    grower = _line_value(r"Grower\s*:\s*(.+)", text)
    customer = _line_value(r"Customer\s*:\s*(.+)", text)
    provided_by = _line_value(r"Product\s+Provided\s+By\s*:\s*(.+)", text)
    comments = _comments(text)
    window = _application_window(text)
    products = _products(text)
    return {
        "job_number": job_number,
        "batch_number": batch_number,
        "customer": customer,
        "provided_by": provided_by,
        "grower": grower,
        "display_name": grower or customer,
        "crop": crop,
        "pest": pest,
        "fields_text": fields,
        "acres": acres,
        "gpa": gpa,
        "products_text": _products_text(products),
        "products": products,
        "note": comments,
        "days_to_harvest": "",
        "application_window": window,
    }


def _products(text):
    """Each row keeps the rate, the Total Volume, and the Gallons column.

    The first number-plus-unit is the rate per acre. The next number-plus-unit
    on that row, with no new product name between them, is Total Volume. The
    bare number after that is the Gallons column.
    """
    section = _product_section(text)
    found = []
    seen = set()
    pending = ""
    for raw in section.splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        matches = list(_RATE_UNIT.finditer(line))
        if not matches:
            if not _skip_product_name(line):
                pending = line
            continue
        index = 0
        while index < len(matches):
            match = matches[index]
            start = matches[index - 1].end() if index else 0
            name = _trailing_name(line[start:match.start()]) or pending
            pending = ""
            if _skip_product_name(name) or not re.match(r"[A-Za-z]", name or ""):
                index += 1
                continue
            product = {
                "name": name,
                "rate": _number(match.group(1)),
                "unit": _clean_unit(match.group(2)),
                "total_volume": "",
                "total_unit": "",
                "gallons": "",
            }
            index += 1
            if index < len(matches) and not _trailing_name(line[match.end():matches[index].start()]):
                total = matches[index]
                product["total_volume"] = _number(total.group(1))
                product["total_unit"] = _clean_unit(total.group(2))
                product["gallons"] = _leading_number(line[total.end():])
                index += 1
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            found.append(product)
    return found


def _leading_number(text):
    match = re.match(r"\s*(\d+(?:\.\d+)?)", text or "")
    if not match:
        return ""
    return _number(match.group(1))


def _trailing_name(prefix):
    words = []
    for word in (prefix or "").replace("|", " ").split():
        if re.match(r"[A-Za-z]", word):
            words.append(word)
        else:
            words = []
    return " ".join(words)


def _product_section(text):
    match = re.search(
        r"Product\(s\)\s+Provided by\b(.*?)(?:\n\s*Carrier\s*:|\bCarrier\s*:)",
        text or "",
        re.IGNORECASE | re.DOTALL,
    )
    if match:
        return match.group(1)
    return text or ""


def _skip_product_name(name):
    key = " ".join(name.casefold().replace("(s)", "").split())
    if key in _SKIP_PRODUCT:
        return True
    if key.startswith("rate ") or key.startswith("total ") or key.startswith("product"):
        return True
    return False


def _clean_unit(unit):
    key = re.sub(r"[^a-z]", "", (unit or "").casefold())
    if key in {"floz", "flozs"}:
        return "flozs"
    if key in {"ounce", "ounces", "oz"}:
        return "ounces"
    if key in {"pint", "pints", "pt", "pts"}:
        return "pints"
    if key in {"quart", "quarts", "qt", "qts"}:
        return "quarts"
    if key in {"gallon", "gallons", "gal", "gals"}:
        return "gallons"
    if key in {"lb", "lbs", "pound", "pounds"}:
        return "lbs"
    return " ".join((unit or "").split())


def _products_text(products):
    return "; ".join(
        f"{item['name']} ({item['rate']} {item['unit']})" for item in products
    )


def _comments(text):
    match = re.search(
        r"Comments\s*:\s*(.*?)(?:Released by|App\.\s*Start|Created at|\Z)",
        text or "",
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return ""
    body = match.group(1)
    body = re.sub(r"\s+", " ", body).strip(" -:")
    if body.casefold() in {"none", "n/a", "na"}:
        return ""
    return body


def _application_window(text):
    marker = re.search(r"Released by|App\.\s*Start", text or "", re.IGNORECASE)
    region = (text or "")[marker.start():] if marker else (text or "")
    found = _DATE.findall(region)
    if len(found) < 2:
        return ""
    start = _date_parts(found[0])
    end = _date_parts(found[1])
    assigned = _date_parts(found[2]) if len(found) > 2 else None
    if start[0] == end[0]:
        span = f"{start[0]} {start[1]}\u2013{end[1]}"
    else:
        span = f"{start[0]} {start[1]}\u2013{end[0]} {end[1]}"
    if assigned:
        return f"{span} (assigned {assigned[0]} {assigned[1]})"
    return span


def _date_parts(pair):
    month = pair[0][:3].title()
    return month, str(int(pair[1]))


def _crop_pest(text):
    match = re.search(
        r"Crop\s*:\s*(.+?)\s+Pest\s*:\s*([^\n]+)",
        text or "",
        re.IGNORECASE,
    )
    if not match:
        return "", ""
    return " ".join(match.group(1).split()), " ".join(match.group(2).split())


def _line_value(pattern, text):
    match = re.search(pattern, text or "", re.IGNORECASE)
    if not match:
        return ""
    return " ".join(match.group(1).split())


def _first(pattern, text):
    match = re.search(pattern, text or "", re.IGNORECASE)
    return match.group(1).strip() if match else ""


def _number(value):
    text = (value or "").replace(",", "").strip()
    if not text:
        return ""
    try:
        number = fpo_client.clean_text(text)
    except Exception:
        number = text
    match = re.search(r"\d+(?:\.\d+)?", number)
    if not match:
        return ""
    raw = match.group(0)
    if "." in raw:
        raw = raw.rstrip("0").rstrip(".")
    return raw


def _cross_check(master, jobs):
    if not master:
        return []
    warnings = []
    by_number = {job.get("job_number"): job for job in jobs}
    master_jobs = master.get("jobs") or {}
    for number, acres in master_jobs.items():
        if number not in by_number:
            warnings.append(f"Master lists job {number}, and that job page was not in the PDF.")
            continue
        page_acres = (by_number[number].get("acres") or "")
        if acres and page_acres and acres != page_acres:
            warnings.append(
                f"Job {number} acres are {page_acres} on the job page and {acres} on the master. Using the job page."
            )
    for job in jobs:
        number = job.get("job_number") or ""
        if number and master_jobs and number not in master_jobs:
            warnings.append(f"Job {number} is on a job page and not on the master.")
        if master.get("batch_number") and job.get("batch_number") and job["batch_number"] != master["batch_number"]:
            warnings.append(
                f"Job {number} says batch {job['batch_number']}. The master says batch {master['batch_number']}."
            )
        if master.get("gpa") and job.get("gpa") and job["gpa"] != master["gpa"]:
            warnings.append(
                f"Job {number} GPA is {job['gpa']}. The master GPA is {master['gpa']}. The form uses the job GPA."
            )
    return warnings
