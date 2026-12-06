"""Count containers in a delivery photo. The result only fills boxes; it does not save.

The image goes to a vision model (xAI Grok or OpenAI). The key is read from
Streamlit secrets and is never written into a message the pilot can see.
"""

from __future__ import annotations

import base64
import io
import json
import re

PHOTO_COUNT_NEEDS_KEY = "Photo counting needs an AI key in the app settings."
CHECK_BEFORE_SAVING = "Check these numbers before saving."
XAI_BASE_URL = "https://api.x.ai/v1"
OPENAI_BASE_URL = "https://api.openai.com/v1"
XAI_VISION_MODEL = "grok-4.3"
OPENAI_VISION_MODEL = "gpt-4o"

COUNT_PROMPT = """You count chemical containers in one delivery photo.
Return only JSON. No markdown. Use this shape:
{"items":[{"product":"","container_size":0,"container_unit":"","count":0,"cases":"","total_amount":0,"total_unit":"","confidence":"high","note":""}]}

Rules:
- Read the label on each jug and each case.
- A case labeled "2 X 2.5 GAL" is 2 containers of 2.5 gal, so that case is 5 gal. Put "2 x 2.5 gal" in cases.
- Add loose jugs of the same product. One Stinger 2.5 gal jug plus a case labeled 2 X 2.5 GAL is 7.5 gal of Stinger.
- Use the product name printed on the label, such as InterLock, Stinger, Preference, or Patriot.
- total_unit is gal, qt, pt, fl oz, oz, or lb.
- A small Patriot bottle of about 10 oz is 10 oz.
- confidence is high, medium, or low.
- Do not invent a product that is not visible.
- total_amount is the full amount of that product in the photo.
"""

_CASE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
_UNIT_TO_INVENTORY = {
    "floz": "fl oz",
    "pint": "pt",
    "quart": "qt",
    "gallon": "gal",
    "ounce": "oz (dry)",
    "lb": "lb",
}


class PhotoCountError(Exception):
    """A counted photo the app can explain without showing a secret."""

    def __init__(self, message, detail=""):
        super().__init__(message)
        self.detail = detail or ""


RETRY_STATUSES = {429, 500, 502, 503, 504}
RETRY_WAITS = (2, 5)
REQUEST_TIMEOUT = 90
IMAGE_MAX_SIDE = 1280
IMAGE_TARGET_BYTES = 500_000


def _canon(value):
    return " ".join(str(value or "").casefold().split())


def _name_key(value):
    return re.sub(r"[^a-z0-9]+", "", _canon(value))


def _decimal(value):
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    try:
        from decimal import Decimal
        return Decimal(text)
    except Exception:
        return None


def inventory_unit(unit):
    import batch_sheet

    return _UNIT_TO_INVENTORY.get(batch_sheet.normalize_unit(str(unit or "")), "")


def _secret_value(secrets, name):
    if not secrets:
        return ""
    try:
        value = secrets.get(name)
    except Exception:
        value = None
    if value:
        return str(value).strip()
    try:
        pairs = list(secrets.items())
    except Exception:
        return ""
    for _key, child in pairs:
        if not hasattr(child, "get"):
            continue
        try:
            nested = child.get(name)
        except Exception:
            nested = None
        if nested:
            return str(nested).strip()
    return ""


def vision_settings(secrets):
    """xAI when XAI_API_KEY is set, otherwise OpenAI. None when neither key is set."""
    model = _secret_value(secrets, "INVENTORY_VISION_MODEL")
    xai = _secret_value(secrets, "XAI_API_KEY")
    if xai:
        return {
            "provider": "xai",
            "api_key": xai,
            "base_url": XAI_BASE_URL,
            "model": model or XAI_VISION_MODEL,
        }
    openai = _secret_value(secrets, "OPENAI_API_KEY")
    if openai:
        return {
            "provider": "openai",
            "api_key": openai,
            "base_url": OPENAI_BASE_URL,
            "model": model or OPENAI_VISION_MODEL,
        }
    return None


def redact_secret(text, key):
    raw = str(text or "")
    if key:
        raw = raw.replace(str(key), "the AI key")
    raw = re.sub(r"Bearer\s+\S+", "Bearer the AI key", raw)
    raw = re.sub(r"sk-[A-Za-z0-9_\-]+", "the AI key", raw)
    raw = re.sub(r"xai-[A-Za-z0-9_\-]+", "the AI key", raw)
    return raw[:300]


def is_pdf_upload(filename, data):
    name = str(filename or "").lower()
    payload = data or b""
    return name.endswith(".pdf") or payload[:5] == b"%PDF-"


def _encode_jpeg(image, quality):
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()


