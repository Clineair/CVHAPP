"""Chemical inventory for FAR 137: deliveries, on-hand totals, and batch-sheet use.

Deliveries and usage are new tabs on the same spreadsheet the app already
opens for FRAT (frat_sheet_id, or frat_sheet_name, otherwise "CVH FRAT Log").
Existing tabs are not changed. The delivery-ticket photo is not uploaded;
only its filename is stored. Receipt Drive upload is a separate Apps Script
and is not used here.
"""

from __future__ import annotations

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
LOCATIONS = ("Heli2", "Heli3", "Heli4", "Shop (891 Prater)")
OWNERSHIP = ("Customer-provided", "CVH-owned")
OTHER_PRODUCT = "Other"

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
    "Acres sprayed",
    "Driver",
    "Status",
    "Source",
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


def format_quantity(value):
    number = Decimal(str(value))
    shown = number.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    text = f"{shown:.3f}".rstrip("0").rstrip(".")
    return text or "0"


def build_delivery_record(
    supplier, product, quantity, unit, delivered_to, ownership,
    customer="", job_number="", batch_number="", received_by="",
    lot_number="", epa_reg="", notes="", ticket_filename="",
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
    }


def build_usage_record(
    product, quantity, unit, truck, batch_number="", job_number="",
    acres_sprayed="", driver="", when=None, source="Job sprayed", status="Active",
):
    when = when or datetime.now(PACIFIC)
    quantity = Decimal(str(quantity))
    gallons = to_gallons(quantity, unit)
    pounds = to_pounds(quantity, unit)
    return {
        "Entry ID": "USE-" + uuid.uuid4().hex[:12],
        "Timestamp": format_timestamp(when),
        "Date": pacific_today(when).isoformat(),
        "Product": product,
        "Quantity": format_quantity(quantity),
        "Unit": unit,
        "Gallons": "" if gallons is None else format_quantity(gallons),
        "Pounds": "" if pounds is None else format_quantity(pounds),
        "Truck": truck,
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
        rows.append({
            "product": product.name,
            "quantity": product.rate_per_acre * acres_d,
            "unit": unit,
            "rate": product.rate_per_acre,
            "rate_unit": product.unit,
        })
    return rows


def spray_usage_rows(job, acres, truck, driver, when=None):
    """Usage rows for one sprayed job. Quantity is rate times acres sprayed."""
    when = when or datetime.now(PACIFIC)
    rows = []
    for item in spray_amounts(job.get("products_text"), acres):
        rows.append(build_usage_record(
            item["product"], item["quantity"], item["unit"], truck,
            batch_number=job.get("batch_number") or "",
            job_number=job.get("job_number") or "",
            acres_sprayed=acres,
            driver=driver,
            when=when,
        ))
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
                "batch_number": str(job.get("batch_number") or batch_number or "").strip(),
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


def pending_jobs(jobs, usages):
    done = sprayed_job_numbers(usages)
    return [job for job in jobs or [] if str(job.get("job_number") or "") not in done]


def last_spray_group(usages):
    """The product rows from the latest active Mark sprayed."""
    active = [record for record in usages or [] if usage_is_active(record)]
    if not active:
        return []
    active.sort(key=lambda record: (record.get("Timestamp") or "", record.get("Entry ID") or ""))
    latest = active[-1]
    stamp = latest.get("Timestamp") or ""
    job_number = latest.get("Job #") or ""
    return [
        record for record in active
        if (record.get("Timestamp") or "") == stamp and (record.get("Job #") or "") == job_number
    ]


def negative_warnings(deliveries, usages, new_rows):
    """Names that would be below zero after new_rows. Customer-provided matches on product name."""
    warnings = []
    for row in on_hand(deliveries, list(usages or []) + list(new_rows or [])):
        short = any(qty < 0 for qty in row["units"].values()) or row["gallons"] < 0 or row["pounds"] < 0
        if short:
            warnings.append(f"{row['product']} at {row['location']} would be {row['summary']}.")
    return warnings


def on_hand(deliveries, usages):
    """Delivered minus used, by product and location.

    Liquids sum to gallons and dry products sum to pounds. jug/case is kept
    as a count and is not converted. Each row also keeps the net of every
    unit that was logged.
    """
    buckets = {}

    def bucket_for(product, location):
        key = (canon_name(product), canon_name(location))
        if key not in buckets:
            buckets[key] = {
                "product": " ".join(str(product or "").split()),
                "location": " ".join(str(location or "").split()),
                "units": {},
                "gallons": Decimal(0),
                "pounds": Decimal(0),
            }
        return buckets[key]

    def apply(product, location, quantity, unit, sign):
        if not product or not location:
            return
        qty = Decimal(str(quantity or "0")) * sign
        if qty == 0:
            return
        entry = bucket_for(product, location)
        unit_name = str(unit or "").strip()
        entry["units"][unit_name] = entry["units"].get(unit_name, Decimal(0)) + qty
        gallons = to_gallons(qty, unit_name)
        pounds = to_pounds(qty, unit_name)
        if gallons is not None:
            entry["gallons"] += gallons
        if pounds is not None:
            entry["pounds"] += pounds

    for record in deliveries or []:
        apply(
            record.get("Product"),
            record.get("Delivered to"),
            record.get("Quantity"),
            record.get("Unit"),
            1,
        )
    for record in usages or []:
        if not usage_is_active(record):
            continue
        apply(
            record.get("Product"),
            record.get("Truck"),
            record.get("Quantity"),
            record.get("Unit"),
            -1,
        )
    rows = []
    for entry in buckets.values():
        entry["units"] = {
            unit: qty for unit, qty in entry["units"].items() if qty != 0
        }
        if not entry["units"] and entry["gallons"] == 0 and entry["pounds"] == 0:
            continue
        entry["summary"] = format_on_hand(entry)
        rows.append(entry)
    rows.sort(key=lambda item: (canon_name(item["product"]), canon_name(item["location"])))
    return rows


def format_on_hand(entry):
    """Unit nets, then the converted gallons or pounds."""
    parts = [f"{format_quantity(qty)} {unit}" for unit, qty in entry["units"].items()]
    entered = ", ".join(parts) if parts else "0"
    converted = []
    if entry["gallons"] != 0:
        converted.append(f"{format_quantity(entry['gallons'])} gal")
    if entry["pounds"] != 0:
        converted.append(f"{format_quantity(entry['pounds'])} lb")
    if not converted:
        return entered
    return entered + " = " + ", ".join(converted)


def recent_deliveries(deliveries, limit=20):
    rows = list(deliveries or [])
    rows.sort(key=lambda record: (record.get("Timestamp") or "", record.get("Entry ID") or ""), reverse=True)
    return rows[:limit]


def _worksheet(spreadsheet, title):
    try:
        return spreadsheet.worksheet(title)
    except Exception as exc:
        if exc.__class__.__name__ == "WorksheetNotFound":
            return None
        raise


def ensure_inventory_worksheet(spreadsheet, title, columns):
    """Create the tab and its header the first time. Leave an existing header alone."""
    ws = _worksheet(spreadsheet, title)
    created = False
    if ws is None:
        ws = spreadsheet.add_worksheet(title=title, rows=500, cols=max(len(columns), 8))
        ws.append_row(list(columns), value_input_option="RAW")
        created = True
        return ws, created
    header = []
    if hasattr(ws, "row_values"):
        header = [str(cell).strip() for cell in (ws.row_values(1) or [])]
    if not any(header):
        ws.append_row(list(columns), value_input_option="RAW")
        created = True
    return ws, created


def _append_record(ws, columns, record):
    ws.append_row([record.get(column, "") for column in columns], value_input_option="RAW")


def save_delivery(record, spreadsheet):
    ws, _created = ensure_inventory_worksheet(spreadsheet, DELIVERIES_SHEET, DELIVERY_COLUMNS)
    _append_record(ws, DELIVERY_COLUMNS, record)
    return record


def save_usage_rows(rows, spreadsheet):
    if not rows:
        return []
    ws, _created = ensure_inventory_worksheet(spreadsheet, USAGE_SHEET, USAGE_COLUMNS)
    for record in rows:
        _append_record(ws, USAGE_COLUMNS, record)
    return list(rows)


def mark_job_sprayed(job, acres, truck, driver, spreadsheet, when=None):
    """Write the spray and return (rows, warnings). Refuses a job that is already active."""
    usages = load_usage(spreadsheet)
    job_number = str(job.get("job_number") or "").strip()
    if job_number in sprayed_job_numbers(usages):
        raise ValueError(f"Job {job_number} is already marked sprayed.")
    rows = spray_usage_rows(job, acres, truck, driver, when=when)
    warnings = negative_warnings(load_deliveries(spreadsheet), usages, rows)
    save_usage_rows(rows, spreadsheet)
    return rows, warnings


def undo_last_spray(spreadsheet):
    """Mark the latest active spray Undone. Returns that group, or None."""
    group = last_spray_group(load_usage(spreadsheet))
    if not group:
        return None
    ws = _worksheet(spreadsheet, USAGE_SHEET)
    if ws is None:
        return None
    values = ws.get_all_values()
    if not values:
        return None
    header = [str(cell).strip() for cell in values[0]]
    if "Status" not in header or "Entry ID" not in header:
        raise RuntimeError("Inventory_Usage is missing Status or Entry ID.")
    status_col = header.index("Status") + 1
    id_index = header.index("Entry ID")
    wanted = {record.get("Entry ID") for record in group}
    for row_number, row in enumerate(values[1:], start=2):
        entry_id = row[id_index] if id_index < len(row) else ""
        if entry_id in wanted:
            ws.update_cell(row_number, status_col, "Undone")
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


def load_deliveries(spreadsheet):
    ws = _worksheet(spreadsheet, DELIVERIES_SHEET)
    if ws is None:
        return []
    return _records_from_values(ws.get_all_values(), DELIVERY_COLUMNS)


def load_usage(spreadsheet):
    ws = _worksheet(spreadsheet, USAGE_SHEET)
    if ws is None:
        return []
    return _records_from_values(ws.get_all_values(), USAGE_COLUMNS)


def render_inventory(drivers, spreadsheet_fn):
    """Log a delivery or show what is on hand. Button rows, no dropdowns."""
    import streamlit as st

    mode = st.segmented_control(
        "Inventory",
        ["Log delivery", "On hand", "Job sprayed"],
        default="Log delivery",
        key="inventory_mode",
        wrap=True,
    )
    if mode == "On hand":
        _render_on_hand(spreadsheet_fn)
        return
    if mode == "Job sprayed":
        _render_job_sprayed(drivers, spreadsheet_fn)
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


def _sheet_message(exc):
    detail = ""
    if exc is not None:
        text = str(exc).strip()
        if text and "private_key" not in text and "token" not in text.casefold():
            detail = " " + text[:240]
    return (
        "Could not open the inventory sheet. Deliveries and usage are stored on the "
        "CVH FRAT Log spreadsheet (the frat_sheet_id secret, or the sheet named "
        "CVH FRAT Log) in new tabs Inventory_Deliveries and Inventory_Usage. "
        "Share that spreadsheet with the service account as Editor if a save fails."
        + detail
    )


def _render_log_form(drivers, spreadsheet_fn):
    import streamlit as st

    if st.session_state.get("inventory_saved"):
        st.success(st.session_state.pop("inventory_saved"))
    extra = list(st.session_state.get("inventory_custom_products") or [])
    try:
        for record in load_deliveries(_sheet_call(spreadsheet_fn)):
            extra.append(record.get("Product") or "")
    except Exception:
        extra = list(st.session_state.get("inventory_custom_products") or [])
    supplier = st.segmented_control(
        "Product delivered from", list(SUPPLIERS), default=None, key="inventory_supplier", wrap=True,
    )
    product = st.segmented_control(
        "Product", product_choices(extra), default=None, key="inventory_product", wrap=True,
    )
    other = ""
    if product == OTHER_PRODUCT:
        other = st.text_input("Other product", key="inventory_product_other")
    quantity = st.number_input("Quantity", min_value=0.0, step=0.25, key="inventory_quantity")
    unit = st.segmented_control("Unit", list(UNITS), default=None, key="inventory_unit", wrap=True)
    delivered_to = st.segmented_control(
        "Delivered to", list(LOCATIONS), default=None, key="inventory_location", wrap=True,
    )
    ownership = st.segmented_control(
        "Ownership", list(OWNERSHIP), default=None, key="inventory_ownership", wrap=True,
    )
    if ownership == "Customer-provided" and supplier in SUPPLIERS:
        st.caption(f"Customer defaults to {supplier} if you leave it blank.")
    if "inventory_date" not in st.session_state:
        st.session_state["inventory_date"] = pacific_today()
    st.date_input("Date", key="inventory_date")
    customer = st.text_input("Customer (optional)", key="inventory_customer")
    job_number = st.text_input("Job # (optional)", key="inventory_job")
    batch_number = st.text_input("Batch # (optional)", key="inventory_batch")
    received_by = st.segmented_control(
        "Received by", list(drivers or []), default=None, key="inventory_received_by", wrap=True,
    )
    lot_number = st.text_input("Lot # (optional)", key="inventory_lot")
    epa_reg = st.text_input("EPA Reg # (optional)", key="inventory_epa")
    notes = st.text_area("Notes", key="inventory_notes")
    ticket = st.file_uploader(
        "Delivery ticket photo (optional)",
        type=["jpg", "jpeg", "png", "heic", "webp"],
        key="inventory_ticket",
    )
    st.caption("The photo name is saved with the delivery. The picture itself is not uploaded to Drive yet.")
    if st.button("Save delivery", key="inventory_save", type="primary", use_container_width=True):
        chosen = other.strip() if product == OTHER_PRODUCT else product
        missing = []
        if supplier not in SUPPLIERS:
            missing.append("who delivered it")
        if not chosen:
            missing.append("a product")
        if quantity <= 0:
            missing.append("a quantity")
        if unit not in UNITS:
            missing.append("a unit")
        if delivered_to not in LOCATIONS:
            missing.append("where it was delivered")
        if ownership not in OWNERSHIP:
            missing.append("who owns it")
        if received_by not in set(drivers or []):
            missing.append("who received it")
        if missing:
            st.error("Choose " + ", ".join(missing) + " before saving.")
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
            entry_date=st.session_state.get("inventory_date") or pacific_today(),
        )
        try:
            save_delivery(record, _sheet_call(spreadsheet_fn))
        except Exception as exc:
            st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
            return
        if product == OTHER_PRODUCT and chosen:
            custom = list(st.session_state.get("inventory_custom_products") or [])
            if canon_name(chosen) not in {canon_name(name) for name in custom}:
                custom.append(chosen)
            st.session_state["inventory_custom_products"] = custom
        st.session_state["inventory_saved"] = (
            f"Saved {record['Quantity']} {record['Unit']} of {record['Product']} "
            f"from {record['Supplier']} to {record['Delivered to']}."
        )
        st.session_state["inventory_quantity"] = 0.0
        st.rerun()


