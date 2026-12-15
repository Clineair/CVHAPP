# Employee receipts

Each employee page (EMPLOYEES → name) has **Time Sheet** and **🧾 Receipts**
buttons. Receipts uses the same PIN as the time sheet, and a remembered phone
opens only that employee's receipts.

## What an employee does

1. Tap **🧾 Receipts**, then **🧾 Add a receipt**.
2. **Take a photo** (in-page camera), **Upload a photo or PDF** (on a phone
   this also offers the full camera), or **No receipt copy** when there is no
   paper or photo. A no-copy receipt skips the photo and OCR, and requires a
   short note explaining why (for example lost, or card statement only). That
   reason is stored in Notes as `No receipt copy: …`, and lists show **No photo**
   instead of an Open link.
3. When a photo is provided, the app reads it and fills in Date, Amount, Receipt
   number, and Vendor. The employee checks them and types the Purpose and any notes.
4. **Receipt complete** checks the date, amount, and purpose. Then two menus
   appear: **Job** (CVH, BNSF, Forestry, Other) and **Expense type** (Fuel,
   Parts, Meals, Lodging, Supplies, Other). Both are required.
5. **Save receipt** uploads the photo to Drive and adds one row to the
   **Receipts** tab (created on the first save).
6. **My receipts** lists their receipts and a totals table for this pay
   period, last pay period, or all time: for each job, one line per expense
   type, then a job subtotal, then an all-jobs total.

## Subscriptions

**Subscriptions** is a receipt category for software and online services
(ForeFlight, Grok Bot, and the like). It sits just before Other. A saved row
uses Category `Subscriptions`, Job `CVH`, and Expense Type `Subscriptions`.
No extra submenu. Purpose is the only description required, same as Dues.

## Aircraft on an equipment receipt

The Equipment category lists **Aircraft** first, then **Ground equipment**.
The aircraft are the tails from `flight_time.FLIGHT_AIRCRAFT`, plus any
weight-and-balance registration that is not already in that list. Today that
is N893PC, N480ML, and N480MT. A tail that is not in those lists is not added.
An older share such as `N480ML=33.44` checks that aircraft when the receipt
is edited. Share totals are unchanged.

## If the phone reloads

The open page is kept in the address (`?page=employees&who=...&section=receipts`).
A new visit with no page in the address still opens the Pilot calculator, because
that is the weight-and-balance start screen. If the phone reloads or reconnects
while a receipt is open, it comes back to Receipts for that employee. Amount,
purpose, and the other typed fields come back with it. The photo does not fit
in the address, so it has to be chosen again. The form stays on screen and says so.

## Credits and refunds

Check **This is a credit / refund** and type the amount as a positive number,
for example `25.00`. The Receipts row stores that as a negative Amount
(`-25.00`). Lists, the office summary, equipment shares, and the receipts
summary email show it as `-$25.00 credit`. Totals subtract credits from
charges. Zero is still rejected, and typing a minus sign in the amount box is
still rejected. A fuel credit subtracts IFTA gallons only when gallons were
entered. The photo is optional the same way it is for any other receipt,
including **No receipt copy**.

## Menus

`employee_receipts.RECEIPT_JOBS` and `employee_receipts.RECEIPT_EXPENSE_TYPES`
are the only lists. Edit them to add, remove, or reorder choices. They are
stored in separate `Job` and `Expense Type` columns.

## Photo reading

- PDF: text read with pypdf (same as the BL2 bulletin pre-fill).
- Photo (JPEG/PNG/WebP): Tesseract OCR through `pytesseract`. Streamlit Cloud
  installs Tesseract from `packages.txt`. If Tesseract is missing the form says
  so and the employee types the fields.
- HEIC: stored, not read. iPhones normally send JPEG to the browser.

## Storage

- Sheet: `Receipts` tab of the CVH FRAT Log spreadsheet. Columns:
  Saved At, Entry ID, Employee, Date, Amount, Receipt Number, Vendor, Purpose,
  Job, Expense Type, Photo Link, Photo File, Notes. No other tab is written; the FRAT
  log header is never touched.
- Drive: `apps_script/receipt_upload` (see its README) with Streamlit secrets
  `[receipts] apps_script_url` and `upload_token`. One subfolder per employee.
  If not set up, the row still saves with the file name and the employee is
  told to keep the paper receipt.

## Summary email to Patti

- From the company mailbox in `[timesheet_company_mail]` (clineair891@gmail.com,
  Gmail app password), to Patti (`[timesheet_mail].recipient`, or
  `[receipts_mail].recipient` if set).
- Per employee: for each job, totals by expense type and a job subtotal; then
  one "By expense type (all jobs)" line; then each receipt with its Drive photo link.
- Pay periods are two weeks, Sunday to Saturday, counted from Sunday
  2026-11-15 (`RECEIPTS_PERIOD_ANCHOR`). A receipt counts in the period it was
  saved, so a late receipt is never missed or counted twice.
- **Manual:** EMPLOYEES → **Receipts summary** (Ron Cline and Patti only, with
  their PIN; the phone is remembered like the time sheets). Pick the period,
  preview, tick the confirm box, press **Send receipts summary**. Patti is an
  office PIN user (`timesheet_pin.PIN_OFFICE_USERS`): add her hash as
  `[timesheet_pins] "Patti"` with `python tools/make_pin_hash.py --employee Patti`.
  She cannot open any time sheet or employee receipts. Each send is logged in a `Receipts Mail` tab and a second send of
  the same period needs **Send it again**.
- **Automatic (OFF):** `tools/send_receipts_summary.py --send` sends on the
  Monday after a period ends, only if `[receipts_mail] auto_send = true`.
  `deploy/receipts-summary/receipts-summary.yml` is a parked GitHub Actions
  schedule (Mondays 7:30 AM PST). To turn it on: copy it to
  `.github/workflows/`, add repo secret `CVH_STREAMLIT_SECRETS`, set repo
  variable `RECEIPTS_AUTO_SEND = true`, and set `auto_send = true`.

## Running the bi-weekly send from the Grok Bot box (current setup)

GitHub Actions is parked because the repo token cannot push workflow files.
The Monday routine runs on the box instead:

    python3 /workspace/cvhapp_receipts/tools/send_receipts_summary.py --auto

- Secrets: `/workspace/secrets/receipts_summary_secrets.toml` (600; service
  account, sheet id, mailbox settings, and the `[receipts_mail] auto_send`
  switch). The Gmail app password is read from env `CVH_TIMESHEET_GMAIL_APPPW`
  and is never written to that file.
- The last output line starts with `SENT`, `NOT DUE`, `OFF`, `ALREADY SENT`,
  or `ERROR:`. Exit code is 1 only for `ERROR:`.
- `--dry-run [--today YYYY-MM-DD]` shows what `--auto` would do. It sends nothing and writes nothing.
- `--test-send --to ADDR [--period-start YYYY-MM-DD]` sends one copy with
  `TEST: ` in front of the subject. It is not logged, so it never blocks the real send.
