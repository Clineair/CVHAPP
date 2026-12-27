"""Chemical inventory for FAR 137: deliveries, on-hand totals, and batch-sheet use.

Deliveries and usage are new tabs on the same spreadsheet the app already
opens for FRAT (frat_sheet_id, or frat_sheet_name, otherwise "CVH FRAT Log").
Existing tabs are not changed. The delivery-ticket photo is not uploaded;
only its filename is stored. Receipt Drive upload is a separate Apps Script
and is not used here.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

# Ron's suppliers, in the order he listed. Edit this tuple to add one.
SUPPLIERS = (
    "Ferrovia",
    "Valley Ag",
    "McGregor",
    "Midstate",
    "Wilbur Ellis Spokane",
    "Wilbur Ellis Mt Vernon",
    "Helena",
    "Simplot",
)

# Names already used on the batch sheet. Typed "Other" products are added later.
KNOWN_PRODUCTS = (
    "InterLock",
    "Patriot",
    "Preference",
    "Stinger",
    "Prowl H2O",
    "Crosshair",
    "Whetstone",
    "Panoramic 2 SL",
)

UNITS = ("gal", "qt", "pt", "fl oz", "oz (dry)", "lb", "jug/case")
TICKET_TYPES = ("jpg", "jpeg", "png", "heic", "webp", "pdf")
LOCATIONS = ("Heli2", "Heli3", "Heli4", "Shop (891 Prater)")
OWNERSHIP = ("Customer-provided", "CVH-owned")
OTHER_PRODUCT = "Other"
CLEAR_CHOICE = "Clear"

DELIVERIES_SHEET = "Inventory_Deliveries"
USAGE_SHEET = "Inventory_Usage"

DELIVERY_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Date",
    "Supplier",
    "Product",
    "Quantity",
    "Unit",
    "Gallons",
    "Pounds",
    "Delivered to",
    "Ownership",
    "Customer",
    "Job #",
    "Batch #",
    "Received by",
    "Lot #",
    "EPA Reg #",
    "Notes",
    "Ticket photo",
    "Photo hash",
)
USAGE_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Date",
    "Product",
    "Quantity",
    "Unit",
    "Gallons",
    "Pounds",
    "Truck",
    "Batch #",
    "Job #",
    "Vendor",
    "Acres sprayed",
    "Driver",
    "Status",
    "Source",
)
PICKUPS_SHEET = "Inventory_Pickups"
LOADED_SHEET = "Inventory_Loaded_Jobs"
PICKUP_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Date",
    "Vendor",
    "Product",
    "Quantity",
    "Unit",
    "Gallons",
    "Pounds",
    "picked_up_by_name",
    "initials",
    "released_by",
    "Notes",
)
LOADED_COLUMNS = (
    "Record",
    "Batch #",
    "Job #",
    "Grower",
    "Customer",
    "Acres",
    "Products",
    "Products JSON",
    "Provided by",
    "File hash",
    "Loaded at",
    "Jobs summary",
    "Job status",
    "GPA",
    "Fields",
    "Released usage",
)
SPRAY_TRUCKS = ("Heli2", "Heli3", "Heli4")

# Liquids become gallons. Dry weight becomes pounds. jug/case stays a count.
_TO_GALLONS = {
    "gal": Decimal(1),
    "qt": Decimal(1) / Decimal(4),
    "pt": Decimal(1) / Decimal(8),
    "fl oz": Decimal(1) / Decimal(128),
}
_TO_POUNDS = {
    "oz (dry)": Decimal(1) / Decimal(16),
    "lb": Decimal(1),
}


def pacific_today(now=None):
    when = now or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.date()


def format_timestamp(when=None):
    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def canon_name(value):
    return " ".join(str(value or "").casefold().split())


def to_gallons(quantity, unit):
    factor = _TO_GALLONS.get(str(unit or "").strip())
    if factor is None:
        return None
    return Decimal(str(quantity)) * factor


def to_pounds(quantity, unit):
    factor = _TO_POUNDS.get(str(unit or "").strip())
    if factor is None:
        return None
    return Decimal(str(quantity)) * factor


def default_customer(ownership, supplier, typed):
    """Customer-provided product from a listed supplier defaults to that supplier."""
    typed = " ".join(str(typed or "").split())
    if typed:
        return typed
    if ownership == "Customer-provided" and supplier in SUPPLIERS:
        return supplier
    return ""


def customer_for_job(job, typed, ownership, supplier):
    """A typed customer wins. Otherwise the FPO job's grower, then the supplier."""
    typed = " ".join(str(typed or "").split())
    if typed:
        return default_customer(ownership, supplier, typed)
    grower = str((job or {}).get("grower") or "").strip()
    if grower:
        return grower
    return default_customer(ownership, supplier, "")


def claim_submission(state, token, claim_key, written_key):
    """True only the first time this tap is allowed to write."""
    token = str(token or "").strip()
    if not token:
        return False
    written = list(state.get(written_key) or [])
    if token in written or state.get(claim_key) == token:
        return False
    state[claim_key] = token
    return True


def finish_submission(state, token, claim_key, written_key):
    token = str(token or "").strip()
    written = list(state.get(written_key) or [])
    if token and token not in written:
        written.append(token)
    state[written_key] = written[-30:]
    state[claim_key] = token


def release_submission(state, token, claim_key, written_key):
    token = str(token or "").strip()
    written = list(state.get(written_key) or [])
    if state.get(claim_key) == token and token not in written:
        state[claim_key] = ""


def picked(value):
    """A cleared button is no choice. Save still has to ask for the required ones."""
    if value in (None, "", CLEAR_CHOICE):
        return None
    return value


def choice_options(options):
    items = [item for item in options if item != CLEAR_CHOICE]
    items.append(CLEAR_CHOICE)
    return items


def _single_select(label, options, key, help_text, default=None):
    """Single-select buttons that can be cleared. Clear is applied before the widget exists."""
    import streamlit as st

    if key in st.session_state and st.session_state.get(key) == CLEAR_CHOICE:
        st.session_state[key] = None
    return st.segmented_control(
        label,
        choice_options(options),
        default=default,
        key=key,
        help=help_text,
        required=False,
        wrap=True,
    )


def product_choices(extra_names=()):
    """Known products, then names already typed, then Other."""
    seen = set()
    names = []
    for name in list(KNOWN_PRODUCTS) + list(extra_names or []):
        label = " ".join(str(name or "").split())
        if not label or label == OTHER_PRODUCT:
            continue
        key = canon_name(label)
        if key in seen:
            continue
        seen.add(key)
        names.append(label)
    names.append(OTHER_PRODUCT)
    return names


def normalize_initials(text):
    """2 to 4 letters, saved uppercase. Anything else is not a valid initial."""
    raw = "".join(str(text or "").split()).upper()
    if raw.isalpha() and 2 <= len(raw) <= 4:
        return raw
    return ""


def format_quantity(value):
    number = Decimal(str(value))
    shown = number.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    text = f"{shown:.3f}".rstrip("0").rstrip(".")
    return text or "0"


def build_delivery_record(
    supplier, product, quantity, unit, delivered_to, ownership,
    customer="", job_number="", batch_number="", received_by="",
    lot_number="", epa_reg="", notes="", ticket_filename="",
    photo_hash="",
    when=None, entry_date=None,
):
    when = when or datetime.now(PACIFIC)
    entry_date = entry_date or pacific_today(when)
    quantity = Decimal(str(quantity))
    gallons = to_gallons(quantity, unit)
    pounds = to_pounds(quantity, unit)
    return {
        "Entry ID": "INV-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": entry_date.isoformat(),
        "Supplier": supplier,
        "Product": product,
        "Quantity": format_quantity(quantity),
        "Unit": unit,
        "Gallons": "" if gallons is None else format_quantity(gallons),
        "Pounds": "" if pounds is None else format_quantity(pounds),
        "Delivered to": delivered_to,
        "Ownership": ownership,
        "Customer": default_customer(ownership, supplier, customer),
        "Job #": str(job_number or "").strip(),
        "Batch #": str(batch_number or "").strip(),
        "Received by": received_by,
        "Lot #": str(lot_number or "").strip(),
        "EPA Reg #": str(epa_reg or "").strip(),
        "Notes": str(notes or "").strip(),
        "Ticket photo": str(ticket_filename or "").strip(),
        "Photo hash": str(photo_hash or "").strip(),
    }


ADJUST_PREFIX = "ADJ-"
DEFAULT_ADJUST_REASON = "Photo misread"


def is_adjustment(record):
    """An adjustment corrects a delivery. It is not a new ticket."""
    return str((record or {}).get("Entry ID") or "").startswith(ADJUST_PREFIX)


def delivery_kind(record):
    return "Adjustment" if is_adjustment(record) else "Delivery"


def delivery_choice_label(record):
    """Date, supplier, product, quantity, unit, and job number on one button."""
    record = record or {}
    amount = " ".join(part for part in (str(record.get("Quantity") or "").strip(), str(record.get("Unit") or "").strip()) if part)
    parts = [
        str(record.get("Date") or "").strip(),
        str(record.get("Supplier") or "").strip(),
        str(record.get("Product") or "").strip(),
        amount,
    ]
    job = str(record.get("Job #") or "").strip()
    if job:
        parts.append("Job " + job)
    if is_adjustment(record):
        parts.append("Adjustment")
    return " ".join(part for part in parts if part)


def adjustment_notes(reason, corrects=""):
    text = " ".join(str(reason or "").split()) or DEFAULT_ADJUST_REASON
    entry_id = str(corrects or "").strip()
    if entry_id:
        return text + ". Corrects " + entry_id + "."
    return text


def build_adjustment_record(
    supplier, product, quantity, unit, delivered_to, ownership="",
    customer="", job_number="", batch_number="", reason="", corrects="",
    when=None, entry_date=None,
):
    """A signed correction on Inventory_Deliveries. No ticket, so the photo check does not apply."""
    record = build_delivery_record(
        supplier, product, quantity, unit, delivered_to, ownership,
        customer=customer,
        job_number=job_number,
        batch_number=batch_number,
        notes=adjustment_notes(reason, corrects),
        ticket_filename="",
        photo_hash="",
        when=when,
        entry_date=entry_date,
    )
    record["Entry ID"] = ADJUST_PREFIX + uuid.uuid4().hex[:12]
    record["Ticket photo"] = ""
    record["Photo hash"] = ""
    return record


def adjustment_warnings(deliveries, usages, adjustment, pickups=None):
    """Warn when this correction would put on hand below zero."""
    return negative_warnings(list(deliveries or []) + [adjustment], usages, [], pickups)


def build_usage_record(
    product, quantity, unit, truck, batch_number="", job_number="",
    acres_sprayed="", driver="", vendor="", when=None, source="Job sprayed", status="Active",
    entry_date=None,
):
    when = when or datetime.now(PACIFIC)
    quantity = Decimal(str(quantity))
    gallons = to_gallons(quantity, unit)
    pounds = to_pounds(quantity, unit)
    day = entry_date or pacific_today(when)
    if hasattr(day, "isoformat"):
        day_text = day.isoformat()
    else:
        day_text = str(day)
    return {
        "Entry ID": "USE-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": day_text,
        "Product": product,
        "Quantity": format_quantity(quantity),
        "Unit": unit,
        "Gallons": "" if gallons is None else format_quantity(gallons),
        "Pounds": "" if pounds is None else format_quantity(pounds),
        "Truck": truck,
        "Vendor": str(vendor or "").strip(),
        "Batch #": str(batch_number or "").strip(),
        "Job #": str(job_number or "").strip(),
        "Acres sprayed": "" if acres_sprayed in ("", None) else format_quantity(acres_sprayed),
        "Driver": str(driver or "").strip(),
        "Status": status or "Active",
        "Source": source,
    }


def _inventory_unit(product):
    """Batch-sheet rate units become the inventory unit rows."""
    unit = " ".join(str(product.unit or "").casefold().split())
    if product.kind == "dry" or unit in {"ounce", "ounces", "oz", "lb", "lbs", "pound", "pounds"}:
        if unit in {"lb", "lbs", "pound", "pounds"}:
            return "lb"
        return "oz (dry)"
    liquid = {
        "floz": "fl oz", "flozs": "fl oz", "fl oz": "fl oz", "fl ozs": "fl oz",
        "pint": "pt", "pints": "pt", "pt": "pt",
        "quart": "qt", "quarts": "qt", "qt": "qt",
        "gallon": "gal", "gallons": "gal", "gal": "gal",
    }
    return liquid.get(unit.replace(".", ""))


def spray_amounts(products_text, acres):
    """Planned use is rate per acre times acres sprayed. One row per product."""
    import batch_sheet

    acres_d = Decimal(str(acres))
    rows = []
    for product in batch_sheet.parse_products(products_text or ""):
        unit = _inventory_unit(product)
        if unit is None or product.rate_per_acre is None:
            continue
        if product.rate_per_acre == 0 and not str(product.unit or "").strip():
            continue
        rows.append({
            "product": product.name,
            "quantity": product.rate_per_acre * acres_d,
            "unit": unit,
            "rate": product.rate_per_acre,
            "rate_unit": product.unit,
        })
    return rows


def spray_amounts_for_job(job, acres):
    """Rate times acres. A product with no rate uses its planned amount in proportion to acres."""
    job = job or {}
    rows = spray_amounts(job.get("products_text"), acres)
    seen = {_canon_key(item["product"]) for item in rows}
    planned = _optional_decimal(job.get("acres"))
    acres_d = _optional_decimal(acres)
    if planned is None or planned <= 0 or acres_d is None:
        return rows
    for line in products_needed(job):
        key = _canon_key(line.get("product"))
        if not key or key in seen:
            continue
        needed = _optional_decimal(line.get("needed"))
        unit = str(line.get("unit") or "").strip()
        if needed is None or not unit:
            continue
        quantity = needed * acres_d / planned
        rate = needed / planned
        rows.append({
            "product": line["product"],
            "quantity": quantity,
            "unit": unit,
            "rate": rate,
            "rate_unit": unit,
        })
        seen.add(key)
    return rows


def spray_usage_rows(job, acres, truck, driver, vendors=None, when=None, source="Job sprayed", entry_date=None):
    """Usage rows for one sprayed job. Quantity is rate times acres sprayed."""
    when = when or datetime.now(PACIFIC)
    chosen = {_canon_key(name): value for name, value in (vendors or {}).items()}
    rows = []
    for item in spray_amounts_for_job(job, acres):
        rows.append(build_usage_record(
            item["product"], item["quantity"], item["unit"], truck,
            batch_number=job.get("batch_number") or "",
            job_number=job.get("job_number") or "",
            acres_sprayed=acres,
            driver=driver,
            vendor=chosen.get(_canon_key(item["product"]), ""),
            when=when,
            source=source,
            entry_date=entry_date,
        ))
    return rows


def job_choice_label(job):
    number = str(job.get("job_number") or "").strip()
    grower = str(job.get("grower") or "").strip() or "Job"
    batch = str(job.get("batch_number") or "").strip()
    label = number + " — " + grower
    if batch:
        label += " (batch " + batch + ")"
    return label


def supplier_for_jobs(jobs):
    """One supplier when every selected job maps to the same SUPPLIERS name."""
    found = []
    for job in jobs or []:
        matched = match_supplier(job.get("provided_by") or job.get("customer") or "")
        if matched and matched not in found:
            found.append(matched)
    if len(found) == 1:
        return found[0]
    return ""


_SHEET_INVENTORY_UNIT = {
    "floz": "fl oz",
    "pint": "pt",
    "quart": "qt",
    "gallon": "gal",
    "ounce": "oz (dry)",
    "lb": "lb",
}
_NEEDED_WORD = {
    "gal": "gallons",
    "qt": "qt",
    "pt": "pt",
    "fl oz": "fl oz",
    "oz (dry)": "oz",
    "lb": "lb",
    "jug/case": "jug/case",
}


def inventory_unit_for_sheet(unit):
    import batch_sheet

    return _SHEET_INVENTORY_UNIT.get(batch_sheet.normalize_unit(str(unit or "")), "")


def needed_label(quantity, inventory_unit):
    word = _NEEDED_WORD.get(inventory_unit, inventory_unit or "")
    return format_quantity(quantity) + (" " + word if word else "")


def _optional_decimal(value):
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except Exception:
        return None


def _needed_from_product(product, acres):
    """Gallons column when it is above zero. Otherwise Total Volume. Otherwise rate times acres."""
    name = str(product.get("name") or "").strip()
    if not name:
        return None
    gallons = _optional_decimal(product.get("gallons"))
    if gallons is not None and gallons > 0:
        return {"product": name, "needed": gallons, "unit": "gal", "label": needed_label(gallons, "gal")}
    total = _optional_decimal(product.get("total_volume"))
    total_unit = str(product.get("total_unit") or "").strip()
    if total is not None and total_unit:
        unit = inventory_unit_for_sheet(total_unit)
        if unit:
            return {"product": name, "needed": total, "unit": unit, "label": needed_label(total, unit)}
    rate = _optional_decimal(product.get("rate"))
    rate_unit = str(product.get("unit") or "").strip()
    if rate is None or not rate_unit:
        return None
    try:
        acres_d = Decimal(str(acres or "0"))
    except Exception:
        acres_d = Decimal(0)
    quantity = rate * acres_d
    unit = inventory_unit_for_sheet(rate_unit)
    if not unit:
        return None
    return {"product": name, "needed": quantity, "unit": unit, "label": needed_label(quantity, unit)}


def products_needed(job):
    """One Products Needed row per product on the job."""
    products = job.get("products") if isinstance(job, dict) else None
    if products:
        rows = []
        for product in products:
            if not isinstance(product, dict):
                continue
            line = _needed_from_product(product, job.get("acres"))
            if line:
                rows.append(line)
        if rows:
            return rows
    rows = []
    for item in spray_amounts(job.get("products_text"), job.get("acres") or "0"):
        rows.append({
            "product": item["product"],
            "needed": item["quantity"],
            "unit": item["unit"],
            "label": needed_label(item["quantity"], item["unit"]),
        })
    return rows


def job_needed_heading(job):
    name = str(job.get("grower") or job.get("customer") or "Job").strip() or "Job"
    return name + " Job# " + str(job.get("job_number") or "").strip()


def unique_jobs(jobs):
    """One row per FPO job number. A repeated upload must not count twice."""
    seen = set()
    rows = []
    for job in jobs or []:
        number = str(job.get("job_number") or "").strip()
        if not number or number in seen:
            continue
        seen.add(number)
        rows.append(job)
    return rows


def delivery_lines_for_jobs(jobs):
    """Combined Products Needed. Gallons add together. Ounces add separately.

    The same job number is counted once. Product names match Job sprayed.
    """
    buckets = {}
    order = []
    for job in unique_jobs(jobs):
        for item in products_needed(job):
            key = (canon_name(item["product"]), item["unit"])
            if key not in buckets:
                buckets[key] = {
                    "product": item["product"],
                    "unit": item["unit"],
                    "needed": Decimal(0),
                    "job_numbers": [],
                    "batch_numbers": [],
                }
                order.append(key)
            row = buckets[key]
            row["needed"] += item["needed"]
            number = str(job.get("job_number") or "").strip()
            batch = str(job.get("batch_number") or "").strip()
            if number and number not in row["job_numbers"]:
                row["job_numbers"].append(number)
            if batch and batch not in row["batch_numbers"]:
                row["batch_numbers"].append(batch)
    lines = []
    for key in order:
        row = buckets[key]
        row["jobs"] = ", ".join(row["job_numbers"])
        row["batches"] = ", ".join(row["batch_numbers"])
        row["label"] = needed_label(row["needed"], row["unit"])
        row["needed_text"] = row["label"]
        lines.append(row)
    return lines


def file_digest(data):
    return hashlib.sha256(data or b"").hexdigest()


