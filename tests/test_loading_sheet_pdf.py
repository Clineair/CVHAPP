"""Loading Sheets PDF parser. Synthetic names only. No live FPO, no real growers."""
import io
import unittest
from decimal import Decimal

import batch_sheet as bs
import loading_sheet_pdf as sheets


def _job_page(job, grower, acres, pest, fields, products, start, end, assigned, comment):
    product_lines = [
        "Product(s) Provided by Customer:",
        "Product Rate per Acre Acres Total Volume Gallons",
    ]
    for name, rate, unit in products:
        product_lines.append(f"{name} {rate} {unit} {acres} 0 {unit} 0.00")
    comment_line = f"Comments: {comment}" if comment else "Comments:"
    return "\n".join([
        "Loading Sheet",
        "Sample Aerial - 100 Test Lane - Sampletown, WA 99999",
        f"Job #: {job}",
        "Batch #: 85",
        "Customer: Harbor Grain Co-op",
        "100 Test Lane, Sampletown, WA 99999",
        "555-0100",
        f"Grower: {grower}",
        "200 Test Lane, Sampletown, WA 99999",
        "555-0101",
        f"Acres: {acres}",
        f"Crop: Grass Hay Pest: {pest}",
        f"Field name(s): {fields}",
        *product_lines,
        "Carrier:",
        f"Water 4.87 gallons {acres} 100.00",
        "GPA: 5.0",
        comment_line,
        "Released by App. Start App. End Assigned App.",
        f"YES {start} {end} {assigned}",
    ])


def synthetic_pages():
    """Same job numbers, acres, and rates as Batch 85. Fake people and places."""
    return [
        "\n".join([
            "Master Loading Sheet",
            "Sample Aerial - 100 Test Lane - Sampletown, WA 99999",
            "Harbor Grain Co-op Products Total Acres Total Volume Batch # 85 - GPA: 5.0",
            "3416597 91 455.00 Grass Hay",
            "3416705 84 420.00 Grass Hay",
            "3416714 55 275.00 Grass Hay",
            "Totals 230 1,150.00",
        ]),
        _job_page(
            "3416597", "Casey Nguyen", "91", "mayweed", "3, 5, 7, 9",
            [
                ("InterLock", "2.813", "flozs"),
                ("Patriot", "0.1", "ounces"),
                ("Preference", "2.813", "flozs"),
                ("Stinger", "10.549", "flozs"),
            ],
            "Dec 02", "Dec 07", "Dec 04",
            "Call the grower a day ahead so livestock are out of the field",
        ),
        _job_page(
            "3416705", "Morgan Ellis", "84", "Thistle", "North 54, North 30",
            [
                ("InterLock", "3.048", "flozs"),
                ("Patriot", "0.1", "ounces"),
                ("Preference", "3.048", "flozs"),
                ("Prowl H2O", "4.0", "pints"),
                ("Stinger", "9.905", "flozs"),
            ],
            "Dec 03", "Dec 08", "Dec 04",
            "",
        ),
        _job_page(
            "3416714", "Morgan Ellis", "55", "Thistle", "B-3 B-4",
            [
                ("Preference", "2.909", "flozs"),
                ("InterLock", "2.909", "flozs"),
                ("Patriot", "0.1", "ounces"),
                ("Stinger", "9.891", "flozs"),
            ],
            "Dec 03", "Dec 08", "Dec 04",
            "",
        ),
    ]


def synthetic_pdf(pages):
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    buffer = io.BytesIO()
    drawing = canvas.Canvas(buffer, pagesize=letter)
    for page in pages:
        y = 750
        for line in page.splitlines():
            drawing.drawString(36, y, line[:140])
            y -= 12
        drawing.showPage()
    drawing.save()
    return buffer.getvalue()


