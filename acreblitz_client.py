"""AcreBlitz REST client for Batch Sheet pesticide label and ESA/PULA checks.

The key is read by the caller. This module does not log it. Answers are
JSON from https://acreblitzconnect.com/v1. Unknown or none_found describe
AcreBlitz records, not a decision that a field is clear to spray.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests

BASE_URL = "https://acreblitzconnect.com/v1"
PRODUCTS_URL = BASE_URL + "/products"
COMPLIANCE_CHECK_URL = BASE_URL + "/compliance-check"
API_KEY_NAME = "ACREBLITZ_API_KEY"
APPLICATION_METHOD_AERIAL = "aerial"
MAX_EPA_NUMBERS = 10
DEFAULT_DISTANCE_M = 400
MAX_DISTANCE_M = 2500
PRODUCT_TIMEOUT = (10, 30)
COMPLIANCE_TIMEOUT = (10, 90)
PACIFIC = ZoneInfo("America/Los_Angeles")

LABEL_REMINDER = (
    "Always read the label on the container and check EPA Bulletins Live! Two "
    "before you spray."
)
NONE_FOUND_WORDING = (
    "No ESA/PULA limits on record in AcreBlitz — verify container label & "
    "EPA Bulletins Live! Two"
)
RESTRICTIONS_WORDING = "Restrictions found — see details"
UNKNOWN_WORDING = (
    "AcreBlitz could not confirm ESA/PULA status — verify container label & "
    "EPA Bulletins Live! Two"
)
MISSING_KEY_NOTE = (
    "AcreBlitz is not configured yet. Create an API key at "
    "https://acreblitzconnect.com and add ACREBLITZ_API_KEY to Streamlit secrets. "
    "The rest of Batch Sheet still works."
)

STATUS_RESTRICTIONS = "restrictions_found"
STATUS_NONE = "none_found"
STATUS_UNKNOWN = "unknown"

_EPA_RE = re.compile(
    r"(?:EPA\s*(?:Reg(?:istration)?\.?\s*)?(?:No\.?|Number|#)?\s*)?"
    r"(?P<epa>\d{1,6}-\d{1,5}(?:-\d{1,6})?)",
    re.IGNORECASE,
)
_HEADERS_BASE = {
    "Accept": "application/json",
    "User-Agent": "CVHAPP Batch Sheet (Central Valley Helicopters)",
}

_STATUS_FALLBACKS = {
    400: "Something in the AcreBlitz request is wrong.",
    401: "The AcreBlitz API key is missing, wrong, or revoked.",
    402: "The AcreBlitz free trial is over, or the monthly limit was reached.",
    403: "The AcreBlitz account is on hold for a billing problem.",
    404: "AcreBlitz does not have that product, or that endpoint.",
    405: "AcreBlitz rejected the request method.",
    413: "The AcreBlitz request is over 512 KB. Simplify the field boundary.",
    429: "Too many AcreBlitz requests. Wait a minute and try again.",
    500: "AcreBlitz could not get the data. Try again in a minute.",
    502: "AcreBlitz could not get the data. Try again in a minute.",
}


class AcreBlitzError(Exception):
    """A failed AcreBlitz call. The message is safe to show on the page."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class AcreBlitzKeyMissing(AcreBlitzError):
    """No ACREBLITZ_API_KEY in secrets or the environment."""

    def __init__(self, message=None):
        super().__init__(message or MISSING_KEY_NOTE, status_code=None)


def _clean_key(value):
    text = "" if value is None else str(value).strip()
    return text


def _reset_secrets(secrets):
    reset = getattr(secrets, "_reset", None)
    if callable(reset):
        try:
            reset()
        except Exception:
            pass
    return secrets


def _mapping_items(node):
    if node is None:
        return []
    items = getattr(node, "items", None)
    if callable(items):
        try:
            return list(items())
        except Exception:
            return []
    return []


def _is_table(value):
    if value is None or isinstance(value, (str, bytes, int, float, bool)):
        return False
    return callable(getattr(value, "items", None))