def merge_loaded_jobs(existing, incoming, file_hash=""):
    """Add a Loading Sheet once. A later file for the same batch adds only new jobs.

    Identity is the batch number plus the FPO job numbers. With no batch number,
    the file hash is the identity.
    """
    existing = unique_jobs(existing)
    incoming = unique_jobs(incoming)
    known_numbers = {str(job.get("job_number") or "") for job in existing}
    known_hashes = {str(job.get("file_hash") or "") for job in existing if job.get("file_hash")}
    batch_ids = []
    for job in incoming:
        batch = str(job.get("batch_number") or "").strip()
        if batch and batch not in batch_ids:
            batch_ids.append(batch)
    if not incoming:
        note = "That sheet is already loaded — nothing added." if file_hash and file_hash in known_hashes else ""
        return {"jobs": existing, "added": [], "note": note}
    if not batch_ids and file_hash and file_hash in known_hashes:
        return {"jobs": existing, "added": [], "note": "That sheet is already loaded — nothing added."}
    added = []
    for job in incoming:
        if str(job.get("job_number") or "") in known_numbers:
            continue
        copy = dict(job)
        if file_hash:
            copy["file_hash"] = file_hash
        added.append(copy)
        known_numbers.add(str(copy.get("job_number") or ""))
    if not added:
        if len(batch_ids) == 1:
            note = "Batch " + batch_ids[0] + " is already loaded — nothing added."
        else:
            note = "Those jobs are already loaded — nothing added."
        return {"jobs": existing, "added": [], "note": note}
    note = ""
    if len(added) < len(incoming):
        numbers = ", ".join(str(job.get("job_number") or "") for job in added)
        if len(batch_ids) == 1:
            note = "Added job " + numbers + " to batch " + batch_ids[0] + "."
        else:
            note = "Added job " + numbers + "."
    return {"jobs": existing + added, "added": added, "note": note}


def repeated_delivery_warnings(deliveries, pending):
    """Job and product pairs that already have a delivery row."""
    seen = set()
    for record in deliveries or []:
        product = canon_name(record.get("Product"))
        for job in re.split(r"\s*,\s*", str(record.get("Job #") or "")):
            job = job.strip()
            if job and product:
                seen.add((job, product))
    warnings = []
    announced = set()
    for item in pending or []:
        job = str(item.get("job_number") or "").strip()
        product = str(item.get("product") or "").strip()
        key = (job, canon_name(product))
        if key in seen and key not in announced:
            announced.add(key)
            warnings.append(product + " for job " + job + " was already delivered.")
    return warnings


def delivery_repeat_signature(entries):
    parts = []
    for entry in entries or []:
        parts.append("|".join([
            str(entry.get("job_number") or "").strip(),
            canon_name(entry.get("product")),
            format_quantity(entry.get("quantity") or 0),
            str(entry.get("unit") or "").strip(),
        ]))
    return "\n".join(sorted(parts))


def last_sheet_text(last):
    """Plain text for the Last sheet loaded box. Empty record is 'None yet'."""
    if not last or not (last.get("batch_number") or last.get("jobs")):
        return "None yet"
    lines = []
    batch = str(last.get("batch_number") or "").strip()
    lines.append("Batch " + batch if batch else "No batch number")
    for job in last.get("jobs") or []:
        number = str(job.get("job_number") or "").strip()
        grower = str(job.get("grower") or "").strip()
        lines.append((number + " " + grower).strip())
    loaded = str(last.get("loaded_at") or "").strip()
    if loaded:
        lines.append(loaded + " Pacific")
    return "\n".join(lines)


def jobs_summary(jobs):
    parts = []
    for job in jobs or []:
        number = str(job.get("job_number") or "").strip()
        if not number:
            continue
        grower = str(job.get("grower") or "").strip()
        parts.append((number + " " + grower).strip())
    return "; ".join(parts)


def parse_jobs_summary(text):
    jobs = []
    for part in str(text or "").split(";"):
        part = " ".join(part.split())
        if not part:
            continue
        number, _, grower = part.partition(" ")
        jobs.append({"job_number": number, "grower": grower})
    return jobs


def delivery_records_for_lines(lines, amounts, units, lots, epas, shared):
    """One delivery row per product with an amount greater than zero."""
    records = []
    for line in lines or []:
        key = (canon_name(line["product"]), line["unit"])
        raw = amounts.get(key, 0)
        try:
            quantity = Decimal(str(raw or "0"))
        except Exception:
            quantity = Decimal(0)
        if quantity <= 0:
            continue
        unit = units.get(key) or line["unit"]
        records.append(build_delivery_record(
            shared.get("supplier"),
            line["product"],
            quantity,
            unit,
            shared.get("delivered_to"),
            shared.get("ownership"),
            customer=shared.get("customer") or "",
            job_number=line.get("jobs") or "",
            batch_number=line.get("batches") or "",
            received_by=shared.get("received_by") or "",
            lot_number=(lots or {}).get(key, ""),
            epa_reg=(epas or {}).get(key, ""),
            notes=shared.get("notes") or "",
            ticket_filename=shared.get("ticket_filename") or "",
            entry_date=shared.get("entry_date"),
        ))
    return records


def match_supplier(text):
    """Map a Loading Sheet customer or 'Product Provided By' onto SUPPLIERS.

    'Valley Ag Service' matches Valley Ag. A longer listed name wins. Two
    equal matches, such as a bare 'Wilbur Ellis', stay unmatched.
    """
    key = canon_name(text)
    if not key:
        return ""
    contained = [name for name in SUPPLIERS if canon_name(name) in key or key == canon_name(name)]
    if contained:
        contained.sort(key=lambda name: len(canon_name(name)), reverse=True)
        if len(contained) == 1 or len(canon_name(contained[0])) > len(canon_name(contained[1])):
            return contained[0]
        return ""
    prefixed = [name for name in SUPPLIERS if canon_name(name).startswith(key)]
    if len(prefixed) == 1:
        return prefixed[0]
    return ""


def choose_vendor(product, job, deliveries, usages, pickups=None):
    """Supplier from the job text, otherwise the oldest delivery that still has some left."""
    matched = match_supplier(job.get("provided_by") or job.get("customer") or "")
    if matched:
        return matched
    return fifo_vendor(product, deliveries, usages, pickups)


def fifo_vendor(product, deliveries, usages, pickups=None):
    left = {
        canon_name(row["vendor"]): row
        for row in stock_rows(deliveries, usages, pickups)
        if canon_name(row["product"]) == canon_name(product)
    }
    ordered = []
    seen = set()
    for record in sorted(deliveries or [], key=lambda item: (item.get("Timestamp") or "", item.get("Entry ID") or "")):
        if canon_name(record.get("Product")) != canon_name(product):
            continue
        vendor = str(record.get("Supplier") or "").strip()
        key = canon_name(vendor)
        if not vendor or key in seen:
            continue
        seen.add(key)
        ordered.append(vendor)
    for vendor in ordered:
        row = left.get(canon_name(vendor))
        if row is not None and row["left_quantity"] > 0:
            return row["vendor"]
    return ordered[0] if ordered else ""


def _snapshot_products(products):
    rows = []
    for product in products or []:
        if not isinstance(product, dict):
            continue
        name = str(product.get("name") or "").strip()
        if not name:
            continue
        rows.append({
            "name": name,
            "rate": str(product.get("rate") or "").strip(),
            "unit": str(product.get("unit") or "").strip(),
            "total_volume": str(product.get("total_volume") or "").strip(),
            "total_unit": str(product.get("total_unit") or "").strip(),
            "gallons": str(product.get("gallons") or "").strip(),
        })
    return rows


def snapshot_jobs(jobs, batch_number=""):
    """Plain job rows Inventory can list after a batch sheet or a Loading Sheets PDF."""
    import batch_sheet

    snapshots = []
    for job in jobs or []:
        if isinstance(job, dict):
            snapshots.append({
                "job_number": str(job.get("job_number") or "").strip(),
                "grower": str(job.get("display_name") or job.get("grower") or job.get("customer") or "").strip(),
                "customer": str(job.get("customer") or "").strip(),
                "acres": str(job.get("acres") or "").strip(),
                "products_text": str(job.get("products_text") or "").strip(),
                "products": _snapshot_products(job.get("products")),
                "batch_number": str(job.get("batch_number") or batch_number or "").strip(),
                "provided_by": str(job.get("provided_by") or "").strip(),
                "file_hash": str(job.get("file_hash") or "").strip(),
                "loaded_at": str(job.get("loaded_at") or "").strip(),
                "gpa": str(job.get("gpa") or "").strip(),
                "fields_text": str(job.get("fields_text") or "").strip(),
                "crop": str(job.get("crop") or "").strip(),
                "pest": str(job.get("pest") or "").strip(),
                "status": str(job.get("status") or "Active").strip() or "Active",
                "released_usage_ids": list(job.get("released_usage_ids") or []),
            })
            continue
        parts = []
        for product in job.products or []:
            parts.append(f"{product.name} ({batch_sheet._rate_text(product.rate_per_acre)} {product.unit})")
        snapshots.append({
            "job_number": str(job.job_number).strip(),
            "grower": str(job.customer or "").strip(),
            "customer": "",
            "acres": format_quantity(job.acres),
            "products_text": "; ".join(parts),
            "batch_number": str(batch_number or "").strip(),
            "provided_by": "",
        })
    return [row for row in snapshots if row["job_number"]]


def usage_is_active(record):
    return (record.get("Status") or "Active") != "Undone"


def sprayed_job_numbers(usages):
    return {
        str(record.get("Job #") or "").strip()
        for record in usages or []
        if usage_is_active(record) and str(record.get("Job #") or "").strip()
    }


def _spray_pass_key(record):
    return (
        str(record.get("Job #") or "").strip(),
        str(record.get("Timestamp") or ""),
        str(record.get("Acres sprayed") or ""),
        str(record.get("Source") or ""),
        str(record.get("Driver") or ""),
        str(record.get("Truck") or ""),
    )


def spray_passes_for_job(usages, job_number):
    """Active spray passes for one job. Each pass is the product rows written together."""
    number = str(job_number or "").strip()
    groups = []
    index = {}
    rows = [
        record for record in usages or []
        if usage_is_active(record) and str(record.get("Job #") or "").strip() == number
    ]
    rows.sort(key=lambda record: (record.get("Timestamp") or "", record.get("Entry ID") or ""))
    for record in rows:
        key = _spray_pass_key(record)
        if key not in index:
            index[key] = []
            groups.append(index[key])
        index[key].append(record)
    return groups


def sprayed_acres_for_job(usages, job_number):
    """Cumulative acres from active spray passes. Blank acres on a pass count as unknown."""
    total = Decimal(0)
    unknown = False
    for group in spray_passes_for_job(usages, job_number):
        parsed = _optional_decimal(group[0].get("Acres sprayed"))
        if parsed is None:
            unknown = True
            continue
        total += parsed
    return total, unknown


def job_spray_progress(job, usages):
    """Sprayed, planned, remaining, and Partial / Completed for one loaded job."""
    import fpo_completions

    planned = _optional_decimal((job or {}).get("acres"))
    number = str((job or {}).get("job_number") or "").strip()
    sprayed, unknown = sprayed_acres_for_job(usages, number)
    has_spray = bool(spray_passes_for_job(usages, number))
    if unknown and has_spray:
        sprayed_for_status = planned if planned is not None else sprayed
        complete = True
        partial = False
        overage = False
        remaining = Decimal(0)
    elif not has_spray:
        sprayed_for_status = Decimal(0)
        complete = False
        partial = False
        overage = False
        remaining = planned if planned is not None else Decimal(0)
    else:
        sprayed_for_status = sprayed
        complete = fpo_completions.acres_complete(planned, sprayed)
        partial = has_spray and not complete
        overage = fpo_completions.acres_over(planned, sprayed)
        left = fpo_completions.remaining_planned_acres(planned, sprayed)
        remaining = left if left is not None else Decimal(0)
    label = ""
    if partial:
        label = (
            format_quantity(sprayed_for_status) + " / " + format_quantity(planned or 0)
            + " ac sprayed · " + format_quantity(remaining) + " ac left"
        )
    elif complete and overage:
        over = sprayed_for_status - (planned or Decimal(0))
        label = (
            format_quantity(sprayed_for_status) + " / " + format_quantity(planned or 0)
            + " ac sprayed · " + format_quantity(over) + " ac over"
        )
    elif complete:
        if planned is not None:
            label = format_quantity(sprayed_for_status) + " / " + format_quantity(planned) + " ac sprayed"
        else:
            label = format_quantity(sprayed_for_status) + " ac sprayed"
    return {
        "planned": planned,
        "sprayed": sprayed_for_status,
        "remaining": remaining,
        "complete": complete,
        "partial": partial,
        "overage": overage,
        "has_spray": has_spray,
        "label": label,
    }


def job_is_spray_complete(job, usages):
    return bool(job_spray_progress(job, usages).get("complete"))


def pending_jobs(jobs, usages):
    return [
        job for job in jobs or []
        if not job_is_spray_complete(job, usages) and not job_is_cancelled(job)
    ]


def last_spray_group(usages):
    """The product rows from the latest active Mark sprayed."""
    active = [record for record in usages or [] if usage_is_active(record)]
    if not active:
        return []
    active.sort(key=lambda record: (record.get("Timestamp") or "", record.get("Entry ID") or ""))
    latest = active[-1]
    key = _spray_pass_key(latest)
    return [record for record in active if _spray_pass_key(record) == key]


def negative_warnings(deliveries, usages, new_rows, pickups=None):
    """Vendor and product that would be below zero. Matching is by vendor and product name."""
    warnings = []
    for row in on_hand(deliveries, list(usages or []) + list(new_rows or []), pickups):
        short = row["left_quantity"] < 0 or row["gallons"] < 0 or row["pounds"] < 0
        if short:
            warnings.append(f"{row['product']} from {row['vendor']} would be {row['summary']}.")
    return warnings


def _canon_key(value):
    return canon_name(value)


def _empty_stock(vendor, product):
    return {
        "vendor": " ".join(str(vendor or "").split()),
        "product": " ".join(str(product or "").split()),
        "locations": [],
        "delivered_units": {},
        "sprayed_units": {},
        "picked_units": {},
        "delivered_gal": Decimal(0),
        "sprayed_gal": Decimal(0),
        "picked_gal": Decimal(0),
        "delivered_lb": Decimal(0),
        "sprayed_lb": Decimal(0),
        "picked_lb": Decimal(0),
        "adjustment_count": 0,
    }


def _add_units(store, unit, qty):
    if qty == 0:
        return
    store[unit] = store.get(unit, Decimal(0)) + qty


def stock_rows(deliveries, usages, pickups=None):
    """Delivered, sprayed, and picked up by vendor and product. Location is detail."""
    buckets = {}

    def bucket_for(vendor, product):
        key = (canon_name(vendor), canon_name(product))
        if key not in buckets:
            buckets[key] = _empty_stock(vendor, product)
        return buckets[key]

    def add_measure(entry, prefix, quantity, unit):
        qty = Decimal(str(quantity or "0"))
        if qty == 0:
            return
        unit_name = str(unit or "").strip()
        _add_units(entry[prefix + "_units"], unit_name, qty)
        gallons = to_gallons(qty, unit_name)
        pounds = to_pounds(qty, unit_name)
        if gallons is not None:
            entry[prefix + "_gal"] += gallons
        if pounds is not None:
            entry[prefix + "_lb"] += pounds

    for record in deliveries or []:
        entry = bucket_for(record.get("Supplier"), record.get("Product"))
        place = " ".join(str(record.get("Delivered to") or "").split())
        if place and place not in entry["locations"]:
            entry["locations"].append(place)
        add_measure(entry, "delivered", record.get("Quantity"), record.get("Unit"))
        if is_adjustment(record):
            entry["adjustment_count"] += 1
    for record in usages or []:
        if not usage_is_active(record):
            continue
        entry = bucket_for(record.get("Vendor"), record.get("Product"))
        add_measure(entry, "sprayed", record.get("Quantity"), record.get("Unit"))
    for record in pickups or []:
        entry = bucket_for(record.get("Vendor"), record.get("Product"))
        add_measure(entry, "picked", record.get("Quantity"), record.get("Unit"))
    rows = []
    for entry in buckets.values():
        if not entry["vendor"] or not entry["product"]:
            continue
        entry["left_gal"] = entry["delivered_gal"] - entry["sprayed_gal"] - entry["picked_gal"]
        entry["left_lb"] = entry["delivered_lb"] - entry["sprayed_lb"] - entry["picked_lb"]
        entry["gallons"] = entry["left_gal"]
        entry["pounds"] = entry["left_lb"]
        unit, left_qty = _left_in_logged_unit(entry)
        entry["unit"] = unit
        entry["left_quantity"] = left_qty
        entry["delivered"] = _measure_text(entry["delivered_units"], entry["delivered_gal"], entry["delivered_lb"])
        entry["sprayed"] = _measure_text(entry["sprayed_units"], entry["sprayed_gal"], entry["sprayed_lb"])
        entry["picked_up"] = _measure_text(entry["picked_units"], entry["picked_gal"], entry["picked_lb"])
        entry["amount_left"] = _left_text(entry)
        entry["summary"] = entry["amount_left"]
        entry["location"] = ", ".join(entry["locations"])
        rows.append(entry)
    rows.sort(key=lambda item: (canon_name(item["vendor"]), canon_name(item["product"])))
    return rows


def on_hand(deliveries, usages, pickups=None):
    """Delivered minus sprayed minus picked up, by vendor and product."""
    return [row for row in stock_rows(deliveries, usages, pickups) if row["left_quantity"] != 0]


def residual_groups(deliveries, usages, pickups=None):
    """Vendors, then products that still have some left."""
    grouped = {}
    order = []
    for row in stock_rows(deliveries, usages, pickups):
        key = canon_name(row["vendor"])
        if key not in grouped:
            grouped[key] = {"vendor": row["vendor"], "products": []}
            order.append(key)
        if row["left_quantity"] > 0:
            grouped[key]["products"].append(row)
    groups = []
    for key in order:
        group = grouped[key]
        group["empty"] = not group["products"]
        groups.append(group)
    return groups


def _measure_text(units, gallons, pounds):
    parts = [f"{format_quantity(qty)} {unit}" for unit, qty in units.items() if qty != 0]
    entered = ", ".join(parts) if parts else "0"
    converted = []
    if gallons != 0:
        converted.append(f"{format_quantity(gallons)} gal")
    if pounds != 0:
        converted.append(f"{format_quantity(pounds)} lb")
    if not converted or (len(parts) == 1 and parts[0] == (converted[0] if len(converted) == 1 else None)):
        if not converted:
            return entered
    if not parts:
        return ", ".join(converted) if converted else "0"
    if not converted:
        return entered
    return entered + " = " + ", ".join(converted)


def _delivery_units(entry):
    return [unit for unit, qty in entry["delivered_units"].items() if qty != 0]


def _left_in_logged_unit(entry):
    units = _delivery_units(entry)
    if len(units) == 1:
        unit = units[0]
        if unit in _TO_GALLONS and (entry["delivered_gal"] or entry["sprayed_gal"] or entry["picked_gal"]):
            return unit, entry["left_gal"] / _TO_GALLONS[unit]
        if unit in _TO_POUNDS and (entry["delivered_lb"] or entry["sprayed_lb"] or entry["picked_lb"]):
            return unit, entry["left_lb"] / _TO_POUNDS[unit]
        net = entry["delivered_units"].get(unit, Decimal(0))
        net -= entry["sprayed_units"].get(unit, Decimal(0))
        net -= entry["picked_units"].get(unit, Decimal(0))
        return unit, net
    if entry["delivered_gal"] or entry["sprayed_gal"] or entry["picked_gal"]:
        return "gal", entry["left_gal"]
    if entry["delivered_lb"] or entry["sprayed_lb"] or entry["picked_lb"]:
        return "lb", entry["left_lb"]
    return "jug/case", Decimal(0)


def _left_text(entry):
    text = f"{format_quantity(entry['left_quantity'])} {entry['unit']}"
    extra = []
    if entry["unit"] != "gal" and entry["left_gal"] != 0:
        extra.append(f"{format_quantity(entry['left_gal'])} gal")
    if entry["unit"] != "lb" and entry["left_lb"] != 0:
        extra.append(f"{format_quantity(entry['left_lb'])} lb")
    if extra:
        return text + " = " + ", ".join(extra)
    return text


def format_on_hand(entry):
    """Amount left, in the logged unit and in gallons or pounds."""
    return entry.get("amount_left") or _left_text(entry)


def recent_deliveries(deliveries, limit=20):
    rows = list(deliveries or [])
    rows.sort(key=lambda record: (record.get("Timestamp") or "", record.get("Entry ID") or ""), reverse=True)
    return rows[:limit]


