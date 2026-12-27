"""Batch Sheet load math and the approved Batch 85 layout. No network."""
import ast
from decimal import Decimal
from pathlib import Path
import unittest

import batch_sheet as bs
import inventory as inv
import pdf_open

ROOT = Path(__file__).resolve().parents[1]
APPROVED = Path(__file__).resolve().parent / "fixtures" / "batch_85_approved.html"


def _drivers_in_app():
    """The IFTA DRIVERS list in app.py. Batch Sheet must use this, not a copy."""
    module = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    for node in module.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "DRIVERS":
                    return ast.literal_eval(node.value)
    raise AssertionError("app.py has no DRIVERS list")


def product(name, rate, unit, rei=None):
    return bs.product_from_rate(name, rate, unit, rei_hours=rei)


def batch_85_jobs():
    """Approved sheet inputs. FPO listed GPA 5.0; this sheet was flown at 4.0 GPA."""
    return [
        bs.JobInput(
            job_number="3416597",
            customer="Robert Schnebly",
            acres=Decimal("91"),
            gpa=Decimal("4"),
            products=[
                product("InterLock", "2.813", "flozs"),
                product("Patriot", "0.1", "ounces"),
                product("Preference", "2.813", "flozs"),
                product("Stinger", "10.549", "flozs"),
            ],
            crop="Grass hay",
            pest="Mayweed",
            fields=["3", "5", "7", "9"],
            note="Please let Bob know a day ahead of time so he can make sure cows aren’t out in a field",
            days_to_harvest="none (grass hay at these rates)",
            application_window="Dec 2–7 (assigned Dec 4)",
        ),
        bs.JobInput(
            job_number="3416705",
            customer="Tyler Deaton",
            acres=Decimal("84"),
            gpa=Decimal("4"),
            products=[
                product("Patriot", "0.1", "ounces"),
                product("Prowl H2O", "4.0", "pints"),
                product("Stinger", Decimal(832) / Decimal(84), "flozs"),
                product("Preference", Decimal(256) / Decimal(84), "flozs"),
                product("InterLock", Decimal(256) / Decimal(84), "flozs"),
            ],
            crop="Grass hay",
            pest="Thistle",
            fields=["Dave 54", "Dave 30"],
            days_to_harvest="none for grass-only hay (14 days if a mixed alfalfa stand)",
            application_window="Dec 3–8 (assigned Dec 4)",
        ),
        bs.JobInput(
            job_number="3416714",
            customer="Tyler Deaton",
            acres=Decimal("55"),
            gpa=Decimal("4"),
            products=[
                product("Patriot", "0.1", "ounces"),
                product("Stinger", Decimal(544) / Decimal(55), "flozs"),
                product("Preference", Decimal(160) / Decimal(55), "flozs"),
                product("InterLock", Decimal(160) / Decimal(55), "flozs"),
            ],
            crop="Grass hay",
            pest="Thistle",
            fields=["B-3", "B-4"],
            days_to_harvest="none (grass hay at these rates)",
            application_window="Dec 3–8 (assigned Dec 4)",
        ),
    ]


class TruckAndAircraftTests(unittest.TestCase):
    def test_truck_constants_and_aircraft_default(self):
        self.assertEqual(bs.TRUCKS["Heli2"], {"batch_tank_gal": 160, "pull_gal": 20, "max_loads_per_batch": 8})
        self.assertEqual(bs.TRUCKS["Heli3"], {"batch_tank_gal": 200, "pull_gal": 25, "max_loads_per_batch": 8})
        self.assertEqual(bs.TRUCKS["Heli4"], {"batch_tank_gal": 200, "pull_gal": 20, "max_loads_per_batch": 10})
        self.assertEqual(bs.max_load_for("N893PC"), 64)
        self.assertEqual(bs.max_load_for("N893PC – Robinson R44"), 64)
        self.assertEqual(bs.max_load_for("N480ML"), bs.DEFAULT_MAX_LOAD_GAL)
        self.assertEqual(bs.DEFAULT_MAX_LOAD_GAL, 64)

    def test_gate_matches_far_137_after_an_aircraft_is_chosen(self):
        self.assertFalse(bs.pilot_menu_batch_sheet("", "Part 137")["button"])
        self.assertFalse(bs.pilot_menu_batch_sheet("Robinson R44 Raven II", "Part 135")["button"])
        self.assertFalse(bs.pilot_menu_batch_sheet("Robinson R44 Raven II", "Part 91")["button"])
        closed = bs.pilot_menu_batch_sheet("Robinson R44 Raven II", "Part 137", opened=False)
        self.assertTrue(closed["button"])
        self.assertFalse(closed["pages"])
        opened = bs.pilot_menu_batch_sheet("Robinson R44 Raven II", "Part 137", opened=True)
        self.assertTrue(opened["pages"])


class LoadMathTests(unittest.TestCase):
    def test_heli4_91_acres_at_4_gpa(self):
        plan = bs.plan_loads(91, "4.0", 64, 20, 10)
        self.assertEqual(plan["loads"], 6)
        self.assertEqual(plan["acres_per_load_text"], "15.17")
        self.assertEqual(plan["gal_per_load"], 61)
        self.assertEqual(plan["gal_per_acre_text"], "4.02")
        self.assertEqual(plan["split"], [6])
        self.assertEqual(plan["phrase"], "1 batch total, 6 loads per batch")
        self.assertEqual(plan["batch_gallons"], [120])
        self.assertEqual(plan["top_off"], 41)

    def test_heli4_84_and_55_acres_at_4_gpa(self):
        mid = bs.plan_loads(84, 4, 64, 20, 10)
        self.assertEqual((mid["loads"], mid["acres_per_load_text"], mid["gal_per_load"], mid["gal_per_acre_text"]), (6, "14", 56, "4.00"))
        self.assertEqual(mid["batch_gallons"], [120])
        self.assertEqual(mid["top_off"], 36)
        small = bs.plan_loads(55, 4, 64, 20, 10)
        self.assertEqual((small["loads"], small["acres_per_load_text"], small["gal_per_load"], small["gal_per_acre_text"]), (4, "13.75", 55, "4.00"))
        self.assertEqual(small["phrase"], "1 batch total, 4 loads per batch")
        self.assertEqual(small["batch_gallons"], [80])
        self.assertEqual(small["top_off"], 35)

    def test_fpo_gpa_5_is_a_different_plan_than_the_approved_sheet(self):
        plan = bs.plan_loads(91, "5.0", 64, 20, 10)
        self.assertEqual(plan["loads"], 8)
        self.assertEqual(plan["acres_per_load_text"], "11.38")
        self.assertEqual(plan["gal_per_load"], 57)
        self.assertEqual(plan["batch_gallons"], [160])
        self.assertEqual(plan["top_off"], 37)

    def test_heli3_pull_changes_the_batch_and_the_top_off(self):
        plan = bs.plan_loads(91, 4, 64, bs.TRUCKS["Heli3"]["pull_gal"], bs.TRUCKS["Heli3"]["max_loads_per_batch"])
        self.assertEqual(plan["loads"], 6)
        self.assertEqual(plan["gal_per_load"], 61)
        self.assertEqual(plan["top_off"], 36)
        self.assertEqual(plan["batch_gallons"], [150])

    def test_loads_split_evenly_and_the_uneven_phrase(self):
        even = bs.plan_loads(224, 4, 64, 20, 8)
        self.assertEqual(even["loads"], 14)
        self.assertEqual(even["split"], [7, 7])
        self.assertEqual(even["phrase"], "2 batches total, 7 loads per batch")
        uneven = bs.plan_loads(225, 4, 64, 20, 8)
        self.assertEqual(uneven["loads"], 15)
        self.assertEqual(uneven["split"], [8, 7])
        self.assertEqual(uneven["phrase"], "2 batches: 8 + 7 loads")
        self.assertEqual(uneven["batch_gallons"], [160, 140])
        self.assertEqual(bs.batch_phrase([8, 6]), "2 batches: 8 + 6 loads")

    def test_fluid_ounces_roll_into_gallons_only_at_128(self):
        self.assertEqual(bs.format_fluid_ounces(Decimal("959.959")), "7 gal 64 oz")
        self.assertEqual(bs.format_fluid_ounces(Decimal("255.983")), "2 gal 0 oz")
        self.assertEqual(bs.format_fluid_ounces(Decimal("127.4")), "0 gal 127 oz")
        self.assertEqual(bs.format_fluid_ounces(Decimal("128")), "1 gal 0 oz")
        self.assertEqual(bs.format_fluid_ounces(Decimal("5376")), "42 gal 0 oz")

    def test_product_amounts_for_the_three_batch_85_jobs(self):
        said = False
        expected = [
            ["9.1 oz", "7 gal 64 oz", "2 gal 0 oz", "2 gal 0 oz"],
            ["8.4 oz", "42 gal 0 oz", "6 gal 64 oz", "2 gal 0 oz", "2 gal 0 oz"],
            ["5.5 oz", "4 gal 32 oz", "1 gal 32 oz", "1 gal 32 oz"],
        ]
        for job, amounts in zip(batch_85_jobs(), expected):
            plan, said = bs.plan_job(job, "Heli4", 64, said)
            self.assertEqual(plan.batches[0].amounts, amounts)
            self.assertEqual(plan.batches[0].label, "1 batch")


