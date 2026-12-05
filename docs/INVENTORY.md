# Inventory

Pilot, Part 137, then **Inventory**, next to Batch Sheet. The buttons are rows, the same kind as Mixtruck and Driver Name, so they open on an iPhone.

## What it stores

Same spreadsheet the app already uses for FRAT:

- the `frat_sheet_id` secret, or
- the sheet named in `frat_sheet_name`, or
- **CVH FRAT Log**

Two new tabs, created the first time something is saved. Existing tabs are not changed.

- `Inventory_Deliveries` — product that arrived
- `Inventory_Usage` — product subtracted when a job is marked sprayed

The service account in `gcp_service_account` must be an Editor on that spreadsheet. If FRAT already saves, it already is. If a save fails, share the spreadsheet with that service account as Editor.

A delivery ticket photo can be chosen from the camera or the photo library. Only the file name is stored. The picture is not uploaded to Drive. The receipt uploader is only for employee receipts.

## Log delivery

Date defaults to today, Pacific time. Product delivered from is Ferrovia, Valley Ag, McGregor, Midstate, Wilbur Ellis Spokane, Wilbur Ellis Mt Vernon, Helena, and Simplot (`SUPPLIERS` in `inventory.py`). Product buttons start from the batch-sheet names (InterLock, Patriot, Preference, Stinger, Prowl H2O, Crosshair, Whetstone, Panoramic 2 SL) plus any name saved before. **Other** takes a typed name.

Quantity and a unit: gal, qt, pt, fl oz, oz (dry), lb, or jug/case. Liquids are also stored as gallons (4 qt = 1 gal, 8 pt = 1 gal, 128 fl oz = 1 gal). Dry weight is also stored as pounds (16 oz = 1 lb). jug/case is a count and is not converted.

Delivered to is Heli2, Heli3, Heli4, or Shop (891 Prater). Ownership is Customer-provided or CVH-owned. If it is customer-provided and Customer is left blank, Customer becomes the supplier name. Received by is the IFTA `DRIVERS` list.

## On hand

On hand is deliveries minus sprayed use, by product and place. Customer-provided and CVH-owned product with the same name are one pile. The row shows the units that were logged and the gallons or pounds.

Recent deliveries list the supplier on each row.

## Job sprayed

Generating a batch sheet does not subtract anything. After a batch sheet is generated, or after the Loading Sheets PDF is uploaded under **Job sprayed**, each waiting job is a button (job number and grower).

Open one, set **Acres sprayed** (it starts at the job acres), and the amounts recompute as rate per acre times acres. Pick Heli2, Heli3, or Heli4 and the driver, then **Mark sprayed**. That writes `Inventory_Usage` and On hand goes down. If a product would go negative, the rows are still saved and a warning is shown.

A job that is already sprayed is not offered again. **Undo last spray** puts the most recent one back.