PHOTO_HASH_COLUMN = "Photo hash"


def photo_digest(data):
    """SHA-256 of the ticket file. Empty when there is no file."""
    if not data:
        return ""
    return hashlib.sha256(data).hexdigest()


def duplicate_photo_row(deliveries, digest):
    wanted = str(digest or "").strip().lower()
    if not wanted:
        return None
    for record in deliveries or []:
        if str(record.get(PHOTO_HASH_COLUMN) or "").strip().lower() == wanted:
            return record
    return None


def duplicate_photo_message(record):
    when = str((record or {}).get("Date") or "").strip() or "an earlier date"
    job = str((record or {}).get("Job #") or "").strip() or "—"
    return "This photo was already saved on " + when + " for Job# " + job + " — nothing added."


def ticket_bytes(ticket):
    if ticket is None:
        return b""
    try:
        data = ticket.getvalue()
    except Exception:
        return b""
    return data or b""


# Google allows about 60 Sheet writes a minute. Inventory used to spend one
# write per cell, so one delivery of three products used the whole minute.
SHEETS_BACKOFF_SECONDS = (2, 5, 10)
SHEETS_BUSY_MESSAGE = "Google is busy, try again in a minute."
_GRID_ROW_HEADROOM = 50
_SHEET_READY = {}
_sheets_sleep = None


class SheetsBusy(RuntimeError):
    """Sheets returned 429 or 5xx after the retries. Safe to show as-is."""