class ProductOrderTests(unittest.TestCase):
    def test_units_and_adjuvant_rei(self):
        parsed = bs.parse_products(
            "InterLock (2.813 flozs); Patriot (0.1 ounces); Preference (2.813 flozs); "
            "Stinger (10.549 flozs); Prowl H2O (4.0 pints); Crosshair (1 quart); "
            "Example (1 lb)"
        )
        by_name = {item.name: item for item in parsed}
        self.assertEqual(by_name["Patriot"].kind, "dry")
        self.assertEqual(by_name["Patriot"].base_per_acre, Decimal("0.1"))
        self.assertEqual(by_name["Patriot"].rei_hours, Decimal(4))
        self.assertEqual(by_name["Stinger"].rei_hours, Decimal(12))
        self.assertEqual(by_name["Prowl H2O"].kind, "liquid")
        self.assertEqual(by_name["Prowl H2O"].base_per_acre, Decimal(64))
        self.assertEqual(by_name["Prowl H2O"].rei_hours, Decimal(24))
        self.assertTrue(by_name["InterLock"].adjuvant)
        self.assertIsNone(by_name["InterLock"].rei_hours)
        self.assertTrue(by_name["Preference"].adjuvant)
        self.assertTrue(by_name["Crosshair"].adjuvant)
        self.assertEqual(by_name["Crosshair"].base_per_acre, Decimal(32))
        self.assertEqual(by_name["Example"].kind, "dry")
        self.assertEqual(by_name["Example"].base_per_acre, Decimal(16))
        self.assertIsNone(bs.known_rei_hours("Panoramic 2 SL"))
        unknown = product("Panoramic 2 SL", "2", "ounces")
        self.assertIsNone(unknown.rei_hours)
        self.assertEqual(product("Panoramic 2 SL", "2", "ounces", rei="4").rei_hours, Decimal(4))

    def test_mix_order_is_dry_then_liquid_then_adjuvant_with_interlock_last(self):
        products = bs.parse_products(
            "InterLock (2.813 flozs); Preference (2.813 flozs); Stinger (10.549 flozs); Patriot (0.1 ounces)"
        )
        self.assertEqual([item.name for item in bs.mix_order(products)], ["Patriot", "Stinger", "Preference", "InterLock"])

    def test_half_gallon_product_and_quarts(self):
        job = bs.JobInput(
            job_number="1",
            customer="Grower",
            acres=Decimal("2"),
            gpa=Decimal("4"),
            products=[product("Carrier", "0.5", "gallons"), product("Boost", "1", "quart")],
        )
        plan, _said = bs.plan_job(job, "Heli4", 64)
        self.assertEqual(plan.batches[0].amounts[0], "1 gal 0 oz")
        self.assertEqual(plan.batches[0].amounts[1], "0 gal 64 oz")


class ProductTotalRowTests(unittest.TestCase):
    def _html(self, products, acres="10"):
        job = bs.JobInput(
            job_number="1",
            customer="Grower",
            acres=Decimal(str(acres)),
            gpa=Decimal("4"),
            products=products,
        )
        return bs.render_batch_sheet_html("Heli4", "N893PC", "10", [job], logo_src="")

    def test_single_product_total_row(self):
        html = self._html([product("Stinger", "1", "pints")])
        self.assertEqual(html.count('<tr class="total">'), 1)
        self.assertIn("<td><b>Total</b></td>", html)
        self.assertIn("<td>1 gal 32 oz</td>", html)
        self.assertIn("<td>Liquid 1 gal 32 oz</td>", html)
        self.assertNotIn("Dry ", html)
        self.assertNotIn("Jar test", html)
        self.assertNotIn("Keep agitating", html)
        self.assertNotIn("Signals", html)

    def test_multiple_liquid_products_sum_in_gallons_and_ounces(self):
        html = self._html([
            product("Stinger", "1", "pints"),
            product("Preference", "2", "flozs"),
        ])
        self.assertIn("<td>1 gal 32 oz</td>", html)
        self.assertIn("<td>0 gal 20 oz</td>", html)
        self.assertIn("<td>Liquid 1 gal 52 oz</td>", html)
        self.assertEqual(bs.job_product_total_summary(
            [product("Stinger", "1", "pints"), product("Preference", "2", "flozs")],
            Decimal("10"),
        ), "Liquid 1 gal 52 oz")

    def test_mixed_liquid_and_dry_totals_stay_separate(self):
        html = self._html([
            product("Patriot", "0.1", "ounces"),
            product("Stinger", "1", "pints"),
        ])
        self.assertIn("<td>1.0 oz</td>", html)
        self.assertIn("<td>1 gal 32 oz</td>", html)
        self.assertIn("<td>Liquid 1 gal 32 oz · Dry 1.0 oz</td>", html)
        heavy = self._html([product("Patriot", "1", "ounces")], acres="20")
        self.assertIn("<td>20.0 oz</td>", heavy)
        self.assertIn("<td>Dry 1 lb 4 oz</td>", heavy)
        self.assertEqual(bs.format_dry_total(Decimal("20")), "1 lb 4 oz")
        self.assertEqual(bs.format_dry_total(Decimal("9.1")), "9.1 oz")

    def test_two_batch_total_is_the_full_job_not_one_batch(self):
        job = bs.JobInput(
            job_number="9",
            customer="Grower",
            acres=Decimal("225"),
            gpa=Decimal("4"),
            products=[product("Stinger", "1", "pints")],
        )
        html = bs.render_batch_sheet_html("Heli2", "N893PC", "10", [job], logo_src="")
        self.assertIn("<b>Batch 1 (8 loads)</b>", html)
        self.assertIn("<b>Batch 2 (7 loads)</b>", html)
        self.assertIn('<tr class="total">', html)
        self.assertIn("<td>Liquid 28 gal 16 oz</td>", html)
        plan, _said = bs.plan_job(job, "Heli2", 64)
        self.assertNotEqual(plan.batches[0].amounts[0], plan.batches[1].amounts[0])
        self.assertEqual(bs.product_job_amount(job.products[0], job.acres), "28 gal 16 oz")

    def test_revised_sheet_keeps_the_total_row(self):
        jobs = [{
            "job_number": "1003",
            "grower": "Casey Nguyen",
            "customer": "Casey Nguyen",
            "acres": "10",
            "gpa": "3",
            "fields_text": "North 40",
            "batch_number": "85",
            "products_text": "Stinger (1 gallons)",
            "products": [{
                "name": "Stinger", "rate": "1", "unit": "gallons",
                "total_volume": "", "total_unit": "", "gallons": "",
            }],
            "status": "Active",
        }]
        html, _stamp = inv.revised_batch_html(jobs, "85", "Heli4", "N893PC", "Ron Cline")
        self.assertIn('<tr class="total">', html)
        self.assertIn("<td><b>Total</b></td>", html)
        self.assertIn("Liquid 10 gal 0 oz", html)


