# Inventory

Pilot, Part 137, then **Inventory**, next to Batch Sheet. The buttons are rows, the same kind as Mixtruck and Driver Name, so they open on an iPhone.

## What it stores

Same spreadsheet the app already uses for FRAT:

- the `frat_sheet_id` secret, or
- the sheet named in `frat_sheet_name`, or
- **CVH FRAT Log**

Two new tabs, created the first time something is saved. Existing tabs are not changed.

- `Inventory_Deliveries` — product that arrived
- `Inventory_Usage` — product subtracted when a job is marked sprayed, with the vendor
- `Inventory_Pickups` — residual the vendor's person picked up, with their name, initials, and the CVH driver who released it

The service account in `gcp_service_account` must be an Editor on that spreadsheet. If FRAT already saves, it already is. If a save fails, share the spreadsheet with that service account as Editor.

A delivery ticket photo can be chosen from the camera or the photo library. Only the file name is stored. The picture is not uploaded to Drive. The receipt uploader is only for employee receipts.

## Log delivery

**From FPO job** is at the top. Upload a Loading Sheets PDF, or use jobs already loaded when a batch sheet was generated or a PDF was uploaded for Job sprayed. Tap one or more jobs. The same product on those jobs is one row. It shows how much the jobs need (rate per acre times acres) and a box for the amount that was delivered. The box starts at 0. The unit is a button row, starting as the job's unit. Lot number and EPA number are optional on each row.

Product delivered from, where it went, who owns it, who received it, the ticket photo, and notes apply to the whole delivery. If the Loading Sheet customer or Product Provided By matches one supplier (Valley Ag Service matches Valley Ag), that supplier is selected. **Save delivery** writes one `Inventory_Deliveries` row for each product with an amount above 0, and stores the job numbers on that row. Zeros are skipped. The confirmation lists what was saved. Those product names are the same ones Job sprayed subtracts.

**Add a product not on a job** is the earlier single-product form, folded away until you open it.

Date defaults to today, Pacific time. Product delivered from is Ferrovia, Valley Ag, McGregor, Midstate, Wilbur Ellis Spokane, Wilbur Ellis Mt Vernon, Helena, and Simplot (`SUPPLIERS` in `inventory.py`). On the manual form, product buttons start from the batch-sheet names (InterLock, Patriot, Preference, Stinger, Prowl H2O, Crosshair, Whetstone, Panoramic 2 SL) plus any name saved before. **Other** takes a typed name.

Quantity and a unit: gal, qt, pt, fl oz, oz (dry), lb, or jug/case. Liquids are also stored as gallons (4 qt = 1 gal, 8 pt = 1 gal, 128 fl oz = 1 gal). Dry weight is also stored as pounds (16 oz = 1 lb). jug/case is a count and is not converted.

Delivered to is Heli2, Heli3, Heli4, or Shop (891 Prater). Ownership is Customer-provided or CVH-owned. If it is customer-provided and Customer is left blank, Customer becomes the supplier name. Received by is the IFTA `DRIVERS` list.

## On hand

On hand is delivered minus sprayed minus picked up, kept separate for each vendor and product. The place it was delivered (Heli2, Heli3, Heli4, or Shop) is shown as extra detail. It is not one pile per product name. The row shows the units that were logged and the gallons or pounds.

Recent deliveries list the supplier on each row.

## Job sprayed

Generating a batch sheet does not subtract anything. After a batch sheet is generated, or after the Loading Sheets PDF is uploaded under **Job sprayed**, each waiting job is a button (job number and grower).

Open one, set **Acres sprayed** (it starts at the job acres), and the amounts recompute as rate per acre times acres. Each product shows a vendor button row. The app picks the vendor from the Loading Sheet customer or Product Provided By (`Valley Ag Service` matches Valley Ag; other names match a supplier when the text contains that name or starts with it). If nothing matches, it uses the oldest delivery that still has that product. The pilot can change the vendor. Pick Heli2, Heli3, or Heli4 and the driver, then **Mark sprayed**. That writes `Inventory_Usage`, including the vendor, and On hand goes down. If a product would go negative, the rows are still saved and a warning is shown.

A job that is already sprayed is not offered again. **Undo last spray** puts the most recent one back.

## Residual product

**Residual product** lists each vendor. Under a vendor, each product with amount left shows Delivered, Sprayed, Picked up, and Amount Left, in the logged unit and in gallons or pounds. A vendor with nothing left gets a note instead of a product list.

**Picked up** beside a product asks for the amount (it starts at the full amount left, in that product's unit), the date (today, Pacific), **Picked up by (name)**, **Initials** (2 to 4 letters, saved in capitals), **Released by (CVH)** from the driver buttons, and notes. Save stays off until the name and the initials are both filled. The person who picks up the residual is the vendor's person, so that name and those initials are required. Released by is the CVH driver who handed it over. Saving writes `Inventory_Pickups` and subtracts from Amount Left. More than the amount left shows a warning and is still saved. The pickup history on this view shows the initials.