def _grid_size(ws, name):
    value = getattr(ws, name, None)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _status_code(exc):
    if exc is None:
        return None
    for attr in ("code", "status_code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        error = response.get("error") or {}
        code = error.get("code")
        if isinstance(code, int):
            return code
    if response is not None:
        for attr in ("status_code", "status"):
            value = getattr(response, attr, None)
            if isinstance(value, int):
                return value
    text = str(exc)
    for code in (429, 500, 502, 503, 504):
        if "[%d]" % code in text:
            return code
    return None


def sheets_call_is_retryable(exc):
    return _status_code(exc) in (429, 500, 502, 503, 504)


def sheets_io(func):
    """Run one Sheets read or write. Wait 2s, 5s, then 10s on 429 and 5xx."""
    import time

    sleeper = _sheets_sleep or time.sleep
    delays = SHEETS_BACKOFF_SECONDS
    last = None
    for attempt in range(len(delays) + 1):
        try:
            return func()
        except SheetsBusy:
            raise
        except Exception as exc:
            last = exc
            if not sheets_call_is_retryable(exc) or attempt >= len(delays):
                if sheets_call_is_retryable(exc):
                    raise SheetsBusy(SHEETS_BUSY_MESSAGE) from exc
                raise
            sleeper(delays[attempt])
    raise SheetsBusy(SHEETS_BUSY_MESSAGE) from last


def _script_context():
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
    except Exception:
        return None
    try:
        return get_script_run_ctx(suppress_warning=True)
    except TypeError:
        return get_script_run_ctx()


def _ready_store():
    """Per-session cache of tabs that are already opened, sized, and headed."""
    if _script_context() is None:
        return _SHEET_READY
    try:
        import streamlit as st
        store = st.session_state.get("inventory_sheet_ready")
        if not isinstance(store, dict):
            store = {}
            st.session_state["inventory_sheet_ready"] = store
        return store
    except Exception:
        return _SHEET_READY


def _sheet_key(spreadsheet, title):
    ident = getattr(spreadsheet, "id", None)
    if not ident:
        ident = getattr(spreadsheet, "_cvh_cache_id", None)
        if not ident:
            ident = uuid.uuid4().hex
            try:
                spreadsheet._cvh_cache_id = ident
            except Exception:
                ident = id(spreadsheet)
    return (str(ident), title)


def _trim_header(header):
    cells = [str(cell).strip() for cell in (header or [])]
    while cells and cells[-1] == "":
        cells.pop()
    return cells


def _header_covers(header, columns):
    have = set(header or [])
    return all(name in have for name in columns if name)


def _grid_ok(cached, needed_cols, needed_rows):
    cols = cached.get("cols")
    rows = cached.get("rows")
    if cols is not None and needed_cols > cols:
        return False
    if rows is not None and needed_rows is not None and needed_rows > rows:
        return False
    return True


def _is_memory_sheet(ws):
    return isinstance(getattr(ws, "rows", None), list) and not hasattr(ws, "batch_update")


def _col_name(index):
    name = ""
    while index > 0:
        index, rem = divmod(index - 1, 26)
        name = chr(65 + rem) + name
    return name


def _range_a1(start_row, start_col, end_row, end_col):
    return "%s%d:%s%d" % (_col_name(start_col), start_row, _col_name(end_col), end_row)


def _worksheet(spreadsheet, title):
    def attempt():
        try:
            return spreadsheet.worksheet(title)
        except Exception as exc:
            if exc.__class__.__name__ == "WorksheetNotFound":
                return None
            raise

    return sheets_io(attempt)


def _open_or_create(spreadsheet, title, columns):
    """One tab. A retry looks the tab up again so it is not created twice."""
    def attempt():
        try:
            return spreadsheet.worksheet(title), False
        except Exception as exc:
            if exc.__class__.__name__ != "WorksheetNotFound":
                raise
            ws = spreadsheet.add_worksheet(title=title, rows=500, cols=max(len(columns), 8))
            return ws, True

    return sheets_io(attempt)


def ensure_sheet_capacity(ws, needed_cols, needed_rows=None):
    """Grow the grid in as few writes as possible. Rows get spare room."""
    def attempt():
        cols = _grid_size(ws, "col_count")
        rows = _grid_size(ws, "row_count")
        add_cols = needed_cols - cols if cols is not None and needed_cols > cols else 0
        add_rows = 0
        if rows is not None and needed_rows is not None and needed_rows > rows:
            add_rows = max(needed_rows - rows, _GRID_ROW_HEADROOM)
        if add_cols <= 0 and add_rows <= 0:
            return
        spreadsheet = getattr(ws, "spreadsheet", None)
        sheet_id = getattr(ws, "id", None)
        if (add_cols and add_rows and spreadsheet is not None and sheet_id is not None
                and hasattr(spreadsheet, "batch_update")):
            requests = []
            if add_cols:
                requests.append({
                    "appendDimension": {"sheetId": sheet_id, "dimension": "COLUMNS", "length": add_cols},
                })
            if add_rows:
                requests.append({
                    "appendDimension": {"sheetId": sheet_id, "dimension": "ROWS", "length": add_rows},
                })
            spreadsheet.batch_update({"requests": requests})
            if cols is not None:
                ws.col_count = cols + add_cols
            if rows is not None:
                ws.row_count = rows + add_rows
            return
        if add_cols and hasattr(ws, "add_cols"):
            ws.add_cols(add_cols)
        if add_rows and hasattr(ws, "add_rows"):
            ws.add_rows(add_rows)

    cols = _grid_size(ws, "col_count")
    rows = _grid_size(ws, "row_count")
    short_cols = cols is not None and needed_cols > cols
    short_rows = rows is not None and needed_rows is not None and needed_rows > rows
    if short_cols or short_rows:
        sheets_io(attempt)


def _read_header(ws):
    if hasattr(ws, "row_values"):
        return _trim_header(sheets_io(lambda: ws.row_values(1)) or [])
    values = sheets_io(lambda: ws.get_all_values()) or []
    return _trim_header(values[0] if values else [])


def _read_values(ws):
    if _is_memory_sheet(ws):
        return [list(row) for row in ws.rows]
    if hasattr(ws, "get_all_values"):
        return sheets_io(lambda: ws.get_all_values()) or []
    return []


def _stash_values(spreadsheet, title, values):
    stash = getattr(spreadsheet, "_inventory_values", None)
    if not isinstance(stash, dict):
        try:
            spreadsheet._inventory_values = {}
        except Exception:
            return
        stash = spreadsheet._inventory_values
    stash[title] = values


def _take_fresh_values(spreadsheet, title):
    stash = getattr(spreadsheet, "_inventory_values", None)
    if not isinstance(stash, dict):
        return None
    return stash.pop(title, None)


def _cache_ready(cached, columns, needed_rows):
    if not isinstance(cached, dict) or not cached.get("ready") or cached.get("ws") is None:
        return False
    if cached.get("header_dirty"):
        return False
    if not _header_covers(cached.get("header") or [], columns):
        return False
    width = max(len(cached.get("header") or []), len(columns))
    return _grid_ok(cached, width, needed_rows)


def _remember_grid(cached, ws):
    cached["cols"] = _grid_size(ws, "col_count")
    cached["rows"] = _grid_size(ws, "row_count")


def _prepare_sheet(spreadsheet, title, columns, needed_rows=1):
    """Open the tab, and size it, at most once per session. Reads before any write."""
    store = _ready_store()
    key = _sheet_key(spreadsheet, title)
    cached = store.get(key)
    if _cache_ready(cached, columns, needed_rows):
        return cached
    if (isinstance(cached, dict) and cached.get("ws") is not None and not cached.get("header_dirty")
            and _header_covers(cached.get("header") or [], columns)):
        width = max(len(cached["header"]), len(columns))
        ensure_sheet_capacity(cached["ws"], width, needed_rows)
        _remember_grid(cached, cached["ws"])
        cached["ready"] = _grid_ok(cached, width, needed_rows)
        return cached

    ws = cached.get("ws") if isinstance(cached, dict) else None
    created = False
    if ws is None:
        ws, created = _open_or_create(spreadsheet, title, columns)
    header = [] if created else _read_header(ws)
    dirty = False
    if not any(header):
        header = list(columns)
        dirty = True
    else:
        missing = [name for name in columns if name and name not in header]
        if missing:
            header = list(header) + missing
            dirty = True
    width = max(len(header), 1)
    ensure_sheet_capacity(ws, width, needed_rows)
    fresh = {
        "ws": ws,
        "header": header,
        "header_dirty": dirty,
        "append_at": 2 if created else (cached or {}).get("append_at"),
        "created": created,
        "ready": False,
    }
    _remember_grid(fresh, ws)
    fresh["ready"] = (not dirty) and _grid_ok(fresh, width, needed_rows)
    store[key] = fresh
    return fresh


def _write_blocks(ws, blocks):
    """Write every rectangle in one Sheets call. No cell-by-cell updates."""
    blocks = [(row, col, matrix) for row, col, matrix in blocks if matrix]
    if not blocks:
        return
    if _is_memory_sheet(ws):
        rows = ws.rows
        for start_row, start_col, matrix in blocks:
            for offset, line in enumerate(matrix):
                row_index = start_row + offset
                while len(rows) < row_index:
                    rows.append([])
                current = rows[row_index - 1]
                if not isinstance(current, list):
                    current = list(current)
                    rows[row_index - 1] = current
                end = start_col - 1 + len(line)
                while len(current) < end:
                    current.append("")
                for index, value in enumerate(line):
                    current[start_col - 1 + index] = "" if value is None else value
        return
    data = []
    for start_row, start_col, matrix in blocks:
        width = max(len(line) for line in matrix)
        padded = [list(line) + [""] * (width - len(line)) for line in matrix]
        end_row = start_row + len(padded) - 1
        end_col = start_col + width - 1
        data.append({
            "range": _range_a1(start_row, start_col, end_row, end_col),
            "values": padded,
        })
    if hasattr(ws, "batch_update"):
        ws.batch_update(data, raw=True)
        return
    if len(data) == 1 and hasattr(ws, "update"):
        item = data[0]
        ws.update(item["range"], item["values"], value_input_option="RAW")
        return
    raise RuntimeError("This worksheet cannot take a batch update.")


def _record_line(header, record):
    return ["" if record.get(name, "") is None else record.get(name, "") for name in header]


def _row_identity(record):
    entry = str(record.get("Entry ID") or "").strip()
    if entry:
        return ("id", entry)
    kind = str(record.get("Record") or "").strip()
    if kind == "job":
        return ("job", str(record.get("Job #") or "").strip(), str(record.get("File hash") or "").strip())
    if kind == "last":
        return ("last", str(record.get("Loaded at") or "").strip(), str(record.get("File hash") or "").strip())
    return None


def _identities_in(values, header):
    found = set()
    if not values:
        return found
    index = {name: pos for pos, name in enumerate(header) if name}
    for row in values[1:]:
        if not any(str(cell).strip() for cell in row):
            continue
        record = {name: (row[pos] if pos < len(row) else "") for name, pos in index.items()}
        identity = _row_identity(record)
        if identity and identity[1]:
            found.add(identity)
    return found


def _blocks_for_placed(placed):
    blocks = []
    start = None
    matrix = []
    previous = None
    for row_number, line in placed:
        if start is not None and row_number == previous + 1:
            matrix.append(line)
            previous = row_number
            continue
        if start is not None:
            blocks.append((start, 1, matrix))
        start = row_number
        matrix = [line]
        previous = row_number
    if start is not None:
        blocks.append((start, 1, matrix))
    return blocks


def _place_records(values, header, records):
    open_rows = []
    for offset, row in enumerate(values[1:], start=2):
        if not any(str(cell).strip() for cell in row):
            open_rows.append(offset)
    next_new = (len(values) + 1) if values else 2
    placed = []
    for record in records:
        if open_rows:
            row_number = open_rows.pop(0)
        else:
            row_number = next_new
            next_new += 1
        placed.append((row_number, _record_line(header, record)))
    end_row = placed[-1][0] if placed else (next_new - 1)
    return _blocks_for_placed(placed), not open_rows, end_row + 1


def _commit_once(spreadsheet, title, columns, records, known_values, force_read=False):
    cached = _prepare_sheet(spreadsheet, title, columns, 1)
    ws = cached["ws"]
    header = list(cached["header"])
    values = None if force_read else known_values
    if values is None and (force_read or not (cached.get("append_at") and not cached.get("header_dirty"))):
        values = _read_values(ws)
    if values is not None and values:
        live = _trim_header(values[0])
        if live and _header_covers(live, columns):
            header = live
            cached["header"] = list(header)
            cached["header_dirty"] = False
    if values is None:
        pending = list(records)
    else:
        existing = _identities_in(values, header if not cached.get("header_dirty") else _trim_header(values[0] if values else []))
        pending = []
        for record in records:
            identity = _row_identity(record)
            if identity and identity in existing:
                continue
            pending.append(record)
    blocks = []
    if cached.get("header_dirty"):
        blocks.append((1, 1, [header]))
    append_at = None
    contiguous = False
    if pending:
        if values is None:
            start = cached.get("append_at") or 2
            matrix = [_record_line(header, record) for record in pending]
            blocks.append((start, 1, matrix))
            append_at = start + len(matrix)
            contiguous = True
            end_row = start + len(matrix) - 1
        else:
            data_blocks, contiguous, append_at = _place_records(values, header, pending)
            blocks.extend(data_blocks)
            end_row = max(start + len(matrix) - 1 for start, _col, matrix in data_blocks)
    else:
        end_row = 1
    if cached.get("header_dirty"):
        end_row = max(end_row, 1)
    if blocks:
        ensure_sheet_capacity(ws, len(header), end_row)
        _write_blocks(ws, blocks)
    cached["header"] = header
    cached["header_dirty"] = False
    cached["ready"] = True
    _remember_grid(cached, ws)
    if pending and contiguous:
        cached["append_at"] = append_at
    elif pending:
        cached["append_at"] = None
    elif values is not None and _first_open_row(values) == len(values) + 1:
        cached["append_at"] = len(values) + 1


def _commit_records(spreadsheet, title, columns, records):
    """Write every record in one batch. A retry skips rows already stored."""
    records = [record for record in records if record]
    if not records:
        return []
    state = {"first": True}

    def attempt():
        # A retry reads the tab again and skips Entry IDs already stored.
        force_read = not state["first"]
        known = None if force_read else _take_fresh_values(spreadsheet, title)
        state["first"] = False
        _commit_once(spreadsheet, title, columns, records, known, force_read=force_read)

    sheets_io(attempt)
    return list(records)


def _header_cells(ws):
    return _read_header(ws)


def ensure_header_columns(ws, columns):
    """Append missing header names in one write. Existing header cells stay put."""
    header = _read_header(ws)
    missing = [name for name in columns if name and name not in header]
    if not missing:
        return header
    header = list(header) + missing
    ensure_sheet_capacity(ws, len(header), 1)
    _write_blocks(ws, [(1, 1, [header])])
    return header


def ensure_photo_hash_column(ws):
    """Add Photo hash at the end of the header. Existing header cells stay put."""
    return ensure_header_columns(ws, [PHOTO_HASH_COLUMN])


def _first_open_row(values):
    """First blank row under the header, so cleared rows are reused."""
    for offset, row in enumerate(values[1:], start=2):
        if not any(str(cell).strip() for cell in row):
            return offset
    return len(values) + 1


def write_aligned_row(ws, header, record):
    values = _read_values(ws) or [list(header)]
    row_number = _first_open_row(values)
    ensure_sheet_capacity(ws, len(header), row_number)
    _write_blocks(ws, [(row_number, 1, [_record_line(header, record)])])
    return row_number


def ensure_inventory_worksheet(spreadsheet, title, columns):
    """Create the tab and its header the first time. Grow the grid before a new column."""
    cached = _prepare_sheet(spreadsheet, title, columns, 1)
    if cached.get("header_dirty"):
        ensure_sheet_capacity(cached["ws"], len(cached["header"]), 1)
        _write_blocks(cached["ws"], [(1, 1, [list(cached["header"])])])
        cached["header_dirty"] = False
        cached["ready"] = True
        cached["append_at"] = cached.get("append_at") or 2
    return cached["ws"], bool(cached.get("created"))


def save_delivery(record, spreadsheet):
    save_deliveries([record], spreadsheet)
    return record


def save_deliveries(records, spreadsheet):
    """One Save delivery. Every product row goes out in a single batch."""
    _commit_records(spreadsheet, DELIVERIES_SHEET, DELIVERY_COLUMNS, records)
    return list(records)


def _products_json(products):
    return json.dumps(_snapshot_products(products), separators=(",", ":"))


def job_status(job):
    text = str((job or {}).get("status") or "Active").strip()
    return text or "Active"


def job_is_cancelled(job):
    return job_status(job).casefold() == "cancelled"


def loaded_job_record(job, file_hash="", loaded_at=""):
    return {
        "Record": "job",
        "Batch #": str(job.get("batch_number") or "").strip(),
        "Job #": str(job.get("job_number") or "").strip(),
        "Grower": str(job.get("grower") or "").strip(),
        "Customer": str(job.get("customer") or "").strip(),
        "Acres": str(job.get("acres") or "").strip(),
        "Products": str(job.get("products_text") or "").strip(),
        "Products JSON": _products_json(job.get("products")),
        "Provided by": str(job.get("provided_by") or "").strip(),
        "File hash": str(file_hash or job.get("file_hash") or "").strip(),
        "Loaded at": str(loaded_at or job.get("loaded_at") or "").strip(),
        "Jobs summary": "",
        "Job status": job_status(job),
        "GPA": str(job.get("gpa") or "").strip(),
        "Fields": str(job.get("fields_text") or "").strip(),
        "Released usage": ",".join(str(item) for item in (job.get("released_usage_ids") or []) if str(item).strip()),
    }


def last_sheet_record(last):
    return {
        "Record": "last",
        "Batch #": str((last or {}).get("batch_number") or "").strip(),
        "Job #": "",
        "Grower": "",
        "Customer": "",
        "Acres": "",
        "Products": "",
        "Products JSON": "",
        "Provided by": "",
        "File hash": str((last or {}).get("file_hash") or "").strip(),
        "Loaded at": str((last or {}).get("loaded_at") or "").strip(),
        "Jobs summary": jobs_summary((last or {}).get("jobs")),
    }


def save_loaded_jobs(jobs, spreadsheet, file_hash="", loaded_at="", last=None):
    if not jobs and not last:
        return []
    saved = [loaded_job_record(job, file_hash, loaded_at) for job in (jobs or [])]
    if last:
        saved.append(last_sheet_record(last))
    _commit_records(spreadsheet, LOADED_SHEET, LOADED_COLUMNS, saved)
    return [record for record in saved if record.get("Record") != "last"]


def save_last_sheet(last, spreadsheet):
    record = last_sheet_record(last)
    _commit_records(spreadsheet, LOADED_SHEET, LOADED_COLUMNS, [record])
    return record


def load_loaded_records(spreadsheet):
    return _load_tab(spreadsheet, LOADED_SHEET, LOADED_COLUMNS)


def jobs_from_loaded_records(records):
    jobs = []
    for record in records or []:
        if (record.get("Record") or "job") != "job":
            continue
        if not str(record.get("Job #") or "").strip():
            continue
        products = []
        raw = record.get("Products JSON") or ""
        if raw:
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = []
            if isinstance(parsed, list):
                products = _snapshot_products(parsed)
        jobs.append({
            "job_number": str(record.get("Job #") or "").strip(),
            "grower": str(record.get("Grower") or "").strip(),
            "customer": str(record.get("Customer") or "").strip(),
            "acres": str(record.get("Acres") or "").strip(),
            "products_text": str(record.get("Products") or "").strip(),
            "products": products,
            "batch_number": str(record.get("Batch #") or "").strip(),
            "provided_by": str(record.get("Provided by") or "").strip(),
            "file_hash": str(record.get("File hash") or "").strip(),
            "loaded_at": str(record.get("Loaded at") or "").strip(),
            "gpa": str(record.get("GPA") or "").strip(),
            "fields_text": str(record.get("Fields") or "").strip(),
            "status": str(record.get("Job status") or "Active").strip() or "Active",
            "released_usage_ids": [
                part.strip() for part in str(record.get("Released usage") or "").split(",") if part.strip()
            ],
        })
    return unique_jobs(jobs)


AUDIT_SHEET = "Inventory_Job_Audit"
AUDIT_COLUMNS = (
    "Entry ID",
    "Timestamp",
    "Who",
    "Action",
    "Batch #",
    "Job #",
    "Before",
    "After",
    "Inventory delta",
)
JOB_CHANGE_NOTE = (
    "A sprayed job is what inventory subtracted. A partial job has some acres sprayed and acres left. "
    "Cancelling it marks every spray pass undone, so the product is on hand again at the mix site. "
    "A job that was delivered but not sprayed was never subtracted, so the product stays on hand "
    "and is not added a second time. Adjust acres changes the actual sprayed acres and moves inventory by the difference."
)


def _find_loaded_job(jobs, job_number, batch_number=""):
    number = str(job_number or "").strip()
    batch = str(batch_number or "").strip()
    for job in jobs or []:
        if str(job.get("job_number") or "").strip() != number:
            continue
        if batch and str(job.get("batch_number") or "").strip() != batch:
            continue
        return job
    return None


def job_amount_text(job):
    lines = products_needed(job)
    if not lines:
        return "none"
    return "; ".join(item["product"] + " " + item["label"] for item in lines)


def _usage_phrase(record):
    return (
        str(record.get("Product") or "").strip()
        + " "
        + str(record.get("Quantity") or "").strip()
        + " "
        + str(record.get("Unit") or "").strip()
    ).strip()


def active_usage_for_job(usages, job_number):
    number = str(job_number or "").strip()
    return [
        record for record in usages or []
        if usage_is_active(record) and str(record.get("Job #") or "").strip() == number
    ]


def on_hand_lines(deliveries, usages, pickups=None):
    lines = []
    for row in on_hand(deliveries, usages, pickups):
        place = row.get("location") or ""
        lines.append(row["vendor"] + " " + row["product"] + ": " + row["summary"] + ((" at " + place) if place else ""))
    return lines


def set_usage_status(spreadsheet, entry_ids, status):
    """Set Status on these usage rows only. Returns the rows that changed."""
    wanted = {str(item).strip() for item in (entry_ids or []) if str(item).strip()}
    if not wanted:
        return []
    cached = _prepare_sheet(spreadsheet, USAGE_SHEET, USAGE_COLUMNS, 1)
    ws = cached["ws"]

    changed = []

    def attempt():
        values = _read_values(ws)
        if not values:
            return
        header = [str(cell).strip() for cell in values[0]]
        if "Status" not in header or "Entry ID" not in header:
            raise RuntimeError("Inventory_Usage is missing Status or Entry ID.")
        status_col = header.index("Status") + 1
        id_index = header.index("Entry ID")
        blocks = []
        for row_number, row in enumerate(values[1:], start=2):
            entry_id = row[id_index] if id_index < len(row) else ""
            if str(entry_id).strip() not in wanted:
                continue
            record = {name: "" for name in USAGE_COLUMNS}
            for index, name in enumerate(header):
                if name:
                    record[name] = str(row[index]).strip() if index < len(row) else ""
            record["Status"] = status
            changed.append(record)
            blocks.append((row_number, status_col, [[status]]))
        _write_blocks(ws, blocks)

    sheets_io(attempt)
    return changed


def update_loaded_job(spreadsheet, job):
    """Rewrite one loaded-job row in place. The row is kept."""
    ensure_inventory_worksheet(spreadsheet, LOADED_SHEET, LOADED_COLUMNS)
    cached = _prepare_sheet(spreadsheet, LOADED_SHEET, LOADED_COLUMNS, 1)
    ws = cached["ws"]
    number = str(job.get("job_number") or "").strip()
    batch = str(job.get("batch_number") or "").strip()
    record = loaded_job_record(job)
    found = None

    def attempt():
        nonlocal found
        values = _read_values(ws)
        if not values:
            return
        header = [str(cell).strip() for cell in values[0]]
        missing = [name for name in LOADED_COLUMNS if name not in header]
        if missing:
            header = list(header) + missing
            _write_blocks(ws, [(1, 1, [header])])
        job_at = header.index("Job #") if "Job #" in header else None
        batch_at = header.index("Batch #") if "Batch #" in header else None
        record_at = header.index("Record") if "Record" in header else None
        if job_at is None:
            return
        for row_number, row in enumerate(values[1:], start=2):
            kind = row[record_at] if record_at is not None and record_at < len(row) else "job"
            if str(kind).strip() not in ("", "job"):
                continue
            if job_at >= len(row) or str(row[job_at]).strip() != number:
                continue
            if batch and batch_at is not None and batch_at < len(row) and str(row[batch_at]).strip() not in ("", batch):
                continue
            found = row_number
        if found is not None:
            _write_blocks(ws, [(found, 1, [_record_line(header, record)])])

    sheets_io(attempt)
    if found is None:
        _commit_records(spreadsheet, LOADED_SHEET, LOADED_COLUMNS, [record])
    return record


def _audit_record(action, who, job, before, after, delta, when=None):
    when = when or datetime.now(PACIFIC)
    if not str(who or "").strip():
        raise ValueError("Sign in with your PIN before changing a job.")
    return {
        "Entry ID": "AUD-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Who": str(who).strip(),
        "Action": action,
        "Batch #": str(job.get("batch_number") or "").strip(),
        "Job #": str(job.get("job_number") or "").strip(),
        "Before": before,
        "After": after,
        "Inventory delta": delta,
    }


def save_job_audit(record, spreadsheet):
    _commit_records(spreadsheet, AUDIT_SHEET, AUDIT_COLUMNS, [record])
    return record


def load_job_audit(spreadsheet):
    return _load_tab(spreadsheet, AUDIT_SHEET, AUDIT_COLUMNS)


def _sync_job_products(job, products, acres):
    """Replace planned products. Stored gallons are cleared so the amount is rate times acres."""
    rows = []
    for product in products or []:
        name = str(product.get("name") or "").strip()
        if not name:
            continue
        rows.append({
            "name": name,
            "rate": str(product.get("rate") or "").strip(),
            "unit": str(product.get("unit") or "").strip(),
            "total_volume": "",
            "total_unit": "",
            "gallons": "",
        })
    if not rows:
        raise ValueError("A job needs at least one product.")
    if acres is not None and str(acres).strip() != "":
        try:
            acres_d = Decimal(str(acres))
        except Exception as exc:
            raise ValueError("Acres must be a number.") from exc
        if acres_d <= 0:
            raise ValueError("Acres must be greater than zero.")
        job["acres"] = format_quantity(acres_d)
    job["products"] = rows
    parts = []
    for product in rows:
        if product["rate"] and product["unit"]:
            parts.append(product["name"] + " (" + product["rate"] + " " + product["unit"] + ")")
        else:
            parts.append(product["name"])
    job["products_text"] = "; ".join(parts)
    return job


def product_dicts_from_job(job):
    products = _snapshot_products((job or {}).get("products"))
    if products:
        return products
    import batch_sheet

    rows = []
    for product in batch_sheet.parse_products((job or {}).get("products_text") or ""):
        rate = "" if product.rate_per_acre is None else format_quantity(product.rate_per_acre)
        rows.append({
            "name": product.name,
            "rate": rate,
            "unit": product.unit,
            "total_volume": "",
            "total_unit": "",
            "gallons": "",
        })
    return rows


def cancel_loaded_job(jobs, job_number, who, spreadsheet, batch_number="", when=None):
    """Keep the job row and mark it cancelled.

    Active spray rows for that job are marked Undone, which puts that product
    back on hand. A job with no spray is not credited again.
    """
    job = _find_loaded_job(jobs, job_number, batch_number)
    if job is None:
        raise ValueError("Job " + str(job_number) + " is not on a loaded batch.")
    if job_is_cancelled(job):
        raise ValueError("Job " + str(job.get("job_number")) + " is already cancelled.")
    when = when or datetime.now(PACIFIC)
    before = job_amount_text(job)
    usages = load_usage(spreadsheet)
    active = active_usage_for_job(usages, job.get("job_number"))
    released = set_usage_status(spreadsheet, [record.get("Entry ID") for record in active], "Undone")
    job["status"] = "Cancelled"
    job["released_usage_ids"] = [str(record.get("Entry ID") or "") for record in released if record.get("Entry ID")]
    if released:
        delta = "Returned to on hand: " + "; ".join(_usage_phrase(record) for record in released)
    else:
        delta = "No spray was on this job. Delivered product stays on hand."
    update_loaded_job(spreadsheet, job)
    audit = _audit_record("Cancel", who, job, before, "Cancelled. " + before, delta, when)
    save_job_audit(audit, spreadsheet)
    deliveries = load_deliveries(spreadsheet)
    pickups = load_pickups(spreadsheet)
    return {
        "job": job,
        "audit": audit,
        "on_hand": on_hand_lines(deliveries, load_usage(spreadsheet), pickups),
        "delta": delta,
    }


def undo_cancel_loaded_job(jobs, job_number, who, spreadsheet, batch_number="", when=None):
    """Put a cancelled job back. Spray rows this cancel released become active again."""
    job = _find_loaded_job(jobs, job_number, batch_number)
    if job is None:
        raise ValueError("Job " + str(job_number) + " is not on a loaded batch.")
    if not job_is_cancelled(job):
        raise ValueError("Job " + str(job.get("job_number")) + " is not cancelled.")
    when = when or datetime.now(PACIFIC)
    before = "Cancelled. " + job_amount_text(job)
    ids = list(job.get("released_usage_ids") or [])
    restored = set_usage_status(spreadsheet, ids, "Active")
    job["status"] = "Active"
    job["released_usage_ids"] = []
    if restored:
        delta = "Deducted again: " + "; ".join(_usage_phrase(record) for record in restored)
    else:
        delta = "No spray was restored."
    update_loaded_job(spreadsheet, job)
    audit = _audit_record("Undo cancel", who, job, before, job_amount_text(job), delta, when)
    save_job_audit(audit, spreadsheet)
    deliveries = load_deliveries(spreadsheet)
    pickups = load_pickups(spreadsheet)
    return {
        "job": job,
        "audit": audit,
        "on_hand": on_hand_lines(deliveries, load_usage(spreadsheet), pickups),
        "delta": delta,
        "warnings": negative_warnings(deliveries, load_usage(spreadsheet), [], pickups) if restored else [],
    }


def edit_loaded_job(jobs, job_number, who, spreadsheet, acres=None, products=None, batch_number="", when=None):
    """Change products, rate, or acres. Sprayed inventory moves by the difference only."""
    job = _find_loaded_job(jobs, job_number, batch_number)
    if job is None:
        raise ValueError("Job " + str(job_number) + " is not on a loaded batch.")
    if job_is_cancelled(job):
        raise ValueError("Undo the cancel before editing job " + str(job.get("job_number")) + ".")
    when = when or datetime.now(PACIFIC)
    before = job_amount_text(job)
    _sync_job_products(job, products if products is not None else product_dicts_from_job(job), acres)
    after = job_amount_text(job)
    usages = load_usage(spreadsheet)
    active = active_usage_for_job(usages, job.get("job_number"))
    warnings = []
    if active:
        vendors = {}
        for record in active:
            vendors[record.get("Product") or ""] = record.get("Vendor") or ""
        fallback = next((record.get("Vendor") for record in active if record.get("Vendor")), "")
        truck = active[0].get("Truck") or ""
        driver = active[0].get("Driver") or ""
        sprayed, unknown = sprayed_acres_for_job(usages, job.get("job_number"))
        rewrite_acres = job.get("acres") or "0" if unknown or sprayed <= 0 else sprayed
        chosen = {}
        for item in spray_amounts_for_job(job, rewrite_acres):
            chosen[item["product"]] = vendors.get(item["product"]) or fallback
        new_rows = spray_usage_rows(
            job, rewrite_acres, truck, driver, vendors=chosen, when=when,
            source=active[0].get("Source") or "Job sprayed",
        )
        deliveries = load_deliveries(spreadsheet)
        pickups = load_pickups(spreadsheet)
        remaining = [record for record in usages if record not in active and usage_is_active(record)]
        warnings = negative_warnings(deliveries, remaining, new_rows, pickups)
        set_usage_status(spreadsheet, [record.get("Entry ID") for record in active], "Undone")
        save_usage_rows(new_rows, spreadsheet)
        delta = (
            "Returned: " + "; ".join(_usage_phrase(record) for record in active)
            + ". Deducted: " + "; ".join(_usage_phrase(record) for record in new_rows)
        )
    else:
        delta = "No spray was on this job. On hand was not changed. Planned amounts are now " + after + "."
    update_loaded_job(spreadsheet, job)
    audit = _audit_record("Edit", who, job, before, after, delta, when)
    save_job_audit(audit, spreadsheet)
    deliveries = load_deliveries(spreadsheet)
    pickups = load_pickups(spreadsheet)
    return {
        "job": job,
        "audit": audit,
        "on_hand": on_hand_lines(deliveries, load_usage(spreadsheet), pickups),
        "delta": delta,
        "warnings": warnings,
    }


def revised_batch_html(jobs, batch_number, mixtruck, aircraft, driver="", when=None):
    """Approved batch-sheet layout for the jobs still active, marked Revised."""
    import batch_sheet

    batch = str(batch_number or "").strip()
    when = when or datetime.now(PACIFIC)
    stamp = format_timestamp(when)
    chosen = []
    for job in jobs or []:
        if str(job.get("batch_number") or "").strip() != batch:
            continue
        if job_is_cancelled(job):
            continue
        chosen.append(job)
    if not chosen:
        raise ValueError("Batch " + batch + " has no jobs left to print.")
    inputs = []
    for job in chosen:
        gpa = str(job.get("gpa") or "").strip()
        if not gpa:
            raise ValueError("Job " + str(job.get("job_number")) + " has no GPA, so the revised sheet cannot plan loads.")
        products = []
        for product in product_dicts_from_job(job):
            if not product.get("rate") or not product.get("unit"):
                continue
            products.append({"name": product["name"], "rate": product["rate"], "unit": product["unit"]})
        if not products:
            raise ValueError("Job " + str(job.get("job_number")) + " has no rate per acre.")
        inputs.append(batch_sheet.job_input_from_form({
            "job_number": job.get("job_number") or "",
            "customer": job.get("grower") or job.get("customer") or "",
            "acres": job.get("acres") or "0",
            "gpa": gpa,
            "fields_text": job.get("fields_text") or "",
            "crop": job.get("crop") or "",
            "pest": job.get("pest") or "",
            "products": products,
        }))
    html = batch_sheet.render_batch_sheet_html(
        mixtruck, aircraft, batch, inputs, logo_src="", driver=driver, revised_at=stamp,
    )
    return html, stamp


def last_sheet_from_records(records):
    lasts = [record for record in records or [] if record.get("Record") == "last" and (record.get("Loaded at") or record.get("Batch #") or record.get("Jobs summary"))]
    if not lasts:
        return None
    lasts.sort(key=lambda record: record.get("Loaded at") or "")
    latest = lasts[-1]
    return {
        "batch_number": str(latest.get("Batch #") or "").strip(),
        "loaded_at": str(latest.get("Loaded at") or "").strip(),
        "file_hash": str(latest.get("File hash") or "").strip(),
        "jobs": parse_jobs_summary(latest.get("Jobs summary")),
    }


def build_pickup_record(vendor, product, quantity, unit, picked_up_by_name, initials, released_by="", notes="", when=None, entry_date=None):
    when = when or datetime.now(PACIFIC)
    entry_date = entry_date or pacific_today(when)
    quantity = Decimal(str(quantity))
    gallons = to_gallons(quantity, unit)
    pounds = to_pounds(quantity, unit)
    return {
        "Entry ID": "PKU-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": entry_date.isoformat(),
        "Vendor": str(vendor or "").strip(),
        "Product": str(product or "").strip(),
        "Quantity": format_quantity(quantity),
        "Unit": unit,
        "Gallons": "" if gallons is None else format_quantity(gallons),
        "Pounds": "" if pounds is None else format_quantity(pounds),
        "picked_up_by_name": " ".join(str(picked_up_by_name or "").split()),
        "initials": normalize_initials(initials),
        "released_by": str(released_by or "").strip(),
        "Notes": str(notes or "").strip(),
    }


def save_pickup(record, spreadsheet):
    _commit_records(spreadsheet, PICKUPS_SHEET, PICKUP_COLUMNS, [record])
    return record


def load_pickups(spreadsheet):
    return _load_tab(spreadsheet, PICKUPS_SHEET, PICKUP_COLUMNS)


def pickup_exceeds_left(amount, left):
    return Decimal(str(amount)) > Decimal(str(left))


def save_usage_rows(rows, spreadsheet):
    if not rows:
        return []
    _commit_records(spreadsheet, USAGE_SHEET, USAGE_COLUMNS, rows)
    return list(rows)


def _unique_usage_when(spreadsheet, when=None):
    """Keep each spray pass on its own timestamp so Undo last spray can separate passes."""
    from datetime import timedelta

    when = when or datetime.now(PACIFIC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=PACIFIC)
    else:
        when = when.astimezone(PACIFIC)
    taken = {str(record.get("Timestamp") or "") for record in load_usage(spreadsheet)}
    stamp = format_timestamp(when)
    while stamp in taken:
        when = when + timedelta(seconds=1)
        stamp = format_timestamp(when)
    return when


def mark_job_sprayed(
    job, acres, truck, driver, spreadsheet, vendors=None, when=None, source="Job sprayed",
    entry_date=None, allow_additional=False,
):
    """Write the spray and return (rows, warnings). A completed job is refused unless allow_additional."""
    deliveries = load_deliveries(spreadsheet)
    usages = load_usage(spreadsheet)
    pickups = load_pickups(spreadsheet)
    job_number = str(job.get("job_number") or "").strip()
    if job_is_spray_complete(job, usages) and not allow_additional:
        raise ValueError(f"Job {job_number} is already marked sprayed.")
    acres_d = _optional_decimal(acres)
    if acres_d is None or acres_d <= 0:
        raise ValueError("Enter the acres sprayed.")
    chosen = dict(vendors or {})
    if not chosen:
        for item in spray_amounts_for_job(job, acres):
            chosen[item["product"]] = choose_vendor(item["product"], job, deliveries, usages, pickups)
    when = _unique_usage_when(spreadsheet, when or datetime.now(PACIFIC))
    rows = spray_usage_rows(
        job, acres, truck, driver, vendors=chosen, when=when, source=source, entry_date=entry_date,
    )
    warnings = negative_warnings(deliveries, usages, rows, pickups)
    save_usage_rows(rows, spreadsheet)
    return rows, warnings


def _rewrite_job_spray(job, usages, new_acres, spreadsheet, when, source):
    """Undo the active spray and write one replacement pass at new_acres. Zero clears the spray."""
    active = active_usage_for_job(usages, job.get("job_number"))
    if not active:
        return [], [], "No spray was on this job."
    set_usage_status(spreadsheet, [record.get("Entry ID") for record in active], "Undone")
    new_acres_d = _optional_decimal(new_acres) or Decimal(0)
    if new_acres_d <= 0:
        delta = "Returned: " + "; ".join(_usage_phrase(record) for record in active) + ". No spray remains."
        return active, [], delta
    vendors = {}
    for record in active:
        vendors[record.get("Product") or ""] = record.get("Vendor") or ""
    fallback = next((record.get("Vendor") for record in active if record.get("Vendor")), "")
    truck = active[0].get("Truck") or ""
    driver = active[0].get("Driver") or ""
    chosen = {}
    for item in spray_amounts_for_job(job, new_acres_d):
        chosen[item["product"]] = vendors.get(item["product"]) or fallback
    when = _unique_usage_when(spreadsheet, when)
    new_rows = spray_usage_rows(
        job, new_acres_d, truck, driver, vendors=chosen, when=when, source=source,
        entry_date=active[0].get("Date") or None,
    )
    save_usage_rows(new_rows, spreadsheet)
    delta = (
        "Returned: " + "; ".join(_usage_phrase(record) for record in active)
        + ". Deducted: " + "; ".join(_usage_phrase(record) for record in new_rows)
    )
    return active, new_rows, delta


def adjust_job_acres(
    jobs, job_number, who, spreadsheet, delta=None, new_total=None, reason="",
    batch_number="", when=None,
):
    """Add, subtract, or set actual sprayed acres. Inventory moves by the product difference."""
    job = _find_loaded_job(jobs, job_number, batch_number)
    if job is None:
        raise ValueError("Job " + str(job_number) + " is not on a loaded batch.")
    if job_is_cancelled(job):
        raise ValueError("Undo the cancel before adjusting acres on job " + str(job.get("job_number")) + ".")
    if not str(who or "").strip():
        raise ValueError("Sign in with your PIN before changing a job.")
    reason = " ".join(str(reason or "").split())
    if not reason:
        raise ValueError("Enter a reason for the acre adjustment.")
    when = when or datetime.now(PACIFIC)
    usages = load_usage(spreadsheet)
    progress = job_spray_progress(job, usages)
    if not progress["has_spray"]:
        raise ValueError("Mark job " + str(job.get("job_number")) + " sprayed before adjusting acres.")
    current = progress["sprayed"]
    if new_total is not None and str(new_total).strip() != "":
        target = _optional_decimal(new_total)
        if target is None:
            raise ValueError("Actual sprayed acres must be a number.")
    elif delta is not None and str(delta).strip() != "":
        change = _optional_decimal(delta)
        if change is None:
            raise ValueError("Acre adjustment must be a number.")
        target = current + change
    else:
        raise ValueError("Enter acres to add or subtract, or a new actual sprayed acres total.")
    if target < 0:
        raise ValueError("Sprayed acres cannot go below zero.")
    if target == current:
        raise ValueError("The sprayed acres are already " + format_quantity(current) + ".")
    before = (
        format_quantity(current) + " acres sprayed"
        + (" (Partial)" if progress["partial"] else " (Completed)" if progress["complete"] else "")
        + ". " + job_amount_text(job)
    )
    active, new_rows, delta_text = _rewrite_job_spray(
        job, usages, target, spreadsheet, when, source="Acre adjustment",
    )
    deliveries = load_deliveries(spreadsheet)
    pickups = load_pickups(spreadsheet)
    remaining_usage = [
        record for record in load_usage(spreadsheet)
        if usage_is_active(record)
    ]
    warnings = negative_warnings(deliveries, remaining_usage, [], pickups) if new_rows else []
    after_progress = job_spray_progress(job, load_usage(spreadsheet))
    after = (
        format_quantity(after_progress["sprayed"]) + " acres sprayed"
        + (" (Partial)" if after_progress["partial"] else " (Completed)" if after_progress["complete"] else " (unsprayed)")
        + ". Reason: " + reason + ". " + job_amount_text(job)
    )
    audit = _audit_record("Adjust acres", who, job, before, after, delta_text, when)
    save_job_audit(audit, spreadsheet)
    return {
        "job": job,
        "audit": audit,
        "on_hand": on_hand_lines(deliveries, load_usage(spreadsheet), pickups),
        "delta": delta_text,
        "warnings": warnings,
        "before_acres": current,
        "after_acres": after_progress["sprayed"],
        "progress": after_progress,
    }


def fpo_completion_mark(usages, job_number, job=None):
    """Spray badge for a job. via_email is true when an FPO email wrote a spray pass."""
    rows = active_usage_for_job(usages, job_number)
    if not rows:
        return None
    import fpo_completions
    via = any(str(record.get("Source") or "").strip() == fpo_completions.SOURCE for record in rows)
    rows_sorted = sorted(rows, key=lambda record: (record.get("Timestamp") or "", record.get("Entry ID") or ""))
    progress = job_spray_progress(job or {"job_number": job_number}, usages)
    return {
        "date": str(rows_sorted[-1].get("Date") or "").strip(),
        "via_email": via,
        "partial": progress["partial"],
        "complete": progress["complete"],
        "overage": progress["overage"],
        "label": progress["label"],
        "sprayed": progress["sprayed"],
        "planned": progress["planned"],
        "remaining": progress["remaining"],
    }


def _completion_records_from_values(values):
    import fpo_completions
    if not values:
        return [], []
    header = [str(cell).strip() for cell in values[0]]
    records = []
    for row in values[1:]:
        record = {column: "" for column in fpo_completions.COLUMNS}
        if not any(str(cell).strip() for cell in row):
            records.append(None)
            continue
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return header, records


def process_fpo_completions(spreadsheet, jobs, create=False):
    """Mark matching new FPO_Completions rows sprayed. A second call does not spray again.

    The tab is created only when create is true (the Sync button). Opening
    Inventory does not create it.
    """
    import fpo_completions

    title = fpo_completions.SHEET_TITLE
    ws = _worksheet(spreadsheet, title)
    if ws is None:
        if not create:
            return {"missing": True, "unmatched": [], "mismatch": [], "acted": []}
        ensure_inventory_worksheet(spreadsheet, title, fpo_completions.COLUMNS)
        return {"missing": False, "unmatched": [], "mismatch": [], "acted": []}
    values = _read_values(ws)
    header, records = _completion_records_from_values(values)
    if not header:
        return {"missing": False, "unmatched": [], "mismatch": [], "acted": []}
    live = [record for record in records if record]
    usages = load_usage(spreadsheet)
    sprayed_acres = {}
    cancelled = set()
    for job in jobs or []:
        number = str(job.get("job_number") or "").strip()
        if not number:
            continue
        if job_is_cancelled(job):
            cancelled.add(number)
        progress = job_spray_progress(job, usages)
        if progress["has_spray"]:
            sprayed_acres[number] = progress["sprayed"]
    actions = fpo_completions.plan_completion_actions(
        records, jobs, sprayed_acres, cancelled_job_numbers=cancelled,
    )
    acted = []
    for action in actions:
        record = records[action["index"]]
        if action.get("spray"):
            job = action["job"]
            acres = action.get("acres")
            if acres in ("", None):
                acres = job.get("acres") or "0"
            if not spray_amounts_for_job(job, acres):
                action = dict(action)
                action["spray"] = False
                action["status"] = fpo_completions.STATUS_MISMATCH
                action["note"] = "Job has no planned product amounts, so it was not marked sprayed."
            else:
                when = datetime.now(PACIFIC)
                entry_date = None
                application = action.get("when")
                if application is not None:
                    entry_date = application.date() if hasattr(application, "date") else application
                try:
                    mark_job_sprayed(
                        job, acres, "", "FPO email", spreadsheet,
                        when=when, source=fpo_completions.SOURCE, entry_date=entry_date,
                        allow_additional=True,
                    )
                except ValueError as exc:
                    action = dict(action)
                    action["spray"] = False
                    action["note"] = (action.get("note") or str(exc) or "Already completed.") + " No second usage was written."
        row_number = action["index"] + 2
        blocks = []
        if "status" in header:
            blocks.append((row_number, header.index("status") + 1, [[action["status"]]]))
        if "note" in header:
            blocks.append((row_number, header.index("note") + 1, [[action.get("note") or ""]]))
        if blocks:
            _write_blocks(ws, blocks)
        if record is not None:
            record["status"] = action["status"]
            record["note"] = action.get("note") or ""
        acted.append(action)
    fresh = [record for record in records if record]
    return {
        "missing": False,
        "unmatched": [record for record in fresh if str(record.get("status") or "").strip() == fpo_completions.STATUS_UNMATCHED],
        "mismatch": [record for record in fresh if str(record.get("status") or "").strip() == fpo_completions.STATUS_MISMATCH],
        "acted": acted,
        "records": fresh or live,
    }


def undo_last_spray(spreadsheet):
    """Mark the latest active spray Undone. One batch, not one write per row."""
    group = last_spray_group(load_usage(spreadsheet))
    if not group:
        return None
    cached = _prepare_sheet(spreadsheet, USAGE_SHEET, USAGE_COLUMNS, 1)
    ws = cached["ws"]

    def attempt():
        values = _read_values(ws)
        if not values:
            return
        header = [str(cell).strip() for cell in values[0]]
        if "Status" not in header or "Entry ID" not in header:
            raise RuntimeError("Inventory_Usage is missing Status or Entry ID.")
        status_col = header.index("Status") + 1
        id_index = header.index("Entry ID")
        wanted = {record.get("Entry ID") for record in group}
        blocks = []
        for row_number, row in enumerate(values[1:], start=2):
            entry_id = row[id_index] if id_index < len(row) else ""
            if entry_id in wanted:
                blocks.append((row_number, status_col, [["Undone"]]))
        _write_blocks(ws, blocks)

    sheets_io(attempt)
    return group


def _records_from_values(values, columns):
    if not values:
        return []
    header = [str(cell).strip() for cell in values[0]]
    records = []
    for row in values[1:]:
        if not any(str(cell).strip() for cell in row):
            continue
        record = {column: "" for column in columns}
        for index, name in enumerate(header):
            if name:
                record[name] = str(row[index]).strip() if index < len(row) else ""
        records.append(record)
    return records


def _load_tab(spreadsheet, title, columns):
    cached = _ready_store().get(_sheet_key(spreadsheet, title))
    ws = cached.get("ws") if isinstance(cached, dict) else None
    if ws is None:
        ws = _worksheet(spreadsheet, title)
        if ws is None:
            return []
        store = _ready_store()
        current = store.get(_sheet_key(spreadsheet, title))
        if not isinstance(current, dict):
            store[_sheet_key(spreadsheet, title)] = {"ws": ws, "ready": False, "header_dirty": False}
    values = _read_values(ws)
    _stash_values(spreadsheet, title, values)
    return _records_from_values(values, columns)


def load_deliveries(spreadsheet):
    return _load_tab(spreadsheet, DELIVERIES_SHEET, DELIVERY_COLUMNS)


def load_usage(spreadsheet):
    return _load_tab(spreadsheet, USAGE_SHEET, USAGE_COLUMNS)


INVENTORY_MODE_HELP = (
    "Log delivery: product that just arrived. "
    "On hand: what is still in stock. "
    "Job sprayed: subtract what a finished job used. "
    "Residual product: product left in the mix tank or aircraft after a job. "
    "It stays on hand until the vendor's person picks it up. "
    "Adjust / correct: add or subtract when a ticket photo was read wrong. "
    "Batch jobs: cancel, edit, or adjust acres on one job on a loaded batch."
)
INVENTORY_HOW_TO = (
    "Upload the FPO Loading Sheets PDF. Those jobs show up under Log delivery and Job sprayed.",
    "When a delivery arrives, stay on Log delivery. Tap the job, add the ticket photo, tap Count from photo, check the amounts, and tap Save delivery once.",
    "A product that is not on the job goes under Add a product not on a job.",
    "If the photo count was wrong, open Adjust / correct. Pick that delivery, enter plus or minus in its unit, and save. The reason starts as Photo misread.",
    "After the job is sprayed, open Job sprayed. Set the acres, the vendor, the truck, and the driver, then tap Mark sprayed. That stock goes down. A partial job stays listed, and Acres sprayed starts at the acres left.",
    "Leftovers are under Residual product, listed by vendor. Tap Picked up when the vendor's person takes product back.",
    "Open On hand any time to see what is still in stock.",
    "To cancel or change one job, open Batch jobs. Cancel keeps the row. Sprayed product goes back on hand. A job that was only delivered stays on hand.",
    "If a completion email or a later pass changes the acres, open Batch jobs and use Adjust acres. Add or subtract acres, or set the actual total, and enter a reason.",
)

HELP = {
    "loading_pdf": "The Loading Sheets PDF from the FPO batch. It lists the jobs and the products to deliver.",
    "jobs": "Tap one or more jobs from that sheet. The products on those jobs appear below.",
    "delivered": "How much of this product actually arrived. It starts empty. The line above is what the job needs.",
    "unit": "The unit for the amount that arrived. It starts as the unit on the loading sheet.",
    "lot": "Lot number from the ticket, if you have it. Optional.",
    "epa": "EPA registration number from the label, if you have it. Optional.",
    "supplier": "Who brought the product. Valley Ag Service on the sheet matches Valley Ag.",
    "delivered_to": "Where it was put: Heli2, Heli3, Heli4, or the shop at 891 Prater.",
    "ownership": "Customer-provided means the customer owns it. CVH-owned means CVH bought it.",
    "date": "Delivery date. It starts as today, Pacific time.",
    "customer": "Who the product is for. Leave it blank and the job's grower is used.",
    "received_by": "The CVH driver who took the delivery.",
    "notes": "Anything else about this delivery. Optional.",
    "ticket": "Photo or PDF of the delivery ticket. Only the file name is saved, not the picture.",
    "count": "Reads the photo and fills the amount boxes. Check the numbers. It does not save.",
    "save": "Writes one row per product that has an amount. Tap it once.",
    "save_anyway": "Saves again when this job and product were already delivered. Not used for the same photo.",
    "manual_product": "A product that is not listed on the selected jobs.",
    "manual_other": "Type the product name when you tap Other.",
    "manual_qty": "How much of that extra product arrived.",
    "manual_unit": "Unit for the extra product.",
    "manual_job": "Job number for this extra product, if you have it.",
    "manual_batch": "Batch number, if you have it.",
    "on_hand": "Delivered minus sprayed minus picked up, kept separate for each vendor and product.",
    "recent": "The latest deliveries, with the supplier on each row. An adjustment is labeled Adjustment.",
    "adjust_delivery": "The delivery to correct. Date, supplier, product, amount, unit, and job number. Tap Clear to pick by vendor instead.",
    "adjust_vendor": "Who supplied the product, when you are not picking a saved delivery.",
    "adjust_product": "Which product to correct.",
    "adjust_location": "Where that product is: Heli2, Heli3, Heli4, or the shop.",
    "adjust_unit": "The unit already on the delivery. The adjustment uses that same unit.",
    "adjust_amount": "How much to add or subtract. 6 adds six. -6 subtracts six. Use the unit shown.",
    "adjust_reason": "Why this correction is needed. It starts as Photo misread. Required.",
    "adjust_save": "Writes one adjustment row. The original delivery and its photo stay as they are.",
    "adjust_anyway": "Saves even though on hand would go below zero. Read the warning first.",
    "spray_pdf": "Loading Sheets PDF for the jobs you are about to mark sprayed.",
    "spray_job": "Tap the job that was sprayed. A completed job is not listed. A partial job stays listed.",
    "acres": "Acres actually sprayed on this pass. It starts at the acres left. Amount used is rate times these acres.",
    "vendor": "Whose product was sprayed. The sheet picks one when it can. You can change it.",
    "truck": "Which helicopter the product came out of: Heli2, Heli3, or Heli4.",
    "spray_driver": "Who flew or ran the job.",
    "mark_sprayed": "Subtracts the sprayed amounts from on hand. Generating a batch sheet does not do this.",
    "undo_spray": "Puts the most recent spray pass back into on hand. Earlier passes on the same job stay.",
    "adjust_acres": "Add or subtract sprayed acres, or set the actual total. Inventory moves by the product difference.",
    "adjust_acres_delta": "Plus acres add a spray. Minus acres return product. Example: 5 or -8.",
    "adjust_acres_total": "The actual acres sprayed after this correction.",
    "adjust_acres_reason": "Why the acres changed. Required.",
    "adjust_acres_save": "Updates sprayed acres, on hand, and the audit log.",
    "picked_up": "The vendor's person is taking this leftover. It comes out of amount left.",
    "pickup_name": "Name of the vendor's person who picked it up. Required.",
    "pickup_initials": "That person's initials, 2 to 4 letters. Required.",
    "pickup_amount": "How much they took. It starts at the full amount left.",
    "pickup_date": "Pickup date. It starts as today, Pacific time.",
    "released_by": "The CVH driver who handed the product over.",
    "pickup_notes": "Anything else about the pickup. Optional.",
    "pickup_save": "Writes the pickup. Stays off until the name and initials are filled in.",
}


def inventory_how_to_lines():
    return tuple(str(index) + ". " + step for index, step in enumerate(INVENTORY_HOW_TO, start=1))


def _show_inventory_help():
    import streamlit as st

    with st.expander("How to use Inventory", expanded=False):
        for line in inventory_how_to_lines():
            st.markdown(line)


def _batch_groups(jobs):
    groups = []
    index = {}
    for job in jobs or []:
        batch = str(job.get("batch_number") or "").strip() or "No batch number"
        if batch not in index:
            index[batch] = []
            groups.append(batch)
        index[batch].append(job)
    return [(batch, index[batch]) for batch in groups]


def _pin_user():
    import streamlit as st

    return str(st.session_state.get("timesheet_pin_employee") or "").strip()


def _sync_fpo_on_load(spreadsheet_fn):
    """Process new FPO completion rows when Inventory opens. Missing tab is left alone."""
    import streamlit as st

    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        jobs = list(st.session_state.get("inventory_pending_jobs") or [])
        process_fpo_completions(spreadsheet, jobs, create=False)
    except Exception:
        return


def _render_fpo_sync(spreadsheet, jobs):
    import streamlit as st
    import fpo_completions

    if st.button("Sync FPO completions", key="inventory_sync_fpo", use_container_width=True):
        try:
            result = process_fpo_completions(spreadsheet, jobs, create=True)
        except Exception as exc:
            st.error(_sheet_message(exc))
        else:
            if result.get("missing"):
                st.info("No FPO_Completions sheet yet.")
            else:
                st.session_state["inventory_job_saved"] = "Synced FPO completions."
                st.rerun()
    try:
        ws = _worksheet(spreadsheet, fpo_completions.SHEET_TITLE)
    except Exception:
        ws = None
    records = []
    if ws is not None:
        _header, rows = _completion_records_from_values(_read_values(ws))
        records = [row for row in rows if row]
    unmatched = [row for row in records if str(row.get("status") or "").strip() == fpo_completions.STATUS_UNMATCHED]
    mismatch = [row for row in records if str(row.get("status") or "").strip() == fpo_completions.STATUS_MISMATCH]
    st.subheader("FPO email completions")
    if not records:
        st.caption("No FPO completion rows yet. The mail routine appends them to FPO_Completions.")
        return
    if not unmatched and not mismatch:
        st.caption("No unmatched or mismatch rows.")
    if unmatched:
        st.markdown("**Unmatched**")
        for row in unmatched:
            st.caption("Job " + (row.get("job_number") or "—") + " — " + (row.get("note") or "No loaded job."))
    if mismatch:
        st.markdown("**Mismatch**")
        for row in mismatch:
            st.caption(
                "Job " + (row.get("job_number") or "—")
                + " — applied " + (row.get("acres_applied") or "—")
                + " acres. " + (row.get("note") or "")
            )


def _render_batch_jobs(drivers, spreadsheet_fn):
    import streamlit as st

    st.caption(JOB_CHANGE_NOTE)
    if st.session_state.get("inventory_job_saved"):
        st.success(st.session_state.pop("inventory_job_saved"))
    if st.session_state.get("inventory_job_warning"):
        st.warning(st.session_state.pop("inventory_job_warning"))
    who = _pin_user()
    if not who:
        st.info("Sign in with your time-sheet PIN before cancelling, editing, or adjusting acres on a job. The list below is only a preview until then.")
    jobs = list(st.session_state.get("inventory_pending_jobs") or [])
    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
    except Exception as exc:
        st.error(_sheet_message(exc))
        return
    usages = []
    try:
        usages = load_usage(spreadsheet)
    except Exception:
        usages = []
    _render_fpo_sync(spreadsheet, jobs)
    try:
        usages = load_usage(spreadsheet)
    except Exception:
        pass
    if not jobs:
        st.info("No batch is loaded. Upload a Loading Sheets PDF under Job sprayed or Log delivery.")
        return
    for batch, batch_jobs in _batch_groups(jobs):
        st.subheader("Batch " + batch)
        for job in batch_jobs:
            number = str(job.get("job_number") or "")
            grower = job.get("grower") or job.get("customer") or "Job"
            field_name = job.get("fields_text") or "—"
            acres = job.get("acres") or "—"
            status = job_status(job)
            st.markdown("**Job " + number + " — " + grower + "**")
            mark = fpo_completion_mark(usages, number, job)
            progress = job_spray_progress(job, usages)
            if mark:
                if mark.get("partial"):
                    badge = "Partial · " + (mark.get("label") or "")
                elif mark.get("overage"):
                    badge = "Completed · " + (mark.get("label") or "")
                else:
                    badge = "Completed " + (mark["date"] or "")
                    if mark.get("label"):
                        badge += " · " + mark["label"]
                if mark["via_email"]:
                    badge += " · via FPO email"
                st.markdown("**" + badge + "**")
            st.caption(
                "Field " + field_name
                + " · " + str(acres) + " acres · "
                + job_amount_text(job)
                + (" · Cancelled" if job_is_cancelled(job) else "")
            )
            key_base = "inv_job_" + batch.replace(" ", "_") + "_" + number
            if job_is_cancelled(job):
                if st.button("Undo cancel", key=key_base + "_undo", use_container_width=True):
                    if not who:
                        st.error("Sign in with your time-sheet PIN first.")
                    else:
                        try:
                            result = undo_cancel_loaded_job(jobs, number, who, spreadsheet, batch_number=job.get("batch_number") or "")
                        except Exception as exc:
                            st.error(str(exc))
                        else:
                            st.session_state["inventory_pending_jobs"] = jobs
                            note = "Restored job " + number + ". " + result["delta"]
                            if result.get("on_hand"):
                                note += " On hand: " + "; ".join(result["on_hand"])
                            st.session_state["inventory_job_saved"] = note
                            if result.get("warnings"):
                                st.session_state["inventory_job_warning"] = " ".join(result["warnings"])
                            st.rerun()
                continue
            show_adjust = bool(progress.get("has_spray"))
            if show_adjust:
                cancel_col, edit_col, adjust_col = st.columns(3)
            else:
                cancel_col, edit_col = st.columns(2)
                adjust_col = None
            with cancel_col:
                if st.button("Cancel job", key=key_base + "_cancel", use_container_width=True):
                    st.session_state["inventory_cancel_target"] = key_base
                    st.session_state.pop("inventory_edit_target", None)
                    st.session_state.pop("inventory_adjust_target", None)
                    st.rerun()
            with edit_col:
                if st.button("Edit job", key=key_base + "_edit", use_container_width=True):
                    st.session_state["inventory_edit_target"] = key_base
                    st.session_state.pop("inventory_cancel_target", None)
                    st.session_state.pop("inventory_adjust_target", None)
                    st.rerun()
            if adjust_col is not None:
                with adjust_col:
                    if st.button("Adjust acres", key=key_base + "_adjust", use_container_width=True, help=HELP["adjust_acres"]):
                        st.session_state["inventory_adjust_target"] = key_base
                        st.session_state.pop("inventory_cancel_target", None)
                        st.session_state.pop("inventory_edit_target", None)
                        st.rerun()
            if st.session_state.get("inventory_cancel_target") == key_base:
                st.warning(
                    "Cancel job " + number + "? The row stays on the batch. "
                    "If it was marked sprayed, every spray pass goes back on hand."
                )
                yes_col, no_col = st.columns(2)
                with yes_col:
                    if st.button("Confirm cancel", key=key_base + "_yes", type="primary", use_container_width=True):
                        if not who:
                            st.error("Sign in with your time-sheet PIN first.")
                        else:
                            try:
                                result = cancel_loaded_job(jobs, number, who, spreadsheet, batch_number=job.get("batch_number") or "")
                            except Exception as exc:
                                st.error(str(exc))
                            else:
                                st.session_state["inventory_pending_jobs"] = jobs
                                st.session_state.pop("inventory_cancel_target", None)
                                note = "Cancelled job " + number + ". " + result["delta"]
                                if result.get("on_hand"):
                                    note += " On hand: " + "; ".join(result["on_hand"])
                                st.session_state["inventory_job_saved"] = note
                                st.rerun()
                with no_col:
                    if st.button("Keep job", key=key_base + "_no", use_container_width=True):
                        st.session_state.pop("inventory_cancel_target", None)
                        st.rerun()
            if st.session_state.get("inventory_edit_target") == key_base:
                _edit_job_form(job, jobs, who, spreadsheet, key_base)
            if st.session_state.get("inventory_adjust_target") == key_base:
                _adjust_acres_form(job, jobs, who, spreadsheet, key_base, progress)
        _revised_sheet_form(batch, batch_jobs, drivers, key_base if batch_jobs else batch)

    st.subheader("Audit log")
    try:
        rows = load_job_audit(spreadsheet)
    except Exception as exc:
        st.error(_sheet_message(exc))
        return
    if not rows:
        st.caption("No cancels, edits, or acre adjustments yet.")
        return
    for record in reversed(rows):
        st.markdown(
            "**" + (record.get("Timestamp") or "") + "** — "
            + (record.get("Who") or "") + " — " + (record.get("Action") or "")
            + " — job " + (record.get("Job #") or "")
        )
        st.caption(
            "Before: " + (record.get("Before") or "—")
            + "  \nAfter: " + (record.get("After") or "—")
            + "  \nInventory: " + (record.get("Inventory delta") or "—")
        )


def _edit_job_form(job, jobs, who, spreadsheet, key_base):
    import streamlit as st

    products = product_dicts_from_job(job)
    acres_key = key_base + "_acres"
    if acres_key not in st.session_state:
        try:
            st.session_state[acres_key] = float(job.get("acres") or 0)
        except (TypeError, ValueError):
            st.session_state[acres_key] = 0.0
    acres = st.number_input("Acres", min_value=0.0, step=0.25, key=acres_key)
    edited = []
    for index, product in enumerate(products):
        st.markdown("**Product " + str(index + 1) + "**")
        name_key = key_base + "_name_" + str(index)
        rate_key = key_base + "_rate_" + str(index)
        unit_key = key_base + "_unit_" + str(index)
        if name_key not in st.session_state:
            st.session_state[name_key] = product.get("name") or ""
        if rate_key not in st.session_state:
            st.session_state[rate_key] = product.get("rate") or ""
        if unit_key not in st.session_state:
            st.session_state[unit_key] = product.get("unit") or ""
        name = st.text_input("Product", key=name_key)
        rate = st.text_input("Rate per acre", key=rate_key)
        unit = st.text_input("Rate unit", key=unit_key)
        edited.append({"name": name, "rate": rate, "unit": unit})
    if st.button("Save edit", key=key_base + "_save_edit", type="primary", use_container_width=True):
        if not who:
            st.error("Sign in with your time-sheet PIN first.")
            return
        try:
            result = edit_loaded_job(
                jobs, job.get("job_number"), who, spreadsheet,
                acres=acres, products=edited, batch_number=job.get("batch_number") or "",
            )
        except Exception as exc:
            st.error(str(exc))
            return
        st.session_state["inventory_pending_jobs"] = jobs
        st.session_state.pop("inventory_edit_target", None)
        note = "Edited job " + str(job.get("job_number")) + ". " + result["delta"]
        if result.get("on_hand"):
            note += " On hand: " + "; ".join(result["on_hand"])
        st.session_state["inventory_job_saved"] = note
        if result.get("warnings"):
            st.session_state["inventory_job_warning"] = "Short in inventory. " + " ".join(result["warnings"])
        st.rerun()


def _adjust_acres_form(job, jobs, who, spreadsheet, key_base, progress):
    import streamlit as st

    sprayed = progress.get("sprayed") or 0
    planned = progress.get("planned")
    st.caption(
        "Sprayed acres now: " + format_quantity(sprayed)
        + ((" of " + format_quantity(planned) + " planned") if planned is not None else "")
        + ". Edit job changes the plan. Adjust acres changes what was actually sprayed."
    )
    mode_key = key_base + "_adjust_mode"
    if mode_key not in st.session_state:
        st.session_state[mode_key] = "Add or subtract acres"
    mode = st.segmented_control(
        "Adjust acres",
        ["Add or subtract acres", "Set actual sprayed acres"],
        key=mode_key,
        required=True,
    )
    delta = None
    new_total = None
    if mode == "Set actual sprayed acres":
        total_key = key_base + "_adjust_total"
        if total_key not in st.session_state:
            try:
                st.session_state[total_key] = float(sprayed)
            except (TypeError, ValueError):
                st.session_state[total_key] = 0.0
        new_total = st.number_input(
            "Actual sprayed acres", min_value=0.0, step=0.25, key=total_key, help=HELP["adjust_acres_total"],
        )
    else:
        delta_key = key_base + "_adjust_delta"
        if delta_key not in st.session_state:
            st.session_state[delta_key] = 0.0
        delta = st.number_input(
            "Acres to add or subtract", step=0.25, key=delta_key, help=HELP["adjust_acres_delta"],
        )
    reason = st.text_input("Reason", key=key_base + "_adjust_reason", help=HELP["adjust_acres_reason"])
    if st.button("Save acre adjustment", key=key_base + "_save_adjust", type="primary", use_container_width=True, help=HELP["adjust_acres_save"]):
        if not who:
            st.error("Sign in with your time-sheet PIN first.")
            return
        try:
            result = adjust_job_acres(
                jobs, job.get("job_number"), who, spreadsheet,
                delta=delta, new_total=new_total, reason=reason,
                batch_number=job.get("batch_number") or "",
            )
        except Exception as exc:
            st.error(str(exc))
            return
        st.session_state["inventory_pending_jobs"] = jobs
        st.session_state.pop("inventory_adjust_target", None)
        note = (
            "Adjusted acres on job " + str(job.get("job_number"))
            + " from " + format_quantity(result["before_acres"])
            + " to " + format_quantity(result["after_acres"])
            + ". " + result["delta"]
        )
        if result.get("on_hand"):
            note += " On hand: " + "; ".join(result["on_hand"])
        st.session_state["inventory_job_saved"] = note
        if result.get("warnings"):
            st.session_state["inventory_job_warning"] = "Short in inventory. " + " ".join(result["warnings"])
        st.rerun()


def _revised_sheet_form(batch, batch_jobs, drivers, key_base):
    import streamlit as st

    active = [job for job in batch_jobs if not job_is_cancelled(job)]
    st.caption("Revised sheet for batch " + batch + " uses the jobs that are not cancelled.")
    truck = st.selectbox("Mixtruck", list(SPRAY_TRUCKS), key=key_base + "_truck")
    aircraft = st.text_input("Aircraft", value="N893PC", key=key_base + "_tail")
    driver = st.selectbox("Driver", list(drivers or ["Ron Cline"]), key=key_base + "_driver")
    if st.button("Build revised sheet", key=key_base + "_revised", use_container_width=True):
        try:
            html, stamp = revised_batch_html(batch_jobs, batch if batch != "No batch number" else "", truck, aircraft, driver)
        except Exception as exc:
            st.error(str(exc))
            return
        st.session_state["inventory_revised_html"] = html
        st.session_state["inventory_revised_stamp"] = stamp
        st.session_state["inventory_revised_batch"] = batch
    if st.session_state.get("inventory_revised_batch") == batch and st.session_state.get("inventory_revised_html"):
        stamp = st.session_state.get("inventory_revised_stamp") or ""
        html = st.session_state.get("inventory_revised_html") or ""
        st.markdown("**Revised " + stamp + "**")
        st.caption("Jobs on this sheet: " + ", ".join(str(job.get("job_number")) for job in active))
        st.download_button(
            "Download revised HTML",
            data=html.encode("utf-8"),
            file_name="Batch_" + batch + "_revised.html",
            mime="text/html",
            key=key_base + "_html",
            use_container_width=True,
        )
        try:
            import batch_sheet
            pdf = batch_sheet.html_to_pdf(html)
        except Exception as exc:
            st.caption("PDF was not built: " + str(exc)[:200])
        else:
            import pdf_open
            pdf_open.show_pdf_download(pdf, "Batch_" + batch + "_revised.pdf", label="Open revised PDF", preview=False)


def render_inventory(drivers, spreadsheet_fn):
    """Log a delivery or show what is on hand. Button rows, no dropdowns."""
    import streamlit as st

    _hydrate_loaded_jobs(spreadsheet_fn)
    _sync_fpo_on_load(spreadsheet_fn)
    if st.button("Back to Home", key="inventory_back_home", use_container_width=True):
        st.session_state.current_mode = "Pilot"
        st.session_state.selected_heli = None
        st.rerun()
    _show_inventory_help()
    mode = st.segmented_control(
        "Inventory",
        ["Log delivery", "On hand", "Job sprayed", "Residual product", "Adjust / correct", "Batch jobs"],
        default="Log delivery",
        key="inventory_mode",
        help=INVENTORY_MODE_HELP,
        required=True,
        wrap=True,
    )
    if mode == "On hand":
        _render_on_hand(spreadsheet_fn)
        return
    if mode == "Job sprayed":
        _render_job_sprayed(drivers, spreadsheet_fn)
        return
    if mode == "Residual product":
        _render_residual(drivers, spreadsheet_fn)
        return
    if mode == "Adjust / correct":
        _render_adjust(spreadsheet_fn)
        return
    if mode == "Batch jobs":
        _render_batch_jobs(drivers, spreadsheet_fn)
        return
    _render_log_form(drivers, spreadsheet_fn)


def _sheet_call(spreadsheet_fn):
    try:
        spreadsheet = spreadsheet_fn()
    except Exception as exc:
        raise RuntimeError(_sheet_message(exc)) from exc
    if spreadsheet is None:
        raise RuntimeError(_sheet_message(None))
    return spreadsheet


def _busy_error(exc):
    current = exc
    seen = 0
    while current is not None and seen < 6:
        if isinstance(current, SheetsBusy) or sheets_call_is_retryable(current):
            return True
        text = str(current).lower()
        if "quota exceeded" in text or "rate limit" in text:
            return True
        current = getattr(current, "__cause__", None) or getattr(current, "__context__", None)
        seen += 1
    return False


def _sheet_message(exc):
    if _busy_error(exc):
        return SHEETS_BUSY_MESSAGE
    detail = ""
    if exc is not None:
        text = str(exc).strip()
        if text and "private_key" not in text and "token" not in text.casefold():
            detail = " " + text[:240]
    return (
        "Could not open the inventory sheet. Deliveries and usage are stored on the "
        "CVH FRAT Log spreadsheet (the frat_sheet_id secret, or the sheet named "
        "CVH FRAT Log) in new tabs Inventory_Deliveries, Inventory_Usage, Inventory_Pickups, and Inventory_Loaded_Jobs. "
        "Share that spreadsheet with the service account as Editor if a save fails."
        + detail
    )


def _prepare_delivery_form_state():
    """Reset saved boxes before any widget is created. One token per tap."""
    import streamlit as st

    for key in list(st.session_state.pop("inventory_fpo_clear_keys", None) or []):
        st.session_state.pop(key, None)
    if st.session_state.pop("inventory_manual_clear", False):
        st.session_state["inventory_quantity"] = 0.0
    if st.session_state.pop("inventory_fpo_rotate_token", False):
        st.session_state["inventory_fpo_submit_token"] = uuid.uuid4().hex
        st.session_state["inventory_fpo_claim"] = ""
    if st.session_state.pop("inventory_manual_rotate_token", False):
        st.session_state["inventory_manual_submit_token"] = uuid.uuid4().hex
        st.session_state["inventory_manual_claim"] = ""
    if not st.session_state.get("inventory_fpo_submit_token"):
        st.session_state["inventory_fpo_submit_token"] = uuid.uuid4().hex
    if not st.session_state.get("inventory_manual_submit_token"):
        st.session_state["inventory_manual_submit_token"] = uuid.uuid4().hex


def _render_log_form(drivers, spreadsheet_fn):
    import streamlit as st

    _prepare_delivery_form_state()
    if st.session_state.get("inventory_saved"):
        message = st.session_state.pop("inventory_saved")
        st.success(message)
        st.toast(message)
    st.subheader("From FPO job")
    st.caption("Upload a Loading Sheets PDF, or use jobs already loaded for Job sprayed. Tap one or more jobs, then type the amount that was delivered. The box starts empty.")
    if st.session_state.get("inventory_load_note"):
        st.info(st.session_state.pop("inventory_load_note"))
    if st.session_state.get("inventory_repeat_warning"):
        st.warning(st.session_state.get("inventory_repeat_warning"))
    upload_col, last_col = st.columns(2)
    with upload_col:
        upload = st.file_uploader(
            "Upload FPO Loading Sheets PDF",
            type=["pdf"],
            key="inventory_delivery_pdf",
            help=HELP["loading_pdf"],
        )
    with last_col:
        st.markdown("**Last sheet loaded**")
        st.text(last_sheet_text(st.session_state.get("inventory_last_sheet")))
    if upload is not None:
        token = (upload.name, getattr(upload, "size", None))
        if st.session_state.get("inventory_delivery_pdf_token") != token:
            st.session_state["inventory_delivery_pdf_token"] = token
            _remember_jobs_from_pdf(upload.getvalue(), spreadsheet_fn)
    known_jobs = unique_jobs(st.session_state.get("inventory_pending_jobs"))
    selected_jobs = []
    if known_jobs:
        labels = {str(job["job_number"]): job_choice_label(job) for job in known_jobs}
        picked = st.segmented_control(
            "Jobs",
            list(labels),
            selection_mode="multi",
            default=[],
            format_func=lambda number: labels.get(str(number), str(number)),
            key="inventory_fpo_jobs",
            help=HELP["jobs"],
            wrap=True,
        )
        chosen_numbers = {str(number) for number in (picked or [])}
        selected_jobs = [job for job in known_jobs if str(job.get("job_number")) in chosen_numbers]
    else:
        st.info("No FPO jobs yet. Upload a Loading Sheets PDF here, or generate a batch sheet.")
    suggested = supplier_for_jobs(selected_jobs)
    source = tuple(str(job.get("job_number") or "") for job in selected_jobs)
    if suggested and st.session_state.get("inventory_fpo_supplier_for") != source:
        st.session_state["inventory_supplier"] = suggested
        st.session_state["inventory_fpo_supplier_for"] = source
    amount_keys = []
    entries = []
    plan = []
    for job in selected_jobs:
        for line in products_needed(job):
            plan.append((job, line, _entry_suffix(job, line)))
    _apply_photo_count(plan, selected_jobs)
    if st.session_state.get("inventory_photo_count"):
        st.info("Check these numbers before saving.")
    for job in selected_jobs:
        lines = products_needed(job)
        if not lines:
            continue
        st.markdown("**" + job_needed_heading(job) + "**")
        st.markdown("Products Needed:")
        for line in lines:
            suffix = _entry_suffix(job, line)
            amount_key = "inventory_fpo_qty_" + suffix
            unit_key = "inventory_fpo_unit_" + suffix
            if unit_key not in st.session_state:
                st.session_state[unit_key] = line["unit"] if line["unit"] in UNITS else None
            name_col, amount_col = st.columns([3, 2])
            with name_col:
                st.markdown(line["product"] + " - " + line["label"])
            with amount_col:
                number_kwargs = {
                    "min_value": 0.0, "step": 0.25, "key": amount_key,
                    "placeholder": "Amount", "help": HELP["delivered"],
                }
                if amount_key not in st.session_state:
                    number_kwargs["value"] = None
                st.number_input("Delivered", **number_kwargs)
            _single_select("Unit", UNITS, unit_key, HELP["unit"])
            st.text_input("Lot # (optional)", key="inventory_fpo_lot_" + suffix, help=HELP["lot"])
            st.text_input("EPA Reg # (optional)", key="inventory_fpo_epa_" + suffix, help=HELP["epa"])
            amount_keys.append(amount_key)
            entries.append((job, line, suffix))
    if len(selected_jobs) > 1:
        st.markdown("**Combined**")
        for line in delivery_lines_for_jobs(selected_jobs):
            st.markdown(line["product"] + " - " + line["label"])
    extra = list(st.session_state.get("inventory_custom_products") or [])
    try:
        for record in load_deliveries(_sheet_call(spreadsheet_fn)):
            extra.append(record.get("Product") or "")
    except Exception:
        extra = list(st.session_state.get("inventory_custom_products") or [])
    supplier = _single_select("Product delivered from", SUPPLIERS, "inventory_supplier", HELP["supplier"])
    delivered_to = _single_select("Delivered to", LOCATIONS, "inventory_location", HELP["delivered_to"])
    ownership = _single_select("Ownership", OWNERSHIP, "inventory_ownership", HELP["ownership"])
    growers = []
    for job in selected_jobs:
        name = str(job.get("grower") or "").strip()
        if name and name not in growers:
            growers.append(name)
    if ownership == "Customer-provided":
        if len(growers) == 1:
            st.caption("Customer defaults to " + growers[0] + " if you leave it blank.")
        elif len(growers) > 1:
            st.caption("Customer defaults to the grower on each job if you leave it blank.")
        elif supplier in SUPPLIERS:
            st.caption("Customer defaults to " + supplier + " if you leave it blank.")
    if "inventory_date" not in st.session_state:
        st.session_state["inventory_date"] = pacific_today()
    st.date_input("Date", key="inventory_date", help=HELP["date"])
    customer = st.text_input("Customer (optional)", key="inventory_customer", help=HELP["customer"])
    received_by = _single_select("Received by", drivers or [], "inventory_received_by", HELP["received_by"])
    notes = st.text_area("Notes", key="inventory_notes", help=HELP["notes"])
    ticket = st.file_uploader(
        "Delivery ticket photo (optional)",
        type=list(TICKET_TYPES),
        key="inventory_ticket",
        help=HELP["ticket"],
    )
    st.caption("A photo or a PDF is fine. The file name is saved with the delivery. The file itself is not uploaded to Drive yet.")
    _render_photo_count(ticket, selected_jobs)
    if entries and st.button("Save delivery", key="inventory_fpo_save", type="primary", use_container_width=True, help=HELP["save"]):
        _save_fpo_job_delivery(
            entries, supplier, delivered_to, ownership, customer, received_by,
            notes, ticket, spreadsheet_fn, amount_keys, drivers, confirm=False,
        )
    if entries and st.session_state.get("inventory_repeat_warning") and st.button(
        "Save this delivery anyway", key="inventory_fpo_save_anyway", use_container_width=True, help=HELP["save_anyway"],
    ):
        _save_fpo_job_delivery(
            entries, supplier, delivered_to, ownership, customer, received_by,
            notes, ticket, spreadsheet_fn, amount_keys, drivers, confirm=True,
        )
    expander_kwargs = {}
    if st.session_state.pop("inventory_manual_open", False):
        expander_kwargs["expanded"] = True
    with st.expander("Add a product not on a job", **expander_kwargs):
        _render_manual_product(
            extra, supplier, delivered_to, ownership, customer, received_by, notes, ticket, spreadsheet_fn, drivers,
        )


def _shared_delivery_missing(supplier, delivered_to, ownership, received_by, drivers):
    missing = []
    if picked(supplier) not in SUPPLIERS:
        missing.append("Pick who delivered it")
    if picked(delivered_to) not in LOCATIONS:
        missing.append("Pick where it was delivered")
    if picked(ownership) not in OWNERSHIP:
        missing.append("Pick who owns it")
    if picked(received_by) not in set(drivers or []):
        missing.append("Pick who received it")
    return missing


def _pick_message(missing):
    return " ".join(item if item.endswith(".") else item + "." for item in missing)


def _apply_photo_count(plan, selected_jobs):
    """Copy a finished photo count into empty delivery boxes once. Never saves."""
    import streamlit as st
    import photo_count

    count = st.session_state.get("inventory_photo_count") or {}
    items = count.get("items") or []
    if not items:
        return
    result = photo_count.assign_counts(items, selected_jobs)
    st.session_state["inventory_photo_review"] = result
    if not plan:
        return
    count_id = count.get("id")
    if st.session_state.get("inventory_photo_applied_id") != count_id:
        st.session_state["inventory_photo_applied"] = []
        st.session_state["inventory_photo_applied_id"] = count_id
    applied = set(st.session_state.get("inventory_photo_applied") or [])
    for fill in result["filled"]:
        for job, line, suffix in plan:
            if str(job.get("job_number") or "") != fill["job_number"]:
                continue
            if canon_name(line["product"]) != canon_name(fill["product"]):
                continue
            if suffix in applied:
                break
            st.session_state["inventory_fpo_qty_" + suffix] = float(fill["quantity"])
            if fill["unit"] in UNITS:
                st.session_state["inventory_fpo_unit_" + suffix] = fill["unit"]
            applied.add(suffix)
            break
    st.session_state["inventory_photo_applied"] = list(applied)
    st.session_state["inventory_photo_review"] = result


def _render_photo_count(ticket, selected_jobs):
    import streamlit as st
    import photo_count

    if ticket is None:
        return
    name = getattr(ticket, "name", "") or ""
    data = b""
    try:
        data = ticket.getvalue()
    except Exception:
        data = b""
    if photo_count.is_pdf_upload(name, data):
        st.caption("Count from photo works on a picture, not a PDF.")
        return
    try:
        settings = photo_count.vision_settings(st.secrets)
    except Exception:
        settings = None
    if not settings:
        st.button("Count from photo", key="inventory_count_photo", disabled=True, use_container_width=True, help=HELP["count"])
        st.caption(photo_count.PHOTO_COUNT_NEEDS_KEY)
        return
    if st.button("Count from photo", key="inventory_count_photo", use_container_width=True, help=HELP["count"]):
        try:
            with st.spinner("Reading photo..."):
                counted = photo_count.count_delivery_photo(data, name, st.secrets)
        except photo_count.PhotoCountError as exc:
            st.error(str(exc))
            if getattr(exc, "detail", ""):
                with st.expander("Details"):
                    st.text(exc.detail)
            return
        except Exception:
            st.error("The photo count could not be finished. Try again.")
            return
        st.session_state["inventory_photo_count"] = {
            "id": uuid.uuid4().hex,
            "items": counted.get("items") or [],
            "note": counted.get("note") or "",
        }
        st.session_state["inventory_photo_applied"] = []
        st.session_state.pop("inventory_photo_applied_id", None)
        st.rerun()
    counted_state = st.session_state.get("inventory_photo_count") or {}
    review = st.session_state.get("inventory_photo_review") or {}
    if not counted_state:
        return
    if counted_state.get("note"):
        st.caption(counted_state["note"])
    if not selected_jobs:
        st.warning("Select the FPO job so the counted amounts can fill the boxes.")
    for item in review.get("unmatched") or []:
        amount = item.get("total_amount")
        unit = item.get("total_unit") or item.get("printed_unit") or ""
        label = item.get("product") or "Item"
        detail = label
        if amount is not None:
            detail += " — " + format_quantity(amount) + (" " + unit if unit else "")
        if item.get("note"):
            detail += ". " + str(item["note"])
        st.warning("Not on the selected jobs: " + detail)
        if amount is None or not unit or unit not in UNITS:
            continue
        button = "Add " + label + " as a product not on a job"
        if st.button(button, key="inventory_add_unmatched_" + canon_name(label).replace(" ", "_")):
            st.session_state["inventory_product"] = OTHER_PRODUCT
            st.session_state["inventory_product_other"] = label
            st.session_state["inventory_quantity"] = float(amount)
            st.session_state["inventory_unit"] = unit
            st.session_state["inventory_manual_open"] = True
            st.rerun()


def _entry_suffix(job, line):
    number = str(job.get("job_number") or "")
    name = canon_name(line["product"]).replace(" ", "_")
    unit = (line["unit"] or "unit").replace(" ", "_")
    return number + "_" + name + "_" + unit


def _pending_fpo_entries(entries):
    import streamlit as st

    pending = []
    for job, line, suffix in entries:
        raw = st.session_state.get("inventory_fpo_qty_" + suffix)
        try:
            quantity = Decimal(str(raw)) if raw not in (None, "") else Decimal(0)
        except Exception:
            quantity = Decimal(0)
        if quantity <= 0:
            continue
        unit = picked(st.session_state.get("inventory_fpo_unit_" + suffix))
        pending.append({
            "job": job,
            "line": line,
            "suffix": suffix,
            "job_number": str(job.get("job_number") or "").strip(),
            "product": line["product"],
            "quantity": quantity,
            "unit": unit,
            "lot": st.session_state.get("inventory_fpo_lot_" + suffix, ""),
            "epa": st.session_state.get("inventory_fpo_epa_" + suffix, ""),
        })
    return pending


def _save_fpo_job_delivery(entries, supplier, delivered_to, ownership, customer, received_by, notes, ticket, spreadsheet_fn, amount_keys, drivers, confirm=False):
    import streamlit as st

    missing = _shared_delivery_missing(supplier, delivered_to, ownership, received_by, drivers)
    if missing:
        st.error(_pick_message(missing))
        return
    pending = _pending_fpo_entries(entries)
    if not pending:
        st.error("Enter an amount delivered for at least one product.")
        return
    missing_unit = [item["product"] for item in pending if picked(item["unit"]) not in UNITS]
    if missing_unit:
        st.error("Pick a unit for " + ", ".join(missing_unit) + ".")
        return
    signature = delivery_repeat_signature(pending)
    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        existing = load_deliveries(spreadsheet)
    except Exception as exc:
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    photo = ticket_bytes(ticket)
    digest = photo_digest(photo)
    prior = duplicate_photo_row(existing, digest)
    if prior:
        st.error(duplicate_photo_message(prior))
        return
    warnings = repeated_delivery_warnings(existing, pending)
    if warnings and not (confirm and st.session_state.get("inventory_repeat_signature") == signature):
        st.session_state["inventory_repeat_warning"] = (
            " ".join(warnings) + " Save again only if this is another delivery."
        )
        st.session_state["inventory_repeat_signature"] = signature
        st.rerun()
        return
    shared = {
        "supplier": supplier,
        "delivered_to": delivered_to,
        "ownership": ownership,
        "customer": customer,
        "received_by": received_by,
        "notes": notes,
        "ticket_filename": getattr(ticket, "name", "") or "",
        "entry_date": st.session_state.get("inventory_date") or pacific_today(),
    }
    token = str(st.session_state.get("inventory_fpo_submit_token") or "")
    if not claim_submission(st.session_state, token, "inventory_fpo_claim", "inventory_fpo_written"):
        _finish_fpo_save_ui(amount_keys)
        return
    records = []
    for item in pending:
        records.append(build_delivery_record(
            shared["supplier"], item["product"], item["quantity"], item["unit"],
            shared["delivered_to"], shared["ownership"],
            customer=customer_for_job(item["job"], shared["customer"], shared["ownership"], shared["supplier"]),
            job_number=item["job_number"],
            batch_number=item["job"].get("batch_number") or "",
            received_by=shared["received_by"],
            lot_number=item["lot"],
            epa_reg=item["epa"],
            notes=shared["notes"],
            ticket_filename=shared["ticket_filename"],
            photo_hash=digest,
            entry_date=shared["entry_date"],
        ))
    try:
        save_deliveries(records, spreadsheet)
    except Exception as exc:
        release_submission(st.session_state, token, "inventory_fpo_claim", "inventory_fpo_written")
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    finish_submission(st.session_state, token, "inventory_fpo_claim", "inventory_fpo_written")
    _finish_fpo_save_ui(amount_keys)


def _finish_fpo_save_ui(amount_keys):
    """Queue a form reset. Widget keys are cleared on the next run, before they are created."""
    import streamlit as st

    st.session_state["inventory_saved"] = "Delivery saved"
    st.session_state.pop("inventory_repeat_warning", None)
    st.session_state.pop("inventory_repeat_signature", None)
    st.session_state["inventory_fpo_clear_keys"] = list(amount_keys)
    st.session_state["inventory_fpo_rotate_token"] = True
    st.rerun()


def _render_manual_product(extra, supplier, delivered_to, ownership, customer, received_by, notes, ticket, spreadsheet_fn, drivers):
    import streamlit as st

    product = _single_select("Product", product_choices(extra), "inventory_product", HELP["manual_product"])
    other = ""
    if product == OTHER_PRODUCT:
        other = st.text_input("Other product", key="inventory_product_other", help=HELP["manual_other"])
    quantity = st.number_input("Quantity", min_value=0.0, step=0.25, key="inventory_quantity", help=HELP["manual_qty"])
    unit = _single_select("Unit", UNITS, "inventory_unit", HELP["manual_unit"])
    job_number = st.text_input("Job # (optional)", key="inventory_job", help=HELP["manual_job"])
    batch_number = st.text_input("Batch # (optional)", key="inventory_batch", help=HELP["manual_batch"])
    lot_number = st.text_input("Lot # (optional)", key="inventory_lot", help=HELP["lot"])
    epa_reg = st.text_input("EPA Reg # (optional)", key="inventory_epa", help=HELP["epa"])
    if st.button("Save delivery", key="inventory_save", use_container_width=True, help=HELP["save"]):
        product = picked(product)
        unit = picked(unit)
        chosen = other.strip() if product == OTHER_PRODUCT else product
        missing = _shared_delivery_missing(supplier, delivered_to, ownership, received_by, drivers)
        if not chosen:
            missing.append("Pick a product")
        if quantity <= 0:
            missing.append("Pick a quantity")
        if unit not in UNITS:
            missing.append("Pick a unit")
        if missing:
            st.error(_pick_message(dict.fromkeys(missing)))
            return
        try:
            spreadsheet = _sheet_call(spreadsheet_fn)
            existing = load_deliveries(spreadsheet)
        except Exception as exc:
            st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
            return
        photo = ticket_bytes(ticket)
        digest = photo_digest(photo)
        prior = duplicate_photo_row(existing, digest)
        if prior:
            st.error(duplicate_photo_message(prior))
            return
        token = str(st.session_state.get("inventory_manual_submit_token") or "")
        if not claim_submission(st.session_state, token, "inventory_manual_claim", "inventory_manual_written"):
            st.session_state["inventory_saved"] = "Delivery saved"
            st.session_state["inventory_manual_clear"] = True
            st.session_state["inventory_manual_rotate_token"] = True
            st.rerun()
            return
        record = build_delivery_record(
            supplier, chosen, quantity, unit, delivered_to, ownership,
            customer=customer,
            job_number=job_number,
            batch_number=batch_number,
            received_by=received_by,
            lot_number=lot_number,
            epa_reg=epa_reg,
            notes=notes,
            ticket_filename=getattr(ticket, "name", "") or "",
            photo_hash=digest,
            entry_date=st.session_state.get("inventory_date") or pacific_today(),
        )
        try:
            save_delivery(record, spreadsheet)
        except Exception as exc:
            release_submission(st.session_state, token, "inventory_manual_claim", "inventory_manual_written")
            st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
            return
        finish_submission(st.session_state, token, "inventory_manual_claim", "inventory_manual_written")
        if product == OTHER_PRODUCT and chosen:
            custom = list(st.session_state.get("inventory_custom_products") or [])
            if canon_name(chosen) not in {canon_name(name) for name in custom}:
                custom.append(chosen)
            st.session_state["inventory_custom_products"] = custom
        st.session_state["inventory_saved"] = "Delivery saved"
        st.session_state["inventory_manual_clear"] = True
        st.session_state["inventory_manual_rotate_token"] = True
        st.rerun()


def _render_job_sprayed(drivers, spreadsheet_fn):
    import streamlit as st

    if st.session_state.get("inventory_spray_saved"):
        st.success(st.session_state.pop("inventory_spray_saved"))
    if st.session_state.get("inventory_spray_warning"):
        st.warning(st.session_state.pop("inventory_spray_warning"))
    st.caption("A sprayed job is subtracted from the product that was delivered. Upload the Loading Sheets PDF here, or generate a batch sheet first.")
    if st.session_state.get("inventory_load_note"):
        st.info(st.session_state.pop("inventory_load_note"))
    upload_col, last_col = st.columns(2)
    with upload_col:
        upload = st.file_uploader(
            "Upload FPO Loading Sheets PDF",
            type=["pdf"],
            key="inventory_loading_pdf",
            help=HELP["spray_pdf"],
        )
    with last_col:
        st.markdown("**Last sheet loaded**")
        st.text(last_sheet_text(st.session_state.get("inventory_last_sheet")))
    if upload is not None:
        token = (upload.name, getattr(upload, "size", None))
        if st.session_state.get("inventory_pdf_token") != token:
            st.session_state["inventory_pdf_token"] = token
            _remember_jobs_from_pdf(upload.getvalue(), spreadsheet_fn)
    jobs = list(st.session_state.get("inventory_pending_jobs") or [])
    usages = []
    sheet_error = ""
    try:
        usages = load_usage(_sheet_call(spreadsheet_fn))
    except Exception as exc:
        sheet_error = _sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc)
    if sheet_error:
        st.error(sheet_error)
    else:
        group = last_spray_group(usages)
        if group:
            label = group[0].get("Job #") or "job"
            if st.button(f"Undo last spray (job {label})", key="inventory_undo_spray", help=HELP["undo_spray"]):
                try:
                    undo_last_spray(_sheet_call(spreadsheet_fn))
                except Exception as exc:
                    st.error(_sheet_message(exc))
                else:
                    st.session_state.pop("inventory_spray_job", None)
                    st.session_state.pop("inventory_spray_acres_" + str(label), None)
                    st.success(f"Undid the spray for job {label}.")
                    st.rerun()
    waiting = pending_jobs(jobs, usages)
    if not waiting:
        st.info("No jobs are waiting. Upload a Loading Sheets PDF, or generate a batch sheet, then come back here.")
        return
    st.caption("Job sprayed")
    selected = str(st.session_state.get("inventory_spray_job") or "")
    for job in waiting:
        number = str(job.get("job_number") or "")
        grower = job.get("grower") or "Grower"
        progress = job_spray_progress(job, usages)
        label = f"{number} — {grower}"
        if progress.get("partial"):
            label += " · " + progress.get("label")
        if st.button(
            label,
            key="inventory_job_btn_" + number,
            help=HELP["spray_job"],
            use_container_width=True,
            type="primary" if number == selected else "secondary",
        ):
            st.session_state["inventory_spray_job"] = number
            st.rerun()
    job = next((item for item in waiting if str(item.get("job_number") or "") == selected), None)
    if job is None:
        return
    acres_key = "inventory_spray_acres_" + selected
    progress = job_spray_progress(job, usages)
    if acres_key not in st.session_state:
        default_acres = progress.get("remaining") if progress.get("partial") else (job.get("acres") or 0)
        try:
            st.session_state[acres_key] = float(default_acres or 0)
        except (TypeError, ValueError):
            st.session_state[acres_key] = 0.0
    if progress.get("partial"):
        st.caption("Partial · " + (progress.get("label") or "") + ". Acres sprayed starts at the acres left.")
    acres = st.number_input("Acres sprayed", min_value=0.0, step=0.25, key=acres_key, help=HELP["acres"])
    amounts = spray_amounts_for_job(job, acres)
    deliveries, pickups = _load_stock(spreadsheet_fn)
    if amounts:
        st.dataframe(
            [{
                "Product": item["product"],
                "Rate": f"{format_quantity(item['rate'])} {item['rate_unit']}/ac",
                "Amount": f"{format_quantity(item['quantity'])} {item['unit']}",
                "Normalized": _normalized_text(item["quantity"], item["unit"]),
            } for item in amounts],
            hide_index=True,
            use_container_width=True,
        )
        for item in amounts:
            vendor_key = "inventory_vendor_" + selected + "_" + canon_name(item["product"]).replace(" ", "_")
            if vendor_key not in st.session_state:
                guess = choose_vendor(item["product"], job, deliveries, usages, pickups)
                st.session_state[vendor_key] = guess if guess in SUPPLIERS else None
            _single_select("Vendor for " + item["product"], SUPPLIERS, vendor_key, HELP["vendor"])
    else:
        st.warning("This job has no products with a rate per acre.")
    truck = _single_select("Taken from", SPRAY_TRUCKS, "inventory_spray_truck", HELP["truck"])
    driver = _single_select("Driver", drivers or [], "inventory_spray_driver", HELP["spray_driver"])
    if st.button("Mark sprayed", key="inventory_mark_sprayed", type="primary", use_container_width=True, help=HELP["mark_sprayed"]):
        if acres <= 0:
            st.error("Enter the acres sprayed.")
            return
        if picked(truck) not in SPRAY_TRUCKS:
            st.error("Pick which helicopter it came from.")
            return
        if picked(driver) not in set(drivers or []):
            st.error("Pick the driver.")
            return
        if not amounts:
            st.error("Nothing to subtract for this job.")
            return
        vendors = {}
        missing_vendor = []
        for item in amounts:
            vendor_key = "inventory_vendor_" + selected + "_" + canon_name(item["product"]).replace(" ", "_")
            chosen = picked(st.session_state.get(vendor_key))
            if chosen not in SUPPLIERS:
                missing_vendor.append(item["product"])
            else:
                vendors[item["product"]] = chosen
        if missing_vendor:
            st.error("Pick a vendor for " + ", ".join(missing_vendor) + ".")
            return
        try:
            _rows, warnings = mark_job_sprayed(
                job, acres, picked(truck), picked(driver), _sheet_call(spreadsheet_fn), vendors=vendors,
            )
        except ValueError as exc:
            st.error(str(exc))
            return
        except Exception as exc:
            st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
            return
        st.session_state.pop("inventory_spray_job", None)
        st.session_state.pop(acres_key, None)
        if warnings:
            st.session_state["inventory_spray_warning"] = "Saved, and on hand went negative. " + " ".join(warnings)
        saved = f"Marked job {selected} sprayed. {format_quantity(acres)} acres subtracted."
        try:
            after = job_spray_progress(job, load_usage(_sheet_call(spreadsheet_fn)))
        except Exception:
            after = {}
        if after.get("partial"):
            saved += " Partial · " + (after.get("label") or "") + "."
        elif after.get("overage"):
            saved += " " + (after.get("label") or "") + "."
        st.session_state["inventory_spray_saved"] = saved
        st.rerun()