class LayoutTests(unittest.TestCase):
    def test_approved_batch_85_html(self):
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "85", batch_85_jobs(), logo_src="flaglogo.png", driver="Ron Cline"
        )
        self.assertEqual(html, APPROVED.read_text(encoding="utf-8"))
        self.assertIn("10.549 fl oz/ac", html)
        self.assertIn("0.1 oz/ac", html)
        self.assertIn("2.813 fl oz/ac", html)
        self.assertIn(bs.SHEET_CSS, html)
        self.assertIn(bs.SHEET_FOOTER, html)
        self.assertNotIn("add products first", html.casefold())
        self.assertNotIn("then fill with water", html.casefold())
        for line in html.splitlines():
            if "water" in line.casefold() and "ounces" not in line.casefold():
                self.assertNotRegex(line, r"\d+\s*oz")

    def test_two_batches_use_two_rows_and_the_split_in_the_heading(self):
        job = bs.JobInput(
            job_number="9",
            customer="Grower",
            acres=Decimal("225"),
            gpa=Decimal("4"),
            products=[product("Stinger", "1", "pints")],
            crop="Wheat",
            pest="Rye",
            fields=["1", "2"],
        )
        html = bs.render_batch_sheet_html("Heli2", "N893PC", "10", [job], logo_src="")
        self.assertNotIn("<img", html)
        self.assertIn("<b>2 batches: 8 + 7 loads</b>", html)
        self.assertIn("<b>Batch 1 (8 loads)</b>", html)
        self.assertIn("<b>Batch 2 (7 loads)</b>", html)
        self.assertIn("Fill with water to <b>160 gal</b>", html)
        self.assertIn("Fill with water to <b>140 gal</b>", html)
        self.assertEqual(html.count("<b>Mixing order:</b>"), 1)
        self.assertIn("Batch 1: <b>80 gal</b> water; Batch 2: <b>70 gal</b> water", html)
        self.assertIn("Fill with water to batch total.", html)
        self.assertIn("☐", html)
        self.assertEqual(html.count("☐"), 2)
        self.assertIn('<tr class="total">', html)
        self.assertIn("<td><b>Total</b></td>", html)
        self.assertIn("Liquid 28 gal 16 oz", html)

    def test_logo_embeds_when_the_flag_file_is_present(self):
        src = bs.bundled_logo_src()
        self.assertTrue(src.startswith("data:image/png;base64,"))

    def test_pdf_is_one_landscape_page(self):
        html = APPROVED.read_text(encoding="utf-8")
        pdf = bs.html_to_pdf(html)
        self.assertTrue(pdf.startswith(b"%PDF"))
        from weasyprint import HTML
        document = HTML(string=html).render()
        self.assertEqual(len(document.pages), 1)
        longest = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "85", batch_85_jobs(), logo_src="flaglogo.png",
            driver="Robert Rackley",
        )
        self.assertIn('<div class="meta">Driver: Robert Rackley</div>', longest)
        self.assertEqual(len(HTML(string=longest).render().pages), 1)


class NumberParseTests(unittest.TestCase):
    def _form(self, **overrides):
        data = {
            "job_number": "3417765",
            "customer": "William Roozen - Washington Bulb Co.",
            "acres": "21",
            "gpa": "5",
            "products": [
                {"name": "Crosshair", "rate": "4", "unit": "flozs", "rei_hours": None},
            ],
            "fields_text": "OO #1",
        }
        data.update(overrides)
        return data

    def test_blank_or_malformed_numbers_raise_plain_english(self):
        from decimal import Decimal, InvalidOperation

        with self.assertRaises(InvalidOperation) as raw:
            Decimal("")
        self.assertEqual(str(raw.exception), "[<class 'decimal.ConversionSyntax'>]")
        self.assertEqual(
            bs.user_error_text(raw.exception),
            "Enter a valid number for acres, GPA, rate, or REI.",
        )
        self.assertNotIn("ConversionSyntax", bs.user_error_text(raw.exception))

        with self.assertRaises(ValueError) as blank_acres:
            bs.job_input_from_form(self._form(acres=""))
        self.assertEqual(str(blank_acres.exception), "Enter acres.")
        self.assertNotIn("ConversionSyntax", str(blank_acres.exception))

        with self.assertRaises(ValueError) as blank_gpa:
            bs.job_input_from_form(self._form(gpa="  "))
        self.assertEqual(str(blank_gpa.exception), "Enter GPA.")

        with self.assertRaises(ValueError) as bad_rate:
            bs.job_input_from_form(self._form(products=[
                {"name": "Crosshair", "rate": "4 fl oz", "unit": "flozs", "rei_hours": None},
            ]))
        self.assertEqual(str(bad_rate.exception), "Crosshair rate must be a number.")
        self.assertNotIn("ConversionSyntax", str(bad_rate.exception))

        with self.assertRaises(ValueError) as bad_rei:
            bs.product_from_rate("Patriot", "0.1", "ounces", rei_hours="four")
        self.assertEqual(str(bad_rei.exception), "Patriot REI hours must be a number.")

        parsed = bs.job_input_from_form(self._form(acres="1,234.5", gpa="5.0"))
        self.assertEqual(parsed.acres, Decimal("1234.5"))
        self.assertEqual(parsed.gpa, Decimal("5.0"))

    def test_job_form_warning_does_not_show_conversion_syntax(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(BLANK_ACRES_FORM_APP, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        warnings = [item.value or "" for item in at.warning]
        self.assertTrue(any(text == "Enter acres." for text in warnings), warnings)
        self.assertFalse(any("ConversionSyntax" in text for text in warnings), warnings)


BLANK_ACRES_FORM_APP = """
import streamlit as st
import batch_sheet as bs

if not st.session_state.get("_blank_acres_seeded"):
    st.session_state["batch_sheet_jobs"] = [{
        "job_number": "3417765",
        "display_name": "William Roozen - Washington Bulb Co.",
        "customer": "Wilbur Ellis Mt. Vernon",
        "grower": "William Roozen - Washington Bulb Co.",
        "acres": "",
        "gpa": "5",
        "products_text": "Crosshair (4 flozs)",
        "fields_text": "OO #1",
        "application_window": "Dec 21–Jan 7 (assigned Dec 28)",
        "note": "",
    }]
    st.session_state["batch_sheet_active_number"] = "WB"
    st.session_state["_blank_acres_seeded"] = True
bs.render_batch_sheet_panel("Heli4", "N893PC", "Barry Markham")
"""


class ManualEntryTests(unittest.TestCase):
    def test_rows_become_jobs(self):
        rows = bs.jobs_from_manual_rows([
            {
                "Job #": "3416597",
                "Grower": "Robert Schnebly",
                "Customer": "Valley Ag Service",
                "Crop": "Grass hay",
                "Pest": "Mayweed",
                "Fields": "3, 5, 7, 9",
                "Acres": "91",
                "GPA": "4",
                "Products": "Patriot (0.1 ounces); Stinger (10.549 flozs)",
                "Note": "Call Bob",
                "Days to harvest": "none",
                "Application window": "Dec 2–7",
            },
            {"Job #": "", "Acres": ""},
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["display_name"], "Robert Schnebly")
        self.assertEqual(rows[0]["customer"], "Valley Ag Service")
        spec = bs.job_input_from_form({
            "job_number": rows[0]["job_number"],
            "customer": rows[0]["display_name"],
            "acres": rows[0]["acres"],
            "gpa": rows[0]["gpa"],
            "fields_text": rows[0]["fields_text"],
            "crop": rows[0]["crop"],
            "pest": rows[0]["pest"],
            "note": rows[0]["note"],
            "days_to_harvest": rows[0]["days_to_harvest"],
            "application_window": rows[0]["application_window"],
            "products": [
                {"name": "Patriot", "rate": "0.1", "unit": "ounces", "rei_hours": "4"},
                {"name": "Stinger", "rate": "10.549", "unit": "flozs", "rei_hours": "12"},
            ],
        })
        plan, _said = bs.plan_job(spec, "Heli4", 64)
        self.assertEqual(plan.loads, 6)
        self.assertEqual(plan.gal_per_load, 61)
        self.assertEqual(plan.top_off, 41)
        self.assertEqual(plan.batches[0].gallons, 120)


class AppHookTests(unittest.TestCase):
    def test_batch_sheet_follows_the_bnsf_gate(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        pilot = source.index('if st.session_state.current_mode == "Pilot":')
        frat = source.index('st.tabs(["📋 FRAT", "🗂️ FRAT History"])', pilot)
        block = source[pilot:frat]
        aircraft = block.index('st.selectbox("Select Aircraft"')
        far = block.index('st.segmented_control("Operation (FAR Part)"')
        bnsf = block.index('st.button("BNSF"')
        mixtruck = block.index('st.segmented_control(\n            "Mixtruck"')
        driver = block.index('st.segmented_control(\n            "Driver Name"')
        button = block.index('st.button("Batch Sheet"')
        panel = block.index("batch_sheet.render_batch_sheet_panel")
        self.assertLess(aircraft, far)
        self.assertLess(far, bnsf)
        self.assertLess(bnsf, mixtruck)
        self.assertLess(mixtruck, driver)
        self.assertLess(driver, button)
        self.assertLess(button, panel)
        self.assertNotIn('st.button("Inventory"', block)
        self.assertIn("list(DRIVERS)", block)
        self.assertIn("batch_sheet.DRIVER_REQUIRED_PROMPT", block)
        self.assertIn("pilot_menu_batch_sheet", block)
        self.assertEqual(block.count("batch_sheet.render_batch_sheet_panel"), 1)
        self.assertIn("import batch_sheet", source)
        self.assertIn("import fpo_client", source)
        self.assertIn("import loading_sheet_pdf", source)

    def test_part_137_shows_the_button_and_missing_secrets(self):
        from streamlit.testing.v1 import AppTest
        from test_aircraft_weights import offline_app

        at = AppTest.from_string(offline_app(), default_timeout=90).run()
        self.assertFalse(list(at.exception))
        self.assertFalse(any(getattr(widget, "key", "") == "pilot_batch_sheet_open_btn" for widget in at.button))
        self.assertFalse(any(getattr(widget, "label", "") == "Drive Name" for widget in at.selectbox))
        self.assertFalse(any(getattr(widget, "label", "") == "Mixtruck" for widget in at.segmented_control))
        self.assertFalse(any(getattr(widget, "label", "") == "Driver Name" for widget in at.segmented_control))
        at.segmented_control[0].set_value("Part 137").run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(getattr(widget, "key", "") == "pilot_batch_sheet_open_btn" for widget in at.button))
        drive = next(widget for widget in at.segmented_control if widget.label == "Mixtruck")
        self.assertEqual(list(drive.options), ["Heli2", "Heli3", "Heli4"])
        self.assertEqual(drive.value, "Heli4")
        driver = next(widget for widget in at.segmented_control if widget.label == "Driver Name")
        self.assertEqual(list(driver.options), _drivers_in_app())
        self.assertIsNone(driver.value)
        self.assertNotIn("Skylar Fingerle", list(driver.options))
        self.assertTrue(any(bs.DRIVER_REQUIRED_PROMPT in (item.value or "") for item in at.info))
        self.assertTrue(any("batch tank 200 gal" in (item.value or "") and "pull 20" in (item.value or "") for item in at.caption))
        drive.set_value("Heli2").run()
        self.assertTrue(any("batch tank 160 gal" in (item.value or "") and "pull 20" in (item.value or "") for item in at.caption))
        at.button(key="pilot_batch_sheet_open_btn").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(getattr(widget, "label", "") == "Upload FPO Loading Sheets PDF" for widget in at.get("file_uploader")))
        self.assertTrue(any(
            "tap Loading Sheets, then upload that PDF here" in (item.value or "")
            for item in at.caption
        ))
        self.assertFalse(any("above any [bracket] line" in (item.value or "") for item in at.error))
        self.assertFalse(any("FPO blocked" in (item.value or "") for item in at.error))
        self.assertFalse(at.session_state.get("batch_sheet_fpo_requested"))
        at.button(key="batch_sheet_try_fpo").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any("above any [bracket] line" in (item.value or "") for item in at.error))
        at.button(key="batch_sheet_try_fpo").click().run()
        self.assertTrue(any("above any [bracket] line" in (item.value or "") for item in at.error))
        self.assertFalse(any(getattr(widget, "key", "") == "pilot_inventory_open_btn" for widget in at.button))
        at.segmented_control[0].set_value("Part 135").run()
        self.assertFalse(any(getattr(widget, "key", "") == "pilot_batch_sheet_open_btn" for widget in at.button))

    def test_inventory_opens_from_home_without_a_driver(self):
        from streamlit.testing.v1 import AppTest
        from test_aircraft_weights import offline_app

        at = AppTest.from_string(offline_app(), default_timeout=90).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(getattr(widget, "key", "") == "nav_inventory" for widget in at.button))
        at.button(key="nav_inventory").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertEqual(at.session_state.get("current_mode"), "Inventory")
        self.assertTrue(any(getattr(widget, "label", "") == "How to use Inventory" for widget in at.expander))
        self.assertTrue(any(getattr(widget, "label", "") == "Back to Home" for widget in at.button))
        modes = next(widget for widget in at.segmented_control if widget.label == "Inventory")
        self.assertEqual(list(modes.options), [
            "Log delivery", "On hand", "Job sprayed", "Residual product", "Adjust / correct", "Batch jobs",
        ])
        suppliers = next(widget for widget in at.segmented_control if widget.label == "Product delivered from")
        self.assertEqual([item for item in suppliers.options if item != "Clear"], list(inv.SUPPLIERS))
        self.assertFalse(any(getattr(widget, "label", "") == "Driver Name" for widget in at.segmented_control))
        at.button(key="inventory_back_home").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertEqual(at.session_state.get("current_mode"), "Pilot")
        self.assertTrue(any(getattr(widget, "label", "") == "Select Aircraft" for widget in at.selectbox))
        self.assertFalse(any(getattr(widget, "label", "") == "Product delivered from" for widget in at.segmented_control))