def _walk_api_key(mapping):
    """Top-level ACREBLITZ_API_KEY wins. Nested tables are searched after that."""
    found = []

    def walk(node, depth):
        for key, value in _mapping_items(node):
            if _is_table(value):
                walk(value, depth + 1)
                continue
            if str(key).strip().casefold() != API_KEY_NAME.casefold():
                continue
            text = _clean_key(value)
            if text:
                found.append((depth, text))

    walk(mapping, 0)
    if not found:
        return ""
    found.sort(key=lambda item: item[0])
    return found[0][1]


def api_key_from_sources(secrets=None, environ=None):
    """Read ACREBLITZ_API_KEY from secrets, then the environment.

    Secrets are re-read when Streamlit exposes _reset, so a later edit is
    not hidden by a saved miss. The value is never logged.
    """
    if secrets is not None:
        try:
            key = _walk_api_key(_reset_secrets(secrets))
        except Exception:
            key = ""
        if key:
            return key
    source = os.environ if environ is None else environ
    try:
        return _clean_key(source.get(API_KEY_NAME))
    except Exception:
        return ""


def require_api_key(api_key=None, secrets=None, environ=None):
    key = _clean_key(api_key) or api_key_from_sources(secrets=secrets, environ=environ)
    if not key:
        raise AcreBlitzKeyMissing()
    return key


def error_message_from_response(response):
    """AcreBlitz's human-readable error, or a status fallback."""
    status = getattr(response, "status_code", None)
    try:
        payload = response.json()
    except (ValueError, TypeError, AttributeError):
        payload = None
    if isinstance(payload, dict):
        message = payload.get("error")
        if message is not None and str(message).strip():
            return str(message).strip()
    if status in _STATUS_FALLBACKS:
        return _STATUS_FALLBACKS[status]
    if status:
        return f"AcreBlitz is unavailable ({status})"
    return "AcreBlitz is unavailable"


def _headers(api_key):
    headers = dict(_HEADERS_BASE)
    headers["Authorization"] = "Bearer " + api_key
    return headers


def _request(method, url, *, api_key, timeout, session=None, **kwargs):
    http = session or requests
    try:
        response = http.request(
            method,
            url,
            headers=_headers(api_key),
            timeout=timeout,
            **kwargs,
        )
    except requests.Timeout as exc:
        raise AcreBlitzError("AcreBlitz timed out. Try again in a minute.") from exc
    except requests.RequestException as exc:
        raise AcreBlitzError("AcreBlitz is unavailable. Try again in a minute.") from exc
    if not getattr(response, "ok", False):
        raise AcreBlitzError(
            error_message_from_response(response),
            status_code=getattr(response, "status_code", None),
        )
    try:
        payload = response.json()
    except (ValueError, TypeError) as exc:
        raise AcreBlitzError("AcreBlitz returned an answer that was not JSON.") from exc
    if not isinstance(payload, dict):
        raise AcreBlitzError("AcreBlitz returned an answer that was not JSON.")
    return payload


def search_products(search, limit=25, *, api_key=None, secrets=None, environ=None, session=None):
    """GET /v1/products. search must be at least 2 characters."""
    query = " ".join(str(search or "").split())
    if len(query) < 2:
        raise AcreBlitzError("Product search needs at least 2 characters.", status_code=400)
    try:
        limit_n = int(limit)
    except (TypeError, ValueError) as exc:
        raise AcreBlitzError("Product search limit must be a number from 1 to 100.", status_code=400) from exc
    if limit_n < 1 or limit_n > 100:
        raise AcreBlitzError("Product search limit must be from 1 to 100.", status_code=400)
    key = require_api_key(api_key, secrets=secrets, environ=environ)
    return _request(
        "GET",
        PRODUCTS_URL,
        api_key=key,
        timeout=PRODUCT_TIMEOUT,
        session=session,
        params={"search": query, "limit": limit_n},
    )


def normalize_epa_numbers(epa_numbers):
    """Keep unique EPA numbers in order. Distributor numbers stay whole."""
    seen = set()
    cleaned = []
    for raw in epa_numbers or []:
        text = " ".join(str(raw or "").split())
        if not text:
            continue
        match = _EPA_RE.search(text)
        number = match.group("epa") if match else text
        key = number.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(number)
    return cleaned


def extract_epa_numbers(text):
    """EPA registration numbers found in free text, including EPA Reg. No. forms."""
    found = []
    seen = set()
    for match in _EPA_RE.finditer(str(text or "")):
        number = match.group("epa")
        key = number.casefold()
        if key in seen:
            continue
        seen.add(key)
        found.append(number)
    return found