def _normalized_text(quantity, unit):
    gallons = to_gallons(quantity, unit)
    if gallons is not None:
        return format_quantity(gallons) + " gal"
    pounds = to_pounds(quantity, unit)
    if pounds is not None:
        return format_quantity(pounds) + " lb"
    return ""


def _remember_jobs_from_pdf(data, spreadsheet_fn):
    import streamlit as st
    import loading_sheet_pdf

    try:
        parsed = loading_sheet_pdf.parse_loading_sheet_pdf(data)
    except Exception:
        st.error("Could not read that PDF. Use the Loading Sheets download from the batch page.")
        return
    incoming = snapshot_jobs(parsed.get("jobs") or [], parsed.get("batch_number") or "")
    if not incoming:
        st.error("That PDF did not include any Loading Sheet job pages.")
        return
    digest = file_digest(data)
    result = merge_loaded_jobs(st.session_state.get("inventory_pending_jobs"), incoming, digest)
    st.session_state["inventory_pending_jobs"] = result["jobs"]
    st.session_state.pop("inventory_spray_job", None)
    if result["note"]:
        st.session_state["inventory_load_note"] = result["note"]
    if not result["added"]:
        return
    loaded_at = format_timestamp()
    for job in result["added"]:
        job["loaded_at"] = loaded_at
        job["file_hash"] = digest
    batch = parsed.get("batch_number") or result["added"][0].get("batch_number") or ""
    last = {
        "batch_number": batch,
        "loaded_at": loaded_at,
        "file_hash": digest,
        "jobs": [
            {"job_number": job.get("job_number") or "", "grower": job.get("grower") or ""}
            for job in incoming
        ],
    }
    st.session_state["inventory_last_sheet"] = last
    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        save_loaded_jobs(result["added"], spreadsheet, digest, loaded_at, last=last)
    except Exception as exc:
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    if not result["note"]:
        st.session_state["inventory_load_note"] = "Loaded " + str(len(result["added"])) + " jobs from batch " + str(batch) + "."