def _bulb_job(number, acres, rate="2", gpa="5", customer="Washington Bulb Co.", fields=None):
    return bs.JobInput(
        job_number=number,
        customer=customer,
        acres=Decimal(str(acres)),
        gpa=Decimal(str(gpa)),
        products=[product("Stinger", rate, "flozs"), product("Preference", "2", "flozs")],
        crop="Tulips",
        pest="Weeds",
        fields=fields or [number],
        days_to_harvest="14",
        application_window="Mar 1–5",
    )


class ClearBatchTests(unittest.TestCase):
    def test_clear_drops_the_loaded_batch_and_resets_the_uploader(self):
        state = {
            "current_mode": "Pilot",
            "pilot_batch_sheet_open": True,
            "batch_sheet_drive": "Heli4",
            "batch_sheet_driver": "Ron Cline",
            "batch_sheet_jobs": [{"job_number": "1"}],
            "batch_sheet_active_number": "9",
            "batch_sheet_form_number": "9",
            "batch_sheet_show_output": True,
            "batch_sheet_last_pdf": b"%PDF",
            "batch_sheet_last_html": "<html>",
            "batch_sheet_last_name": "sheet",
            "batch_sheet_pdf_token": ("a.pdf", 10),
            "batch_sheet_pdf_warnings": ["x"],
            "batch_sheet_uploader_gen": 2,
            "batch_sheet_max_load": "55",
            "bs_9_1_acres": "10",
            "fpo_session": {"cookie": "x"},
            "inventory_pending_jobs": [{"job_number": "1"}],
            "other": "keep",
        }
        bs.clear_batch_state(state)
        self.assertNotIn("batch_sheet_jobs", state)
        self.assertNotIn("batch_sheet_last_pdf", state)
        self.assertNotIn("batch_sheet_last_html", state)
        self.assertNotIn("batch_sheet_show_output", state)
        self.assertNotIn("batch_sheet_max_load", state)
        self.assertNotIn("bs_9_1_acres", state)
        self.assertNotIn("fpo_session", state)
        self.assertNotIn("inventory_pending_jobs", state)
        self.assertEqual(state["batch_sheet_drive"], "Heli4")
        self.assertEqual(state["batch_sheet_driver"], "Ron Cline")
        self.assertTrue(state["pilot_batch_sheet_open"])
        self.assertEqual(state["other"], "keep")
        self.assertEqual(state["batch_sheet_uploader_gen"], 3)
        self.assertTrue(state["batch_sheet_just_cleared"])
        self.assertEqual(bs.batch_uploader_key(state, "loading_pdf"), "batch_sheet_loading_pdf_3")

    def test_clear_button_is_shown_only_while_a_batch_is_loaded(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(CLEAR_BATCH_APP, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(widget.label == "Clear batch" for widget in at.button))
        self.assertTrue(any(widget.label == "Upload FPO Loading Sheets PDF" for widget in at.get("file_uploader")))
        at.button(key="batch_sheet_clear").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertFalse(at.session_state.get("batch_sheet_jobs"))
        self.assertIsNone(at.session_state.get("batch_sheet_last_pdf"))
        self.assertEqual(at.session_state.get("batch_sheet_uploader_gen"), 1)
        self.assertTrue(any(item.value == "Batch cleared" for item in at.success))
        self.assertFalse(any(widget.label == "Clear batch" for widget in at.button))


CLEAR_BATCH_APP = """
import streamlit as st
import batch_sheet as bs

if not st.session_state.get("_clear_batch_seeded"):
    st.session_state["batch_sheet_jobs"] = [{
        "job_number": "1",
        "display_name": "North Farm",
        "acres": "10",
        "gpa": "4",
        "products_text": "Stinger (2 flozs)",
        "fields_text": "North",
    }]
    st.session_state["batch_sheet_active_number"] = "1"
    st.session_state["batch_sheet_last_pdf"] = b"%PDF"
    st.session_state["_clear_batch_seeded"] = True
bs.render_batch_sheet_panel("Heli4", "N893PC", "Ron Cline")
"""


class WashingtonBulbTests(unittest.TestCase):
    def test_name_matches_washington_bulb_or_wa_bulb(self):
        self.assertTrue(bs.is_washington_bulb("Washington Bulb Co."))
        self.assertTrue(bs.is_washington_bulb("Sample Farm - WASHINGTON BULB co."))
        self.assertTrue(bs.is_washington_bulb("Wa Bulb"))
        self.assertFalse(bs.is_washington_bulb("Washington Farms"))
        self.assertFalse(bs.is_washington_bulb("Bulb Growers"))

    def test_same_products_pool_at_5_gpa_and_n893pc_uses_65(self):
        jobs = [_bulb_job("1", 8, fields=["North"]), _bulb_job("2", 5, fields=["South"])]
        self.assertTrue(bs.washington_bulb_combined(jobs))
        self.assertEqual(bs.max_load_for_batch("N893PC", jobs), 65)
        self.assertEqual(bs.max_load_for("N893PC"), 64)
        html = bs.render_batch_sheet_html("Heli2", "N893PC", "WB", jobs, logo_src="", driver="Ron Cline")
        self.assertIn("Combined — Washington Bulb (5 GPA pool, 65 gal max)", html)
        self.assertNotIn("N893PC max load 65 gal", html)
        self.assertNotIn("one pool at 5 GPA", html)
        self.assertEqual(html.count("<h2>"), 0)
        self.assertIn("<td>1</td>", html)
        self.assertIn("<td>2</td>", html)
        self.assertIn("North", html)
        self.assertIn("South", html)
        self.assertIn(bs.SHEET_FOOTER, html)
        self.assertIn("RECONNAISSANCE – EVERY SITE, EVERY TIME FOR FIRST LANDING.", html)
        self.assertNotIn("2. RECONNAISSANCE", html)
        self.assertIn("2 fl oz/ac", html)
        plan, _said = bs.plan_job(bs.pooled_washington_bulb_job(jobs), "Heli2", 65)
        self.assertEqual(plan.loads, 1)
        self.assertEqual(plan.gal_per_load, 65)
        self.assertEqual(plan.acres_text, "13")
        self.assertEqual(plan.phrase, "1 batch total, 1 load per batch")
        self.assertIn(">65<", html)
        note = bs.washington_bulb_note(jobs, "Heli2", "N893PC")
        self.assertIn("65 gal", note)
        self.assertIn("5 GPA", note)

    def test_another_aircraft_pools_at_5_gpa_with_its_normal_max_load(self):
        jobs = [_bulb_job("1", 8), _bulb_job("2", 5)]
        self.assertEqual(bs.max_load_for_batch("N480ML", jobs), 64)
        plan, _said = bs.plan_job(bs.pooled_washington_bulb_job(jobs), "Heli4", 64)
        self.assertEqual(plan.loads, 2)
        self.assertEqual(plan.gal_per_load, 33)
        html = bs.render_batch_sheet_html("Heli4", "N480ML", "WB", jobs, logo_src="")
        self.assertIn("Combined — Washington Bulb (5 GPA pool, 64 gal max)", html)
        self.assertNotIn("N480ML max load 64 gal", html)
        self.assertNotIn("65 gal max", html)
        self.assertEqual(html.count("<h2>"), 0)

    def test_a_different_customer_with_the_same_mix_pools_at_the_normal_max_load(self):
        jobs = [
            _bulb_job("1", 8),
            _bulb_job("2", 5, customer="Other Grower"),
        ]
        self.assertFalse(bs.washington_bulb_combined(jobs))
        self.assertEqual(bs.max_load_for_batch("N893PC", jobs), 64)
        self.assertEqual(bs.washington_bulb_note(jobs, "Heli2", "N893PC"), "")
        html = bs.render_batch_sheet_html("Heli2", "N893PC", "WB", jobs, logo_src="")
        self.assertIn(bs.pool_row_label(False, 5, 64), html)
        self.assertNotIn("Combined — Washington Bulb", html)
        self.assertNotIn("65 gal", html)
        self.assertNotIn("these jobs are one pool at 5 GPA", html)
        self.assertNotIn("Washington Bulb: same products", html)
        self.assertEqual(html.count("<h2>"), 0)
        plan = bs.plan_sheet_blocks(jobs, "Heli2", "N893PC")[0].plan
        self.assertEqual(plan.loads, 2)
        self.assertEqual(plan.gal_per_load, 33)

    def test_different_rates_keep_each_job_separate(self):
        jobs = [_bulb_job("1", 8, rate="2"), _bulb_job("2", 5, rate="3")]
        self.assertFalse(bs.same_product_rates(jobs))
        self.assertFalse(bs.washington_bulb_combined(jobs))
        html = bs.render_batch_sheet_html("Heli2", "N893PC", "WB", jobs, logo_src="")
        self.assertNotIn("Combined — Washington Bulb", html)
        self.assertEqual(html.count("<h2>"), 2)
        self.assertEqual(bs.max_load_for_batch("N893PC", jobs), 64)


def _farm_job(number, acres, rate="2", gpa="4", customer="North Farm"):
    return bs.JobInput(
        job_number=number,
        customer=customer,
        acres=Decimal(str(acres)),
        gpa=Decimal(str(gpa)),
        products=[product("Stinger", rate, "flozs")],
        crop="Wheat",
        pest="Weeds",
        fields=[number],
    )


class GeneralPoolTests(unittest.TestCase):
    def test_any_customer_with_the_same_mix_is_one_pool_at_64_gal(self):
        jobs = [
            _farm_job("11", 40, customer="North Farm"),
            _farm_job("12", 30, customer="South Farm"),
        ]
        self.assertFalse(bs.is_washington_bulb("North Farm"))
        blocks = bs.plan_sheet_blocks(jobs, "Heli4", "N893PC")
        self.assertEqual(len(blocks), 1)
        self.assertTrue(blocks[0].pooled)
        self.assertEqual(blocks[0].label, bs.pool_row_label(False, 4, 64))
        self.assertEqual(blocks[0].plan.loads, 5)
        self.assertEqual(blocks[0].plan.gal_per_load, 56)
        self.assertEqual(blocks[0].plan.acres_text, "70")
        self.assertEqual(blocks[0].plan.gal_per_acre_text, "4.00")
        self.assertEqual(blocks[0].plan.split, [5])
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "G", jobs, logo_src="")
        self.assertIn(bs.pool_row_label(False, 4, 64), html)
        self.assertNotIn("one pool at 4 GPA", html)
        self.assertNotIn("N893PC max load 64 gal", html)
        self.assertNotIn("65 gal", html)
        self.assertEqual(html.count("<h2>"), 0)
        self.assertIn("<td>11</td>", html)
        self.assertIn("<td>12</td>", html)
        note = bs.pooling_note(jobs, "Heli4", "N893PC")
        self.assertIn("4 GPA", note)
        self.assertNotIn("5 GPA", note)

    def test_one_pool_and_one_different_job_share_the_sheet(self):
        jobs = [
            _farm_job("11", 40, customer="North Farm"),
            _farm_job("12", 30, customer="South Farm"),
            _farm_job("13", 20, rate="3", customer="Other Farm"),
        ]
        blocks = bs.plan_sheet_blocks(jobs, "Heli4", "N893PC")
        self.assertEqual(len(blocks), 2)
        self.assertTrue(blocks[0].pooled)
        self.assertEqual([job.job_number for job in blocks[0].jobs], ["11", "12"])
        self.assertFalse(blocks[1].pooled)
        self.assertEqual(blocks[1].jobs[0].job_number, "13")
        self.assertEqual(blocks[1].plan.loads, 2)
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "G", jobs, logo_src="")
        self.assertEqual(html.count("<h2>"), 1)
        self.assertEqual(html.count(bs.pool_row_label(False, 4, 64)), 1)
        self.assertIn("Job # 13", html)
        self.assertNotIn("65 gal", html)

    def test_different_gpas_are_not_pooled(self):
        jobs = [
            _farm_job("11", 40, gpa="4"),
            _farm_job("12", 30, gpa="5", customer="South Farm"),
        ]
        self.assertFalse(bs.same_product_rates(jobs))
        blocks = bs.plan_sheet_blocks(jobs, "Heli4", "N893PC")
        self.assertEqual(len(blocks), 2)
        self.assertFalse(any(block.pooled for block in blocks))
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "G", jobs, logo_src="")
        self.assertNotIn("Combined —", html)
        self.assertEqual(html.count("<h2>"), 2)
        self.assertEqual(bs.pooling_note(jobs, "Heli4", "N893PC"), "")