def prepare_count_image(data, filename=""):
    """JPEG under about 500 KB. PDFs are not counted. Phone rotation is corrected."""
    if is_pdf_upload(filename, data):
        raise PhotoCountError("Count from photo works on a picture, not a PDF.")
    if not data:
        raise PhotoCountError("Choose a photo first.")
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except Exception:
        pass
    try:
        from PIL import Image, ImageOps
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        image = image.convert("RGB")
    except Exception as exc:
        raise PhotoCountError("Could not read that photo. Use a JPG or PNG.") from exc
    image.thumbnail((IMAGE_MAX_SIDE, IMAGE_MAX_SIDE))
    jpeg = _encode_jpeg(image, 80)
    quality = 70
    side = IMAGE_MAX_SIDE
    while len(jpeg) > IMAGE_TARGET_BYTES and (quality >= 40 or side > 640):
        if quality >= 40:
            quality -= 10
        else:
            side = max(640, int(side * 0.8))
            image.thumbnail((side, side))
            quality = 60
        jpeg = _encode_jpeg(image, max(quality, 40))
    return jpeg


def case_amount(cases):
    """'2 x 2.5 gal' is 5. The unit is whatever the label printed."""
    match = _CASE_RE.search(str(cases or ""))
    if not match:
        return None
    from decimal import Decimal
    return Decimal(match.group(1)) * Decimal(match.group(2))


def _loose_amount(item):
    count = _decimal(item.get("count"))
    size = _decimal(item.get("container_size"))
    if count is None or size is None:
        return None
    return count * size


def row_total(item):
    """Prefer the model's total. Otherwise add the case label to the loose jugs."""
    total = _decimal(item.get("total_amount"))
    unit = str(item.get("total_unit") or item.get("container_unit") or "").strip()
    if total is not None and total > 0:
        return total, unit
    case = case_amount(item.get("cases"))
    loose = _loose_amount(item)
    if case is None and loose is None:
        return None, unit
    from decimal import Decimal
    amount = (case or Decimal(0)) + (loose or Decimal(0))
    if amount <= 0:
        return None, unit
    return amount, unit or str(item.get("container_unit") or "").strip()


def _field(item, *names):
    for name in names:
        if name in item and item.get(name) not in (None, ""):
            return item.get(name)
    return ""


def normalize_item(item):
    product = str(_field(item, "product", "product_name", "name") or "").strip()
    total, unit = row_total({
        "total_amount": _field(item, "total_amount", "total"),
        "total_unit": _field(item, "total_unit", "unit"),
        "container_unit": _field(item, "container_unit"),
        "container_size": _field(item, "container_size", "size"),
        "count": _field(item, "count", "container_count"),
        "cases": _field(item, "cases", "case"),
    })
    printed = str(unit or "").strip()
    mapped = inventory_unit(printed)
    return {
        "product": product,
        "container_size": str(_field(item, "container_size", "size") or "").strip(),
        "container_unit": str(_field(item, "container_unit") or "").strip(),
        "count": str(_field(item, "count", "container_count") or "").strip(),
        "cases": str(_field(item, "cases", "case") or "").strip(),
        "total_amount": total,
        "total_unit": mapped,
        "printed_unit": printed,
        "confidence": str(_field(item, "confidence") or "").strip(),
        "note": str(_field(item, "note") or "").strip(),
    }


