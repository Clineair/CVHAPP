# Inventory

**Inventory** is a Home button, the same kind as Equipment and Yearly Items. Tap it to open the inventory screen. **Back to Home** returns to Pilot. You do not pick a Driver Name first. Who received a delivery, who sprayed, and who released a pickup are chosen on the form. Batch Sheet stays under Pilot, Part 137.

**How to use Inventory** is closed at the top. Open it for the steps: upload the Loading Sheet, log the delivery, mark the job sprayed, record leftovers, then check On hand. Each box also has a **?** with a short explanation. Tap **Clear** on a button row to undo that choice. Save still asks you to pick who delivered it, where it went, who owns it, and who received it.

## What it stores

Same spreadsheet the app already uses for FRAT:

- the `frat_sheet_id` secret, or
- the sheet named in `frat_sheet_name`, or
- **CVH FRAT Log**

New tabs, created the first time something is saved. Existing tabs are not changed.

- `Inventory_Deliveries` — product that arrived
- `Inventory_Usage` — product subtracted when a job is marked sprayed, with the vendor
- `Inventory_Pickups` — residual the vendor's person picked up, with their name, initials, and the CVH driver who released it
- `Inventory_Loaded_Jobs` — Loading Sheet jobs already loaded, and the last sheet that was loaded. This is what comes back after the app is reopened.

The service account in `gcp_service_account` must be an Editor on that spreadsheet. If FRAT already saves, it already is. If a save fails, share the spreadsheet with that service account as Editor.

A delivery ticket can be a photo or a PDF. Only the file name is stored. The file is not uploaded to Drive. The receipt uploader is only for employee receipts.

## Log delivery

**From FPO job** is at the top. The upload button and **Last sheet loaded** sit side by side (on a phone the last-sheet box drops under the button). The box shows the batch number, each job number with the grower, and the Pacific date and time that sheet was loaded. It reads the saved record, so it is still there after the app is reopened. Before anything has been loaded it says **None yet**.

Uploading the same batch again does not add those jobs a second time. The note says **Batch 85 is already loaded — nothing added.** A later sheet for that batch adds only job numbers that were not already there. If the PDF has no batch number, the file itself is the check. Combined totals count each job once.

Tap one or more jobs. Each job is its own block:

Casey Nguyen Job# 1001

Products Needed:

InterLock - 2 gallons

Patriot - 9.1 oz

The amount beside the name is the sheet's Gallons column when that column is above zero, shown as gallons (2.00 becomes 2 gallons, 7.50 becomes 7.5 gallons). When Gallons is 0, the amount is the Total Volume in the printed unit (9.1 ounces becomes 9.1 oz). The delivered box starts empty. The unit buttons start on gal or oz (dry) to match. Lot number and EPA number are optional on each row. With more than one job selected, each job stays listed and a **Combined** block adds gallons together and ounces together.

Product delivered from, where it went, who owns it, who received it, the ticket (photo or PDF), and notes apply to the whole delivery. If the Loading Sheet customer or Product Provided By matches one supplier (Valley Ag Service matches Valley Ag), that supplier is selected. **Save delivery** writes one `Inventory_Deliveries` row for each product with an amount filled in, and stores that job number on the row. Customer is the grower on that job when the customer box is left blank. One tap writes that set of rows once, in a single Sheets update. If Google answers that it is busy, the page says **Google is busy, try again in a minute.** A retry of that save does not add the row twice. The page then says **Delivery saved**. The same ticket photo or PDF cannot be saved again. Its SHA-256 is stored in **Photo hash** on `Inventory_Deliveries`. If that tab is only 19 columns wide, the app adds a column before it writes the header. A repeat says that photo was already saved on that date for that job number, and nothing is added. There is no save-anyway for the same file. Blank boxes are skipped. If that job and product were already saved, the app warns and does not write until **Save this delivery anyway**. A second tap of Save does not silently write another row. The confirmation lists what was saved. Those product names are the same ones Job sprayed subtracts. If the sheet has no Total Volume, the needed amount falls back to rate per acre times acres.

**Count from photo** sits under the delivery ticket. It runs on a picture, not a PDF. The app sends the photo to a vision model and fills the amount boxes for products that match the selected jobs (Interlock matches InterLock). A case labeled 2 X 2.5 GAL counts as 5 gal, and a loose 2.5 gal jug of the same product is added to that. Nothing is saved by the count. The note says **Check these numbers before saving.** A product in the photo that is not on the selected jobs is listed on its own, with a button to add it under **Add a product not on a job**.

If no AI key is set, the button is off and the caption says **Photo counting needs an AI key in the app settings.**