def _render_job_sprayed(drivers, spreadsheet_fn):
    import streamlit as st

    if st.session_state.get("inventory_spray_saved"):
        st.success(st.session_state.pop("inventory_spray_saved"))
    if st.session_state.get("inventory_spray_warning"):
        st.warning(st.session_state.pop("inventory_spray_warning"))
    st.caption("A sprayed job is subtracted from the product that was delivered. Upload the Loading Sheets PDF here, or generate a batch sheet first.")
    upload = st.file_uploader(
        "Upload FPO Loading Sheets PDF",
        type=["pdf"],
        key="inventory_loading_pdf",
    )
    if upload is not None:
        token = (upload.name, getattr(upload, "size", None))
        if st.session_state.get("inventory_pdf_token") != token:
            st.session_state["inventory_pdf_token"] = token
            _remember_jobs_from_pdf(upload.getvalue())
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
            if st.button(f"Undo last spray (job {label})", key="inventory_undo_spray"):
                try:
                    undo_last_spray(_sheet_call(spreadsheet_fn))
                except Exception as exc:
                    st.error(_sheet_message(exc))
                else:
                    st.session_state.pop("inventory_spray_job", None)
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
        if st.button(
            f"{number} — {grower}",
            key="inventory_job_btn_" + number,
            use_container_width=True,
            type="primary" if number == selected else "secondary",
        ):
            st.session_state["inventory_spray_job"] = number
            st.rerun()
    job = next((item for item in waiting if str(item.get("job_number") or "") == selected), None)
    if job is None:
        return
    acres_key = "inventory_spray_acres_" + selected
    if acres_key not in st.session_state:
        try:
            st.session_state[acres_key] = float(job.get("acres") or 0)
        except (TypeError, ValueError):
            st.session_state[acres_key] = 0.0
    acres = st.number_input("Acres sprayed", min_value=0.0, step=0.25, key=acres_key)
    amounts = spray_amounts(job.get("products_text"), acres)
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
    else:
        st.warning("This job has no products with a rate per acre.")
    truck = st.segmented_control(
        "Taken from", list(SPRAY_TRUCKS), default=None, key="inventory_spray_truck", wrap=True,
    )
    driver = st.segmented_control(
        "Driver", list(drivers or []), default=None, key="inventory_spray_driver", wrap=True,
    )
    if st.button("Mark sprayed", key="inventory_mark_sprayed", type="primary", use_container_width=True):
        if acres <= 0:
            st.error("Enter the acres sprayed.")
            return
        if truck not in SPRAY_TRUCKS:
            st.error("Choose the truck the product came from.")
            return
        if driver not in set(drivers or []):
            st.error("Choose the driver.")
            return
        if not amounts:
            st.error("Nothing to subtract for this job.")
            return
        try:
            _rows, warnings = mark_job_sprayed(
                job, acres, truck, driver, _sheet_call(spreadsheet_fn),
            )
        except ValueError as exc:
            st.error(str(exc))
            return
        except Exception as exc:
            st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
            return
        st.session_state.pop("inventory_spray_job", None)
        if warnings:
            st.session_state["inventory_spray_warning"] = "Saved, and on hand went negative. " + " ".join(warnings)
        st.session_state["inventory_spray_saved"] = (
            f"Marked job {selected} sprayed. {format_quantity(acres)} acres subtracted."
        )
        st.rerun()