def _items_from(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if "items" in data or "products" in data:
            rows = data.get("items")
            if rows is None:
                rows = data.get("products")
            return rows if isinstance(rows, list) else None
        if data.get("product") or data.get("product_name") or data.get("name"):
            return [data]
    return None


def _normalize_rows(rows):
    items = []
    for row in rows or []:
        if isinstance(row, dict):
            item = normalize_item(row)
            if item["product"]:
                items.append(item)
    return items


def _first_json_items(blob):
    text = str(blob or "").strip()
    if not text:
        return None
    decoder = json.JSONDecoder()
    try:
        data = json.loads(text)
    except Exception:
        data = None
    rows = _items_from(data) if data is not None else None
    if rows is not None:
        return _normalize_rows(rows)
    for match in re.finditer(r"[\{\[]", text):
        try:
            parsed, _end = decoder.raw_decode(text[match.start():])
        except Exception:
            continue
        rows = _items_from(parsed)
        if rows is None:
            continue
        items = _normalize_rows(rows)
        if items:
            return items
    return None


def parse_count_json(text):
    """Pull the items list out of a reply that also has reasoning or markdown."""
    raw = str(text or "").strip()
    blobs = []
    for fenced in re.finditer(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL | re.IGNORECASE):
        blobs.append(fenced.group(1))
    blobs.append(raw)
    for blob in blobs:
        items = _first_json_items(blob)
        if items:
            return items
    scanned = _first_json_items(raw)
    if scanned:
        return scanned
    raise PhotoCountError("The photo count came back in a form the app could not read.")


def match_score(detected, candidate):
    left = _name_key(detected)
    right = _name_key(candidate)
    if not left or not right:
        return 0
    if left == right:
        return 100
    if len(right) >= 4 and right in left:
        return 80
    if len(left) >= 4 and left in right:
        return 70
    return 0


def _job_lines(job):
    lines = []
    for line in job.get("lines") or []:
        name = str(line.get("product") or "").strip()
        if name:
            lines.append(name)
    if lines:
        return lines
    import inventory
    for line in inventory.products_needed(job):
        lines.append(line["product"])
    return lines


def assign_counts(items, jobs):
    """Fill the first selected job that has each product. Same unit on that job is added together."""
    filled = {}
    order = []
    unmatched = []
    job_rows = []
    for job in jobs or []:
        number = str(job.get("job_number") or "").strip()
        for name in _job_lines(job):
            job_rows.append((number, name))
    for item in items or []:
        product = str(item.get("product") or "").strip()
        amount = item.get("total_amount")
        unit = item.get("total_unit") or ""
        if not product or amount is None or amount <= 0 or not unit:
            unmatched.append(dict(item))
            continue
        best = None
        best_score = 0
        for number, name in job_rows:
            score = match_score(product, name)
            if score > best_score:
                best_score = score
                best = (number, name)
        if best is None or best_score < 70:
            unmatched.append(dict(item))
            continue
        key = (best[0], _canon(best[1]), unit)
        if key not in filled:
            filled[key] = {
                "job_number": best[0],
                "product": best[1],
                "quantity": amount,
                "unit": unit,
                "detected": product,
                "confidence": item.get("confidence") or "",
                "note": item.get("note") or "",
            }
            order.append(key)
        else:
            filled[key]["quantity"] += amount
    return {"filled": [filled[key] for key in order], "unmatched": unmatched}


def message_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(str(part.get("text") or ""))
            else:
                parts.append(str(part or ""))
        return "\n".join(parts)
    return str(content or "")


def choice_text(payload):
    """Reply text plus any reasoning block, so JSON can sit in either place."""
    try:
        message = payload["choices"][0]["message"] or {}
    except Exception:
        return ""
    parts = [message_text(message.get("content"))]
    for key in ("reasoning_content", "reasoning"):
        if message.get(key):
            parts.append(message_text(message.get(key)))
    return "\n".join(part for part in parts if part)


def busy_message(provider):
    name = "xAI" if provider == "xai" else "OpenAI"
    return name + " was busy, tap Count from photo again."


def _post_count(sender, url, key, model, encoded):
    return sender(
        url,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": COUNT_PROMPT},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + encoded}},
                ],
            }],
        },
        timeout=REQUEST_TIMEOUT,
    )


def count_delivery_photo(data, filename, secrets, post=None, sleep=None):
    """Send one image. Returns {'items', 'note'}. Raises PhotoCountError.

    Busy responses and timeouts are tried again, twice, after 2 s and 5 s.
    A retired xAI model name is tried once more as grok-4.3.
    """
    import time
    import requests

    settings = vision_settings(secrets)
    if not settings:
        raise PhotoCountError(PHOTO_COUNT_NEEDS_KEY)
    jpeg = prepare_count_image(data, filename)
    encoded = base64.b64encode(jpeg).decode("ascii")
    sender = post or requests.post
    pause = sleep or time.sleep
    url = settings["base_url"].rstrip("/") + "/chat/completions"
    key = settings["api_key"]
    provider = settings["provider"]
    model = settings["model"]
    note = ""
    fell_back = False
    attempt = 0
    response = None
    while True:
        try:
            response = _post_count(sender, url, key, model, encoded)
        except requests.Timeout as exc:
            if attempt >= len(RETRY_WAITS):
                raise PhotoCountError(busy_message(provider), detail=redact_secret(exc, key)) from exc
            pause(RETRY_WAITS[attempt])
            attempt += 1
            continue
        except requests.RequestException as exc:
            raise PhotoCountError(
                "The photo count could not reach the AI service.",
                detail=redact_secret(exc, key),
            ) from exc
        status = getattr(response, "status_code", 200)
        if status == 404 and provider == "xai" and model != XAI_VISION_MODEL and not fell_back:
            note = model + " was not available. Counted with " + XAI_VISION_MODEL + "."
            model = XAI_VISION_MODEL
            fell_back = True
            attempt = 0
            continue
        if status in RETRY_STATUSES:
            if attempt >= len(RETRY_WAITS):
                detail = redact_secret(getattr(response, "text", ""), key)
                raise PhotoCountError(busy_message(provider), detail=detail)
            pause(RETRY_WAITS[attempt])
            attempt += 1
            continue
        if status >= 400:
            detail = redact_secret(getattr(response, "text", "") or str(status), key)
            raise PhotoCountError("The photo count was rejected.", detail=detail)
        break
    try:
        payload = response.json()
        items = parse_count_json(choice_text(payload))
    except PhotoCountError:
        raise
    except Exception as exc:
        raise PhotoCountError("The photo count came back in a form the app could not read.") from exc
    if not items:
        raise PhotoCountError("No products were counted in that photo.")
    return {"items": items, "note": note}