On Streamlit Cloud, open the app, then **App settings** and **Secrets**. Add one of these. If both keys are present, the xAI key is used. `INVENTORY_VISION_MODEL` is optional.

```toml
XAI_API_KEY = "xai-paste-the-key-here"
INVENTORY_VISION_MODEL = "grok-4.3"
```

Or, instead of the xAI key:

```toml
OPENAI_API_KEY = "sk-paste-the-key-here"
INVENTORY_VISION_MODEL = "gpt-4o"
```

Leave out `INVENTORY_VISION_MODEL` to use grok-4.3 for xAI, or gpt-4o for OpenAI. The photo is rotated upright and shrunk before it is sent. If xAI is busy, the app tries again. If a chosen model name is no longer available, the count uses grok-4.3 and says so. The key is not shown on the page and is not written into the spreadsheet.

**Add a product not on a job** is the earlier single-product form, folded away until you open it.

Date defaults to today, Pacific time. Product delivered from is Ferrovia, Valley Ag, McGregor, Midstate, Wilbur Ellis Spokane, Wilbur Ellis Mt Vernon, Helena, and Simplot (`SUPPLIERS` in `inventory.py`). On the manual form, product buttons start from the batch-sheet names (InterLock, Patriot, Preference, Stinger, Prowl H2O, Crosshair, Whetstone, Panoramic 2 SL) plus any name saved before. **Other** takes a typed name.

Quantity and a unit: gal, qt, pt, fl oz, oz (dry), lb, or jug/case. Liquids are also stored as gallons (4 qt = 1 gal, 8 pt = 1 gal, 128 fl oz = 1 gal). Dry weight is also stored as pounds (16 oz = 1 lb). jug/case is a count and is not converted.

Delivered to is Heli2, Heli3, Heli4, or Shop (891 Prater). Ownership is Customer-provided or CVH-owned. If it is customer-provided and Customer is left blank, Customer becomes the supplier name. Received by is the IFTA `DRIVERS` list.

## Adjust / correct

**Adjust / correct** sits with Log delivery, On hand, Job sprayed, and Residual product. Use it when a ticket photo was counted wrong. The original delivery stays, and the same photo is still blocked from being saved again.

Pick the delivery from the recent list (date, supplier, product, quantity, unit, and job number), or tap Clear and pick the vendor, product, and where it is. Enter a plus or minus amount in that product's unit, such as +6 oz (dry). The reason starts as **Photo misread** and has to be filled in. **Save adjustment** writes one `Inventory_Deliveries` row with an `ADJ-` entry id. Notes hold the reason and the entry id being corrected. The ticket name and photo hash are left blank. Gallons and pounds convert the same way as a delivery (16 oz dry = 1 lb). On hand, Residual product, and Recent deliveries include that row. Recent deliveries label it **Adjustment**. If the correction would put on hand below zero, it is not saved until **Save this adjustment anyway**.

## On hand

On hand is delivered minus sprayed minus picked up, kept separate for each vendor and product. The place it was delivered (Heli2, Heli3, Heli4, or Shop) is shown as extra detail. It is not one pile per product name. The row shows the units that were logged and the gallons or pounds.

Recent deliveries list the supplier on each row. An adjustment is labeled Adjustment. On hand shows Adjustment in the Note column when a correction is included in that product.

## Batch jobs

**Batch jobs** lists every job on a loaded batch: job number, customer, field, acres, and the product amounts. Each job has **Cancel job** and **Edit job**. A job that already has a spray also has **Adjust acres**.

A job with some acres sprayed, and more than 1 acre still left against the plan, shows **Partial** with the sprayed acres, the planned acres, and the acres left, such as **Partial · 60 / 100 ac sprayed · 40 ac left**. When cumulative sprayed acres reach the plan within 1 acre, or go above it, the job shows **Completed**. If sprayed acres exceed the plan by more than 1 acre, the job is still Completed and the overage is on the badge, such as **Completed · 103 / 100 ac sprayed · 3 ac over**.

Cancel asks you to confirm. The row stays. It is not deleted. If that job was marked sprayed, every active spray pass is marked undone, which is the same subtraction in reverse, and the product is on hand again at the mix site. If the job was delivered but never sprayed, nothing was subtracted, so the product stays on hand and is not added a second time. **Undo cancel** puts the job back and, when spray passes were released, deducts those same rows again.

Edit changes a product name, its rate per acre, or the planned acres. The job's amount is rate times acres. If the job was sprayed, the old spray is undone and the new rate is deducted for the acres already sprayed, so a partial job stays partial and inventory moves by the difference. A short product is still saved, with a warning. A job that was not sprayed only changes the plan. On hand does not move until it is sprayed.