def _normalized_text(quantity, unit):
    gallons = to_gallons(quantity, unit)
    if gallons is not None:
        return format_quantity(gallons) + " gal"
    pounds = to_pounds(quantity, unit)
    if pounds is not None:
        return format_quantity(pounds) + " lb"
    return ""


def _remember_jobs_from_pdf(data):
    import streamlit as st
    import loading_sheet_pdf

    try:
        parsed = loading_sheet_pdf.parse_loading_sheet_pdf(data)
    except Exception:
        st.error("Could not read that PDF. Use the Loading Sheets download from the batch page.")
        return
    jobs = snapshot_jobs(parsed.get("jobs") or [], parsed.get("batch_number") or "")
    if not jobs:
        st.error("That PDF did not include any Loading Sheet job pages.")
        return
    st.session_state["inventory_pending_jobs"] = jobs
    st.session_state.pop("inventory_spray_job", None)
    st.success(f"Loaded {len(jobs)} jobs from batch {parsed.get('batch_number') or ''}.")


def _render_on_hand(spreadsheet_fn):
    import streamlit as st

    try:
        spreadsheet = _sheet_call(spreadsheet_fn)
        deliveries = load_deliveries(spreadsheet)
        usages = load_usage(spreadsheet)
    except Exception as exc:
        st.error(_sheet_message(exc.__cause__ if isinstance(exc, RuntimeError) and exc.__cause__ else exc))
        return
    rows = on_hand(deliveries, usages)
    st.subheader("On hand")
    if not rows:
        st.info("Nothing on hand yet.")
    else:
        st.dataframe(
            [{
                "Product": row["product"],
                "Location": row["location"],
                "On hand": row["summary"],
            } for row in rows],
            hide_index=True,
            use_container_width=True,
        )
    st.subheader("Recent deliveries")
    recent = recent_deliveries(deliveries)
    if not recent:
        st.caption("No deliveries saved yet.")
        return
    st.dataframe(
        [{
            "Date": record.get("Date") or "",
            "Supplier": record.get("Supplier") or "",
            "Product": record.get("Product") or "",
            "Quantity": record.get("Quantity") or "",
            "Unit": record.get("Unit") or "",
            "Delivered to": record.get("Delivered to") or "",
            "Received by": record.get("Received by") or "",
        } for record in recent],
        hide_index=True,
        use_container_width=True,
    )
