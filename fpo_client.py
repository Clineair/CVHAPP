"""Read-only AgriSmart Flight Plan Online client for Batch Sheet.

FPO has no public API. The app signs in through the HTML login form and then
only GETs batch and job pages. The only POST this module ever sends is that
login. Credentials are passed in by the caller. This module does not read
them from the environment and does not log them.

The pages are server-rendered HTML behind Cloudflare. Parsers below follow
the table layout Ron described. If the live markup drifts, parsing fails
with a clear error instead of inventing rows. A Cloudflare challenge is
reported as FpoBlocked so the pilot can type the batch in by hand.
"""

from __future__ import annotations

import re
from decimal import Decimal
from urllib.parse import urljoin

import requests

APPLICATOR_ID = 212
PARTNERSHIP_ID = 1380
BASE_URL = "https://flightplanonline.agrismartis.com"
LOGIN_URL = BASE_URL + "/account/login"
BATCHES_URL = BASE_URL + f"/applicators/{APPLICATOR_ID}/batches"
MAX_LIST_PAGES = 25
REQUEST_TIMEOUT = (10, 30)

_HEADERS = {
    "User-Agent": "CVHAPP Batch Sheet (Central Valley Helicopters)",
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
}

_CLOSED_STATUS_WORDS = {"billed", "paid"}
_CHALLENGE_MARKERS = (
    "cf-mitigated",
    "cf-challenge",
    "challenge-platform",
    "cdn-cgi/challenge",
    "just a moment",
    "attention required",
    "cf-turnstile",
)
_USERNAME_HINTS = ("email", "e-mail", "username", "user_name", "login", "user")

_BATCH_HEADERS = {
    "number": "number",
    "schedule date": "schedule_date",
    "status": "status",
    "pilot/operator": "pilot",
    "pilot": "pilot",
    "operator": "pilot",
    "total acres": "total_acres",
    "product(s)": "products",
    "products": "products",
    "customer(s)": "customers",
    "customers": "customers",
    "customer": "customers",
    "grower(s)": "growers",
    "growers": "growers",
    "grower": "growers",
    "airports/facilities": "airports",
    "comments": "comments",
    "job type(s)": "job_types",
    "job types": "job_types",
}

_JOB_HEADERS = {
    "job #": "job_number",
    "job#": "job_number",
    "job number": "job_number",
    "job": "job_number",
    "release start": "release_start",
    "status": "status",
    "job type": "job_type",
    "acres": "acres",
    "products": "products",
    "product(s)": "products",
    "gpa": "gpa",
    "customer": "customer",
    "print?": "print",
    "log file(s)": "log_files",
    "grower": "grower",
    "field(s)": "fields",
    "fields": "fields",
    "field": "fields",
}

_CROP_LABELS = {"crop", "crop type"}
_PEST_LABELS = {"pest", "target", "target pest", "pest/target", "target/pest", "weed", "weeds"}
_COMMENT_LABELS = {"comments", "comment", "notes", "note"}
_WINDOW_LABELS = {
    "application window",
    "app window",
    "app. window",
    "application period",
    "spray window",
}


class FpoError(Exception):
    """Pilot-facing FPO failure. The message is safe to show in the app."""


class FpoCredentialsMissing(FpoError):
    def __init__(self, found_keys=None):
        self.found_keys = tuple(found_keys or ())
        super().__init__(credentials_missing_message(self.found_keys))


class FpoBlocked(FpoError):
    def __init__(self):
        super().__init__("FPO blocked the app's sign-in")


class FpoLoginFailed(FpoError):
    def __init__(self):
        super().__init__("FPO did not accept the sign-in. Check FPO_USERNAME and FPO_PASSWORD.")


class FpoReadOnlyError(FpoError):
    def __init__(self):
        super().__init__("Refusing to change anything on FPO.")


def credentials_missing_message(found_keys=()):
    """Pilot-facing text. Key names only — never a secret value."""
    text = (
        "Put FPO_USERNAME and FPO_PASSWORD at the very top of Secrets, "
        "above any [bracket] line."
    )
    names = []
    for name in found_keys or ():
        label = str(name).strip()
        if label and label not in names:
            names.append(label)
    if names:
        text += " Found key names: " + ", ".join(names) + "."
    return text


