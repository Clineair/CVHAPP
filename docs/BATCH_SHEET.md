# Batch Sheet

Pilot → choose the aircraft → Operation **Part 137** → **Mixtruck** (Heli2, Heli3, or Heli4) → **Driver Name** → **Batch Sheet**. Heli4 is the default mixtruck. No driver is selected until someone taps one. The names are the IFTA driver list (`DRIVERS` in app.py). Generate asks for a driver if that row is still empty. The sheet header shows Driver next to Mixtruck and Aircraft.

Generating a sheet does not subtract inventory. Mark the job sprayed under Inventory after it is flown. See `docs/INVENTORY.md`.

The usual path is the Loading Sheets PDF. In Flight Plan Online open the batch, tap Loading Sheets, and upload that PDF. The app reads each job page (acres, products, crop, pest, comments, and the application dates) into the same form as before. Sign-in stays on **Try FPO sign-in** and is not attempted by itself. Paste or CSV is under **Enter a batch by hand**.

## Secrets Ron needs to add

Streamlit Community Cloud → the **CVHAPP** app (not a test app) → Settings → Secrets.

Put these two lines at the **very top** of Secrets, above any `[bracket]` line. In TOML, a key written below a `[section]` belongs to that section, and the app used to miss it. Use the AgriSmart login the pilots already use. Do not put the real values in git or in this file.

```toml
FPO_USERNAME = "the FPO username"
FPO_PASSWORD = "the FPO password"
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

Aircraft max load defaults to 64 gal. N893PC is 64 gal.

When every job in the batch is Washington Bulb (the grower or customer name contains "Washington Bulb" or "Wa Bulb") and every job has the same products, rates, and GPA, the acres are planned as one pool at 5 GPA. N893PC's max load for that pool is 65 gal. Any other aircraft keeps its normal max load. Each field stays on its own row. One bold combined row and one mixing section cover the pool. If a job is a different customer, or the products or rates differ, each job is planned on its own, and N893PC stays at 64 gal.

## Checklist before the first real batch

1. Put `FPO_USERNAME` and `FPO_PASSWORD` at the top of the CVHAPP app secrets, above any `[bracket]` line. Save, then click **Try FPO again**. A reboot is only needed if that still does not see them.
2. Open Pilot, select the aircraft, select Part 137, pick a mixtruck and a driver, and open Batch Sheet. Generate stays blocked until a driver is selected.
3. The list should show Number, Schedule Date, Status, Pilot, Total Acres, Customers, and Products. Billed and Paid stay hidden until **Show billed and paid** is on.
4. Load a batch you already know (Batch 85 is the sample in the tests). Check job numbers, acres, growers, and fields.
5. GPA and each product rate should be filled in from Flight Plan Online. Crop and pest fill in when the job page has them. Fix anything that is blank.
6. Generate the sheet. The PDF link opens in a new tab so an iPhone Home Screen icon is not replaced by the PDF viewer. Swipe or tap Done to come back. The batch stays on the page, and Home does not clear it. The HTML download still works if the PDF step fails.
7. On a known job, check loads, gallons per load, batch gallons, the pull, and the top-off against the mix you would actually fly.
8. Mixing order starts with water at least half full, dry products before liquids, and InterLock last. Water is in gallons, never ounces. Dry products say weight ounces. Each product's rate per acre from the loading sheet is printed beside that product's batch amount.
9. REI lists the products that are not adjuvants. Preference, InterLock, Crosshair, and Whetstone have no REI. An unknown product leaves the REI box empty so you can type the hours.