class ParseTests(unittest.TestCase):
    def test_batch_85_numbers_from_synthetic_pages(self):
        parsed = sheets.parse_loading_sheet_pages(synthetic_pages())
        self.assertEqual(parsed["batch_number"], "85")
        self.assertEqual(parsed["batch_gpa"], "5")
        self.assertEqual(parsed["warnings"], [])
        jobs = {job["job_number"]: job for job in parsed["jobs"]}
        self.assertEqual(set(jobs), {"3416597", "3416705", "3416714"})
        first = jobs["3416597"]
        self.assertEqual(first["acres"], "91")
        self.assertEqual(first["customer"], "Harbor Grain Co-op")
        self.assertEqual(first["grower"], "Casey Nguyen")
        self.assertEqual(first["crop"], "Grass Hay")
        self.assertEqual(first["pest"], "mayweed")
        self.assertEqual(first["fields_text"], "3, 5, 7, 9")
        self.assertEqual(first["gpa"], "5")
        self.assertEqual(first["application_window"], "Dec 2\u20137 (assigned Dec 4)")
        self.assertIn("livestock", first["note"])
        self.assertNotIn("555-0100", str(first.values()))
        self.assertNotIn("100 Test Lane", str(first.values()))
        products = {item.name: item for item in bs.parse_products(first["products_text"])}
        self.assertEqual(products["InterLock"].rate_per_acre, Decimal("2.813"))
        self.assertEqual(products["InterLock"].unit, "flozs")
        self.assertEqual(products["Patriot"].rate_per_acre, Decimal("0.1"))
        self.assertEqual(products["Patriot"].kind, "dry")
        self.assertEqual(products["Preference"].rate_per_acre, Decimal("2.813"))
        self.assertEqual(products["Stinger"].rate_per_acre, Decimal("10.549"))
        plan = bs.plan_loads(first["acres"], "4.0", 64, 20, 10)
        self.assertEqual(plan["loads"], 6)
        self.assertEqual(plan["gal_per_load"], 61)
        self.assertEqual(plan["batch_gallons"], [120])
        self.assertEqual(plan["top_off"], 41)
        second = jobs["3416705"]
        self.assertEqual(second["acres"], "84")
        self.assertEqual(second["note"], "")
        self.assertEqual(second["application_window"], "Dec 3\u20138 (assigned Dec 4)")
        second_products = {item.name: item for item in bs.parse_products(second["products_text"])}
        self.assertEqual(second_products["Prowl H2O"].rate_per_acre, Decimal("4.0"))
        self.assertEqual(second_products["Prowl H2O"].unit, "pints")
        self.assertEqual(second_products["Stinger"].rate_per_acre, Decimal("9.905"))
        third = jobs["3416714"]
        self.assertEqual(third["acres"], "55")
        self.assertEqual(third["fields_text"], "B-3 B-4")
        third_products = {item.name: item for item in bs.parse_products(third["products_text"])}
        self.assertEqual(third_products["Stinger"].rate_per_acre, Decimal("9.891"))
        self.assertEqual(third_products["Preference"].rate_per_acre, Decimal("2.909"))

    def test_job_page_acres_win_when_the_master_disagrees(self):
        pages = synthetic_pages()
        pages[0] = pages[0].replace("3416597 91 455.00", "3416597 90 455.00")
        parsed = sheets.parse_loading_sheet_pages(pages)
        first = next(job for job in parsed["jobs"] if job["job_number"] == "3416597")
        self.assertEqual(first["acres"], "91")
        self.assertTrue(any("Using the job page" in warning for warning in parsed["warnings"]))

    def test_addresses_are_not_part_of_the_model(self):
        parsed = sheets.parse_loading_sheet_pages(synthetic_pages())
        blob = " ".join(
            str(value) for job in parsed["jobs"] for value in job.values() if not isinstance(value, list)
        )
        self.assertNotIn("555-0100", blob)
        self.assertNotIn("555-0101", blob)
        self.assertNotIn("Test Lane", blob)

    def test_wide_layout_spacing_still_reads_the_rate_per_acre(self):
        page = "\n".join([
            "Loading Sheet",
            "Job #: 3416597",
            "Batch #: 85",
            "Customer: Harbor Grain Co-op",
            "Grower: Casey Nguyen",
            "Acres: 91",
            "Crop: Grass Hay Pest: mayweed",
            "Field name(s): 3, 5, 7, 9",
            "Product(s) Provided by Customer:",
            " Product                                          Rate per Acre      Acres         Total Volume              Gallons",
            " InterLock                                        2.813 flozs        91            255.98 flozs                        2.00",
            " Patriot                                          0.1 ounces         91            9.1 ounces                          0.00",
            "Carrier:",
            " Water                                            4.87 gallons       91                                           443.50",
            "GPA: 5.0",
            "Comments: Call ahead",
            "Released by",
            "YES              Dec 02       Dec 07         Dec 04",
        ])
        parsed = sheets.parse_loading_sheet_pages(["Master Loading Sheet\nBatch # 85 - GPA: 5.0", page])
        job = parsed["jobs"][0]
        products = {item.name: item for item in bs.parse_products(job["products_text"])}
        self.assertEqual(set(products), {"InterLock", "Patriot"})
        self.assertNotIn("Water", products)
        self.assertEqual(products["InterLock"].rate_per_acre, Decimal("2.813"))
        self.assertEqual(job["application_window"], "Dec 2\u20137 (assigned Dec 4)")
        by_name = {item["name"]: item for item in job["products"]}
        self.assertEqual(by_name["InterLock"]["total_volume"], "255.98")
        self.assertEqual(by_name["InterLock"]["total_unit"], "flozs")
        self.assertEqual(by_name["InterLock"]["gallons"], "2")
        self.assertEqual(by_name["Patriot"]["total_volume"], "9.1")
        self.assertEqual(by_name["Patriot"]["total_unit"], "ounces")
        self.assertEqual(by_name["Patriot"]["gallons"], "0")
        self.assertNotIn("Water", by_name)

    def test_product_provided_by_is_kept_for_the_vendor_match(self):
        page = "\n".join([
            "Loading Sheet",
            "Job #: 1001",
            "Batch #: 3",
            "Customer: Valley Ag Service",
            "Product Provided By: Valley Ag Service",
            "Grower: Casey Nguyen",
            "Acres: 10",
            "Crop: Grass Hay Pest: weeds",
            "Field name(s): 1",
            "Product(s) Provided by Customer:",
            "Stinger 1 gallons 10 10 gallons 10.00",
            "Carrier:",
            "Water 4 gallons 10 40.00",
            "GPA: 5.0",
            "Comments:",
        ])
        job = sheets.parse_loading_sheet_pages([page])["jobs"][0]
        self.assertEqual(job["provided_by"], "Valley Ag Service")
        self.assertEqual(job["customer"], "Valley Ag Service")

    def test_pdf_round_trip_keeps_the_first_job_rates(self):
        parsed = sheets.parse_loading_sheet_pdf(synthetic_pdf(synthetic_pages()))
        first = next(job for job in parsed["jobs"] if job["job_number"] == "3416597")
        products = {item.name: item for item in bs.parse_products(first["products_text"])}
        self.assertEqual(first["acres"], "91")
        self.assertEqual(products["InterLock"].rate_per_acre, Decimal("2.813"))
        self.assertEqual(products["Patriot"].rate_per_acre, Decimal("0.1"))
        self.assertEqual(products["Preference"].rate_per_acre, Decimal("2.813"))
        self.assertEqual(products["Stinger"].rate_per_acre, Decimal("10.549"))
        self.assertEqual(parsed["batch_number"], "85")
        plan = bs.plan_loads(first["acres"], "4.0", 64, 20, 10)
        self.assertEqual((plan["loads"], plan["gal_per_load"], plan["batch_gallons"], plan["top_off"]), (6, 61, [120], 41))


if __name__ == "__main__":
    unittest.main()
