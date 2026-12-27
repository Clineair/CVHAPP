# Batch Sheet

Pilot → choose the aircraft → Operation **Part 137** → **Mixtruck** (Heli2, Heli3, or Heli4) → **Driver Name** → **Batch Sheet**. Heli4 is the default mixtruck. No driver is selected until someone taps one. The names are the IFTA driver list (`DRIVERS` in app.py). Generate asks for a driver if that row is still empty. The sheet header shows Driver next to Mixtruck and Aircraft.

Generating a sheet does not subtract inventory. Mark the job sprayed under Inventory after it is flown. See `docs/INVENTORY.md`.

The usual path is the Loading Sheets PDF. In Flight Plan Online open the batch, tap Loading Sheets, and upload that PDF. The app reads each job page (acres, products, crop, pest, comments, and the application dates) into the same form as before. Sign-in stays on **Try FPO sign-in** and is not attempted by itself. Paste or CSV is under **Enter a batch by hand**.

## Secrets Ron needs to add

Streamlit Community Cloud → the **CVHAPP** app (not a test app) → Settings → Secrets.

Put these keys at the **very top** of Secrets, above any `[bracket]` line. In TOML, a key written below a `[section]` belongs to that section, and the app used to miss it. Use the AgriSmart login the pilots already use. Create the AcreBlitz key at acreblitzconnect.com. Do not put the real values in git or in this file.

```toml
FPO_USERNAME = "the FPO username"
FPO_PASSWORD = "the FPO password"
ACREBLITZ_API_KEY = "the AcreBlitz API key"
```

`secrets.example.toml` has the same keys with placeholders, already above the first `[section]`.

The app also looks inside nested sections, and an `[fpo]` section with `username` and `password` works. **Try FPO again** reads Secrets again after you save. It never shows the values. If the keys are still missing, the message names only the key names it did find.

The app only signs in and reads batches. It does not create or edit anything on Flight Plan Online.

## If Flight Plan Online blocks the sign-in

Cloudflare sometimes answers the app with a challenge instead of the login page. The app then says **FPO blocked the app's sign-in** and opens a table where the batch can be pasted or uploaded as CSV. The PDF and HTML still generate from that table.

## Mix trucks

| Drive | Batch tank | Pull per load | Max loads per batch |
| --- | --- | --- | --- |
| Heli2 | 160 gal | 20 gal | 8 |
| Heli3 | 200 gal | 25 gal | 8 |
| Heli4 | 200 gal | 20 gal | 10 |

Aircraft max load defaults to 64 gal. N893PC is 64 gal. Beside **Generate batch sheet**, **Max load (gal)** stays blank and uses that default. Type a lower cap when density altitude requires it. A blank box keeps the default. Clear batch empties the override.

Jobs in one batch that share the same products, the same rates per acre, and the same GPA are planned as one acre pool. The pool uses that GPA and the aircraft's normal max load (64 gal for N893PC). Each matching field keeps its own row. One bold combined row and one mixing section cover the pool. The combined row names the pool, GPA, and max load, so the printed sheet does not repeat that summary above the table. A job with different products, rates, or GPA stays on its own plan in the same sheet. The screen shows a note for each pool.

Washington Bulb is the exception. When every job in a pool is Washington Bulb (the grower or customer name contains "Washington Bulb" or "Wa Bulb"), that pool is planned at 5 GPA, and N893PC's max load is 65 gal. Any other aircraft still uses 5 GPA and keeps its normal max load. A typed max load replaces both the 64 gal and 65 gal defaults.

## Checklist before the first real batch

1. Put `FPO_USERNAME` and `FPO_PASSWORD` at the top of the CVHAPP app secrets, above any `[bracket]` line. Save, then click **Try FPO again**. A reboot is only needed if that still does not see them.
2. Open Pilot, select the aircraft, select Part 137, pick a mixtruck and a driver, and open Batch Sheet. Generate stays blocked until a driver is selected.
3. The list should show Number, Schedule Date, Status, Pilot, Total Acres, Customers, and Products. Billed and Paid stay hidden until **Show billed and paid** is on.
4. Load a batch you already know (Batch 85 is the sample in the tests). Check job numbers, acres, growers, and fields.
5. GPA and each product rate should be filled in from Flight Plan Online. Crop and pest fill in when the job page has them. Fix anything that is blank.
6. Generate the sheet. The PDF link opens in a new tab so an iPhone Home Screen icon is not replaced by the PDF viewer. Swipe or tap Done to come back. The batch stays on the page, and Home does not clear it. The HTML download still works if the PDF step fails. Each generated sheet is also saved to **Saved Batch Sheets** so it can be opened later from another phone or computer. If that save fails, the sheet on screen and the downloads still work, and the page shows a warning.
7. On a known job, check loads, gallons per load, batch gallons, the pull, and the top-off against the mix you would actually fly.
8. Mixing order is printed once per section. It starts with water at least half full and agitator on, then dry products before liquids, and InterLock last. When batch sizes differ, step 1 lists the starting water for each batch and the last step says fill with water to batch total. Water is in gallons, never ounces. Dry products say weight ounces. Each product's rate per acre from the loading sheet is printed beside that product's batch amount. The last row of each job's product table is **Total**: each product's full-job amount, plus a liquid total in gal/oz and a dry total in oz or lb/oz when both kinds are on the job.
9. REI lists the products that are not adjuvants. Preference, InterLock, Crosshair, and Whetstone have no REI. An unknown product leaves the REI box empty so you can type the hours.
10. Job comments print in a Comments box, one line each. When a comment belongs to a field, the line starts with that Field #. Application windows print there too.
11. **AcreBlitz Compliance Check** looks up EPA numbers for the loaded products and runs an aerial ESA/PULA check for the field. Enter latitude and longitude (Ellensburg is about 47.00, -120.55), or paste a GeoJSON boundary. **Look up EPA numbers** uses AcreBlitz product search. **Check AcreBlitz Compliance** fills the COMPLIANCE fields from the answer. `none_found` and `unknown` are not treated as clear to spray: the sheet says what AcreBlitz has on record and reminds the crew to verify the container label and EPA Bulletins Live! Two. If `ACREBLITZ_API_KEY` is missing, Batch Sheet still works and the page asks Ron to add the key.
12. **Compliance** is optional. Leave **Compliance status** on **Not checked / omit** and the printed sheet stays unchanged. Choose **Compliant (Federal Label & ESA/PULA)**, **Limits apply — see notes**, or one of the AcreBlitz record statuses to print one compact COMPLIANCE line for the customer: status, date checked, ESA/PULA result, source (default **Federal EPA Label & ESA/PULA**), and any note. Clear batch resets those fields.

## Saved Batch Sheets

**Saved Batch Sheets** is a Home button, and it is also on the Pilot Batch Sheet screen and the Driver screen. It lists every generated sheet, newest first, with batch number, mixtruck, aircraft, driver, growers, acres, and the Pacific date and time. Search by those labels. Open a row to preview the sheet and download the PDF or HTML.

The history is stored on the same spreadsheet as FRAT and inventory (`Batch_Sheets` and `Batch_Sheet_Files` tabs, created on the first save). HTML and PDF files are also copied to the Google Drive folder **CVH Saved Batch Sheets** when the service account can use Drive. The folder link is shown at the top of the page. A PDF dropped into that folder appears in the same list.

**Upload Batch Sheet PDF** saves a sheet that was made outside CVHAPP. Label, batch number, mixtruck, and driver are optional.
