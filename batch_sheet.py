"""Batch Sheet math and the approved mix-sheet layout.

Ron's load rules live here, separate from the Flight Plan Online client.
Nothing in this module talks to FPO except through the Streamlit panel,
which only calls the read-only client.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
from html import escape
from pathlib import Path

import acreblitz_client
import fpo_client
import loading_sheet_pdf

TRUCKS = {
    "Heli2": {"batch_tank_gal": 160, "pull_gal": 20, "max_loads_per_batch": 8},
    "Heli3": {"batch_tank_gal": 200, "pull_gal": 25, "max_loads_per_batch": 8},
    "Heli4": {"batch_tank_gal": 200, "pull_gal": 20, "max_loads_per_batch": 10},
}
DRIVE_NAMES = ("Heli2", "Heli3", "Heli4")
DRIVER_REQUIRED_PROMPT = "Select a driver before generating the batch sheet."

# Per-aircraft hopper limit for one load. Unknown tails use the default.
AIRCRAFT_MAX_LOAD_GAL = {"N893PC": 64}
DEFAULT_MAX_LOAD_GAL = 64
# Washington Bulb, same products and rates: N893PC carries 65 gal, and the
# pooled acres are planned at 5 GPA. Other aircraft keep their normal max load.
WA_BULB_GPA = Decimal(5)
WA_BULB_N893PC_MAX_LOAD = 65
WA_BULB_LABEL_PREFIX = "Combined — Washington Bulb"

# Confirmed REIs. Panoramic 2 SL is left out on purpose: 4 h is not confirmed,
# so the form leaves that product blank and editable.
KNOWN_REI_HOURS = {
    "patriot": 4,
    "stinger": 12,
    "prowl h2o": 24,
}
KNOWN_REI_ORDER = ("patriot", "stinger", "prowl h2o")

COMPLIANCE_OMIT = "Not checked / omit"
COMPLIANCE_COMPLIANT = "Compliant (Federal Label & ESA/PULA)"
COMPLIANCE_LIMITS = "Limits apply — see notes"
COMPLIANCE_NONE_ON_RECORD = acreblitz_client.NONE_FOUND_WORDING
COMPLIANCE_UNKNOWN = acreblitz_client.UNKNOWN_WORDING
COMPLIANCE_STATUS_OPTIONS = (
    COMPLIANCE_OMIT,
    COMPLIANCE_COMPLIANT,
    COMPLIANCE_LIMITS,
    COMPLIANCE_NONE_ON_RECORD,
    COMPLIANCE_UNKNOWN,
)
COMPLIANCE_ESA_DEFAULT = "No active PULA restrictions"
COMPLIANCE_SOURCE_DEFAULT = "Federal EPA Label & ESA/PULA"
COMPLIANCE_SOURCE_ACREBLITZ = "AcreBlitz ESA/PULA check"
_COMPLIANCE_OMIT_STATUSES = {
    "",
    "omit",
    "not checked",
    "not checked / omit",
}

ADJUVANT_NAMES = ("interlock", "preference", "crosshair", "whetstone")
ADJUVANT_HINTS = ("surfactant", "drift agent", "drift control", "adjuvant", "spreader", "sticker")

FL_OZ_PER_GALLON = Decimal(128)
_LIQUID_TO_FLOZ = {
    "floz": Decimal(1),
    "pint": Decimal(16),
    "quart": Decimal(32),
    "gallon": FL_OZ_PER_GALLON,
}
_DRY_TO_OZ = {
    "ounce": Decimal(1),
    "lb": Decimal(16),
}
_UNIT_ALIASES = {
    "floz": "floz",
    "flozs": "floz",
    "fl oz": "floz",
    "fl ozs": "floz",
    "fluid oz": "floz",
    "fluid ounce": "floz",
    "fluid ounces": "floz",
    "ounce": "ounce",
    "ounces": "ounce",
    "oz": "ounce",
    "dry oz": "ounce",
    "pint": "pint",
    "pints": "pint",
    "pt": "pint",
    "pts": "pint",
    "quart": "quart",
    "quarts": "quart",
    "qt": "quart",
    "qts": "quart",
    "gallon": "gallon",
    "gallons": "gallon",
    "gal": "gallon",
    "gals": "gallon",
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
}

SHEET_CSS = """@page { size: letter landscape; margin: 0.15in 0.25in; }
body { font-family: Arial Narrow, Arial, Helvetica, sans-serif; color: #111; margin: 0; font-size: 10pt; line-height: 1.00; }
.hd { display: flex; align-items: center; border-bottom: 2px solid #1f3a68; padding-bottom: 2px; margin-bottom: 3px; }
.hd img { height: 28px; margin-right: 8px; }
.hd .n { font-size: 15pt; font-weight: bold; color: #1f3a68; }
.meta { font-size: 13pt; margin: 0; font-weight: bold; display: inline-block; margin-right: 24px; }
table.jobs { border-collapse: collapse; width: 100%; margin: 2px 0 3px; font-size: 11pt; }
table.jobs th, table.jobs td { border: 1px solid #555; padding: 0 2px; text-align: center; vertical-align: middle; }
table.jobs th { background: #e8e8e8; font-weight: bold; font-size: 10.5pt; }
table.jobs td:nth-child(2), table.jobs th:nth-child(2),
table.jobs td:nth-child(5), table.jobs th:nth-child(5) { text-align: left; }
.b { font-weight: bold; }
h2 { font-size: 12pt; margin: 2px 0 0; border-bottom: 1.5px solid #333; padding-bottom: 0; }
table.mix { border-collapse: collapse; width: 100%; margin-bottom: 1px; font-size: 9.5pt; }
table.mix th, table.mix td { border: 1px solid #888; padding: 0 2px; text-align: center; }
table.mix th { background: #e8e8e8; font-weight: bold; line-height: 1.05; }
table.mix .rate { font-weight: normal; font-size: 8pt; white-space: nowrap; }
table.mix td:first-child, table.mix th:first-child { text-align: left; }
table.mix tr.total td { font-weight: bold; background: #f4f4f4; }
.mix, .load, .rei, .note, .alert { margin: 1px 0; }
.alert { font-weight: bold; }
.comments { border: 1px solid #555; margin: 3px 0; padding: 1px 6px 2px; }
.comments .title { font-weight: bold; }
.comments ul { margin: 1px 0 1px 16px; padding: 0; }
.comments li { margin: 2px 0; }
.compliance { border-top: 1px solid #1f3a68; margin: 1px 0 0; padding: 1px 0 0; font-size: 9.5pt; line-height: 1.05; }
.foot { margin-top: 1px; }"""

SHEET_FOOTER = """<div class="foot">
<div class="note"><b>Mixtruck site:</b> clear of obstructions to flight path. Position mixtruck level (≤ 6°, 9:1). Mixtruck platform tipped downslope is better than tipped back.</div>
<div class="note"><b>RECONNAISSANCE – EVERY SITE, EVERY TIME FOR FIRST LANDING.</b></div>
</div>"""

PATRIOT_DRY_NOTE = "Patriot is a dry WDG — amounts are weight ounces, not fluid ounces."
_PRODUCT_RE = re.compile(
    r"^(?P<name>.+?)\s*\(\s*(?P<rate>\d+(?:\.\d+)?)\s*(?P<unit>[A-Za-z][A-Za-z.\s]*?)\s*\)\s*$"
)


@dataclass
class Product:
    name: str
    rate_per_acre: Decimal
    unit: str
    kind: str
    base_per_acre: Decimal | None
    adjuvant: bool
    rei_hours: Decimal | None = None


@dataclass
class ComplianceInfo:
    status: str = ""
    date_checked: str = ""
    esa_pula: str = ""
    note: str = ""
    source: str = COMPLIANCE_SOURCE_DEFAULT


@dataclass
class JobInput:
    job_number: str
    customer: str
    acres: Decimal
    gpa: Decimal
    products: list[Product] = field(default_factory=list)
    crop: str = ""
    pest: str = ""
    fields: list[str] = field(default_factory=list)
    note: str = ""
    days_to_harvest: str = ""
    application_window: str = ""

    @property
    def fields_text(self):
        return ", ".join(self.fields)


@dataclass
class BatchPortion:
    label: str
    loads: int
    gallons: int
    half_text: str
    amounts: list[str]
    fit_note: str = ""


@dataclass
class JobPlan:
    loads: int
    acres_text: str
    acres_per_load_text: str
    gal_per_load: int
    gal_per_acre_text: str
    split: list[int]
    phrase: str
    loads_per_batch_text: str
    top_off: int
    pull_gal: int
    ordered: list[Product]
    batches: list[BatchPortion]
    heading_inner: str
    mixing_body: str
    load_html: str
    rei_html: str
    warnings: list[str]
    acres: Decimal = Decimal(0)


def pilot_menu_batch_sheet(aircraft, far_part, opened=False):
    """Same gate as BNSF: an aircraft is chosen and the operation is FAR 137."""
    visible = bool(str(aircraft or "").strip()) and str(far_part or "").strip() == "Part 137"
    return {"button": visible, "pages": visible and bool(opened)}


def max_load_for(registration):
    tail = tail_number(registration)
    return AIRCRAFT_MAX_LOAD_GAL.get(tail, DEFAULT_MAX_LOAD_GAL)


def is_washington_bulb(name):
    """True when the grower or customer is Washington Bulb Co."""
    text = " ".join(str(name or "").casefold().split())
    return "washington bulb" in text or "wa bulb" in text


def _rate_signature(job):
    keys = []
    for product in job.products or []:
        keys.append((
            " ".join(product.name.casefold().split()),
            D(product.rate_per_acre),
            normalize_unit(product.unit),
        ))
    return (D(job.gpa), tuple(sorted(keys)))


def same_product_rates(jobs):
    """True when every job lists the same products, rates, and GPA."""
    if not jobs:
        return False
    first = _rate_signature(jobs[0])
    return all(_rate_signature(job) == first for job in jobs[1:])


def washington_bulb_combined(jobs):
    """True when every job is Washington Bulb and the products, rates, and GPA match."""
    if not jobs:
        return False
    if not all(is_washington_bulb(job.customer) for job in jobs):
        return False
    return same_product_rates(jobs)


def max_load_for_batch(registration, jobs, override=None):
    """65 gal on N893PC when the whole batch is one Washington Bulb pool. Otherwise 64.

    A pilot override replaces that default for every job and pool on the sheet.
    """
    custom = parse_max_load_override(override)
    if custom is not None:
        return custom
    if washington_bulb_combined(jobs) and tail_number(registration) == "N893PC":
        return WA_BULB_N893PC_MAX_LOAD
    return max_load_for(registration)


def parse_max_load_override(value):
    """Blank means use the aircraft default. Malformed text raises a plain-English error."""
    text = str(value or "").strip()
    if not text:
        return None
    number = parse_number(text, "Max load")
    if number <= 0:
        raise ValueError("Max load must be greater than zero.")
    if number != number.to_integral_value():
        raise ValueError("Max load must be a whole number of gallons.")
    return int(number)


def placeholder_max_load(registration, jobs):
    """Default cap shown beside the override box, including the Washington Bulb 65 gal rule."""
    names = []
    for job in jobs or []:
        if isinstance(job, dict):
            names.append(job.get("display_name") or job.get("grower") or job.get("customer") or job.get("name"))
        else:
            names.append(getattr(job, "customer", ""))
    if names and all(is_washington_bulb(name) for name in names) and tail_number(registration) == "N893PC":
        return WA_BULB_N893PC_MAX_LOAD
    return max_load_for(registration)


def _same_or_join(values):
    items = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in items:
            items.append(text)
    return " / ".join(items)


def rate_groups(jobs):
    """Jobs that share products, rates, and GPA, in the order the first one appears."""
    order = []
    buckets = {}
    for job in jobs or []:
        signature = _rate_signature(job)
        if signature not in buckets:
            buckets[signature] = []
            order.append(signature)
        buckets[signature].append(job)
    return [buckets[signature] for signature in order]


def _pool_this_group(group, jobs):
    """Two or more matching jobs pool. A batch that is only one Washington Bulb job still uses that rule."""
    if len(group) >= 2:
        return True
    return len(jobs) == 1 and bool(group) and is_washington_bulb(group[0].customer)


def _group_is_washington_bulb(group):
    return bool(group) and all(is_washington_bulb(job.customer) for job in group)


def pooled_job(jobs, gpa, customer):
    """One stand-in job whose acres are the sum and whose products are the shared list."""
    notes = []
    for job in jobs:
        text = (job.note or "").strip()
        if text and text not in notes:
            notes.append(text)
    return JobInput(
        job_number="Combined",
        customer=customer,
        acres=sum((D(job.acres) for job in jobs), Decimal(0)),
        gpa=D(gpa),
        products=list(jobs[0].products),
        crop=_same_or_join(job.crop for job in jobs),
        pest=_same_or_join(job.pest for job in jobs),
        fields=[],
        note=" ".join(notes),
        days_to_harvest=_same_or_join(job.days_to_harvest for job in jobs),
        application_window=_same_or_join(job.application_window for job in jobs),
    )


def pooled_washington_bulb_job(jobs):
    """Washington Bulb pool: summed acres, planned at 5 GPA."""
    return pooled_job(jobs, WA_BULB_GPA, "Washington Bulb Co.")


GENERAL_POOL_LABEL_PREFIX = "Combined — same products and rates"


def pool_row_label(washington_bulb, gpa, max_load_gal):
    """Combined-row label: GPA pool and aircraft max load, already in the table."""
    gpa_text = format_acres(gpa)
    prefix = WA_BULB_LABEL_PREFIX if washington_bulb else GENERAL_POOL_LABEL_PREFIX
    return f"{prefix} ({gpa_text} GPA pool, {int(max_load_gal)} gal max)"


@dataclass
class SheetBlock:
    jobs: list
    plan: JobPlan
    pooled: bool
    label: str
    note: str


def _pool_note(plan, tail, max_load, washington_bulb, gpa):
    load_word = "load" if plan.loads == 1 else "loads"
    detail = (
        f"{tail} max load {max_load} gal. "
        f"{plan.loads} {load_word}, {plan.acres_per_load_text} acres/load, "
        f"{plan.gal_per_load} gal/load, {plan.gal_per_acre_text} gal/acre. {plan.phrase}."
    )
    if washington_bulb:
        return (
            "Washington Bulb: same products and rates, so all acres are one pool at 5 GPA. "
            + detail
        )
    return (
        "Same products and rates, so these jobs are one pool at "
        f"{format_acres(gpa)} GPA. " + detail
    )


def plan_sheet_blocks(jobs, mixtruck, aircraft, max_load_override=None):
    """One block per pool, plus one block per job that does not match any other job.

    A pool uses the shared GPA and the aircraft's normal max load. A pool whose
    jobs are all Washington Bulb uses 5 GPA, and 65 gal on N893PC. A pilot
    override replaces that cap for every block on the sheet.
    """
    blocks = []
    dry_said = False
    tail = tail_number(aircraft) or "Aircraft"
    override = parse_max_load_override(max_load_override)
    normal_max = override if override is not None else max_load_for(aircraft)
    for group in rate_groups(jobs):
        pooled = _pool_this_group(group, jobs)
        washington = pooled and _group_is_washington_bulb(group)
        if pooled:
            gpa = WA_BULB_GPA if washington else group[0].gpa
            if override is not None:
                max_load = override
            else:
                max_load = WA_BULB_N893PC_MAX_LOAD if washington and tail == "N893PC" else normal_max
            customer = "Washington Bulb Co." if washington else _same_or_join(job.customer for job in group)
            synthetic = pooled_job(group, gpa, customer or "Combined")
            plan, dry_said = plan_job(synthetic, mixtruck, max_load, dry_said)
            label = pool_row_label(washington, gpa, max_load)
            note = _pool_note(plan, tail, max_load, washington, gpa)
            blocks.append(SheetBlock(list(group), plan, True, label, note))
        else:
            plan, dry_said = plan_job(group[0], mixtruck, normal_max, dry_said)
            blocks.append(SheetBlock(list(group), plan, False, "", ""))
    return blocks


def pooling_note(jobs, mixtruck, aircraft, max_load_override=None):
    """Screen note for every pool on this batch. Empty when nothing is pooled."""
    return " ".join(
        block.note
        for block in plan_sheet_blocks(jobs, mixtruck, aircraft, max_load_override)
        if block.note
    )


def washington_bulb_note(jobs, mixtruck, aircraft, max_load_override=None):
    """Note for a batch that is entirely one Washington Bulb pool. Empty otherwise."""
    if not washington_bulb_combined(jobs):
        return ""
    return pooling_note(jobs, mixtruck, aircraft, max_load_override)


def tail_number(registration):
    text = str(registration or "").strip().upper()
    match = re.search(r"\bN[0-9A-Z]+\b", text)
    return match.group(0) if match else text


def truck_for(name):
    try:
        spec = TRUCKS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown mixtruck {name}.") from exc
    return spec


def D(value):
    if isinstance(value, Decimal):
        return value
    return parse_number(value, "This value")


def parse_number(value, label="This value"):
    """Read a form number. Blank or malformed text raises a plain-English ValueError."""
    if isinstance(value, Decimal):
        return value
    text = str(value if value is not None else "").strip().replace(",", "")
    name = str(label or "This value").strip() or "This value"
    if not text:
        raise ValueError(f"Enter {name}.")
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a number.") from exc


def user_error_text(exc):
    """Never show a raw Decimal ConversionSyntax warning on the Batch Sheet form."""
    text = str(exc or "").strip()
    if (
        not text
        or "ConversionSyntax" in text
        or "InvalidOperation" in text
        or text.startswith("[<class ")
    ):
        return "Enter a valid number for acres, GPA, rate, or REI."
    return text


def plan_loads(acres, gpa, max_load_gal, pull_gal, max_loads_per_batch):
    """Equal loads, fewest that stay within the aircraft max, then even batches."""
    acres_d = D(acres)
    gpa_d = D(gpa)
    if acres_d <= 0 or gpa_d <= 0:
        raise ValueError("Acres and GPA must be greater than zero.")
    if D(max_load_gal) <= 0 or int(pull_gal) <= 0 or int(max_loads_per_batch) <= 0:
        raise ValueError("Truck and aircraft limits must be greater than zero.")
    needed = acres_d * gpa_d / D(max_load_gal)
    loads = _ceil_number(needed)
    if loads < 1:
        loads = 1
    acres_per_load = acres_d / D(loads)
    acres_per_load_text = format_acres(acres_per_load)
    gal_per_load = round_half_up_int(acres_d * gpa_d / D(loads))
    gal_per_acre_text = format_fixed(D(gal_per_load) / D(acres_per_load_text), 2)
    batch_count = _ceil_number(D(loads) / D(max_loads_per_batch))
    if batch_count < 1:
        batch_count = 1
    split = even_split(loads, batch_count)
    return {
        "loads": loads,
        "acres_text": format_acres(acres_d),
        "acres_per_load": acres_per_load,
        "acres_per_load_text": acres_per_load_text,
        "gal_per_load": gal_per_load,
        "gal_per_acre_text": gal_per_acre_text,
        "split": split,
        "phrase": batch_phrase(split),
        "loads_per_batch_text": loads_per_batch_text(split),
        "top_off": gal_per_load - int(pull_gal),
        "pull_gal": int(pull_gal),
        "batch_gallons": [count * int(pull_gal) for count in split],
    }


def even_split(total, parts):
    """Spread loads across batches. Earlier batches take the extra load."""
    total = int(total)
    parts = int(parts)
    if parts <= 1:
        return [total]
    base, extra = divmod(total, parts)
    return [base + 1] * extra + [base] * (parts - extra)


def batch_phrase(split):
    """'1 batch total, 6 loads per batch', or '2 batches: 8 + 6 loads' when uneven."""
    count = len(split)
    if count == 1:
        return f"1 batch total, {_loads_phrase(split[0])} per batch"
    if len(set(split)) == 1:
        word = "batch" if count == 1 else "batches"
        return f"{count} {word} total, {_loads_phrase(split[0])} per batch"
    word = "batch" if count == 1 else "batches"
    return f"{count} {word}: {' + '.join(str(item) for item in split)} loads"


def loads_per_batch_text(split):
    if len(set(split)) == 1:
        return str(split[0])
    return " + ".join(str(item) for item in split)


def batch_row_label(split, index):
    if len(split) == 1:
        return "1 batch"
    count = split[index]
    load_word = "load" if count == 1 else "loads"
    return f"Batch {index + 1} ({count} {load_word})"


def format_acres(value):
    """Two decimals, then drop trailing zeros. 15.1666 → 15.17, 14 → 14."""
    shown = D(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    text = f"{shown:.2f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_fixed(value, places):
    quant = Decimal("1").scaleb(-places)
    shown = D(value).quantize(quant, rounding=ROUND_HALF_UP)
    return f"{shown:.{places}f}"


def format_gallons_number(value):
    shown = D(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if shown == shown.to_integral_value():
        return str(int(shown))
    return f"{shown:.1f}"


def format_dry_oz(amount):
    shown = D(amount).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{shown:.1f} oz"


def format_dry_total(amount):
    """Dry ounces, or pounds plus leftover ounces once the total reaches 1 lb."""
    shown = D(amount).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if shown < 16:
        return format_dry_oz(shown)
    pounds = int(shown // 16)
    remainder = shown - (Decimal(pounds) * Decimal(16))
    if remainder == remainder.to_integral_value():
        rem_text = str(int(remainder))
    else:
        rem_text = f"{remainder:.1f}"
    return f"{pounds} lb {rem_text} oz"


def product_job_amount(product, acres):
    """Full-job amount for one product, in the same units as the mix table."""
    if product is None or product.base_per_acre is None:
        return "—"
    total = D(product.base_per_acre) * D(acres)
    if product.kind == "dry":
        return format_dry_oz(total)
    return format_fluid_ounces(total)


def job_product_total_summary(products, acres):
    """Liquid and dry totals kept separate. Empty when no product has an amount."""
    liquid = Decimal(0)
    dry = Decimal(0)
    has_liquid = False
    has_dry = False
    for product in products or []:
        if product.base_per_acre is None:
            continue
        amount = D(product.base_per_acre) * D(acres)
        if product.kind == "dry":
            dry += amount
            has_dry = True
        else:
            liquid += amount
            has_liquid = True
    parts = []
    if has_liquid:
        parts.append("Liquid " + format_fluid_ounces(liquid))
    if has_dry:
        parts.append("Dry " + format_dry_total(dry))
    return " · ".join(parts)


def format_fluid_ounces(total_floz):
    """Whole gallons plus leftover fluid ounces.

    Leftover ounces stay in 0–127. A remainder rounds to the nearest ounce,
    and 128 leftover ounces roll into the next gallon. Ounces are not rounded
    up into a gallon any earlier than that.
    """
    total = D(total_floz)
    if total < 0:
        total = Decimal(0)
    gallons = int(total // FL_OZ_PER_GALLON)
    remainder = total - (Decimal(gallons) * FL_OZ_PER_GALLON)
    ounces = int(remainder.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if ounces >= 128:
        gallons += ounces // 128
        ounces = ounces % 128
    return f"{gallons} gal {ounces} oz"


def format_hours(hours):
    number = D(hours)
    if number == number.to_integral_value():
        shown = str(int(number))
        whole = int(number)
    else:
        shown = format_gallons_number(number)
        whole = None
    unit = "hour" if whole == 1 else "hours"
    return f"{shown} {unit}"


def round_half_up_int(value):
    return int(D(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def normalize_unit(unit):
    text = unit.casefold().replace(".", " ")
    text = " ".join(text.split())
    return _UNIT_ALIASES.get(text, text)


def is_interlock(name):
    compact = re.sub(r"[\s\-]+", "", str(name or "").casefold())
    return "interlock" in compact


def is_adjuvant_name(name):
    key = " ".join(str(name or "").casefold().replace("-", " ").split())
    compact = key.replace(" ", "")
    if any(item.replace(" ", "") in compact for item in ADJUVANT_NAMES):
        return True
    return any(hint in key for hint in ADJUVANT_HINTS)


def known_rei_hours(name):
    key = " ".join(str(name or "").casefold().split())
    if key in KNOWN_REI_HOURS:
        return KNOWN_REI_HOURS[key]
    for known, hours in KNOWN_REI_HOURS.items():
        if key.startswith(known):
            return hours
    return None


def parse_products(text):
    """Parse 'Name (rate unit); Name (rate unit)' into products. Unknown rates stay editable."""
    products = []
    for part in re.split(r"\s*;\s*", str(text or "").strip()):
        if not part.strip():
            continue
        products.append(parse_product_piece(part.strip()))
    return products


def parse_product_piece(piece):
    match = _PRODUCT_RE.match(piece.strip())
    if not match:
        return Product(
            name=piece.strip(),
            rate_per_acre=Decimal(0),
            unit="",
            kind="unknown",
            base_per_acre=None,
            adjuvant=is_adjuvant_name(piece),
            rei_hours=None,
        )
    return product_from_rate(match.group("name").strip(), match.group("rate"), match.group("unit").strip())


def product_from_rate(name, rate, unit, rei_hours=None):
    canonical = normalize_unit(unit)
    rate_d = parse_number(rate, f"{name} rate")
    kind = "unknown"
    base = None
    if canonical in _LIQUID_TO_FLOZ:
        kind = "liquid"
        base = rate_d * _LIQUID_TO_FLOZ[canonical]
    elif canonical in _DRY_TO_OZ:
        kind = "dry"
        base = rate_d * _DRY_TO_OZ[canonical]
    adjuvant = is_adjuvant_name(name)
    if rei_hours is None and not adjuvant:
        known = known_rei_hours(name)
        rei = Decimal(known) if known is not None else None
    elif rei_hours is None or str(rei_hours).strip() == "":
        rei = None
    else:
        rei = parse_number(rei_hours, f"{name} REI hours")
    if adjuvant:
        rei = None
    return Product(
        name=" ".join(str(name).split()),
        rate_per_acre=rate_d,
        unit=" ".join(str(unit).split()),
        kind=kind,
        base_per_acre=base,
        adjuvant=adjuvant,
        rei_hours=rei,
    )


def mix_order(products):
    """Dry, then liquids, then adjuvants. InterLock is last and marked LAST."""
    dry, liquids, adjuvants, last = [], [], [], []
    for product in products:
        if is_interlock(product.name):
            last.append(product)
        elif product.adjuvant:
            adjuvants.append(product)
        elif product.kind == "dry":
            dry.append(product)
        else:
            liquids.append(product)
    return dry + liquids + adjuvants + last


def plan_job(job, truck_name, max_load_gal, dry_note_already=False):
    truck = truck_for(truck_name)
    loads = plan_loads(
        job.acres,
        job.gpa,
        max_load_gal,
        truck["pull_gal"],
        truck["max_loads_per_batch"],
    )
    ordered = mix_order(job.products)
    batches = []
    for index, count in enumerate(loads["split"]):
        gallons = count * truck["pull_gal"]
        amounts = [_amount_text(product, job.acres, loads["loads"], count) for product in ordered]
        batches.append(BatchPortion(
            label=batch_row_label(loads["split"], index),
            loads=count,
            gallons=gallons,
            half_text=format_gallons_number(D(gallons) / 2),
            amounts=amounts,
            fit_note=_fit_note(
                ordered, job.acres, loads["loads"], count, gallons,
                label=batch_row_label(loads["split"], index) if len(loads["split"]) > 1 else "",
            ),
        ))
    dry_note, dry_note_already = _dry_note(ordered, dry_note_already)
    warnings = []
    if loads["top_off"] < 0:
        warnings.append("Gal/load is below the mixtruck pull. Check GPA and acres before mixing.")
    for portion in batches:
        if portion.gallons > truck["batch_tank_gal"]:
            warnings.append(
                f"{portion.label} is {portion.gallons} gal, over the {truck['batch_tank_gal']} gal batch tank."
            )
    customer = job.customer
    plan = JobPlan(
        loads=loads["loads"],
        acres_text=loads["acres_text"],
        acres_per_load_text=loads["acres_per_load_text"],
        gal_per_load=loads["gal_per_load"],
        gal_per_acre_text=loads["gal_per_acre_text"],
        split=loads["split"],
        phrase=loads["phrase"],
        loads_per_batch_text=loads["loads_per_batch_text"],
        top_off=loads["top_off"],
        pull_gal=loads["pull_gal"],
        ordered=ordered,
        batches=batches,
        heading_inner=_heading_inner(job, customer, loads["phrase"]),
        mixing_body=_mixing_body(ordered, batches, dry_note),
        load_html=_load_html(loads),
        rei_html=_rei_html(ordered, job),
        warnings=warnings,
        acres=D(job.acres),
    )
    return plan, dry_note_already


def today_checked_text(today=None):
    """Customer-facing date, such as Dec 24, 2026."""
    from datetime import date as date_cls
    day = today or date_cls.today()
    return f"{day.strftime('%b')} {day.day}, {day.year}"


def normalize_compliance(compliance):
    """Return ComplianceInfo when the sheet should print a Compliance block.

    Blank, omitted, or 'Not checked / omit' leaves the sheet unchanged.
    """
    if compliance is None:
        return None
    if isinstance(compliance, ComplianceInfo):
        data = {
            "status": compliance.status,
            "date_checked": compliance.date_checked,
            "esa_pula": compliance.esa_pula,
            "note": compliance.note,
            "source": compliance.source,
        }
    elif isinstance(compliance, dict):
        data = compliance
    else:
        return None
    status = " ".join(str(data.get("status") or "").split())
    if status.casefold() in _COMPLIANCE_OMIT_STATUSES:
        return None
    date_checked = " ".join(str(data.get("date_checked") or "").split())
    esa_pula = " ".join(str(data.get("esa_pula") or "").split())
    note = _clean_note(data.get("note") or "")
    source = " ".join(str(data.get("source") or "").split()) or COMPLIANCE_SOURCE_DEFAULT
    return ComplianceInfo(
        status=status,
        date_checked=date_checked,
        esa_pula=esa_pula,
        note=note,
        source=source,
    )


def compliance_from_session(state):
    """Read the optional Compliance widgets. Omit keeps the printed sheet clean."""
    state = state or {}
    return normalize_compliance({
        "status": state.get("batch_sheet_compliance_status") or COMPLIANCE_OMIT,
        "date_checked": state.get("batch_sheet_compliance_date") or "",
        "esa_pula": state.get("batch_sheet_compliance_esa") or "",
        "note": state.get("batch_sheet_compliance_note") or "",
        "source": state.get("batch_sheet_compliance_source") or COMPLIANCE_SOURCE_DEFAULT,
    })


def render_batch_sheet_html(mixtruck, aircraft, batch_number, jobs, logo_src="flaglogo.png", driver="", revised_at="", max_load_override=None, compliance=None):
    """Approved one-page mix sheet. logo_src '' omits the image."""
    tail = tail_number(aircraft)
    override = parse_max_load_override(max_load_override)
    blocks = plan_sheet_blocks(jobs, mixtruck, aircraft, override)
    title = f"Mixtruck {mixtruck} — {tail} — Batch {batch_number}"
    lines = [
        "<!doctype html>",
        "<html>",
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{escape(title)}</title>",
        "<style>",
        SHEET_CSS,
        "</style>",
        "</head>",
        "<body>",
        '<div class="hd">',
    ]
    if logo_src:
        lines.append(f'  <img src="{logo_src}" alt="">')
    lines.extend([
        '  <div class="n">Central Valley Helicopters</div>',
        f'  <div class="meta" style="margin-left:40px">Mixtruck: {escape(str(mixtruck))}</div>',
        f'  <div class="meta">Aircraft: {escape(tail)}</div>',
    ])
    driver_name = str(driver or "").strip()
    if driver_name:
        lines.append(f'  <div class="meta">Driver: {escape(driver_name)}</div>')
    revised = str(revised_at or "").strip()
    if revised:
        lines.append(f'  <div class="alert">Revised {escape(revised)}</div>')
    if override is not None and not any(block.pooled for block in blocks):
        lines.append(f'  <div class="meta">Max load: {override} gal</div>')
    lines.extend([
        "</div>",
    ])
    lines.extend([
        _jobs_table(blocks),
        "",
    ])
    sections = [_job_section(block) for block in blocks]
    if sections:
        lines.append("\n\n".join(sections))
        lines.append("")
    compliance_html = _compliance_html(compliance)
    if compliance_html:
        lines.append(compliance_html)
        lines.append("")
    lines.extend([SHEET_FOOTER, "</body>", "</html>"])
    return "\n".join(lines) + "\n"


def html_to_pdf(html):
    """Landscape letter PDF from the sheet HTML. Raises if WeasyPrint cannot run."""
    from weasyprint import HTML
    return HTML(string=html).write_pdf()


def bundled_logo_src():
    """Data URI for flaglogo.png, or '' when the file is not beside this module."""
    path = Path(__file__).resolve().parent / "flaglogo.png"
    if not path.is_file():
        return ""
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return "data:image/png;base64," + payload


def jobs_from_manual_rows(rows):
    """Turn pasted or uploaded rows into the same job dicts the FPO path uses."""
    jobs = []
    for row in rows or []:
        data = {str(key).strip().casefold(): value for key, value in (row or {}).items()}
        job_number = _manual_text(data, "job #", "job", "job number")
        acres = _manual_text(data, "acres", "total acres")
        if not job_number and not acres:
            continue
        jobs.append({
            "job_number": job_number,
            "customer": _manual_text(data, "customer", "customers"),
            "grower": _manual_text(data, "grower", "growers"),
            "display_name": _manual_text(data, "grower", "growers") or _manual_text(data, "customer", "customers"),
            "crop": _manual_text(data, "crop"),
            "pest": _manual_text(data, "pest", "target", "target pest"),
            "fields_text": _manual_text(data, "fields", "field", "field #", "field(s)"),
            "acres": acres,
            "gpa": _manual_text(data, "gpa"),
            "products_text": _manual_text(data, "products", "product(s)"),
            "note": _manual_text(data, "note", "notes", "comments"),
            "days_to_harvest": _manual_text(data, "days to harvest", "days"),
            "application_window": _manual_text(data, "application window", "app window", "app. window"),
        })
    return jobs


def job_input_from_form(data):
    """Build a JobInput from the strings the pilot left in the form."""
    products = []
    for raw in data.get("products") or []:
        rei = raw.get("rei_hours")
        product = product_from_rate(raw["name"], raw["rate"], raw["unit"], rei_hours=rei)
        products.append(product)
    fields = fpo_client.parse_fields(data.get("fields_text") or "")
    return JobInput(
        job_number=str(data.get("job_number") or "").strip(),
        customer=str(data.get("customer") or "").strip(),
        acres=parse_number(data.get("acres"), "acres"),
        gpa=parse_number(data.get("gpa"), "GPA"),
        products=products,
        crop=str(data.get("crop") or "").strip(),
        pest=str(data.get("pest") or "").strip(),
        fields=fields,
        note=str(data.get("note") or "").strip(),
        days_to_harvest=str(data.get("days_to_harvest") or "").strip(),
        application_window=str(data.get("application_window") or "").strip(),
    )


def drive_summary(drive_name, registration):
    """One line under the drive buttons: tank, pull, loads, and aircraft max."""
    truck = truck_for(drive_name)
    max_load = max_load_for(registration)
    return (
        f"{drive_name}: batch tank {truck['batch_tank_gal']} gal, "
        f"pull {truck['pull_gal']} gal/load, "
        f"up to {truck['max_loads_per_batch']} loads per batch. "
        f"Aircraft max load {max_load} gal."
    )


# Page chrome. Clearing a batch must not reset the mixtruck, the driver, or close the page.
_BATCH_CLEAR_KEEP = ("batch_sheet_drive", "batch_sheet_driver", "batch_sheet_uploader_gen")


def batch_uploader_key(state, kind):
    """Uploader widget key. The generation changes when the batch is cleared."""
    gen = int((state or {}).get("batch_sheet_uploader_gen") or 0)
    return f"batch_sheet_{kind}_{gen}"


def clear_batch_state(state):
    """Drop the loaded batch, its sheet, and the form widgets. Leave the page open."""
    gen = int(state.get("batch_sheet_uploader_gen") or 0) + 1
    keep = set(_BATCH_CLEAR_KEEP)
    for key in list(state.keys()):
        if not isinstance(key, str) or key in keep:
            continue
        if key.startswith("batch_sheet_") or key.startswith("bs_") or key in ("fpo_session", "inventory_pending_jobs"):
            state.pop(key, None)
    state["batch_sheet_uploader_gen"] = gen
    state["batch_sheet_just_cleared"] = True


def render_batch_sheet_panel(drive_name, registration, driver="", spreadsheet_fn=None, secrets=None):
    """Pilot panel: Loading Sheets PDF first, then the editable mix form."""
    import streamlit as st

    if st.session_state.pop("batch_sheet_just_cleared", False):
        st.success("Batch cleared")
        st.toast("Batch cleared")
    upload_col, clear_col = st.columns([3, 1], vertical_alignment="bottom")
    with upload_col:
        upload = st.file_uploader(
            "Upload FPO Loading Sheets PDF",
            type=["pdf"],
            key=batch_uploader_key(st.session_state, "loading_pdf"),
        )
    with clear_col:
        if st.session_state.get("batch_sheet_jobs"):
            if st.button("Clear batch", key="batch_sheet_clear", use_container_width=True):
                clear_batch_state(st.session_state)
                st.rerun()
    st.caption("In FPO open the batch, tap Loading Sheets, then upload that PDF here.")
    if upload is not None:
        token = (upload.name, getattr(upload, "size", None))
        if st.session_state.get("batch_sheet_pdf_token") != token:
            st.session_state["batch_sheet_pdf_token"] = token
            _apply_loading_sheet_pdf(upload.getvalue())
    for warning in st.session_state.get("batch_sheet_pdf_warnings") or []:
        st.warning(warning)
    if st.button("Try FPO sign-in", key="batch_sheet_try_fpo"):
        for key in (
            "batch_sheet_fetch_done",
            "batch_sheet_batches",
            "batch_sheet_fpo_error",
            "batch_sheet_blocked",
            "batch_sheet_cookies",
            "fpo_session",
        ):
            st.session_state.pop(key, None)
        st.session_state["batch_sheet_fpo_requested"] = True
        st.rerun()
    if st.session_state.get("batch_sheet_fpo_requested"):
        if not st.session_state.get("batch_sheet_fetch_done"):
            _load_fpo_batches()
        error = st.session_state.get("batch_sheet_fpo_error") or ""
        blocked = bool(st.session_state.get("batch_sheet_blocked"))
        if blocked:
            st.error("FPO blocked the app's sign-in")
        elif error:
            st.error(error)
        elif st.session_state.get("batch_sheet_batches") is not None:
            _show_batch_list()
            _load_batch_controls()
    with st.expander("Enter a batch by hand"):
        _manual_entry()
    if st.button("Saved Batch Sheets", key="batch_sheet_open_saved", use_container_width=True):
        st.session_state.current_mode = "Saved Batch Sheets"
        st.rerun()
    if st.session_state.get("batch_sheet_jobs"):
        _job_forms(drive_name, registration, driver, spreadsheet_fn=spreadsheet_fn, secrets=secrets)
    else:
        _acreblitz_section(secrets=secrets)
        _compliance_form()


def _apply_loading_sheet_pdf(data):
    import streamlit as st
    try:
        parsed = loading_sheet_pdf.parse_loading_sheet_pdf(data)
    except Exception:
        st.session_state["batch_sheet_pdf_warnings"] = [
            "Could not read that PDF. Use the Loading Sheets download from the batch page."
        ]
        return
    if not parsed.get("jobs"):
        st.session_state["batch_sheet_pdf_warnings"] = [
            "That PDF did not include any Loading Sheet job pages."
        ]
        return
    st.session_state["batch_sheet_pdf_warnings"] = list(parsed.get("warnings") or [])
    _store_jobs(parsed["jobs"], parsed.get("batch_number") or "")
    _remember_inventory_jobs(parsed["jobs"], parsed.get("batch_number") or "")
    st.rerun()


def _load_fpo_batches():
    import streamlit as st

    st.session_state["batch_sheet_blocked"] = False
    st.session_state["batch_sheet_fpo_error"] = ""
    try:
        username, password = fpo_client.credentials_from_mapping(_secrets_mapping())
    except fpo_client.FpoCredentialsMissing as exc:
        # Remember this attempt so a later rerun does not sign in by itself.
        # Try FPO sign-in clears the flag and reads Secrets again.
        st.session_state["batch_sheet_fpo_error"] = str(exc)
        st.session_state["batch_sheet_fetch_done"] = True
        return
    st.session_state["batch_sheet_fetch_done"] = True
    try:
        session = _session_from_state()
        if _session_has_login(session):
            try:
                batches = fpo_client.fetch_batches(session)
            except fpo_client.FpoLoginFailed:
                session = fpo_client.login(username, password, session=fpo_client.FpoSession())
                _remember_session(session)
                batches = fpo_client.fetch_batches(session)
        else:
            session = fpo_client.login(username, password, session=session)
            _remember_session(session)
            batches = fpo_client.fetch_batches(session)
    except fpo_client.FpoBlocked:
        st.session_state["batch_sheet_blocked"] = True
        st.session_state["batch_sheet_fpo_error"] = "FPO blocked the app's sign-in"
        st.session_state["batch_sheet_cookies"] = {}
        st.session_state.pop("fpo_session", None)
        return
    except fpo_client.FpoError as exc:
        st.session_state["batch_sheet_fpo_error"] = str(exc)
        return
    st.session_state["batch_sheet_batches"] = batches


def requests_cookie_dict(session):
    try:
        return session.cookies.get_dict()
    except Exception:
        return {}


def _secrets_mapping():
    """st.secrets, re-read from disk. A saved miss must not hide a later edit."""
    import streamlit as st
    try:
        secrets = st.secrets
    except Exception as exc:
        raise fpo_client.FpoCredentialsMissing() from exc
    reset = getattr(secrets, "_reset", None)
    if callable(reset):
        try:
            reset()
        except Exception:
            pass
    return secrets


def _remember_session(session):
    import streamlit as st
    st.session_state["fpo_session"] = session
    st.session_state["batch_sheet_cookies"] = requests_cookie_dict(session)


def _session_has_login(session):
    import streamlit as st
    # An empty cookie jar is still an object, so don't use it as a boolean.
    try:
        signed_in = len(session.cookies) > 0
    except Exception:
        signed_in = False
    if st.session_state.get("fpo_session") is session and signed_in:
        return True
    return bool(st.session_state.get("batch_sheet_cookies"))


def _session_from_state():
    import streamlit as st
    existing = st.session_state.get("fpo_session")
    if isinstance(existing, fpo_client.FpoSession):
        return existing
    session = fpo_client.FpoSession()
    cookies = st.session_state.get("batch_sheet_cookies") or {}
    if cookies:
        session.cookies.update(cookies)
    st.session_state["fpo_session"] = session
    return session


def _show_batch_list():
    import streamlit as st
    batches = st.session_state.get("batch_sheet_batches") or []
    show_all = st.toggle("Show billed and paid", key="batch_sheet_show_all")
    visible = batches if show_all else [batch for batch in batches if not batch.get("closed")]
    st.caption(f"{len(visible)} batch{'es' if len(visible) != 1 else ''} shown.")
    st.dataframe(
        [{
            "Number": batch.get("number") or "",
            "Schedule Date": batch.get("schedule_date") or "",
            "Status": batch.get("status") or "",
            "Pilot": batch.get("pilot") or "",
            "Total Acres": batch.get("total_acres") or "",
            "Customers": batch.get("customers") or "",
            "Products": batch.get("products") or "",
        } for batch in visible],
        hide_index=True,
        use_container_width=True,
    )


def _load_batch_controls():
    import streamlit as st
    number = st.text_input("Batch #", key="batch_sheet_number")
    if st.button("Load batch", key="batch_sheet_load"):
        match = fpo_client.find_batch(st.session_state.get("batch_sheet_batches") or [], number)
        if match is None:
            st.error(f"Batch {number.strip() or '(blank)'} is not in the list.")
            return
        if not match.get("internal_id"):
            st.error("That batch has no FPO link to open.")
            return
        try:
            session = _session_from_state()
            detail = fpo_client.fetch_batch(session, match["internal_id"])
            jobs = []
            for job in detail["jobs"]:
                extra = fpo_client.fetch_job_detail(session, job["job_number"])
                jobs.append(_job_dict_from_fpo(job, extra))
        except fpo_client.FpoBlocked:
            st.session_state["batch_sheet_blocked"] = True
            st.session_state["batch_sheet_fpo_error"] = "FPO blocked the app's sign-in"
            st.session_state["batch_sheet_cookies"] = {}
            st.session_state.pop("fpo_session", None)
            st.rerun()
            return
        except fpo_client.FpoError as exc:
            st.error(str(exc))
            return
        _store_jobs(jobs, match.get("number") or number)
        st.rerun()


def _job_dict_from_fpo(job, detail):
    grower = (job.get("grower") or "").strip()
    customer = (job.get("customer") or "").strip()
    return {
        "job_number": job.get("job_number") or "",
        "customer": customer,
        "grower": grower,
        "display_name": grower or customer,
        "crop": (detail or {}).get("crop") or "",
        "pest": (detail or {}).get("pest") or "",
        "fields_text": job.get("fields_text") or ", ".join(job.get("fields") or []),
        "acres": job.get("acres") or "",
        "gpa": job.get("gpa") or "",
        "products_text": job.get("products_text") or "",
        "note": (detail or {}).get("comments") or "",
        "days_to_harvest": "",
        "application_window": (detail or {}).get("application_window") or "",
    }


def _store_jobs(jobs, batch_number):
    import streamlit as st
    st.session_state["batch_sheet_jobs"] = jobs
    st.session_state["batch_sheet_active_number"] = str(batch_number).strip()
    st.session_state["batch_sheet_form_number"] = str(batch_number).strip()
    st.session_state["batch_sheet_show_output"] = False


def _manual_entry():
    import streamlit as st
    st.caption("Paste from a spreadsheet into the table, or upload a CSV. Products look like Patriot (0.1 ounces); Stinger (10.549 flozs).")
    upload = st.file_uploader(
        "Upload a CSV", type=["csv", "txt"], key=batch_uploader_key(st.session_state, "upload"),
    )
    if upload is not None:
        token = (upload.name, getattr(upload, "size", None))
        if st.session_state.get("batch_sheet_upload_token") != token:
            st.session_state["batch_sheet_upload_token"] = token
            st.session_state["batch_sheet_manual_seed"] = _frame_from_upload(upload)
    seed = st.session_state.get("batch_sheet_manual_seed")
    if seed is None:
        seed = [_blank_manual_row()]
    editor_key = "batch_sheet_manual_editor_" + str(st.session_state.get("batch_sheet_upload_token") or "blank")
    edited = st.data_editor(seed, num_rows="dynamic", key=editor_key, use_container_width=True)
    batch_number = st.text_input("Batch # for the hand-entered rows", key="batch_sheet_manual_number")
    if st.button("Use this batch", key="batch_sheet_use_manual"):
        rows = edited.to_dict("records") if hasattr(edited, "to_dict") else list(edited)
        jobs = jobs_from_manual_rows(rows)
        if not jobs:
            st.error("Enter at least one job row.")
            return
        _store_jobs(jobs, batch_number)
        st.rerun()


def _remember_inventory_jobs(jobs, batch_number):
    import streamlit as st
    import inventory

    st.session_state["inventory_pending_jobs"] = inventory.snapshot_jobs(jobs, batch_number)


def _blank_manual_row():
    return {
        "Job #": "",
        "Grower": "",
        "Customer": "",
        "Crop": "",
        "Pest": "",
        "Fields": "",
        "Acres": "",
        "GPA": "",
        "Products": "",
        "Note": "",
        "Days to harvest": "",
        "Application window": "",
    }


def _frame_from_upload(upload):
    import pandas as pd
    upload.seek(0)
    frame = pd.read_csv(upload)
    return frame


def load_pdf_open():
    """pdf_open from this process, reloaded when a deploy left the old module cached.

    Streamlit Cloud can rerun batch_sheet.py from the new file while sys.modules
    still holds the pdf_open that was imported before pdf_matches_jobs existed.
    Calling the missing name crashes the page. Reload reads the file on disk.
    """
    import importlib
    import pdf_open

    needed = ("pdf_matches_jobs", "show_sheet_pdf")
    if all(hasattr(pdf_open, name) for name in needed):
        return pdf_open
    try:
        pdf_open = importlib.reload(pdf_open)
    except Exception:
        return pdf_open
    return pdf_open


def sheet_pdf_ok(module, pdf_bytes, specs):
    """Whether to offer the file. A checker that cannot run does not hide it."""
    if not pdf_bytes:
        return False
    check = getattr(module, "pdf_matches_jobs", None)
    if not callable(check):
        return True
    try:
        return bool(check(pdf_bytes, specs))
    except Exception:
        return True


def _job_forms(drive_name, registration, driver="", spreadsheet_fn=None, secrets=None):
    import streamlit as st
    jobs = st.session_state.get("batch_sheet_jobs") or []
    active = st.session_state.get("batch_sheet_active_number") or ""
    if "batch_sheet_form_number" not in st.session_state:
        st.session_state["batch_sheet_form_number"] = active
    st.text_input("Batch # on the sheet", key="batch_sheet_form_number")
    _init_widget("batch_sheet_max_load", "")
    override_text = str(st.session_state.get("batch_sheet_max_load") or "")
    default_max = placeholder_max_load(registration, jobs)
    preview_max = default_max
    override_error = ""
    try:
        custom_max = parse_max_load_override(override_text)
        if custom_max is not None:
            preview_max = custom_max
    except ValueError as exc:
        override_error = user_error_text(exc)
    ready = []
    for index, job in enumerate(jobs):
        form = _one_job_form(index, job, drive_name, registration, preview_max)
        if form is not None:
            ready.append(form)
    if len(ready) == len(jobs) and jobs:
        try:
            specs_for_note = [job_input_from_form(item) for item in ready]
            if not override_error:
                default_max = max_load_for_batch(registration, specs_for_note)
            note = pooling_note(
                specs_for_note, drive_name, registration, override_text if not override_error else None,
            )
        except (ValueError, ArithmeticError, InvalidOperation):
            note = ""
        if note:
            st.info(note)
    _acreblitz_section(secrets=secrets)
    _compliance_form()
    max_col, generate_col = st.columns([2, 1], vertical_alignment="bottom")
    with max_col:
        st.text_input(
            "Max load (gal)",
            key="batch_sheet_max_load",
            placeholder=f"Default: {default_max} gal (override for DA)",
            help=f"Default: {default_max} gal (override for DA)",
        )
    with generate_col:
        generate_clicked = st.button("Generate batch sheet", key="batch_sheet_generate", use_container_width=True)
    if override_error:
        st.warning(override_error)
    if generate_clicked:
        st.session_state["batch_sheet_show_output"] = True
    if not st.session_state.get("batch_sheet_show_output"):
        return
    driver_name = str(driver or "").strip()
    if not driver_name:
        st.error(DRIVER_REQUIRED_PROMPT)
        return
    if len(ready) != len(jobs):
        st.error("Fix the job rows above before generating the sheet.")
        return
    try:
        specs = [job_input_from_form(item) for item in ready]
        if not specs:
            raise ValueError("Load a batch before generating the sheet.")
        logo = bundled_logo_src()
        if override_error:
            return
        parse_max_load_override(st.session_state.get("batch_sheet_max_load"))
        html = render_batch_sheet_html(
            drive_name,
            registration,
            st.session_state.get("batch_sheet_form_number") or active or "batch",
            specs,
            logo_src=logo,
            driver=driver_name,
            max_load_override=st.session_state.get("batch_sheet_max_load"),
            compliance=compliance_from_session(st.session_state),
        )
    except (ValueError, ArithmeticError, InvalidOperation) as exc:
        st.error(user_error_text(exc))
        return
    batch_label = st.session_state.get("batch_sheet_form_number") or active or "batch"
    _remember_inventory_jobs(specs, batch_label)
    tail = tail_number(registration)
    safe_batch = re.sub(r"[^A-Za-z0-9._-]+", "_", str(batch_label)).strip("_") or "batch"
    file_stem = f"Mixtruck_{drive_name}_{tail}_Batch_{safe_batch}"
    st.session_state["batch_sheet_last_html"] = html
    st.session_state["batch_sheet_last_name"] = file_stem
    st.components.v1.html(html, height=720, scrolling=True)
    pdf_open = load_pdf_open()
    pdf_error = ""
    pdf_bytes = b""
    try:
        pdf_bytes = html_to_pdf(html)
    except Exception as exc:
        pdf_error = exc.__class__.__name__
    # A data: URL paints a white page in Chrome and Safari even when these
    # bytes are a full sheet. Offer the file only when the jobs are on the page.
    # A hot reload can leave pdf_open stale; that must not take the page down.
    offered = False
    try:
        if sheet_pdf_ok(pdf_open, pdf_bytes, specs):
            st.session_state["batch_sheet_last_pdf"] = pdf_bytes
            show = getattr(pdf_open, "show_sheet_pdf", None)
            if callable(show):
                show(
                    pdf_bytes, file_stem + ".pdf", key="batch_sheet_pdf", home=True, home_key="batch_sheet_home",
                )
            else:
                _download_sheet_pdf(pdf_bytes, file_stem)
            offered = True
    except Exception:
        if pdf_bytes:
            st.session_state["batch_sheet_last_pdf"] = pdf_bytes
            _download_sheet_pdf(pdf_bytes, file_stem)
            offered = True
    if not offered:
        st.session_state.pop("batch_sheet_last_pdf", None)
        if pdf_bytes:
            st.error("The PDF came out blank, so it was not offered. Generate the sheet again.")
        else:
            st.warning(f"PDF could not be built ({pdf_error}). Download the HTML instead.")
    st.download_button(
        "Download HTML",
        data=html.encode("utf-8"),
        file_name=file_stem + ".html",
        mime="text/html",
        key="batch_sheet_html",
    )
    if generate_clicked:
        _persist_generated_sheet(
            html,
            st.session_state.get("batch_sheet_last_pdf") or b"",
            batch_label=batch_label,
            mixtruck=drive_name,
            aircraft=registration,
            driver=driver_name,
            jobs=specs,
            file_stem=file_stem,
            spreadsheet_fn=spreadsheet_fn,
            secrets=secrets,
        )


def _persist_generated_sheet(
    html, pdf_bytes, *, batch_label, mixtruck, aircraft, driver, jobs, file_stem,
    spreadsheet_fn=None, secrets=None,
):
    """Save the generated sheet. A storage failure must not hide the download."""
    import streamlit as st

    if spreadsheet_fn is None and secrets is None:
        return
    spreadsheet = None
    try:
        if spreadsheet_fn is not None:
            spreadsheet = spreadsheet_fn()
    except Exception:
        spreadsheet = None
    drive = None
    try:
        import saved_batch_sheets
        drive = saved_batch_sheets.try_open_drive_folder(secrets=secrets, create=True)
        _record, warning = saved_batch_sheets.try_save_generated_sheet(
            spreadsheet,
            html,
            pdf_bytes or b"",
            batch_number=batch_label,
            mixtruck=mixtruck,
            aircraft=aircraft,
            driver=driver,
            jobs=jobs,
            compliance=compliance_from_session(st.session_state),
            file_stem=file_stem,
            drive=drive,
        )
    except Exception:
        warning = "The batch sheet was generated, but it could not be saved to Saved Batch Sheets. Download it now. You can try generating again later."
    if warning:
        st.warning(warning)


def _download_sheet_pdf(pdf_bytes, file_stem):
    """Save the PDF bytes when the sheet viewer itself is missing from a stale import."""
    import streamlit as st

    st.download_button(
        "Download PDF",
        data=pdf_bytes or b"",
        file_name=file_stem + ".pdf",
        mime="application/pdf",
        key="batch_sheet_pdf",
        use_container_width=True,
        on_click="ignore",
    )
    st.caption("Saves the PDF file. Open it from your downloads.")


def _one_job_form(index, job, drive_name, registration, max_load_gal=None):
    import streamlit as st
    job_number = str(job.get("job_number") or index)
    prefix = f"bs_{st.session_state.get('batch_sheet_active_number') or 'hand'}_{job_number}"
    title = job.get("display_name") or job.get("grower") or job.get("customer") or "Job"
    with st.expander(f"Job {job_number} — {title}", expanded=True):
        _init_widget(f"{prefix}_name", job.get("display_name") or job.get("grower") or job.get("customer") or "")
        _init_widget(f"{prefix}_fields", job.get("fields_text") or "")
        _init_widget(f"{prefix}_acres", str(job.get("acres") or ""))
        _init_widget(f"{prefix}_gpa", str(job.get("gpa") or ""))
        _init_widget(f"{prefix}_crop", job.get("crop") or "")
        _init_widget(f"{prefix}_pest", job.get("pest") or "")
        _init_widget(f"{prefix}_days", job.get("days_to_harvest") or "")
        _init_widget(f"{prefix}_window", job.get("application_window") or "")
        _init_widget(f"{prefix}_note", job.get("note") or "")
        if job.get("customer") and job.get("grower") and job["customer"] != job["grower"]:
            st.caption(f"FPO customer: {job['customer']}")
        name = st.text_input("Grower", key=f"{prefix}_name")
        fields = st.text_input("Fields", key=f"{prefix}_fields")
        acres = st.text_input("Acres", key=f"{prefix}_acres")
        gpa = st.text_input("GPA", key=f"{prefix}_gpa")
        crop = st.text_input("Crop", key=f"{prefix}_crop")
        pest = st.text_input("Pest", key=f"{prefix}_pest")
        products = parse_products(job.get("products_text") or "")
        product_rows = []
        form_ok = True
        if not products and (job.get("products_text") or "").strip():
            st.warning("Could not read the products text. Edit it and use the hand-entered batch again.")
            form_ok = False
        for product_index, product in enumerate(products):
            rate_key = f"{prefix}_rate_{product_index}"
            _init_widget(rate_key, _rate_text(product.rate_per_acre) if product.unit else "")
            unit_label = product.unit or "unit unknown"
            rate = st.text_input(f"{product.name} rate per acre ({unit_label})", key=rate_key)
            rei_value = ""
            if not product.adjuvant:
                rei_key = f"{prefix}_rei_{product_index}"
                preset = "" if product.rei_hours is None else format_hours(product.rei_hours).split()[0]
                _init_widget(rei_key, preset)
                rei_value = st.text_input(f"{product.name} REI (hours)", key=rei_key)
                if not preset:
                    st.caption(f"{product.name} has no stored REI. Enter hours, or leave blank.")
            else:
                st.caption(f"{product.name} is an adjuvant (no REI).")
            if product.kind == "unknown":
                st.warning(f"Could not read the unit for {product.name}.")
                form_ok = False
            product_rows.append({
                "name": product.name,
                "rate": rate,
                "unit": product.unit,
                "rei_hours": None if product.adjuvant else rei_value,
            })
        days = st.text_input("Days to harvest", key=f"{prefix}_days")
        window = st.text_input("Application window", key=f"{prefix}_window")
        note = st.text_area("Note (optional)", key=f"{prefix}_note")
        try:
            preview = job_input_from_form({
                "job_number": job_number,
                "customer": name,
                "acres": acres,
                "gpa": gpa,
                "products": [row for row in product_rows if row["unit"]],
                "crop": crop,
                "pest": pest,
                "fields_text": fields,
                "note": note,
                "days_to_harvest": days,
                "application_window": window,
            })
            planned, _said = plan_job(
                preview,
                drive_name,
                max_load_gal if max_load_gal is not None else max_load_for(registration),
            )
            st.caption(
                f"{planned.loads} loads, {planned.acres_per_load_text} ac/load, "
                f"{planned.gal_per_load} gal/load, {planned.gal_per_acre_text} gal/acre, "
                f"{planned.phrase}. Top off {planned.top_off} gal. "
                + ", ".join(f"{portion.label} {portion.gallons} gal" for portion in planned.batches)
            )
            for warning in planned.warnings:
                st.warning(warning)
        except (ValueError, ArithmeticError, InvalidOperation) as exc:
            st.warning(user_error_text(exc))
            form_ok = False
        if not form_ok:
            return None
        return {
            "job_number": job_number,
            "customer": name,
            "acres": acres,
            "gpa": gpa,
            "products": product_rows,
            "crop": crop,
            "pest": pest,
            "fields_text": fields,
            "note": note,
            "days_to_harvest": days,
            "application_window": window,
        }


def products_from_batch_jobs(jobs):
    """Unique product names and any EPA numbers already on the loaded jobs."""
    names = []
    seen_names = set()
    epa_numbers = []
    seen_epa = set()
    for job in jobs or []:
        texts = []
        products = []
        if isinstance(job, dict):
            texts.append(job.get("products_text") or "")
            products = parse_products(job.get("products_text") or "")
            extra = job.get("products") or []
            if extra and not products:
                products = extra
        else:
            products = list(getattr(job, "products", None) or [])
            texts.append(getattr(job, "products_text", "") or "")
        for product in products:
            name = product.name if hasattr(product, "name") else str((product or {}).get("name") or product or "")
            name = " ".join(str(name).split())
            key = name.casefold()
            if name and key not in seen_names:
                seen_names.add(key)
                names.append(name)
            texts.append(name)
        for text in texts:
            for number in acreblitz_client.extract_epa_numbers(text):
                key = number.casefold()
                if key not in seen_epa:
                    seen_epa.add(key)
                    epa_numbers.append(number)
    return names, epa_numbers


def apply_acreblitz_result_to_state(state, result):
    """Fill the existing Compliance widgets from an AcreBlitz check.

    none_found and unknown never become the manual Compliant status.
    """
    fields = acreblitz_client.sheet_fields_from_result(result)
    state["batch_sheet_compliance_status"] = fields["status"]
    state["batch_sheet_compliance_date"] = fields["date_checked"]
    state["batch_sheet_compliance_esa"] = fields["esa_pula"]
    state["batch_sheet_compliance_note"] = fields["note"]
    state["batch_sheet_compliance_source"] = fields["source"]
    state["batch_sheet_acreblitz_result"] = result
    return fields


def _acreblitz_api_key(secrets=None):
    mapping = secrets
    if mapping is None:
        try:
            mapping = _secrets_mapping()
        except Exception:
            mapping = None
    return acreblitz_client.api_key_from_sources(secrets=mapping)


def _seed_acreblitz_fields(jobs):
    import streamlit as st

    names, epa_numbers = products_from_batch_jobs(jobs)
    fingerprint = tuple(names), tuple(epa_numbers)
    if st.session_state.get("batch_sheet_acreblitz_job_fingerprint") != fingerprint:
        st.session_state["batch_sheet_acreblitz_job_fingerprint"] = fingerprint
        st.session_state["batch_sheet_acreblitz_products"] = names
        if epa_numbers and not str(st.session_state.get("batch_sheet_acreblitz_epa") or "").strip():
            st.session_state["batch_sheet_acreblitz_epa"] = ", ".join(epa_numbers)
    _init_widget("batch_sheet_acreblitz_epa", ", ".join(epa_numbers))
    _init_widget("batch_sheet_acreblitz_lat", "")
    _init_widget("batch_sheet_acreblitz_lon", "")
    _init_widget("batch_sheet_acreblitz_distance", str(acreblitz_client.DEFAULT_DISTANCE_M))
    _init_widget("batch_sheet_acreblitz_boundary", "")
    _init_widget("batch_sheet_acreblitz_location_note", "")
    return names


def _acreblitz_section(secrets=None):
    """Mobile-friendly AcreBlitz lookup and aerial compliance check."""
    import streamlit as st

    jobs = st.session_state.get("batch_sheet_jobs") or []
    pending_epa = st.session_state.pop("batch_sheet_acreblitz_epa_pending", None)
    if pending_epa is not None:
        st.session_state["batch_sheet_acreblitz_epa"] = pending_epa
    names = _seed_acreblitz_fields(jobs)
    st.markdown("**AcreBlitz Compliance Check**")
    st.caption(
        "Federal pesticide label and ESA/PULA check for aerial application. "
        "This reports what AcreBlitz has on record. It does not say a field is clear to spray."
    )
    st.caption(acreblitz_client.LABEL_REMINDER)
    api_key = _acreblitz_api_key(secrets)
    if not api_key:
        st.info(acreblitz_client.MISSING_KEY_NOTE)
    if names:
        st.caption("Loaded products: " + ", ".join(names))
    else:
        st.caption("No batch is loaded. Type product names or EPA numbers to check a field on its own.")
    st.text_area(
        "EPA registration numbers",
        key="batch_sheet_acreblitz_epa",
        placeholder="59639-262, 100-1703",
        help="One to 10 EPA numbers. Distributor numbers keep the third part, such as 100-816-55467.",
    )
    lookup_disabled = not api_key
    if st.button(
        "Look up EPA numbers",
        key="batch_sheet_acreblitz_lookup",
        use_container_width=True,
        disabled=lookup_disabled,
    ):
        _run_acreblitz_lookup(names, api_key)
    lookup_notes = st.session_state.get("batch_sheet_acreblitz_lookup_notes") or []
    for note in lookup_notes:
        st.caption(note)
    lookup_choices = st.session_state.get("batch_sheet_acreblitz_lookup_choices") or {}
    for product_name, options in lookup_choices.items():
        labels = [
            f"{item.get('name') or 'Unknown'} ({item.get('epa_number')})"
            for item in options
        ]
        choice = st.selectbox(
            f"EPA match for {product_name}",
            labels,
            key="batch_sheet_acreblitz_choice_" + re.sub(r"[^A-Za-z0-9]+", "_", product_name),
        )
        if st.button(f"Use EPA number for {product_name}", key="batch_sheet_acreblitz_use_" + re.sub(r"[^A-Za-z0-9]+", "_", product_name)):
            picked = options[labels.index(choice)]
            current = acreblitz_client.parse_epa_text(st.session_state.get("batch_sheet_acreblitz_epa"))
            epa = str(picked.get("epa_number") or "").strip()
            if epa and epa not in current:
                current.append(epa)
            st.session_state["batch_sheet_acreblitz_epa_pending"] = ", ".join(current)
            st.rerun()
    lat_col, lon_col = st.columns(2)
    with lat_col:
        st.text_input(
            "Latitude",
            key="batch_sheet_acreblitz_lat",
            placeholder="46.9965",
            help="Ellensburg is about 47.00. Central Washington fields are often near 46.6 to 47.1.",
        )
    with lon_col:
        st.text_input(
            "Longitude",
            key="batch_sheet_acreblitz_lon",
            placeholder="-120.5478",
            help="Ellensburg is about -120.55. Use a minus sign for west longitude.",
        )
    st.text_input(
        "County or location note",
        key="batch_sheet_acreblitz_location_note",
        placeholder="Kittitas County, Ellensburg",
        help="Optional reminder for the crew. The check uses the coordinates or boundary.",
    )
    st.text_input(
        "Search distance (meters)",
        key="batch_sheet_acreblitz_distance",
        help="Used with a point. Default 400 m, up to 2500 m. Make sure it covers the whole field.",
    )
    with st.expander("Field boundary GeoJSON (optional)"):
        st.caption("A boundary is better than a point. Coordinates are [longitude, latitude].")
        st.text_area(
            "GeoJSON boundary",
            key="batch_sheet_acreblitz_boundary",
            placeholder='{"type":"Polygon","coordinates":[...]}',
        )
    if st.button(
        "Check AcreBlitz Compliance",
        key="batch_sheet_acreblitz_check",
        type="primary",
        use_container_width=True,
        disabled=lookup_disabled,
    ):
        _run_acreblitz_check(api_key)
    error = st.session_state.get("batch_sheet_acreblitz_error") or ""
    if error:
        st.error(error)
    result = st.session_state.get("batch_sheet_acreblitz_result")
    if result:
        _show_acreblitz_result(result)


def _run_acreblitz_lookup(names, api_key):
    import streamlit as st

    st.session_state["batch_sheet_acreblitz_error"] = ""
    st.session_state["batch_sheet_acreblitz_lookup_notes"] = []
    st.session_state["batch_sheet_acreblitz_lookup_choices"] = {}
    typed = str(st.session_state.get("batch_sheet_acreblitz_epa") or "")
    search_names = list(names or [])
    if not search_names:
        extra = [part.strip() for part in re.split(r"[,;\n]+", typed) if part.strip() and not acreblitz_client.extract_epa_numbers(part)]
        search_names = extra
    if not search_names:
        st.session_state["batch_sheet_acreblitz_error"] = "Load a batch or type a product name to look up."
        return
    found = acreblitz_client.parse_epa_text(typed)
    notes = []
    choices = {}
    try:
        for name in search_names:
            if len(name) < 2:
                notes.append(f"{name}: name is too short to search.")
                continue
            payload = acreblitz_client.search_products(name, api_key=api_key)
            products = payload.get("products") or []
            match = acreblitz_client.best_product_match(name, products)
            if match and match.get("epa_number"):
                epa = str(match["epa_number"])
                if epa not in found:
                    found.append(epa)
                notes.append(f"{name}: {match.get('name') or name} ({epa})")
            elif products:
                choices[name] = products
                notes.append(f"{name}: more than one AcreBlitz match. Pick the EPA number.")
            else:
                notes.append(f"{name}: AcreBlitz has no product on record for that name.")
    except acreblitz_client.AcreBlitzError as exc:
        st.session_state["batch_sheet_acreblitz_error"] = str(exc)
        return
    st.session_state["batch_sheet_acreblitz_epa_pending"] = ", ".join(found)
    st.session_state["batch_sheet_acreblitz_lookup_notes"] = notes
    st.session_state["batch_sheet_acreblitz_lookup_choices"] = choices
    st.rerun()


def _run_acreblitz_check(api_key):
    import streamlit as st

    st.session_state["batch_sheet_acreblitz_error"] = ""
    try:
        epa_numbers = acreblitz_client.parse_epa_text(st.session_state.get("batch_sheet_acreblitz_epa"))
        boundary = acreblitz_client.parse_boundary(st.session_state.get("batch_sheet_acreblitz_boundary"))
        point = None
        if boundary is None:
            point = acreblitz_client.build_point(
                st.session_state.get("batch_sheet_acreblitz_lat"),
                st.session_state.get("batch_sheet_acreblitz_lon"),
                st.session_state.get("batch_sheet_acreblitz_distance"),
            )
        result = acreblitz_client.compliance_check(
            epa_numbers,
            point=point,
            boundary=boundary,
            application_method=acreblitz_client.APPLICATION_METHOD_AERIAL,
            api_key=api_key,
        )
    except acreblitz_client.AcreBlitzError as exc:
        st.session_state["batch_sheet_acreblitz_error"] = str(exc)
        return
    apply_acreblitz_result_to_state(st.session_state, result)
    st.rerun()


def _show_acreblitz_result(result):
    import streamlit as st

    status = acreblitz_client.overall_status(result)
    wording = acreblitz_client.status_wording(status)
    if status == acreblitz_client.STATUS_RESTRICTIONS:
        st.error(wording)
    elif status == acreblitz_client.STATUS_UNKNOWN:
        st.warning(wording)
    else:
        st.info(wording)
    st.caption(acreblitz_client.LABEL_REMINDER)
    location_note = str(st.session_state.get("batch_sheet_acreblitz_location_note") or "").strip()
    if location_note:
        st.caption("Location note: " + location_note)
    pulas = result.get("pulas") or []
    if pulas:
        st.markdown("**Active PULAs**")
        for pula in pulas:
            if not isinstance(pula, dict):
                continue
            bits = [str(pula.get("name") or "PULA")]
            if pula.get("status"):
                bits.append(str(pula["status"]))
            if pula.get("effective_date"):
                bits.append(str(pula["effective_date"]))
            if pula.get("codes"):
                bits.append(str(pula["codes"]))
            st.write(" · ".join(bits))
    else:
        st.caption("No active PULAs on record for this field in AcreBlitz.")
    for product in result.get("products") or []:
        if not isinstance(product, dict):
            continue
        title = f"{product.get('name') or 'Unknown product'} ({product.get('epa_number') or 'no EPA number'})"
        product_status = product.get("status") or acreblitz_client.STATUS_UNKNOWN
        st.markdown(f"**{title}** — {acreblitz_client.status_wording(product_status)}")
        for note in product.get("notes") or []:
            st.warning(note)
        for limitation in product.get("limitations_in_field") or []:
            if not isinstance(limitation, dict):
                continue
            pula_name = limitation.get("pula_name") or "PULA"
            st.write(f"**{pula_name}**: {limitation.get('text') or ''}")
        buffers = acreblitz_client.product_aerial_buffers(product)
        if buffers:
            st.markdown("Aerial drift buffers")
            for row in buffers:
                st.write(acreblitz_client.format_aerial_buffer(row))
        elif ((product.get("label") or {}).get("drift_buffers")):
            st.caption("AcreBlitz has drift buffers for this label, but none listed for aerial. Check the container label.")
        for runoff in product.get("runoff_points") or []:
            if not isinstance(runoff, dict):
                continue
            st.write(
                "Runoff points: needs {required}, field has {field}, remaining {remaining} ({status})".format(
                    required=runoff.get("required_points"),
                    field=runoff.get("field_points"),
                    remaining=runoff.get("remaining_points"),
                    status=runoff.get("status") or "unknown",
                )
            )
    field_runoff = result.get("field_runoff")
    if isinstance(field_runoff, dict):
        st.caption(
            "Field runoff: {status}, {points} points, soil group {soil}".format(
                status=field_runoff.get("status") or "unknown",
                points=field_runoff.get("points"),
                soil=field_runoff.get("soil_group") or "unknown",
            )
        )
    checked = acreblitz_client.format_checked_at(result.get("checked_at"))
    credits = result.get("credits")
    footer = []
    if checked:
        footer.append("Checked " + checked)
    if credits is not None:
        footer.append(f"{credits} credits used")
    not_checked = result.get("not_checked") or []
    if not_checked:
        footer.append("Not checked: " + ", ".join(str(item) for item in not_checked))
    if footer:
        st.caption(" · ".join(footer))
    st.caption("The COMPLIANCE line on the batch sheet was filled from this check. Generate the sheet to print it.")


def _compliance_form():
    """Optional customer-facing compliance fields. Omit leaves the sheet unchanged."""
    import streamlit as st

    st.markdown("**Compliance**")
    st.caption("Optional. Leave on Not checked / omit to keep the printed sheet unchanged.")
    _init_widget("batch_sheet_compliance_status", COMPLIANCE_OMIT)
    current_status = st.session_state.get("batch_sheet_compliance_status") or COMPLIANCE_OMIT
    if current_status not in COMPLIANCE_STATUS_OPTIONS:
        st.session_state["batch_sheet_compliance_status"] = COMPLIANCE_OMIT
    status = st.selectbox(
        "Compliance status",
        COMPLIANCE_STATUS_OPTIONS,
        key="batch_sheet_compliance_status",
    )
    previous = st.session_state.get("batch_sheet_compliance_status_seen")
    st.session_state["batch_sheet_compliance_status_seen"] = status
    if status == COMPLIANCE_OMIT:
        return
    _init_widget("batch_sheet_compliance_date", today_checked_text())
    esa_default = COMPLIANCE_ESA_DEFAULT if status == COMPLIANCE_COMPLIANT else ""
    _init_widget("batch_sheet_compliance_esa", esa_default)
    current_esa = str(st.session_state.get("batch_sheet_compliance_esa") or "").strip()
    if previous != status:
        if status == COMPLIANCE_LIMITS and current_esa == COMPLIANCE_ESA_DEFAULT:
            st.session_state["batch_sheet_compliance_esa"] = ""
        elif status == COMPLIANCE_COMPLIANT and not current_esa:
            st.session_state["batch_sheet_compliance_esa"] = COMPLIANCE_ESA_DEFAULT
        elif status == COMPLIANCE_NONE_ON_RECORD and (
            not current_esa or current_esa == COMPLIANCE_ESA_DEFAULT
        ):
            st.session_state["batch_sheet_compliance_esa"] = COMPLIANCE_NONE_ON_RECORD
        elif status == COMPLIANCE_UNKNOWN and (
            not current_esa or current_esa == COMPLIANCE_ESA_DEFAULT
        ):
            st.session_state["batch_sheet_compliance_esa"] = COMPLIANCE_UNKNOWN
    _init_widget("batch_sheet_compliance_note", "")
    _init_widget("batch_sheet_compliance_source", COMPLIANCE_SOURCE_DEFAULT)
    date_col, esa_col = st.columns(2)
    with date_col:
        st.text_input("Date checked", key="batch_sheet_compliance_date")
    with esa_col:
        if status == COMPLIANCE_COMPLIANT:
            esa_placeholder = COMPLIANCE_ESA_DEFAULT
        elif status == COMPLIANCE_NONE_ON_RECORD:
            esa_placeholder = COMPLIANCE_NONE_ON_RECORD
        elif status == COMPLIANCE_UNKNOWN:
            esa_placeholder = COMPLIANCE_UNKNOWN
        else:
            esa_placeholder = "Describe the PULA limits"
        st.text_input(
            "ESA/PULA result",
            key="batch_sheet_compliance_esa",
            placeholder=esa_placeholder,
        )
    st.text_input(
        "Source",
        key="batch_sheet_compliance_source",
        help="Printed on the customer sheet. Default is the federal label and ESA/PULA check.",
    )
    st.text_area(
        "Compliance note / REI note (optional)",
        key="batch_sheet_compliance_note",
        placeholder="Shown on the sheet only when filled in.",
    )


def _init_widget(key, value):
    import streamlit as st
    if key not in st.session_state:
        st.session_state[key] = value


def _rate_text(rate):
    text = format(D(rate), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _manual_text(data, *names):
    for name in names:
        if name in data and data[name] is not None and str(data[name]).strip() and str(data[name]).strip().lower() != "nan":
            return str(data[name]).strip()
    return ""


def _amount_text(product, acres, loads, loads_in_batch):
    if product.base_per_acre is None:
        return "—"
    covered = D(acres) / D(loads) * D(loads_in_batch)
    total = D(product.base_per_acre) * covered
    if product.kind == "dry":
        return format_dry_oz(total)
    return format_fluid_ounces(total)


def _fit_note(products, acres, loads, loads_in_batch, batch_gallons, label=""):
    """Warn only when product will not fit, or starting water must be reduced."""
    liquids = []
    for product in products:
        if product.kind != "liquid" or product.base_per_acre is None:
            continue
        covered = D(acres) / D(loads) * D(loads_in_batch)
        liquids.append((product, D(product.base_per_acre) * covered))
    if not liquids:
        return ""
    name, largest = max(liquids, key=lambda item: item[1])
    total = sum((amount for _product, amount in liquids), Decimal(0))
    batch_floz = D(batch_gallons) * FL_OZ_PER_GALLON
    prefix = f"{label}: " if label else ""
    largest_text = format_gallons_number(largest / FL_OZ_PER_GALLON)
    total_text = format_gallons_number(total / FL_OZ_PER_GALLON)
    if total > batch_floz:
        return (
            f"{prefix}{name.name} is {largest_text} gal of this {batch_gallons} gal batch "
            f"(~{total_text} gal total product); that is over the batch size. Check the rates before mixing."
        )
    half_floz = batch_floz / 2
    if total + half_floz > batch_floz:
        start = format_gallons_number((batch_floz - total) / FL_OZ_PER_GALLON)
        return (
            f"{prefix}Start with {start} gal water so {total_text} gal of product fits; "
            f"fill with water to {batch_gallons} gal."
        )
    return ""


def _dry_note(products, already_said):
    if already_said:
        return "", True
    dry = [product for product in products if product.kind == "dry"]
    if not dry:
        return "", False
    if any(product.name.casefold().startswith("patriot") for product in dry):
        return PATRIOT_DRY_NOTE, True
    names = ", ".join(product.name for product in dry)
    return f"{names} amounts are weight ounces, not fluid ounces.", True


def _heading_inner(job, customer, phrase):
    bits = [f"Job # {escape(str(job.job_number))}"]
    if customer:
        bits.append(escape(customer))
    crop = (job.crop or "").strip()
    pest = (job.pest or "").strip()
    if crop and pest:
        bits.append(f"{escape(crop)} ({escape(pest.casefold())})")
    elif crop:
        bits.append(escape(crop))
    elif pest:
        bits.append(escape(pest.casefold()))
    if job.fields_text:
        bits.append("Fields " + escape(job.fields_text))
    bits.append(f"{format_acres(job.acres)} acres")
    return " — ".join(bits) + " — <b>" + escape(phrase) + "</b>"


def _mixing_body(products, batches, dry_note):
    """One mixing order for the section, even when batch sizes differ."""
    steps = [f"1. {_starting_water_step(batches)}, agitator on"]
    for index, product in enumerate(products, start=2):
        steps.append(f"{index}. {_mix_step_name(product)}")
    fill_step = len(products) + 2
    steps.append(f"{fill_step}. {_fill_step(batches)}")
    body = " → ".join(steps) + "."
    extras = [note for note in [dry_note] + [portion.fit_note for portion in batches] if note]
    if extras:
        body += " " + " ".join(extras)
    return body


def _starting_water_step(batches):
    groups = []
    for index, portion in enumerate(batches):
        if groups and groups[-1][2] == portion.half_text:
            groups[-1][1] = index
        else:
            groups.append([index, index, portion.half_text])
    if len(groups) == 1:
        return f"Fill mixtank at least half full: <b>{groups[0][2]} gal</b> water"
    bits = []
    for start, end, half in groups:
        if start == end:
            label = f"Batch {start + 1}"
        else:
            label = f"Batches {start + 1}–{end + 1}"
        bits.append(f"{label}: <b>{half} gal</b> water")
    return "Fill mixtank at least half full (" + "; ".join(bits) + ")"


def _fill_step(batches):
    gallons = {portion.gallons for portion in batches}
    if len(gallons) == 1:
        return f"Fill with water to <b>{batches[0].gallons} gal</b>"
    return "Fill with water to batch total"


def _mix_step_name(product):
    label = escape(product.name)
    if product.kind == "dry":
        label += " (dry)"
    if is_interlock(product.name):
        label += " <b>LAST</b>"
    return label


def _load_html(loads):
    return (
        f"<b>Each load:</b> Pull <b>{loads['pull_gal']} gal</b> from batch tank, "
        f"top off with <b>{loads['top_off']} gal</b> water. "
        f"Bring water up to <b>{loads['gal_per_load']} gallons</b> in helicopter."
    )


def _rei_html(ordered, job):
    rei_products = [product for product in ordered if not product.adjuvant and not is_interlock(product.name)]
    rei_products = sorted(rei_products, key=lambda product: _rei_sort_key(product, ordered.index(product)))
    sentences = []
    bits = []
    for product in rei_products:
        if product.rei_hours is None:
            bits.append(f"{escape(product.name)} — REI not set")
        else:
            bits.append(f"{escape(product.name)} — <b>{escape(format_hours(product.rei_hours))}</b>")
    if bits:
        sentences.append("; ".join(bits) + ".")
    adjuvant_names = []
    for product in ordered:
        if product.adjuvant or is_interlock(product.name):
            if product.name not in adjuvant_names:
                adjuvant_names.append(product.name)
    if adjuvant_names:
        sentences.append(_adjuvant_sentence(adjuvant_names))
    hours = [product.rei_hours for product in rei_products if product.rei_hours is not None]
    if hours:
        sentences.append(f"Longest REI applies: <b>{escape(format_hours(max(hours)))}</b>.")
    body = " ".join(sentences) if sentences else "none listed."
    days = (job.days_to_harvest or "").strip()
    crop = (job.crop or "").strip()
    if crop and days:
        day_text = days if days.endswith(".") else days + "."
        body += f" &nbsp; <b>Days to harvest:</b> {escape(day_text)}"
    return "<b>REI:</b> " + body


def _clean_note(note):
    text = " ".join(str(note or "").split())
    if text.casefold().startswith("note:"):
        text = text[5:].strip()
    return text


def _note_pieces(note):
    text = str(note or "").strip()
    if not text:
        return []
    pieces = [part.strip() for part in re.split(r"[\r\n]+", text) if part.strip()]
    return pieces or [text]


def _comment_sentence(text):
    shown = str(text or "").strip()
    if shown and shown[-1] not in ".!?":
        shown += "."
    return shown


def _comment_lines(jobs):
    """One line per job comment, prefixed with Field # when that field is known."""
    lines = []
    seen = set()
    windows = []
    notes_blob = []
    for job in jobs or []:
        field = (job.fields_text or "").strip()
        for piece in _note_pieces(job.note):
            cleaned = _clean_note(piece)
            if not cleaned:
                continue
            shown = _comment_sentence(cleaned)
            notes_blob.append(shown)
            key = (field.casefold(), shown.casefold())
            if key in seen:
                continue
            seen.add(key)
            if field:
                lines.append(f"<b>{escape(field)}:</b> {escape(shown)}")
            else:
                lines.append(escape(shown))
        window = (job.application_window or "").strip()
        if window:
            windows.append((field, window[:-1] if window.endswith(".") else window))
    joined_notes = " ".join(notes_blob).casefold()
    distinct_windows = []
    for field, window in windows:
        if window.casefold() in joined_notes:
            continue
        distinct_windows.append((field, window))
    unique_window_text = {window.casefold() for _field, window in distinct_windows}
    if len(unique_window_text) == 1:
        window = distinct_windows[0][1]
        line = escape(_comment_sentence(f"App. window {window}"))
        if line not in lines:
            lines.append(line)
    else:
        seen_windows = set()
        for field, window in distinct_windows:
            key = (field.casefold(), window.casefold())
            if key in seen_windows:
                continue
            seen_windows.add(key)
            shown = _comment_sentence(f"App. window {window}")
            if field:
                lines.append(f"<b>{escape(field)}:</b> {escape(shown)}")
            else:
                lines.append(escape(shown))
    return lines


def _comments_html(jobs):
    lines = _comment_lines(jobs)
    if not lines:
        return ""
    items = "\n".join(f"    <li>{line}</li>" for line in lines)
    return (
        '<div class="comments">\n'
        '  <div class="title">Comments</div>\n'
        "  <ul>\n"
        f"{items}\n"
        "  </ul>\n"
        "</div>"
    )


def _compliance_html(compliance):
    """Compact customer-facing Compliance line. Empty when the check was omitted."""
    info = normalize_compliance(compliance)
    if info is None:
        return ""
    bits = [escape(info.status)]
    if info.date_checked:
        bits.append("Checked " + escape(info.date_checked))
    if info.esa_pula:
        bits.append("ESA/PULA: " + escape(info.esa_pula))
    if info.source:
        bits.append("Source: " + escape(info.source))
    if info.note:
        bits.append(escape(_comment_sentence(info.note)))
    return '<div class="compliance"><b>COMPLIANCE:</b> ' + " · ".join(bits) + "</div>"


def _adjuvant_sentence(names):
    safe = [escape(name) for name in names]
    if len(safe) == 1:
        return f"{safe[0]} is an adjuvant (no REI)."
    if len(safe) == 2:
        return f"{safe[0]} and {safe[1]} are adjuvants (no REI)."
    return f"{', '.join(safe[:-1])}, and {safe[-1]} are adjuvants (no REI)."


def _rei_sort_key(product, mix_index):
    key = " ".join(product.name.casefold().split())
    for index, known in enumerate(KNOWN_REI_ORDER):
        if key == known or key.startswith(known):
            return (0, index, mix_index)
    return (1, mix_index, 0)


def _job_row_values(job, plan):
    if plan is None:
        return [
            escape(str(job.job_number)),
            escape(job.customer),
            escape(job.crop or ""),
            escape(job.pest or ""),
            escape(job.fields_text),
            format_acres(job.acres),
            "—", "—", "—", "—", "—", "—",
        ]
    return [
        escape(str(job.job_number)),
        escape(job.customer),
        escape(job.crop or ""),
        escape(job.pest or ""),
        escape(job.fields_text),
        plan.acres_text,
        str(plan.loads),
        plan.acres_per_load_text,
        str(plan.gal_per_load),
        plan.gal_per_acre_text,
        str(len(plan.split)),
        plan.loads_per_batch_text,
    ]


def _append_job_row(lines, values, emphasize):
    lines.append("    <tr>")
    for index, value in enumerate(values):
        if emphasize and index in {6, 10, 11}:
            lines.append(f'      <td class="b">{value}</td>')
        else:
            lines.append(f"      <td>{value}</td>")
    lines.append("    </tr>")


def _jobs_table(blocks):
    headers = [
        "Job #", "Customer", "Crop", "Pest", "Field #", "Total acres",
        "Loads", "Acres/load", "Gal/load", "Gal/acre", "Batches", "Loads/batch",
    ]
    lines = ['<table class="jobs">', "  <thead>", "    <tr>"]
    lines.extend(f"      <th>{header}</th>" for header in headers)
    lines.extend(["    </tr>", "  </thead>", "  <tbody>"])
    for block in blocks:
        if block.pooled:
            for job in block.jobs:
                _append_job_row(lines, _job_row_values(job, None), False)
            summary = [
                block.plan.acres_text,
                str(block.plan.loads),
                block.plan.acres_per_load_text,
                str(block.plan.gal_per_load),
                block.plan.gal_per_acre_text,
                str(len(block.plan.split)),
                block.plan.loads_per_batch_text,
            ]
            lines.append("    <tr>")
            lines.append(f'      <td class="b" colspan="5">{escape(block.label)}</td>')
            for value in summary:
                lines.append(f'      <td class="b">{value}</td>')
            lines.append("    </tr>")
        else:
            _append_job_row(lines, _job_row_values(block.jobs[0], block.plan), True)
    lines.extend(["  </tbody>", "</table>"])
    return "\n".join(lines)


def _job_section(block):
    plan = block.plan
    lines = []
    if not block.pooled:
        lines.append(f"<h2>{plan.heading_inner}</h2>")
    lines.extend([
        _mix_table(plan),
        f'<div class="mix"><b>Mixing order:</b> {plan.mixing_body}</div>',
        f'<div class="load">{plan.load_html}</div>',
        f'<div class="rei">{plan.rei_html}</div>',
    ])
    comments = _comments_html(block.jobs)
    if comments:
        lines.append(comments)
    for warning in plan.warnings:
        lines.append(f'<div class="alert">{escape(warning)}</div>')
    return "\n".join(lines)


def _short_rate_unit(unit):
    canonical = normalize_unit(str(unit or ""))
    return {
        "floz": "fl oz",
        "ounce": "oz",
        "pint": "pt",
        "quart": "qt",
        "gallon": "gal",
        "lb": "lb",
    }.get(canonical, str(unit or "").strip())


def rate_per_acre_label(product):
    """Rate from the loading sheet, shown beside that product's batch amount."""
    if product is None or product.rate_per_acre is None or not str(product.unit or "").strip():
        return ""
    unit = _short_rate_unit(product.unit)
    if not unit:
        return ""
    return _rate_text(product.rate_per_acre) + " " + unit + "/ac"


def _mix_table(plan):
    lines = ['<table class="mix">', "  <tr>", "    <th></th>"]
    for product in plan.ordered:
        label = escape(product.name)
        if product.kind == "dry":
            label += " (dry oz)"
        rate = rate_per_acre_label(product)
        if rate:
            label += ' <span class="rate">' + escape(rate) + "</span>"
        lines.append(f"    <th>{label}</th>")
    lines.extend(["    <th>Mixtank</th>", "    <th>Mixed</th>", "  </tr>"])
    for portion in plan.batches:
        lines.append("  <tr>")
        lines.append(f"    <td><b>{escape(portion.label)}</b></td>")
        for amount in portion.amounts:
            lines.append(f"    <td>{escape(amount)}</td>")
        lines.append(f"    <td>Fill with water to <b>{portion.gallons} gal</b></td>")
        lines.append("    <td>☐</td>")
        lines.append("  </tr>")
    acres = plan.acres if plan.acres else Decimal(0)
    summary = job_product_total_summary(plan.ordered, acres)
    lines.append('  <tr class="total">')
    lines.append("    <td><b>Total</b></td>")
    for product in plan.ordered:
        lines.append(f"    <td>{escape(product_job_amount(product, acres))}</td>")
    lines.append(f"    <td>{escape(summary)}</td>")
    lines.append("    <td></td>")
    lines.append("  </tr>")
    lines.append("</table>")
    return "\n".join(lines)


def _loads_phrase(count):
    word = "load" if int(count) == 1 else "loads"
    return f"{int(count)} {word}"


def _ceil_number(value):
    number = D(value)
    if number == number.to_integral_value():
        return int(number)
    return int(number.to_integral_value(rounding=ROUND_CEILING))