def _assert_sheet_pdf(test, jobs):
    html = bs.render_batch_sheet_html(
        "Heli4", "N893PC", "86", jobs, logo_src="", driver="Barry Markham",
    )
    pdf = bs.html_to_pdf(html)
    test.assertTrue(pdf.startswith(b"%PDF"))
    test.assertTrue(pdf_open.pdf_matches_jobs(pdf, jobs))
    text = pdf_open.pdf_text(pdf)
    test.assertIn("Barry Markham", text)
    test.assertIn("Heli4", text)
    test.assertIn("N893PC", text)
    test.assertGreater(len(text.strip()), 200)


class SheetPdfTests(unittest.TestCase):
    def test_washington_bulb_pool_pdf_is_not_blank(self):
        _assert_sheet_pdf(self, [_bulb_job("1", 40), _bulb_job("2", 30)])

    def test_general_pool_pdf_is_not_blank(self):
        _assert_sheet_pdf(self, [
            _farm_job("11", 40, customer="North Farm"),
            _farm_job("12", 30, customer="South Farm"),
        ])

    def test_single_job_pdf_is_not_blank(self):
        _assert_sheet_pdf(self, [_farm_job("21", 55)])

    def test_stale_pdf_open_is_reloaded_instead_of_crashing(self):
        import importlib
        import pdf_open

        self.assertTrue(callable(pdf_open.pdf_matches_jobs))
        del pdf_open.pdf_matches_jobs
        del pdf_open.show_sheet_pdf
        try:
            module = bs.load_pdf_open()
            self.assertTrue(callable(module.pdf_matches_jobs))
            self.assertTrue(callable(module.show_sheet_pdf))
            self.assertIs(module, pdf_open)
        finally:
            importlib.reload(pdf_open)

    def test_a_checker_that_is_still_missing_offers_the_file(self):
        class Stale:
            pass

        class Raises:
            def pdf_matches_jobs(self, data, jobs):
                raise ImportError("pypdfium2")

        self.assertTrue(bs.sheet_pdf_ok(Stale(), b"%PDF-1.4", [{"job_number": "1"}]))
        self.assertFalse(bs.sheet_pdf_ok(Stale(), b"", [{"job_number": "1"}]))
        self.assertTrue(bs.sheet_pdf_ok(Raises(), b"%PDF-1.4", [{"job_number": "1"}]))
        self.assertFalse(bs.sheet_pdf_ok(pdf_open, b"", [{"job_number": "1"}]))

    def test_unreadable_text_or_a_white_raster_does_not_hide_a_real_sheet(self):
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "86", [_bulb_job("3416597", 40), _bulb_job("3416598", 30)],
            logo_src="", driver="Barry Markham",
        )
        pdf = bs.html_to_pdf(html)
        self.assertIn("3416597", pdf_open.pdf_text(pdf))
        with unittest.mock.patch.object(pdf_open, "pdf_page_has_ink", return_value=False):
            self.assertTrue(pdf_open.pdf_matches_jobs(pdf, [{"job_number": "not-extracted"}]))
        with unittest.mock.patch.object(pdf_open, "pdf_text", side_effect=OSError("pypdf")):
            self.assertTrue(pdf_open.pdf_matches_jobs(pdf, [{"job_number": "3416597"}]))
        blank = __import__("weasyprint").HTML(string="<html><body></body></html>").write_pdf()
        self.assertFalse(pdf_open.pdf_matches_jobs(blank, [{"job_number": "3416597"}]))

    def test_empty_jobs_are_not_a_sheet(self):
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "86", [], logo_src="", driver="Barry Markham")
        pdf = bs.html_to_pdf(html)
        self.assertFalse(pdf_open.pdf_matches_jobs(pdf, []))

    def test_generate_builds_the_pdf_from_the_loaded_jobs(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(GENERATE_PDF_APP, default_timeout=60).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        at.button(key="batch_sheet_generate").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        pdf = at.session_state.get("batch_sheet_last_pdf") or b""
        self.assertTrue(pdf_open.pdf_matches_jobs(pdf, [
            {"job_number": "1"},
            {"job_number": "2"},
        ]))
        text = pdf_open.pdf_text(pdf)
        self.assertIn("Washington Bulb", text)
        self.assertIn("Barry Markham", text)
        self.assertIn("70", text)
        download = next(widget for widget in at.download_button if widget.label == "Download PDF")
        self.assertTrue(download.proto.url)
        sheet = (ROOT / "batch_sheet.py").read_text(encoding="utf-8")
        self.assertIn("show_sheet_pdf", sheet)
        self.assertIn("load_pdf_open", sheet)
        self.assertNotIn("pdf_open.pdf_matches_jobs", sheet)
        self.assertNotIn("show_pdf_download", sheet)
        opener = (ROOT / "pdf_open.py").read_text(encoding="utf-8")
        self.assertIn('mime="application/pdf"', opener[opener.index("def show_sheet_pdf"):])
        self.assertFalse(any("data:application/pdf" in (item.value or "") for item in at.markdown))


GENERATE_PDF_APP = """
import streamlit as st
import batch_sheet as bs

if not st.session_state.get("_pdf_seeded"):
    st.session_state["batch_sheet_jobs"] = [
        {
            "job_number": "1",
            "display_name": "Washington Bulb Co.",
            "customer": "Washington Bulb Co.",
            "acres": "40",
            "gpa": "5",
            "products_text": "Stinger (2 flozs); Preference (2 flozs)",
            "fields_text": "1",
            "crop": "Tulips",
            "pest": "Weeds",
        },
        {
            "job_number": "2",
            "display_name": "Washington Bulb Co.",
            "customer": "Washington Bulb Co.",
            "acres": "30",
            "gpa": "5",
            "products_text": "Stinger (2 flozs); Preference (2 flozs)",
            "fields_text": "2",
            "crop": "Tulips",
            "pest": "Weeds",
        },
    ]
    st.session_state["batch_sheet_active_number"] = "86"
    st.session_state["batch_sheet_form_number"] = "86"
    st.session_state["_pdf_seeded"] = True
bs.render_batch_sheet_panel("Heli4", "N893PC", "Barry Markham")
"""


def _comment_job(number, field, note, window="Dec 21–Jan 7 (assigned Dec 28)"):
    return bs.JobInput(
        job_number=number,
        customer="Washington Bulb Co.",
        acres=Decimal("20"),
        gpa=Decimal("5"),
        products=[
            product("Renegade EA", "1", "flozs"),
            product("Roundup PRO Concentrate", "1", "flozs"),
            product("Crosshair", "4", "flozs"),
        ],
        crop="Tulips",
        pest="Weeds",
        fields=[field],
        note=note,
        application_window=window,
    )


class MaxLoadOverrideTests(unittest.TestCase):
    def test_blank_override_keeps_the_aircraft_and_washington_bulb_defaults(self):
        self.assertIsNone(bs.parse_max_load_override(""))
        self.assertIsNone(bs.parse_max_load_override("  "))
        jobs = [_bulb_job("1", 8), _bulb_job("2", 5)]
        self.assertEqual(bs.max_load_for_batch("N893PC", jobs, ""), 65)
        self.assertEqual(bs.max_load_for_batch("N893PC", [_farm_job("21", 55)], None), 64)
        self.assertEqual(bs.placeholder_max_load("N893PC", [
            {"display_name": "Washington Bulb Co."},
            {"customer": "Wa Bulb"},
        ]), 65)

    def test_custom_max_load_recalculates_an_individual_job(self):
        job = _farm_job("21", 91, gpa="4")
        default_plan, _said = bs.plan_job(job, "Heli4", 64)
        override_plan, _said = bs.plan_job(job, "Heli4", 55)
        self.assertEqual(default_plan.loads, 6)
        self.assertEqual(default_plan.gal_per_load, 61)
        self.assertGreater(override_plan.loads, default_plan.loads)
        self.assertLessEqual(override_plan.gal_per_load, 55)
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "21", [job], logo_src="", max_load_override="55",
        )
        self.assertIn("Max load: 55 gal", html)
        self.assertIn(f'<td class="b">{override_plan.loads}</td>', html)
        self.assertIn(f"<b>{override_plan.gal_per_load} gallons</b>", html)
        self.assertEqual(html.count("Max load: 55 gal"), 1)
        self.assertNotIn("ConversionSyntax", html)

    def test_custom_max_load_overrides_washington_bulb_pooled_jobs(self):
        jobs = [_bulb_job("1", 8, fields=["North"]), _bulb_job("2", 5, fields=["South"])]
        self.assertEqual(bs.max_load_for_batch("N893PC", jobs, "55"), 55)
        default_blocks = bs.plan_sheet_blocks(jobs, "Heli2", "N893PC")
        override_blocks = bs.plan_sheet_blocks(jobs, "Heli2", "N893PC", "55")
        self.assertEqual(default_blocks[0].plan.loads, 1)
        self.assertEqual(default_blocks[0].plan.gal_per_load, 65)
        self.assertEqual(override_blocks[0].plan.loads, 2)
        self.assertEqual(override_blocks[0].plan.gal_per_load, 33)
        self.assertEqual(override_blocks[0].plan.split, [2])
        html = bs.render_batch_sheet_html(
            "Heli2", "N893PC", "WB", jobs, logo_src="", max_load_override="55",
        )
        self.assertIn("Combined — Washington Bulb (5 GPA pool, 55 gal max)", html)
        self.assertNotIn("65 gal max", html)
        self.assertNotIn("Max load: 55 gal", html)
        note = bs.pooling_note(jobs, "Heli2", "N893PC", "55")
        self.assertIn("55 gal", note)
        self.assertNotIn("65 gal", note)

    def test_malformed_max_load_stays_plain_english(self):
        with self.assertRaises(ValueError) as bad:
            bs.parse_max_load_override("55 gal")
        self.assertEqual(str(bad.exception), "Max load must be a number.")
        self.assertNotIn("ConversionSyntax", str(bad.exception))
        with self.assertRaises(ValueError) as zero:
            bs.parse_max_load_override("0")
        self.assertEqual(str(zero.exception), "Max load must be greater than zero.")
        with self.assertRaises(ValueError) as fraction:
            bs.parse_max_load_override("55.5")
        self.assertEqual(str(fraction.exception), "Max load must be a whole number of gallons.")

    def test_max_load_box_sits_with_generate_and_clears_with_the_batch(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(CLEAR_BATCH_APP, default_timeout=30).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        box = next(widget for widget in at.text_input if widget.label == "Max load (gal)")
        self.assertEqual(box.value, "")
        self.assertTrue(any(widget.key == "batch_sheet_generate" for widget in at.button))
        box.set_value("55").run()
        self.assertEqual(at.session_state.get("batch_sheet_max_load"), "55")
        box.set_value("55 gal").run()
        warnings = [item.value or "" for item in at.warning]
        errors = [item.value or "" for item in at.error]
        self.assertEqual(warnings.count("Max load must be a number."), 1)
        self.assertFalse(any("Max load must be a number." in text for text in errors))
        self.assertFalse(any("ConversionSyntax" in text for text in warnings + errors))
        at.button(key="batch_sheet_clear").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertFalse(at.session_state.get("batch_sheet_max_load"))


class SheetFormatTests(unittest.TestCase):
    def test_standing_phrases_are_gone_from_every_sheet(self):
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "85", batch_85_jobs(), logo_src="flaglogo.png", driver="Ron Cline",
        )
        lowered = html.casefold()
        self.assertNotIn("jar-test", lowered)
        self.assertNotIn("jar test", lowered)
        self.assertNotIn("keep agitating", lowered)
        self.assertNotIn("agitation kept on", lowered)
        self.assertNotIn("signals:", lowered)
        self.assertNotIn("loader must communicate", lowered)
        self.assertIn("agitator on", html)
        self.assertIn("Each load:</b> Pull <b>20 gal</b>", html)
        self.assertNotIn("<b>Loads:</b>", html)
        self.assertIn("RECONNAISSANCE – EVERY SITE, EVERY TIME FOR FIRST LANDING.", html)
        self.assertNotIn("2. RECONNAISSANCE", html)
        self.assertNotIn("Note:", html)

    def test_comments_are_separated_and_prefixed_with_the_field(self):
        jobs = [
            _comment_job("3417139", "Grants", "Watch Business park to the West"),
            _comment_job("3417166", "AirPort North 2027 Tul", "Watch WBC Grass field in South West corner, 1 acre."),
            _comment_job("3417166b", "AirPort North 2027 Tul", "Watch WBC Grass field in South West corner, 1 acre."),
            _comment_job("3417179", "Jones South", "Daffs open field — Organic Blueberry Field to the East"),
        ]
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "WB", jobs, logo_src="", driver="Barry Markham")
        self.assertIn('<div class="title">Comments</div>', html)
        self.assertIn("<li><b>Grants:</b> Watch Business park to the West.</li>", html)
        self.assertIn("<li><b>AirPort North 2027 Tul:</b> Watch WBC Grass field in South West corner, 1 acre.</li>", html)
        self.assertEqual(html.count("Watch WBC Grass field in South West corner, 1 acre."), 1)
        self.assertIn("<li><b>Jones South:</b> Daffs open field — Organic Blueberry Field to the East.</li>", html)
        self.assertIn("<li>App. window Dec 21–Jan 7 (assigned Dec 28).</li>", html)
        self.assertNotIn("Note:", html)
        self.assertEqual(html.count("<b>Mixing order:</b>"), 1)
        self.assertEqual(html.count("<h2>"), 0)
        self.assertNotIn("Washington Bulb: same products and rates", html)

    def test_combined_pool_states_mixing_order_once_when_batch_sizes_differ(self):
        acres = [19, 21, 17, 28, 33, 19, 16, 30, 21, 47, 28]
        fields = [
            "Grants", "AirPort North 2027 Tul", "Airport Middle, WBC Grass Plantede",
            "Howard Middle", "PETERSON HORSESHOE", "OO #4", "OO#5", "OO # 8-9",
            "OO #1", "William #2", "Jones South",
        ]
        notes = [
            "Watch Business park to the West, we have had drift complain in past, Can leave buffer if needed.",
            "Watch WBC Grass field in South West corner, 1 acre.",
            "The 1 acre peice in the Northwest of field is a planted Grass field — do not spray and try not to drift on. Spray 17 acres south, ? ask Mike.",
            "Do Not Spray small 1 acre field Tulip Howard Middle.",
            "",
            "Field is in Open, House in West side grower own.",
            "",
            "Field in Open Surrounded by Dyke. Watch House in North West Corner of field, we have had drift complaint in past.",
            "",
            "",
            "Daffs open field — Organic Blueberry Field to the East across Lane, Grower is a concern.",
        ]
        jobs = [
            _comment_job(str(3417139 + index), fields[index], notes[index], window="Dec 21–Jan 7 (assigned Dec 28)")
            for index in range(11)
        ]
        for job, acre in zip(jobs, acres):
            job.acres = Decimal(str(acre))
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "WB", jobs, logo_src="", driver="Barry Markham")
        self.assertIn("Combined — Washington Bulb (5 GPA pool, 65 gal max)", html)
        self.assertIn("<b>Batch 1 (8 loads)</b>", html)
        self.assertIn("<b>Batch 2 (7 loads)</b>", html)
        self.assertIn("<b>Batch 3 (7 loads)</b>", html)
        self.assertEqual(html.count("<b>Mixing order:</b>"), 1)
        self.assertEqual(html.count("Fill mixtank at least half full"), 1)
        self.assertIn(
            "Fill mixtank at least half full (Batch 1: <b>80 gal</b> water; Batches 2–3: <b>70 gal</b> water), agitator on",
            html,
        )
        self.assertIn("Fill with water to batch total.", html)
        self.assertIn("Each load:</b> Pull <b>20 gal</b> from batch tank, top off with <b>43 gal</b> water.", html)
        self.assertIn("Bring water up to <b>63 gallons</b> in helicopter.", html)
        self.assertNotIn("<b>Loads:</b>", html)
        self.assertNotIn("22 loads of", html)
        self.assertIn("<li><b>Grants:</b> Watch Business park to the West, we have had drift complain in past, Can leave buffer if needed.</li>", html)
        self.assertIn("<li><b>Jones South:</b> Daffs open field — Organic Blueberry Field to the East across Lane, Grower is a concern.</li>", html)
        self.assertIn("<li>App. window Dec 21–Jan 7 (assigned Dec 28).</li>", html)
        self.assertEqual(html.count("<li>"), 8)
        from weasyprint import HTML
        self.assertEqual(len(HTML(string=html).render().pages), 1)

    def test_fit_warning_and_reduced_starting_water_still_print(self):
        overflow = bs.JobInput(
            job_number="1",
            customer="Grower",
            acres=Decimal("40"),
            gpa=Decimal("4"),
            products=[product("Prowl H2O", "20", "pints")],
            fields=["North"],
        )
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "9", [overflow], logo_src="")
        self.assertIn("over the batch size", html)
        self.assertNotIn("agitation kept on", html)

        tight = bs.JobInput(
            job_number="2",
            customer="Grower",
            acres=Decimal("40"),
            gpa=Decimal("4"),
            products=[product("Prowl H2O", "8", "pints")],
            fields=["South"],
        )
        plan, _said = bs.plan_job(tight, "Heli4", 64)
        html = bs.render_batch_sheet_html("Heli4", "N893PC", "9", [tight], logo_src="")
        self.assertIn("Start with", plan.batches[0].fit_note)
        self.assertIn(plan.batches[0].fit_note, html)
        self.assertNotIn("Keep agitating", html)