def credentials_from_mapping(secrets):
    """Pull the two secret keys. Never echo the values.

    Top-level FPO_USERNAME and FPO_PASSWORD win. If Ron pasted them under an
    existing [section], TOML nested them, so every nested table is searched
    too. An [fpo] table may use username and password. Names are matched
    without regard to case. A missing secrets file raises when the mapping is
    read; that is the same as the keys being absent.
    """
    try:
        if secrets is None:
            raise FpoCredentialsMissing()
        hits = _credential_hits(secrets)
    except FpoCredentialsMissing:
        raise
    except Exception as exc:
        raise FpoCredentialsMissing() from exc
    username = _pick_credential(hits, "username")
    password = _pick_credential(hits, "password")
    if username is not None and password is not None:
        return username, password
    raise FpoCredentialsMissing(found_keys=[hit.path for hit in hits])


def _credential_hits(mapping):
    """Every username/password key we recognize, in walk order. Values stay on the hit."""
    hits = []

    def walk(node, path, section_name):
        for key, value in _mapping_items(node):
            key_text = str(key)
            canon = _canon_key(key_text)
            here = path + (key_text,)
            if _is_table(value):
                walk(value, here, canon)
                continue
            role, rank = _credential_role(canon, section_name, path, len(hits))
            if role is None:
                continue
            text = "" if value is None else str(value).strip()
            hits.append(_CredentialHit(role, text, ".".join(here), rank))

    walk(mapping, (), "")
    return hits


def _credential_role(canon, section_name, path, order):
    """(role, rank). Lower rank wins. Top-level FPO_* beats a nested copy, which beats [fpo]."""
    depth = len(path)
    if canon == "fpo_username":
        return "username", (0 if depth == 0 else 1, depth, order)
    if canon == "fpo_password":
        return "password", (0 if depth == 0 else 1, depth, order)
    if section_name == "fpo" and canon == "username":
        return "username", (2, depth, order)
    if section_name == "fpo" and canon == "password":
        return "password", (2, depth, order)
    return None, None


def _pick_credential(hits, role):
    chosen = [hit for hit in hits if hit.role == role and hit.value]
    if not chosen:
        return None
    chosen.sort(key=lambda hit: hit.rank)
    return chosen[0].value


def _canon_key(key):
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().casefold()).strip("_")


def _is_table(value):
    if value is None or isinstance(value, (str, bytes, int, float, bool)):
        return False
    return callable(getattr(value, "items", None)) or callable(getattr(value, "keys", None))


def _mapping_items(mapping):
    if isinstance(mapping, dict):
        return list(mapping.items())
    items = getattr(mapping, "items", None)
    if callable(items):
        try:
            return list(items())
        except Exception:
            return []
    keys = getattr(mapping, "keys", None)
    if not callable(keys):
        return []
    found = []
    try:
        key_list = list(keys())
    except Exception:
        return []
    for key in key_list:
        try:
            found.append((key, mapping[key]))
        except Exception:
            continue
    return found


class _CredentialHit:
    def __init__(self, role, value, path, rank):
        self.role = role
        self.value = value
        self.path = path
        self.rank = rank


def is_closed_status(status):
    """Billed and Paid stay off the default list. Unpaid stays on it."""
    tokens = re.findall(r"[a-z0-9]+", (status or "").casefold())
    return any(token in _CLOSED_STATUS_WORDS for token in tokens)


def is_blocked_response(status_code, headers, body):
    """True when Cloudflare, not FPO, is answering the login."""
    folded = {}
    for key, value in (headers or {}).items():
        folded[str(key).lower()] = str(value).lower()
    if folded.get("cf-mitigated"):
        return True
    sample = (body or "")[:12000].lower()
    if any(marker in sample for marker in _CHALLENGE_MARKERS):
        return True
    if status_code in {403, 503} and "cloudflare" in folded.get("server", ""):
        return True
    return False