**Adjust acres** is for the actual acres sprayed, after a Partial or Completed spray. Sign in with the time-sheet PIN. Add or subtract acres, such as +5 or -8, or set a new actual sprayed acres total, and enter a short reason. Saving rewrites that job's spray at the new acre total: more product is deducted when acres go up, and product returns to On hand when acres go down. A short product is still saved, with a warning. The job's Partial or Completed badge follows the new total. A job that has not been sprayed yet is marked sprayed under **Job sprayed**, then acres can be adjusted. Edit job still changes the plan.

Every cancel, undo, edit, and acre adjustment is an `Inventory_Job_Audit` row: the PIN user, Pacific time, the job, the amounts before and after, the reason when acres were adjusted, and the inventory change. The log is on the Batch jobs screen.

**Build revised sheet** reprints that batch in the approved batch-sheet layout, without cancelled jobs and with the edits. Loads are planned again. The sheet says **Revised** with the date and time. Total product plus the initial mixtank water still has to fit the batch tank. Each product shows its rate per acre beside the batch amount, and liquid amounts are gallons plus leftover ounces. The last row of each job's product table is **Total**, with each product's full-job amount and separate liquid and dry totals.

Sign in with the time-sheet PIN first. The name on the audit row is that PIN user.

## FPO job completed emails

A routine outside the app appends one row per email to the **FPO_Completions** tab on the same spreadsheet as inventory (`frat_sheet_id`, or the sheet named in `frat_sheet_name`, otherwise CVH FRAT Log). Opening Inventory processes rows whose status is `new`. **Sync FPO completions** on Batch jobs does the same thing again.

Each new email deducts product for that email's `acres_applied`, at the job's rate per acre. A product with no rate uses its planned amount in proportion to those acres. The usage date is the email's application date. A first email for 60 acres on a 100 acre job leaves the job **Partial · 60 / 100 ac sprayed · 40 ac left**. A later email for the same job number with a different message id deducts that email's acres and adds them to the sprayed total. When the cumulative acres reach the plan within 1 acre, the job shows **Completed**, the date, and **via FPO email**.

If `acres_applied` is blank or cannot be read, the remaining planned acres are used and the row is `mismatch`, so the fallback is visible and the same acres are not deducted twice. If the job is already complete and a later email still has positive acres, those acres are deducted and the row is `mismatch`, with a note that an additional pass was applied. If cumulative sprayed acres exceed the plan by more than 1 acre, the applied acres are still deducted, the job stays Completed, and the overage is noted. A cancelled job is not sprayed. A job number that is not loaded stays `unmatched`. The same job number and message id are not processed twice.

## Job sprayed

Generating a batch sheet does not subtract anything. After a batch sheet is generated, or after the Loading Sheets PDF is uploaded under **Job sprayed**, each waiting job is a button (job number and grower).

Open one, set **Acres sprayed** (it starts at the job acres, or at the acres left on a Partial job), and the amounts recompute as rate per acre times acres. Each product shows a vendor button row. The app picks the vendor from the Loading Sheet customer or Product Provided By (`Valley Ag Service` matches Valley Ag; other names match a supplier when the text contains that name or starts with it). If nothing matches, it uses the oldest delivery that still has that product. The pilot can change the vendor. Pick Heli2, Heli3, or Heli4 and the driver, then **Mark sprayed**. That writes `Inventory_Usage`, including the vendor, and On hand goes down. If a product would go negative, the rows are still saved and a warning is shown.

A Partial job stays listed so the remaining acres can be recorded. A Completed job is not offered again. **Undo last spray** puts the most recent spray pass back. Earlier passes on the same job stay, so undoing the finishing pass returns a Partial job to the list.

## Residual product

**Residual product** lists each vendor. Under a vendor, each product with amount left shows Delivered, Sprayed, Picked up, and Amount Left, in the logged unit and in gallons or pounds. A vendor with nothing left gets a note instead of a product list.

**Picked up** beside a product asks for the amount (it starts at the full amount left, in that product's unit), the date (today, Pacific), **Picked up by (name)**, **Initials** (2 to 4 letters, saved in capitals), **Released by (CVH)** from the driver buttons, and notes. Save stays off until the name and the initials are both filled. The person who picks up the residual is the vendor's person, so that name and those initials are required. Released by is the CVH driver who handed it over. Saving writes `Inventory_Pickups` and subtracts from Amount Left. More than the amount left shows a warning and is still saved. The pickup history on this view shows the initials.