def parse_epa_text(text):
    """Split a typed EPA list on commas, semicolons, or new lines."""
    parts = re.split(r"[,;\n]+", str(text or ""))
    return normalize_epa_numbers(parts)


def _as_float(value, label):
    try:
        return float(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise AcreBlitzError(f"{label} must be a number.", status_code=400) from exc


def build_point(latitude, longitude, distance_m=None):
    lat = _as_float(latitude, "Latitude")
    lon = _as_float(longitude, "Longitude")
    if lat < -90 or lat > 90:
        raise AcreBlitzError("Latitude must be between -90 and 90.", status_code=400)
    if lon < -180 or lon > 180:
        raise AcreBlitzError("Longitude must be between -180 and 180.", status_code=400)
    point = {"latitude": lat, "longitude": lon}
    if distance_m is not None and str(distance_m).strip() != "":
        distance = _as_float(distance_m, "Distance")
        if distance <= 0 or distance > MAX_DISTANCE_M:
            raise AcreBlitzError(
                f"Distance must be greater than 0 and at most {MAX_DISTANCE_M} meters.",
                status_code=400,
            )
        point["distance_m"] = int(distance) if distance == int(distance) else distance
    return point


def parse_boundary(text):
    """Parse optional GeoJSON. Empty text means no boundary."""
    raw = str(text or "").strip()
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AcreBlitzError("Field boundary must be GeoJSON.", status_code=400) from exc
    if not isinstance(payload, dict) or not payload.get("type"):
        raise AcreBlitzError("Field boundary must be GeoJSON.", status_code=400)
    return payload


def compliance_check(
    epa_numbers,
    *,
    point=None,
    boundary=None,
    application_method=APPLICATION_METHOD_AERIAL,
    api_key=None,
    secrets=None,
    environ=None,
    session=None,
):
    """POST /v1/compliance-check for up to 10 EPA numbers against one field."""
    numbers = normalize_epa_numbers(epa_numbers)
    if not numbers:
        raise AcreBlitzError("Enter at least one EPA registration number.", status_code=400)
    if len(numbers) > MAX_EPA_NUMBERS:
        raise AcreBlitzError(
            f"AcreBlitz checks at most {MAX_EPA_NUMBERS} EPA numbers at a time.",
            status_code=400,
        )
    if boundary is None and point is None:
        raise AcreBlitzError("Enter a field location as latitude and longitude, or a GeoJSON boundary.", status_code=400)
    if boundary is not None and point is not None:
        raise AcreBlitzError("Send either a field boundary or a point, not both.", status_code=400)
    body = {
        "epa_numbers": numbers,
        "application_method": application_method or APPLICATION_METHOD_AERIAL,
    }
    if boundary is not None:
        body["boundary"] = boundary
    else:
        body["point"] = point
    key = require_api_key(api_key, secrets=secrets, environ=environ)
    return _request(
        "POST",
        COMPLIANCE_CHECK_URL,
        api_key=key,
        timeout=COMPLIANCE_TIMEOUT,
        session=session,
        json=body,
    )


def overall_status(result):
    """Worst product status: restrictions_found, then unknown, then none_found."""
    products = (result or {}).get("products") or []
    statuses = [str(item.get("status") or STATUS_UNKNOWN) for item in products if isinstance(item, dict)]
    if not statuses:
        return STATUS_UNKNOWN
    if any(status == STATUS_RESTRICTIONS for status in statuses):
        return STATUS_RESTRICTIONS
    if any(status == STATUS_UNKNOWN for status in statuses):
        return STATUS_UNKNOWN
    if all(status == STATUS_NONE for status in statuses):
        return STATUS_NONE
    return STATUS_UNKNOWN


def status_wording(status):
    """Pilot-facing wording. Never says a field is clear to spray."""
    value = str(status or "").strip()
    if value == STATUS_RESTRICTIONS:
        return RESTRICTIONS_WORDING
    if value == STATUS_NONE:
        return NONE_FOUND_WORDING
    return UNKNOWN_WORDING


def format_checked_at(value, tz=PACIFIC):
    """Format AcreBlitz checked_at in America/Los_Angeles."""
    text = str(value or "").strip()
    if not text:
        return ""
    iso = text.replace("Z", "+00:00")
    try:
        when = datetime.fromisoformat(iso)
    except ValueError:
        return text
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    local = when.astimezone(tz)
    hour = local.strftime("%I").lstrip("0") or "12"
    stamp = f"{local.strftime('%b')} {local.day}, {local.year} {hour}:{local.strftime('%M')} {local.strftime('%p')} PT"
    return stamp


def checked_date_text(value, tz=PACIFIC):
    """Customer-facing date from checked_at, such as Dec 25, 2026."""
    text = str(value or "").strip()
    if not text:
        local = datetime.now(tz)
    else:
        iso = text.replace("Z", "+00:00")
        try:
            when = datetime.fromisoformat(iso)
        except ValueError:
            local = datetime.now(tz)
        else:
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            local = when.astimezone(tz)
    return f"{local.strftime('%b')} {local.day}, {local.year}"


def _esa_block(container):
    if not isinstance(container, dict):
        return {}
    drift = container.get("drift_buffers")
    if not isinstance(drift, dict):
        return {}
    esa = drift.get("esa")
    return esa if isinstance(esa, dict) else {}


def aerial_methods_from_esa(esa):
    """Aerial drift-buffer methods from one esa block."""
    methods = []
    buffer_types = (esa or {}).get("buffer_types") or {}
    if not isinstance(buffer_types, dict):
        return methods
    for kind, payload in buffer_types.items():
        if not isinstance(payload, dict):
            continue
        for method in payload.get("methods") or []:
            if not isinstance(method, dict):
                continue
            if str(method.get("type") or "").strip().casefold() != APPLICATION_METHOD_AERIAL:
                continue
            item = dict(method)
            item["buffer_kind"] = kind
            methods.append(item)
    return methods


def product_aerial_buffers(product):
    """Aerial buffers on the label and on limitations in this field."""
    rows = []
    label = (product or {}).get("label") if isinstance(product, dict) else None
    esa = _esa_block(label or {})
    for method in aerial_methods_from_esa(esa):
        rows.append({
            "source": "label",
            "can_mitigate": esa.get("can_mitigate"),
            "exclusion_categories": list(esa.get("exclusion_categories") or []),
            "method": method,
        })
    for limitation in (product or {}).get("limitations_in_field") or []:
        if not isinstance(limitation, dict):
            continue
        esa = _esa_block(limitation)
        for method in aerial_methods_from_esa(esa):
            rows.append({
                "source": limitation.get("pula_name") or "PULA",
                "can_mitigate": esa.get("can_mitigate"),
                "exclusion_categories": list(esa.get("exclusion_categories") or []),
                "method": method,
            })
    return rows


def format_rate_ranges(method):
    ranges = (method or {}).get("rate_ranges") or []
    bits = []
    unit = str((method or {}).get("rate_unit") or "").strip()
    dist_unit = str((method or {}).get("unit") or "feet").strip()
    for item in ranges:
        if not isinstance(item, dict):
            continue
        max_rate = item.get("max_rate")
        distance = item.get("distance")
        piece = []
        if max_rate is not None:
            piece.append(f"up to {max_rate}" + (f" {unit}" if unit else ""))
        if distance is not None:
            piece.append(f"{distance} {dist_unit}")
        if piece:
            bits.append(": ".join(piece) if len(piece) == 2 else piece[0])
    return "; ".join(bits)


def format_aerial_buffer(row):
    method = (row or {}).get("method") or {}
    bits = []
    distance = method.get("distance")
    unit = str(method.get("unit") or "feet").strip()
    if distance is not None:
        bits.append(f"{distance} {unit}")
    kind = str(method.get("buffer_kind") or "").replace("_", " ").strip()
    if kind:
        bits.append(kind)
    droplet = method.get("droplet_size") or method.get("min_droplet_size")
    if droplet:
        bits.append(f"droplet size {droplet}")
    boom = method.get("boom_height")
    if boom:
        bits.append(f"boom height {boom}")
    rates = format_rate_ranges(method)
    if rates:
        bits.append("rate ranges " + rates)
    if row.get("can_mitigate") is True:
        bits.append("mitigation can shorten the buffer")
    elif row.get("can_mitigate") is False:
        bits.append("label does not allow shortening the buffer")
    source = str(row.get("source") or "").strip()
    prefix = f"{source}: " if source and source != "label" else ""
    return prefix + (", ".join(bits) if bits else "aerial buffer listed")


def _name_overlap(needle, label):
    """True when one name contains the other and the shorter name is specific."""
    left = " ".join(str(needle or "").casefold().split())
    right = " ".join(str(label or "").casefold().split())
    if not left or not right:
        return False
    if left == right:
        return True
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    return len(shorter) >= 4 and shorter in longer


def best_product_match(search, products):
    """Pick one lookup hit when the name or EPA number is unambiguous."""
    hits = [item for item in (products or []) if isinstance(item, dict)]
    if not hits:
        return None
    needle = " ".join(str(search or "").casefold().split())
    exact = []
    for item in hits:
        names = [item.get("name") or ""] + list(item.get("other_names") or [])
        epa = str(item.get("epa_number") or "")
        labels = [" ".join(str(name).casefold().split()) for name in names if name]
        if needle and (needle == epa.casefold() or needle in labels):
            exact.append(item)
    if exact:
        pool = exact
    else:
        pool = []
        for item in hits:
            names = [item.get("name") or ""] + list(item.get("other_names") or [])
            labels = [" ".join(str(name).casefold().split()) for name in names if name]
            if needle and any(_name_overlap(needle, label) for label in labels):
                pool.append(item)
        if not pool and len(hits) == 1:
            pool = hits
    unique_epa = []
    seen = set()
    for item in pool:
        epa = str(item.get("epa_number") or "").strip()
        if not epa or epa.casefold() in seen:
            continue
        seen.add(epa.casefold())
        unique_epa.append(item)
    if len(unique_epa) == 1:
        return unique_epa[0]
    return None


def compact_esa_summary(result):
    """Short ESA/PULA line for the printed batch sheet."""
    status = overall_status(result)
    if status == STATUS_NONE:
        return NONE_FOUND_WORDING
    if status == STATUS_UNKNOWN:
        return UNKNOWN_WORDING
    bits = []
    pulas = (result or {}).get("pulas") or []
    names = []
    for pula in pulas:
        if isinstance(pula, dict) and pula.get("name"):
            names.append(str(pula["name"]))
    if names:
        bits.append(", ".join(names))
    for product in (result or {}).get("products") or []:
        if not isinstance(product, dict):
            continue
        if product.get("status") != STATUS_RESTRICTIONS:
            continue
        label = product.get("name") or product.get("epa_number") or "Product"
        piece = [str(label)]
        buffers = product_aerial_buffers(product)
        if buffers:
            method = buffers[0].get("method") or {}
            distance = method.get("distance")
            unit = str(method.get("unit") or "ft").strip()
            if unit == "feet":
                unit = "ft"
            if distance is not None:
                piece.append(f"aerial {distance} {unit}")
        for runoff in product.get("runoff_points") or []:
            if not isinstance(runoff, dict):
                continue
            required = runoff.get("required_points")
            if required is not None:
                piece.append(f"runoff {required} pts")
        bits.append(", ".join(piece))
    if not bits:
        bits.append(RESTRICTIONS_WORDING)
    text = "; ".join(bits)
    if len(text) > 180:
        cut = text[:177].rsplit(" ", 1)[0].rstrip(";,")
        text = (cut or text[:177]).rstrip() + "..."
    return text


def sheet_fields_from_result(result):
    """Values for the existing batch sheet Compliance widgets.

    none_found and unknown never become the manual 'Compliant' status.
    """
    status = overall_status(result)
    if status == STATUS_RESTRICTIONS:
        sheet_status = "Limits apply — see notes"
    elif status == STATUS_NONE:
        sheet_status = NONE_FOUND_WORDING
    else:
        sheet_status = UNKNOWN_WORDING
    note_bits = [LABEL_REMINDER]
    not_checked = (result or {}).get("not_checked") or []
    if not_checked:
        note_bits.append("Not checked: " + ", ".join(str(item) for item in not_checked))
    return {
        "status": sheet_status,
        "date_checked": checked_date_text((result or {}).get("checked_at")),
        "esa_pula": compact_esa_summary(result),
        "note": " ".join(note_bits),
        "source": "AcreBlitz ESA/PULA check",
        "overall_status": status,
    }