def _hydrate_loaded_jobs(spreadsheet_fn):
    import streamlit as st

    if st.session_state.get("inventory_jobs_hydrated"):
        return
    st.session_state["inventory_jobs_hydrated"] = True
    try:
        records = load_loaded_records(_sheet_call(spreadsheet_fn))
    except Exception:
        return
    stored = jobs_from_loaded_records(records)
    current = list(st.session_state.get("inventory_pending_jobs") or [])
    if stored or current:
        st.session_state["inventory_pending_jobs"] = merge_loaded_jobs(stored, current).get("jobs") or []
    last = last_sheet_from_records(records)
    if last and not st.session_state.get("inventory_last_sheet"):
        st.session_state["inventory_last_sheet"] = last


def _load_stock(spreadsheet_fn):
    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        return load_deliveries(spreadsheet), load_pickups(spreadsheet)
    except Exception:
        return [], []


def _render_residual(drivers, spreadsheet_fn):
    import streamlit as st

    if st.session_state.get("inventory_pickup_saved"):
        st.success(st.session_state.pop("inventory_pickup_saved"))
    if st.session_state.get("inventory_pickup_warning"):
        st.warning(st.session_state.pop("inventory_pickup_warning"))
    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        deliveries = load_deliveries(spreadsheet)
        usages = load_usage(spreadsheet)
        pickups = load_pickups(spreadsheet)
    except Exception as exc:
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    groups = residual_groups(deliveries, usages, pickups)
    if not groups:
        st.info("No deliveries yet.")
        return
    target = str(st.session_state.get("inventory_pickup_target") or "")
    for group in groups:
        st.subheader(group["vendor"])
        if group["empty"]:
            st.caption(group["vendor"] + " has nothing left.")
            continue
        for product in group["products"]:
            token = canon_name(group["vendor"]) + "|" + canon_name(product["product"])
            st.markdown("**" + product["product"] + "**")
            st.caption(
                "Delivered " + product["delivered"]
                + ". Sprayed " + product["sprayed"]
                + ". Picked up " + product["picked_up"]
                + ". Amount left " + product["amount_left"]
                + ("." if not product["location"] else ". Delivered to " + product["location"] + ".")
                + (" Adjustment." if product.get("adjustment_count") else "")
            )
            if st.button("Picked up", key="inventory_pick_btn_" + token.replace(" ", "_").replace("|", "_"), help=HELP["picked_up"]):
                st.session_state["inventory_pickup_target"] = token
                st.rerun()
            if target == token:
                _pickup_form(product, drivers, spreadsheet_fn)
    st.subheader("Pickup history")
    if not pickups:
        st.caption("No pickups yet.")
        return
    st.dataframe(
        [{
            "Date": record.get("Date") or "",
            "Vendor": record.get("Vendor") or "",
            "Product": record.get("Product") or "",
            "Amount": (record.get("Quantity") or "") + " " + (record.get("Unit") or ""),
            "Initials": record.get("initials") or "",
            "Picked up by": record.get("picked_up_by_name") or "",
            "Released by": record.get("released_by") or "",
        } for record in recent_deliveries(pickups)],
        hide_index=True,
        use_container_width=True,
    )