def _sample_compliance(**overrides):
    data = {
        "status": bs.COMPLIANCE_COMPLIANT,
        "date_checked": "Dec 24, 2026",
        "esa_pula": bs.COMPLIANCE_ESA_DEFAULT,
        "note": "Follow the longest REI on this sheet before re-entry",
        "source": bs.COMPLIANCE_SOURCE_DEFAULT,
    }
    data.update(overrides)
    return data


class ComplianceTests(unittest.TestCase):
    def test_omitted_compliance_keeps_the_approved_sheet_clean(self):
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "85", batch_85_jobs(), logo_src="flaglogo.png", driver="Ron Cline",
        )
        self.assertEqual(html, APPROVED.read_text(encoding="utf-8"))
        self.assertNotIn("COMPLIANCE", html)
        self.assertNotIn('class="compliance"', html)
        omitted = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "85", batch_85_jobs(), logo_src="flaglogo.png", driver="Ron Cline",
            compliance={"status": bs.COMPLIANCE_OMIT, "date_checked": "Dec 24, 2026"},
        )
        self.assertEqual(omitted, html)
        self.assertIsNone(bs.normalize_compliance(None))
        self.assertIsNone(bs.normalize_compliance({"status": ""}))
        self.assertIsNone(bs.normalize_compliance({"status": "omit"}))

    def test_filled_compliance_prints_a_customer_facing_block(self):
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "85", batch_85_jobs(), logo_src="flaglogo.png", driver="Ron Cline",
            compliance=_sample_compliance(),
        )
        self.assertIn("<b>COMPLIANCE:</b>", html)
        self.assertIn("Compliant (Federal Label &amp; ESA/PULA)", html)
        self.assertIn("Checked Dec 24, 2026", html)
        self.assertIn("ESA/PULA: No active PULA restrictions", html)
        self.assertIn("Source: Federal EPA Label &amp; ESA/PULA", html)
        self.assertIn("Follow the longest REI on this sheet before re-entry.", html)
        self.assertNotIn("Note:", html)
        self.assertNotIn("Bulletin ID", html)
        self.assertNotIn("EPA Reg", html)
        self.assertNotIn("internal_id", html)
        lowered = html.casefold()
        self.assertNotIn("jar test", lowered)
        self.assertNotIn("keep agitating", lowered)
        self.assertNotIn("signals:", lowered)
        self.assertIn("<li><b>3, 5, 7, 9:</b> Please let Bob know a day ahead of time so he can make sure cows aren’t out in a field.</li>", html)
        from weasyprint import HTML
        self.assertEqual(len(HTML(string=html, base_url=str(ROOT)).render().pages), 1)

    def test_limits_apply_prints_the_note_and_stays_one_page_on_a_full_pool(self):
        acres = [19, 21, 17, 28, 33, 19, 16, 30, 21, 47, 28]
        fields = [
            "Grants", "AirPort North 2027 Tul", "Airport Middle, WBC Grass Plantede",
            "Howard Middle", "PETERSON HORSESHOE", "OO #4", "OO#5", "OO # 8-9",
            "OO #1", "William #2", "Jones South",
        ]
        notes = [
            "Watch Business park to the West, we have had drift complain in past, Can leave buffer if needed.",
            "Watch WBC Grass field in South West corner, 1 acre.",
            "The 1 acre peice in the Northwest of field is a planted Grass field — do not spray and try not to drift on. Spray 17 acres south, ? ask Mike.",
            "Do Not Spray small 1 acre field Tulip Howard Middle.",
            "",
            "Field is in Open, House in West side grower own.",
            "",
            "Field in Open Surrounded by Dyke. Watch House in North West Corner of field, we have had drift complaint in past.",
            "",
            "",
            "Daffs open field — Organic Blueberry Field to the East across Lane, Grower is a concern.",
        ]
        jobs = [
            _comment_job(str(3417139 + index), fields[index], notes[index], window="Dec 21–Jan 7 (assigned Dec 28)")
            for index in range(11)
        ]
        for job, acre in zip(jobs, acres):
            job.acres = Decimal(str(acre))
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "WB", jobs, logo_src="", driver="Barry Markham",
            compliance=_sample_compliance(
                status=bs.COMPLIANCE_LIMITS,
                esa_pula="Keep the labeled buffer along the creek",
                note="REI remains 12 hours",
            ),
        )
        self.assertIn("Limits apply — see notes", html)
        self.assertIn("ESA/PULA: Keep the labeled buffer along the creek", html)
        self.assertIn("REI remains 12 hours.", html)
        self.assertEqual(html.count("<b>Mixing order:</b>"), 1)
        self.assertEqual(html.count("<b>COMPLIANCE:</b>"), 1)
        from weasyprint import HTML
        self.assertEqual(len(HTML(string=html).render().pages), 1)

    def test_compliance_fields_default_to_omit_and_print_when_filled(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_string(COMPLIANCE_FORM_APP, default_timeout=60).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        status = next(widget for widget in at.selectbox if widget.label == "Compliance status")
        self.assertEqual(status.value, bs.COMPLIANCE_OMIT)
        self.assertFalse(any(widget.label == "Date checked" for widget in at.text_input))
        at.button(key="batch_sheet_generate").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        omitted_html = at.session_state.get("batch_sheet_last_html") or ""
        self.assertNotIn("COMPLIANCE", omitted_html)
        status.set_value(bs.COMPLIANCE_COMPLIANT).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertTrue(any(widget.label == "Date checked" for widget in at.text_input))
        self.assertEqual(
            next(widget for widget in at.text_input if widget.label == "ESA/PULA result").value,
            bs.COMPLIANCE_ESA_DEFAULT,
        )
        self.assertEqual(
            next(widget for widget in at.text_input if widget.label == "Source").value,
            bs.COMPLIANCE_SOURCE_DEFAULT,
        )
        at.text_input(key="batch_sheet_compliance_date").set_value("Dec 24, 2026").run()
        at.button(key="batch_sheet_generate").click().run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        filled_html = at.session_state.get("batch_sheet_last_html") or ""
        self.assertIn("COMPLIANCE", filled_html)
        self.assertIn("Compliant (Federal Label &amp; ESA/PULA)", filled_html)
        self.assertIn("No active PULA restrictions", filled_html)
        self.assertIn("Federal EPA Label &amp; ESA/PULA", filled_html)
        pdf = at.session_state.get("batch_sheet_last_pdf") or b""
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn("COMPLIANCE", pdf_open.pdf_text(pdf))
        status.set_value(bs.COMPLIANCE_LIMITS).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        self.assertEqual(
            next(widget for widget in at.text_input if widget.label == "ESA/PULA result").value,
            "",
        )


COMPLIANCE_FORM_APP = """
import streamlit as st
import batch_sheet as bs

if not st.session_state.get("_compliance_seeded"):
    st.session_state["batch_sheet_jobs"] = [{
        "job_number": "1",
        "display_name": "North Farm",
        "acres": "10",
        "gpa": "4",
        "products_text": "Stinger (2 flozs)",
        "fields_text": "North",
        "crop": "Wheat",
        "pest": "Weeds",
    }]
    st.session_state["batch_sheet_active_number"] = "1"
    st.session_state["batch_sheet_form_number"] = "1"
    st.session_state["_compliance_seeded"] = True
bs.render_batch_sheet_panel("Heli4", "N893PC", "Ron Cline")
"""


if __name__ == "__main__":
    unittest.main()