class FpoSession(requests.Session):
    """requests session that can POST the login form once and nothing else."""

    def __init__(self):
        super().__init__()
        self._allowed_post = None

    def allow_login_post(self, url):
        self._allowed_post = url

    def post(self, url, *args, **kwargs):
        if not self._allowed_post or not _same_request_target(url, self._allowed_post):
            raise FpoReadOnlyError()
        self._allowed_post = None
        return super().post(url, *args, **kwargs)

    def put(self, url, *args, **kwargs):
        raise FpoReadOnlyError()

    def patch(self, url, *args, **kwargs):
        raise FpoReadOnlyError()

    def delete(self, url, *args, **kwargs):
        raise FpoReadOnlyError()


def login(username, password, session=None, login_url=LOGIN_URL):
    """Sign in. Returns the session. Raises FpoBlocked or FpoLoginFailed."""
    session = session or FpoSession()
    if not isinstance(session, FpoSession):
        raise FpoError("FPO sign-in needs an FpoSession.")
    try:
        page = session.get(login_url, headers=_HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise FpoError("Could not reach FPO. Check the connection and try again.") from exc
    _raise_if_blocked(page)
    if page.status_code >= 400:
        raise FpoError(f"FPO login page returned HTTP {page.status_code}.")
    form = parse_login_form(page.text, page.url)
    if not form:
        raise FpoError("FPO login page did not include a sign-in form.")
    payload = dict(form["fields"])
    payload[form["username_field"]] = username
    payload[form["password_field"]] = password
    session.allow_login_post(form["action"])
    try:
        posted = session.post(
            form["action"],
            data=payload,
            headers={**_HEADERS, "Referer": page.url},
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise FpoError("Could not reach FPO. Check the connection and try again.") from exc
    _raise_if_blocked(posted)
    if posted.status_code >= 400 or _still_on_login(posted):
        raise FpoLoginFailed()
    return session


def fetch_batches(session):
    """Every batch on the applicator list, following pagination."""
    return _collect_pages(session, BATCHES_URL, parse_batch_list_html, "batch list")


def fetch_batch(session, internal_id):
    """Jobs on one batch. internal_id is the URL id, not the batch number."""
    url = f"{BASE_URL}/applicators/{APPLICATOR_ID}/batches/{internal_id}"
    seen = set()
    jobs = []
    pages = 0
    while url and url not in seen and pages < MAX_LIST_PAGES:
        seen.add(url)
        pages += 1
        try:
            response = session.get(url, headers=_HEADERS, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            raise FpoError("Could not reach FPO. Check the connection and try again.") from exc
        _raise_if_blocked(response)
        if response.status_code >= 400:
            raise FpoError(f"FPO batch page returned HTTP {response.status_code}.")
        parsed = parse_batch_html(response.text, response.url)
        if not parsed["jobs"] and pages == 1:
            body = response.text.casefold()
            if "job #" not in body and "job#" not in body:
                raise FpoError("FPO batch page did not include a jobs table.")
        jobs.extend(parsed["jobs"])
        url = parsed.get("next_url")
    deduped = []
    seen_jobs = set()
    for job in jobs:
        if job["job_number"] in seen_jobs:
            continue
        seen_jobs.add(job["job_number"])
        deduped.append(job)
    return {"jobs": deduped}


def fetch_job_detail(session, job_number):
    """Crop, pest, comments, and application window. Failure returns blanks."""
    detail = blank_job_detail()
    url = f"{BASE_URL}/partnerships/{PARTNERSHIP_ID}/jobs/{job_number}"
    try:
        response = session.get(url, headers=_HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException:
        return detail
    if is_blocked_response(response.status_code, response.headers, response.text):
        return detail
    if response.status_code >= 400:
        return detail
    try:
        return parse_job_detail_html(response.text)
    except Exception:
        return detail


def find_batch(batches, number):
    """Match the pilot's batch number to a list row. Internal id stays on the row."""
    wanted = _batch_key(number)
    if not wanted:
        return None
    for batch in batches or []:
        if _batch_key(batch.get("number")) == wanted:
            return batch
    return None


def blank_job_detail():
    return {"crop": "", "pest": "", "comments": "", "application_window": ""}


def parse_login_form(html, page_url):
    """Form action, hidden fields (including the authenticity token), and field names."""
    soup = _soup(html)
    form = None
    for candidate in soup.find_all("form"):
        if candidate.find("input", attrs={"type": _is_password_type}):
            form = candidate
            break
    if form is None:
        return None
    action = urljoin(page_url or LOGIN_URL, form.get("action") or page_url or LOGIN_URL)
    fields = {}
    text_fields = []
    password_field = None
    for element in form.find_all(["input", "textarea", "select"]):
        name = element.get("name")
        if not name:
            continue
        field_type = (element.get("type") or "text").lower()
        if field_type in {"submit", "image", "button", "reset"}:
            continue
        if field_type == "password":
            password_field = name
            continue
        if field_type in {"checkbox", "radio"} and not element.has_attr("checked"):
            continue
        value = element.get("value") if element.get("value") is not None else ""
        if element.name == "select":
            selected = element.find("option", selected=True) or element.find("option")
            value = selected.get("value") if selected and selected.get("value") is not None else ""
        if field_type == "hidden":
            fields[name] = value
            continue
        text_fields.append((name, field_type, element))
        fields.setdefault(name, value)
    username_field = _pick_username_field(text_fields)
    if not username_field or not password_field:
        return None
    fields.pop(username_field, None)
    submit = form.find("input", attrs={"type": _is_submit_type})
    if submit is not None and submit.get("name"):
        fields[submit["name"]] = submit.get("value") or ""
    button = form.find("button")
    if button is not None and button.get("name") and button["name"] not in fields:
        button_type = (button.get("type") or "submit").lower()
        if button_type == "submit":
            fields[button["name"]] = button.get("value") or button.get_text(" ", strip=True)
    token = fields.get("authenticity_token") or fields.get("csrf_token") or fields.get("_token")
    return {
        "action": action,
        "fields": fields,
        "username_field": username_field,
        "password_field": password_field,
        "authenticity_token": token or "",
    }


def parse_batch_list_html(html, page_url=BATCHES_URL):
    table = _best_table(html, _BATCH_HEADERS, required=("number", "status"))
    if table is None:
        return {"batches": [], "next_url": _next_page_url(_soup(html), page_url)}
    headers, rows = table
    batches = []
    for row in rows:
        number = _cell(row, "number")
        internal_id = row.get("number_id") or ""
        if not number and not internal_id:
            continue
        batches.append({
            "number": number,
            "internal_id": internal_id,
            "schedule_date": _cell(row, "schedule_date"),
            "status": _cell(row, "status"),
            "pilot": _cell(row, "pilot"),
            "total_acres": _cell(row, "total_acres"),
            "products": _cell(row, "products"),
            "customers": _cell(row, "customers"),
            "growers": _cell(row, "growers"),
            "airports": _cell(row, "airports"),
            "comments": _cell(row, "comments"),
            "job_types": _cell(row, "job_types"),
            "closed": is_closed_status(_cell(row, "status")),
        })
    return {"batches": batches, "next_url": _next_page_url(_soup(html), page_url)}


def parse_batch_html(html, page_url=""):
    table = _best_table(html, _JOB_HEADERS, required=("job_number", "acres"))
    jobs = []
    if table is not None:
        _headers, rows = table
        for row in rows:
            job_number = row.get("job_number_id") or _digits(_cell(row, "job_number"))
            if not job_number:
                continue
            acres = _decimal_text(_cell(row, "acres"))
            gpa = _decimal_text(_cell(row, "gpa"))
            jobs.append({
                "job_number": job_number,
                "release_start": _cell(row, "release_start"),
                "status": _cell(row, "status"),
                "job_type": _cell(row, "job_type"),
                "acres": acres,
                "products_text": _cell(row, "products"),
                "gpa": gpa,
                "customer": _cell(row, "customer"),
                "grower": _cell(row, "grower"),
                "fields": parse_fields(_cell(row, "fields"), row.get("fields_links") or []),
                "fields_text": "",
            })
            jobs[-1]["fields_text"] = ", ".join(jobs[-1]["fields"])
    return {
        "jobs": jobs,
        "page_url": page_url,
        "next_url": _next_page_url(_soup(html), page_url),
    }


def parse_job_detail_html(html):
    """Best-effort crop, pest, comments, and application window. Never raises."""
    detail = blank_job_detail()
    try:
        soup = _soup(html)
    except Exception:
        return detail
    labeled = []
    for row in soup.find_all("tr"):
        cells = row.find_all(["th", "td"])
        if len(cells) >= 2:
            labeled.append((clean_text(cells[0].get_text(" ", strip=True)), clean_text(cells[1].get_text(" ", strip=True))))
    for term in soup.find_all("dt"):
        value = term.find_next_sibling("dd")
        if value is not None:
            labeled.append((clean_text(term.get_text(" ", strip=True)), clean_text(value.get_text(" ", strip=True))))
    for label in soup.find_all("label"):
        sibling = label.find_next_sibling(["span", "div", "p", "dd"])
        if sibling is not None:
            labeled.append((clean_text(label.get_text(" ", strip=True)), clean_text(sibling.get_text(" ", strip=True))))
    for label, value in labeled:
        _assign_detail(detail, label, value)
    if not any(detail.values()):
        for line in soup.get_text("\n", strip=True).splitlines():
            match = re.match(r"([^:]{2,40}):\s*(.+)", line.strip())
            if match:
                _assign_detail(detail, match.group(1), match.group(2))
    return detail


def parse_fields(text, links=None):
    """Field names from a cell. Keeps 'Dave 30' together. Splits 'B-3 B-4'."""
    names = [clean_text(link) for link in (links or []) if clean_text(link)]
    if len(names) > 1:
        return names
    raw = clean_text(text)
    if not raw and names:
        return names
    parts = [part.strip() for part in re.split(r"\s*[,;/|]\s*", raw) if part.strip()]
    if len(parts) == 1:
        tokens = parts[0].split()
        if len(tokens) > 1 and all(re.search(r"\d", token) for token in tokens):
            return tokens
    return parts


def clean_text(value):
    return " ".join(str(value or "").replace("\xa0", " ").split())


def _collect_pages(session, start_url, parser, label):
    url = start_url
    seen = set()
    found = []
    pages = 0
    while url and url not in seen and pages < MAX_LIST_PAGES:
        seen.add(url)
        pages += 1
        try:
            response = session.get(url, headers=_HEADERS, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            raise FpoError("Could not reach FPO. Check the connection and try again.") from exc
        _raise_if_blocked(response)
        if _still_on_login(response):
            raise FpoLoginFailed()
        if response.status_code >= 400:
            raise FpoError(f"FPO {label} returned HTTP {response.status_code}.")
        parsed = parser(response.text, response.url)
        found.extend(parsed.get("batches", []))
        url = parsed.get("next_url")
    deduped = []
    seen_ids = set()
    for batch in found:
        key = batch.get("internal_id") or _batch_key(batch.get("number"))
        if key in seen_ids:
            continue
        seen_ids.add(key)
        deduped.append(batch)
    return deduped


def _raise_if_blocked(response):
    if is_blocked_response(response.status_code, response.headers, response.text):
        raise FpoBlocked()


def _still_on_login(response):
    url = (getattr(response, "url", "") or "").lower()
    on_login = "/account/login" in url or url.rstrip("/").endswith("/login")
    if not on_login:
        return False
    body = (getattr(response, "text", "") or "").lower()
    return 'type="password"' in body or "type='password'" in body


def _best_table(html, aliases, required):
    soup = _soup(html)
    best = None
    best_score = 0
    for table in soup.find_all("table"):
        parsed = _parse_table(table, aliases)
        if parsed is None:
            continue
        headers, rows = parsed
        names = set(headers.values())
        if not set(required).issubset(names):
            continue
        score = len(names) * 10 + len(rows)
        if score > best_score:
            best = (headers, rows)
            best_score = score
    return best


def _parse_table(table, aliases):
    header_row, header_cells = _header_cells(table, aliases)
    if not header_cells:
        return None
    headers = {}
    for index, cell in enumerate(header_cells):
        key = aliases.get(clean_text(cell.get_text(" ", strip=True)).casefold())
        if key and key not in headers:
            headers[index] = key
    if not headers:
        return None
    rows = []
    for tr in table.find_all("tr"):
        if tr is header_row:
            continue
        cells = tr.find_all(["td", "th"])
        if not cells or all(cell.name == "th" for cell in cells):
            continue
        row = {}
        for index, key in headers.items():
            if index >= len(cells):
                row[key] = ""
                continue
            cell = cells[index]
            row[key] = clean_text(cell.get_text(" ", strip=True))
            link = _meaningful_link(cell)
            if link:
                row[key + "_href"] = link
                row[key + "_id"] = _id_from_href(link)
            links = [clean_text(a.get_text(" ", strip=True)) for a in cell.find_all("a")]
            links = [item for item in links if item]
            if links:
                row[key + "_links"] = links
        if any(row.get(key) or row.get(key + "_id") for key in headers.values()):
            rows.append(row)
    return headers, rows


def _header_cells(table, aliases):
    thead = table.find("thead")
    if thead is not None:
        cells = thead.find_all("th")
        if cells and _looks_like_headers(cells, aliases):
            return thead.find("tr"), cells
    first = table.find("tr")
    if first is None:
        return None, []
    cells = first.find_all(["th", "td"])
    if cells and _looks_like_headers(cells, aliases):
        return first, cells
    return None, []


def _looks_like_headers(cells, aliases):
    labels = [clean_text(cell.get_text(" ", strip=True)).casefold() for cell in cells]
    return any(label in aliases for label in labels)


def _meaningful_link(cell):
    for anchor in cell.find_all("a"):
        href = anchor.get("href") or ""
        if re.search(r"/(batches|jobs)/\d+", href):
            return href
    anchor = cell.find("a")
    return anchor.get("href") if anchor is not None else ""


def _id_from_href(href):
    match = re.search(r"/(?:batches|jobs)/(\d+)", href or "")
    return match.group(1) if match else ""


def _next_page_url(soup, page_url):
    rel_next = soup.find("a", rel=_rel_is_next)
    if rel_next is not None and rel_next.get("href"):
        return urljoin(page_url or BASE_URL, rel_next["href"])
    for anchor in soup.select(".pagination a, .pager a, nav a, ul.pagination a"):
        text = clean_text(anchor.get_text(" ", strip=True)).casefold()
        if text in {"next", "next ›", "next »", "›", "»", ">"} and anchor.get("href"):
            return urljoin(page_url or BASE_URL, anchor["href"])
    return None


def _rel_is_next(value):
    if not value:
        return False
    if isinstance(value, (list, tuple)):
        value = " ".join(value)
    return "next" in str(value).lower()


def _assign_detail(detail, label, value):
    key = clean_text(label).casefold().rstrip(":")
    value = clean_text(value)
    if not value or value.casefold() in {"n/a", "na", "none", "-"}:
        return
    if key in _CROP_LABELS and not detail["crop"]:
        detail["crop"] = value
    elif key in _PEST_LABELS and not detail["pest"]:
        detail["pest"] = value
    elif key in _COMMENT_LABELS and not detail["comments"]:
        detail["comments"] = value
    elif key in _WINDOW_LABELS and not detail["application_window"]:
        detail["application_window"] = value


def _pick_username_field(text_fields):
    for name, field_type, _element in text_fields:
        if field_type == "email":
            return name
    for name, _field_type, element in text_fields:
        blob = " ".join([
            name or "",
            element.get("id") or "",
            element.get("placeholder") or "",
            element.get("autocomplete") or "",
        ]).casefold()
        if any(hint in blob for hint in _USERNAME_HINTS):
            return name
    if text_fields:
        return text_fields[0][0]
    return None


def _cell(row, key):
    return row.get(key) or ""


def _digits(value):
    match = re.search(r"\d+", value or "")
    return match.group(0) if match else ""


def _decimal_text(value):
    match = re.search(r"-?\d+(?:\.\d+)?", (value or "").replace(",", ""))
    if not match:
        return ""
    return str(Decimal(match.group(0)))


def _batch_key(number):
    text = clean_text(number)
    if not text:
        return ""
    if re.fullmatch(r"\d+", text):
        return str(int(text))
    return text.casefold()


def _same_request_target(left, right):
    return clean_text(left).rstrip("/") == clean_text(right).rstrip("/")


def _is_password_type(value):
    return str(value or "").lower() == "password"


def _is_submit_type(value):
    return str(value or "").lower() == "submit"


def _soup(html):
    from bs4 import BeautifulSoup
    return BeautifulSoup(html or "", "html.parser")