def _pickup_form(product, drivers, spreadsheet_fn):
    import streamlit as st

    name = st.text_input(
        "Picked up by (name)",
        key="inventory_pickup_name_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"]),
        help=HELP["pickup_name"],
    )
    initials = st.text_input(
        "Initials",
        key="inventory_pickup_initials_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"]),
        max_chars=4,
        help=HELP["pickup_initials"],
    )
    saved_initials = normalize_initials(initials)
    if initials and not saved_initials:
        st.caption("Initials are 2 to 4 letters.")
    amount_key = "inventory_pickup_amount_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"])
    if amount_key not in st.session_state:
        st.session_state[amount_key] = float(product["left_quantity"])
    amount = st.number_input("Amount picked up", min_value=0.0, step=0.25, key=amount_key, help=HELP["pickup_amount"])
    st.caption("Unit: " + product["unit"] + ". Amount left is " + format_quantity(product["left_quantity"]) + " " + product["unit"] + ".")
    date_key = "inventory_pickup_date_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"])
    if date_key not in st.session_state:
        st.session_state[date_key] = pacific_today()
    st.date_input("Date", key=date_key, help=HELP["pickup_date"])
    released = _single_select(
        "Released by (CVH)",
        drivers or [],
        "inventory_pickup_released_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"]),
        HELP["released_by"],
    )
    notes = st.text_area(
        "Notes",
        key="inventory_pickup_notes_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"]),
        help=HELP["pickup_notes"],
    )
    ready = bool(str(name or "").strip()) and bool(saved_initials)
    if st.button(
        "Save",
        key="inventory_pickup_save_" + canon_name(product["vendor"]) + "_" + canon_name(product["product"]),
        type="primary",
        disabled=not ready,
        help=HELP["pickup_save"],
    ):
        if amount <= 0:
            st.error("Enter the amount picked up.")
            return
        over = pickup_exceeds_left(amount, product["left_quantity"])
        record = build_pickup_record(
            product["vendor"], product["product"], amount, product["unit"],
            name, saved_initials,
            released_by=released or "",
            notes=notes,
            entry_date=st.session_state.get(date_key) or pacific_today(),
        )
        try:
            save_pickup(record, _sheet_call(spreadsheet_fn))
        except Exception as exc:
            st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
            return
        st.session_state["inventory_pickup_saved"] = (
            "Saved pickup of " + record["Quantity"] + " " + record["Unit"] + " "
            + record["Product"] + " from " + record["Vendor"] + ". Initials " + record["initials"] + "."
        )
        if over:
            st.session_state["inventory_pickup_warning"] = (
                "That was more than the " + format_quantity(product["left_quantity"]) + " "
                + product["unit"] + " left. It was still saved."
            )
        st.session_state["inventory_pickup_target"] = ""
        st.rerun()


def _prepare_adjust_state():
    """One token per tap. Clear is removed before the delivery buttons are drawn."""
    import streamlit as st

    if st.session_state.get("inventory_adjust_delivery") == CLEAR_CHOICE:
        st.session_state["inventory_adjust_delivery"] = None
    if st.session_state.pop("inventory_adjust_clear_amount", False):
        st.session_state["inventory_adjust_qty"] = 0.0
    if st.session_state.pop("inventory_adjust_rotate_token", False):
        st.session_state["inventory_adjust_submit_token"] = uuid.uuid4().hex
        st.session_state["inventory_adjust_claim"] = ""
    if not st.session_state.get("inventory_adjust_submit_token"):
        st.session_state["inventory_adjust_submit_token"] = uuid.uuid4().hex
    if "inventory_adjust_reason" not in st.session_state:
        st.session_state["inventory_adjust_reason"] = DEFAULT_ADJUST_REASON


def _adjust_source_missing(supplier, product, location, unit):
    missing = []
    if supplier not in SUPPLIERS:
        missing.append("Pick the vendor")
    if not str(product or "").strip() or product in (CLEAR_CHOICE, OTHER_PRODUCT):
        missing.append("Pick a product")
    if location not in LOCATIONS:
        missing.append("Pick where it is")
    if unit not in UNITS:
        missing.append("Pick the unit")
    return missing


def _adjustment_signature(record):
    return "|".join([
        str(record.get("Supplier") or ""),
        canon_name(record.get("Product")),
        str(record.get("Unit") or ""),
        str(record.get("Quantity") or ""),
        str(record.get("Delivered to") or ""),
        str(record.get("Notes") or ""),
    ])


def _save_adjustment(record, deliveries, usages, pickups, spreadsheet, confirm):
    import streamlit as st

    warnings = adjustment_warnings(deliveries, usages, record, pickups)
    signature = _adjustment_signature(record)
    if warnings and not (confirm and st.session_state.get("inventory_adjust_signature") == signature):
        st.session_state["inventory_adjust_warning"] = (
            " ".join(warnings) + " Save again only if on hand should go below zero."
        )
        st.session_state["inventory_adjust_signature"] = signature
        st.rerun()
        return
    token = str(st.session_state.get("inventory_adjust_submit_token") or "")
    if not claim_submission(st.session_state, token, "inventory_adjust_claim", "inventory_adjust_written"):
        st.session_state["inventory_adjust_saved"] = "Adjustment saved"
        st.session_state["inventory_adjust_rotate_token"] = True
        st.rerun()
        return
    try:
        save_deliveries([record], spreadsheet)
    except Exception as exc:
        release_submission(st.session_state, token, "inventory_adjust_claim", "inventory_adjust_written")
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    finish_submission(st.session_state, token, "inventory_adjust_claim", "inventory_adjust_written")
    amount = record.get("Quantity") or ""
    unit = record.get("Unit") or ""
    st.session_state["inventory_adjust_saved"] = (
        "Saved adjustment of " + amount + " " + unit + " " + (record.get("Product") or "") + "."
    )
    st.session_state.pop("inventory_adjust_warning", None)
    st.session_state.pop("inventory_adjust_signature", None)
    st.session_state["inventory_adjust_clear_amount"] = True
    st.session_state["inventory_adjust_rotate_token"] = True
    st.rerun()


def _render_adjust(spreadsheet_fn):
    """Correct a misread ticket. One adjustment row, no new photo."""
    import streamlit as st

    _prepare_adjust_state()
    if st.session_state.get("inventory_adjust_saved"):
        message = st.session_state.pop("inventory_adjust_saved")
        st.success(message)
        st.toast(message)
    if st.session_state.get("inventory_adjust_warning"):
        st.warning(st.session_state.get("inventory_adjust_warning"))
    st.subheader("Adjust / correct")
    st.caption("The original delivery stays. This adds or subtracts when the ticket photo was read wrong. On hand uses the correction.")
    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        deliveries = load_deliveries(spreadsheet)
        usages = load_usage(spreadsheet)
        pickups = load_pickups(spreadsheet)
    except Exception as exc:
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    choices = [record for record in recent_deliveries(deliveries) if not is_adjustment(record) and record.get("Entry ID")]
    labels = {record["Entry ID"]: delivery_choice_label(record) for record in choices}
    selected = None
    if choices:
        choice = st.segmented_control(
            "Delivery to correct",
            list(labels) + [CLEAR_CHOICE],
            format_func=lambda value: "Clear" if value == CLEAR_CHOICE else labels.get(value, value),
            key="inventory_adjust_delivery",
            help=HELP["adjust_delivery"],
            required=False,
            wrap=True,
        )
        if choice not in (None, "", CLEAR_CHOICE):
            selected = next((record for record in choices if record.get("Entry ID") == choice), None)
    else:
        st.info("No deliveries yet. Pick the vendor, product, and where it is.")
    supplier = product = location = unit = ownership = ""
    customer = job_number = batch_number = corrects = ""
    if selected:
        supplier = selected.get("Supplier") or ""
        product = selected.get("Product") or ""
        location = selected.get("Delivered to") or ""
        unit = selected.get("Unit") or ""
        ownership = selected.get("Ownership") or ""
        customer = selected.get("Customer") or ""
        job_number = selected.get("Job #") or ""
        batch_number = selected.get("Batch #") or ""
        corrects = selected.get("Entry ID") or ""
        st.caption("Unit: " + (unit or "—") + ". This adjustment uses that unit.")
    else:
        names = [record.get("Product") or "" for record in deliveries]
        supplier = _single_select("Vendor", SUPPLIERS, "inventory_adjust_supplier", HELP["adjust_vendor"])
        product = _single_select("Product", product_choices(names), "inventory_adjust_product", HELP["adjust_product"])
        if product == OTHER_PRODUCT:
            product = st.text_input("Other product", key="inventory_adjust_other", help=HELP["manual_other"]).strip()
        location = _single_select("Where it is", LOCATIONS, "inventory_adjust_location", HELP["adjust_location"])
        unit = _single_select("Unit", UNITS, "inventory_adjust_unit", HELP["adjust_unit"])
        ownership = _single_select("Ownership", OWNERSHIP, "inventory_adjust_ownership", HELP["ownership"])
    amount_kwargs = {
        "min_value": -100000.0,
        "max_value": 100000.0,
        "step": 0.25,
        "key": "inventory_adjust_qty",
        "help": HELP["adjust_amount"],
    }
    if "inventory_adjust_qty" not in st.session_state:
        amount_kwargs["value"] = 0.0
    amount = st.number_input("Adjustment (+ or -)", **amount_kwargs)
    reason = st.text_input("Reason", key="inventory_adjust_reason", help=HELP["adjust_reason"])
    if st.button("Save adjustment", key="inventory_adjust_save", type="primary", use_container_width=True, help=HELP["adjust_save"]):
        _start_adjustment(
            selected, supplier, product, location, unit, ownership, customer, job_number, batch_number,
            corrects, amount, reason, deliveries, usages, pickups, spreadsheet, confirm=False,
        )
    if st.session_state.get("inventory_adjust_warning") and st.button(
        "Save this adjustment anyway", key="inventory_adjust_anyway", use_container_width=True, help=HELP["adjust_anyway"],
    ):
        _start_adjustment(
            selected, supplier, product, location, unit, ownership, customer, job_number, batch_number,
            corrects, amount, reason, deliveries, usages, pickups, spreadsheet, confirm=True,
        )


def _start_adjustment(
    selected, supplier, product, location, unit, ownership, customer, job_number, batch_number,
    corrects, amount, reason, deliveries, usages, pickups, spreadsheet, confirm,
):
    import streamlit as st

    reason = " ".join(str(reason or "").split())
    if not reason:
        st.error("Enter a short reason.")
        return
    try:
        quantity = Decimal(str(amount))
    except Exception:
        st.error("Enter an amount to add or subtract.")
        return
    if quantity == 0:
        st.error("Enter an amount to add or subtract. Use a minus to subtract.")
        return
    if selected is None:
        supplier = picked(supplier)
        location = picked(location)
        unit = picked(unit)
        ownership = picked(ownership) or ""
        if product in (None, "", CLEAR_CHOICE, OTHER_PRODUCT):
            product = ""
        missing = _adjust_source_missing(supplier, product, location, unit)
        if missing:
            st.error(_pick_message(missing))
            return
    elif picked(unit) not in UNITS and unit not in UNITS:
        st.error("That delivery has no unit to adjust.")
        return
    record = build_adjustment_record(
        supplier, product, quantity, unit, location, ownership,
        customer=customer,
        job_number=job_number,
        batch_number=batch_number,
        reason=reason,
        corrects=corrects,
    )
    _save_adjustment(record, deliveries, usages, pickups, spreadsheet, confirm)


def _render_on_hand(spreadsheet_fn):
    import streamlit as st

    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        deliveries = load_deliveries(spreadsheet)
        usages = load_usage(spreadsheet)
        pickups = load_pickups(spreadsheet)
    except Exception as exc:
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    rows = on_hand(deliveries, usages, pickups)
    st.subheader("On hand")
    st.caption(HELP["on_hand"])
    if not rows:
        st.info("Nothing on hand yet.")
    else:
        st.dataframe(
            [{
                "Vendor": row["vendor"],
                "Product": row["product"],
                "Location": row["location"],
                "On hand": row["summary"],
                "Note": "Adjustment" if row.get("adjustment_count") else "",
            } for row in rows],
            hide_index=True,
            use_container_width=True,
        )
    st.subheader("Recent deliveries")
    st.caption(HELP["recent"])
    recent = recent_deliveries(deliveries)
    if not recent:
        st.caption("No deliveries saved yet.")
        return
    st.dataframe(
        [{
            "Date": record.get("Date") or "",
            "Kind": delivery_kind(record),
            "Supplier": record.get("Supplier") or "",
            "Product": record.get("Product") or "",
            "Quantity": record.get("Quantity") or "",
            "Unit": record.get("Unit") or "",
            "Job #": record.get("Job #") or "",
            "Delivered to": record.get("Delivered to") or "",
            "Received by": record.get("Received by") or "",
        } for record in recent],
        hide_index=True,
        use_container_width=True,
    )
