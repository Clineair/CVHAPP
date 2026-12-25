"""AcreBlitz client, compliance wording, and Batch Sheet auto-fill. Mocked HTTP."""
from decimal import Decimal
from pathlib import Path
import os
import unittest
from unittest.mock import Mock, patch

import acreblitz_client as ab
import batch_sheet as bs

ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.ok = 200 <= status_code < 300

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def request(self, method, url, headers=None, timeout=None, **kwargs):
        self.calls.append({
            "method": method,
            "url": url,
            "headers": headers or {},
            "timeout": timeout,
            "kwargs": kwargs,
        })
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


PRODUCT_PAYLOAD = {
    "products": [
        {
            "epa_number": "59639-262",
            "name": "EMPERA HERBICIDE",
            "other_names": ["EMPERA HERBICIDE"],
            "manufacturer": "VALENT U.S.A. LLC",
            "active_ingredient": "Epyrifenacil",
            "registration_status": "active",
            "esa_status": "regulated",
        }
    ],
    "credits": 2,
    "checked_at": "2026-12-25T21:01:01.722Z",
}

RESTRICTIONS_PAYLOAD = {
    "location": {"type": "point", "latitude": 46.6378, "longitude": -119.3975, "distance_m": 400},
    "application_method": "aerial",
    "products": [
        {
            "epa_number": "100-1703",
            "name": "Atexzo",
            "manufacturer": "SYNGENTA CROP PROTECTION, LLC",
            "registration_status": "active",
            "status": "restrictions_found",
            "label": {
                "esa_status": "regulated",
                "drift_buffers": {
                    "esa": {
                        "buffer_types": {
                            "wind_directional": {
                                "methods": [
                                    {
                                        "type": "aerial",
                                        "unit": "feet",
                                        "distance": 150,
                                        "min_droplet_size": "medium",
                                        "boom_height": "low",
                                        "rate_ranges": [
                                            {"max_rate": 2, "distance": 75},
                                            {"max_rate": 4, "distance": 150},
                                        ],
                                        "rate_unit": "floz/acre",
                                    }
                                ]
                            }
                        },
                        "can_mitigate": True,
                        "exclusion_categories": ["developed"],
                    }
                },
                "runoff_mitigation": {
                    "required": True,
                    "point_rules": [{"base_points": 2, "mitigation_type": "epa_runoff", "calculation_type": "fixed"}],
                },
            },
            "limitations_in_field": [
                {
                    "pula_id": 113,
                    "pula_name": "Isocycloseram 2025",
                    "text": "6 TOTAL points of runoff/erosion mitigations must be achieved.",
                    "application_methods": ["aerial", "ground"],
                }
            ],
            "runoff_points": [
                {
                    "system": "epa_runoff",
                    "required_points": 2,
                    "field_points": 7,
                    "remaining_points": 0,
                    "status": "enough_points",
                }
            ],
            "notes": [
                "The drift buffers we have for this label cover ground and airblast applications, not aerial."
            ],
        }
    ],
    "pulas": [
        {
            "pula_id": 129,
            "name": "Epyrifenacil 2026",
            "status": "effective",
            "effective_date": "2026-07-01",
            "codes": "EP225,EP425,EP525,EP625",
        }
    ],
    "field_runoff": {
        "status": "available",
        "points": 7,
        "soil_group": "A",
        "counties": [{"county": "Franklin", "state": "Washington", "relief_points": 3}],
    },
    "not_checked": ["crop or use site", "application rate", "application timing", "weather"],
    "credits": 5,
    "checked_at": "2026-12-25T21:01:02.379Z",
}

NONE_FOUND_PAYLOAD = {
    "location": {"type": "point", "latitude": 46.9965, "longitude": -120.5478, "distance_m": 400},
    "application_method": "aerial",
    "products": [
        {
            "epa_number": "62719-695",
            "name": "Enlist One",
            "status": "none_found",
            "label": {"esa_status": "none_on_record", "drift_buffers": None},
            "limitations_in_field": [],
            "runoff_points": [],
            "notes": [],
        }
    ],
    "pulas": [],
    "field_runoff": None,
    "not_checked": ["crop or use site"],
    "credits": 5,
    "checked_at": "2026-12-26T06:15:00.000Z",
}

UNKNOWN_PAYLOAD = {
    "products": [
        {
            "epa_number": "999999-1",
            "name": None,
            "status": "unknown",
            "notes": ["We do not have this product."],
            "limitations_in_field": [],
            "runoff_points": [],
        }
    ],
    "pulas": [],
    "credits": 5,
    "checked_at": "2026-12-25T21:01:02.379Z",
}


def _jobs():
    return [
        bs.JobInput(
            job_number="1",
            customer="North Farm",
            acres=Decimal("10"),
            gpa=Decimal("4"),
            products=[bs.product_from_rate("Stinger", "2", "flozs")],
            fields=["North"],
        )
    ]


class ApiKeyTests(unittest.TestCase):
    def test_reads_top_level_secret_then_environment(self):
        secrets = {"ACREBLITZ_API_KEY": "from-secrets"}
        self.assertEqual(ab.api_key_from_sources(secrets=secrets, environ={}), "from-secrets")
        self.assertEqual(
            ab.api_key_from_sources(secrets={}, environ={"ACREBLITZ_API_KEY": "from-env"}),
            "from-env",
        )

    def test_nested_secret_and_reset(self):
        secrets = Mock()
        secrets._reset = Mock()
        secrets.items.return_value = [("other", {"ACREBLITZ_API_KEY": "nested-key"})]
        self.assertEqual(ab.api_key_from_sources(secrets=secrets, environ={}), "nested-key")
        secrets._reset.assert_called()

    def test_missing_key_raises_without_calling_http(self):
        session = FakeSession(FakeResponse(200, PRODUCT_PAYLOAD))
        with self.assertRaises(ab.AcreBlitzKeyMissing) as caught:
            ab.search_products("empera", api_key="", secrets={}, environ={}, session=session)
        self.assertIn("ACREBLITZ_API_KEY", str(caught.exception))
        self.assertEqual(session.calls, [])


class ProductLookupTests(unittest.TestCase):
    def test_search_products_sends_bearer_key_and_parses_hits(self):
        session = FakeSession(FakeResponse(200, PRODUCT_PAYLOAD))
        payload = ab.search_products("empera", limit=1, api_key="abc_live_test", session=session)
        self.assertEqual(payload["products"][0]["epa_number"], "59639-262")
        self.assertEqual(payload["credits"], 2)
        call = session.calls[0]
        self.assertEqual(call["method"], "GET")
        self.assertEqual(call["url"], "https://acreblitzconnect.com/v1/products")
        self.assertEqual(call["headers"]["Authorization"], "Bearer abc_live_test")
        self.assertEqual(call["kwargs"]["params"], {"search": "empera", "limit": 1})

    def test_best_match_uses_a_single_epa_number(self):
        match = ab.best_product_match("empera", PRODUCT_PAYLOAD["products"])
        self.assertEqual(match["epa_number"], "59639-262")
        ambiguous = ab.best_product_match("herbicide", [
            {"epa_number": "1-1", "name": "A"},
            {"epa_number": "2-2", "name": "B"},
        ])
        self.assertIsNone(ambiguous)


class ComplianceCheckTests(unittest.TestCase):
    def test_aerial_check_posts_point_and_epa_numbers(self):
        session = FakeSession(FakeResponse(200, RESTRICTIONS_PAYLOAD))
        payload = ab.compliance_check(
            ["100-1703"],
            point={"latitude": 46.6378, "longitude": -119.3975, "distance_m": 400},
            api_key="abc_live_test",
            session=session,
        )
        self.assertEqual(payload["products"][0]["status"], "restrictions_found")
        call = session.calls[0]
        self.assertEqual(call["method"], "POST")
        self.assertEqual(call["url"], "https://acreblitzconnect.com/v1/compliance-check")
        body = call["kwargs"]["json"]
        self.assertEqual(body["application_method"], "aerial")
        self.assertEqual(body["epa_numbers"], ["100-1703"])
        self.assertEqual(body["point"]["latitude"], 46.6378)
        self.assertNotIn("boundary", body)

    def test_boundary_is_sent_instead_of_a_point(self):
        session = FakeSession(FakeResponse(200, NONE_FOUND_PAYLOAD))
        boundary = {"type": "Polygon", "coordinates": [[[-120.55, 47.0], [-120.54, 47.0], [-120.54, 47.01], [-120.55, 47.0]]]}
        ab.compliance_check(["62719-695"], boundary=boundary, api_key="k", session=session)
        body = session.calls[0]["kwargs"]["json"]
        self.assertEqual(body["boundary"]["type"], "Polygon")
        self.assertNotIn("point", body)

    def test_restrictions_found_wording_buffers_and_runoff(self):
        self.assertEqual(ab.overall_status(RESTRICTIONS_PAYLOAD), "restrictions_found")
        wording = ab.status_wording("restrictions_found")
        self.assertEqual(wording, ab.RESTRICTIONS_WORDING)
        self.assertNotIn("clear to spray", wording.casefold())
        buffers = ab.product_aerial_buffers(RESTRICTIONS_PAYLOAD["products"][0])
        self.assertEqual(len(buffers), 1)
        text = ab.format_aerial_buffer(buffers[0])
        self.assertIn("150 feet", text)
        self.assertIn("droplet size medium", text)
        self.assertIn("boom height low", text)
        self.assertIn("rate ranges", text)
        self.assertIn("mitigation can shorten the buffer", text)
        runoff = RESTRICTIONS_PAYLOAD["products"][0]["runoff_points"][0]
        self.assertEqual(runoff["required_points"], 2)
        self.assertEqual(runoff["field_points"], 7)
        self.assertEqual(runoff["status"], "enough_points")
        summary = ab.compact_esa_summary(RESTRICTIONS_PAYLOAD)
        self.assertIn("Epyrifenacil 2026", summary)
        self.assertNotIn("PULA: PULA", summary)
        self.assertIn("Atexzo, aerial 150 ft, runoff 2 pts", summary)
        self.assertIn("runoff 2 pts", summary)
        self.assertNotIn("...", summary)
        self.assertLessEqual(len(summary), 180)

    def test_none_found_and_unknown_are_not_clear_to_spray(self):
        self.assertEqual(ab.overall_status(NONE_FOUND_PAYLOAD), "none_found")
        none_text = ab.status_wording("none_found")
        self.assertIn("No ESA/PULA limits on record in AcreBlitz", none_text)
        self.assertIn("verify container label", none_text)
        self.assertNotIn("clear to spray", none_text.casefold())
        self.assertNotIn("compliant", none_text.casefold())
        self.assertEqual(ab.overall_status(UNKNOWN_PAYLOAD), "unknown")
        unknown_text = ab.status_wording("unknown")
        self.assertIn("could not confirm", unknown_text)
        self.assertNotIn("clear to spray", unknown_text.casefold())

    def test_checked_at_is_pacific_time(self):
        text = ab.format_checked_at("2026-12-25T21:01:02.379Z")
        self.assertIn("Dec 25, 2026", text)
        self.assertIn("1:01 PM PT", text)
        overnight = ab.format_checked_at("2026-12-26T06:15:00.000Z")
        self.assertIn("Dec 25, 2026", overnight)
        self.assertIn("10:15 PM PT", overnight)


class ErrorHandlingTests(unittest.TestCase):
    def test_documented_http_errors_surface_acreblitz_message(self):
        cases = {
            400: "Something in the request is wrong",
            401: "Missing, wrong or revoked key",
            402: "The free trial is over, or you reached your monthly limit",
            403: "The account is on hold for a billing problem",
            404: "We do not have a product with EPA number 999999-1.",
            413: "The request is over 512 KB",
            429: "Too many requests",
            500: "We couldn't get the data",
            502: "We couldn't get the data",
        }
        for status, message in cases.items():
            session = FakeSession(FakeResponse(status, {"error": message}))
            with self.assertRaises(ab.AcreBlitzError) as caught:
                ab.search_products("empera", api_key="k", session=session)
            self.assertEqual(str(caught.exception), message)
            self.assertEqual(caught.exception.status_code, status)

    def test_error_without_json_uses_status_fallback(self):
        session = FakeSession(FakeResponse(429, payload=None, text="slow down"))
        with self.assertRaises(ab.AcreBlitzError) as caught:
            ab.compliance_check(
                ["100-1703"],
                point={"latitude": 47.0, "longitude": -120.5},
                api_key="k",
                session=session,
            )
        self.assertIn("Wait a minute", str(caught.exception))


class BatchSheetFillTests(unittest.TestCase):
    def test_extracts_product_names_and_epa_numbers_from_jobs(self):
        jobs = [{
            "products_text": "Stinger (10.549 flozs); Empera EPA Reg. No. 59639-262 (1 flozs)",
        }]
        names, epa = bs.products_from_batch_jobs(jobs)
        self.assertEqual(names, ["Stinger", "Empera EPA Reg. No. 59639-262"])
        self.assertEqual(epa, ["59639-262"])

    def test_restrictions_fill_limits_and_print_compliance_line(self):
        state = {}
        fields = bs.apply_acreblitz_result_to_state(state, RESTRICTIONS_PAYLOAD)
        self.assertEqual(state["batch_sheet_compliance_status"], bs.COMPLIANCE_LIMITS)
        self.assertEqual(fields["source"], bs.COMPLIANCE_SOURCE_ACREBLITZ)
        self.assertIn("Bulletins Live! Two", state["batch_sheet_compliance_note"])
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "1", _jobs(), logo_src="", driver="Ron Cline",
            compliance=bs.compliance_from_session(state),
        )
        self.assertIn("<b>COMPLIANCE:</b>", html)
        self.assertIn("Limits apply — see notes", html)
        self.assertIn("AcreBlitz ESA/PULA check", html)
        self.assertIn("Atexzo, aerial 150 ft, runoff 2 pts", html)
        self.assertNotIn("...", html)
        self.assertNotIn("clear to spray", html.casefold())

    def test_none_found_does_not_print_compliant_or_clear_to_spray(self):
        state = {}
        bs.apply_acreblitz_result_to_state(state, NONE_FOUND_PAYLOAD)
        self.assertEqual(state["batch_sheet_compliance_status"], bs.COMPLIANCE_NONE_ON_RECORD)
        self.assertNotEqual(state["batch_sheet_compliance_status"], bs.COMPLIANCE_COMPLIANT)
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "1", _jobs(), logo_src="", driver="Ron Cline",
            compliance=bs.compliance_from_session(state),
        )
        self.assertIn("No ESA/PULA limits on record in AcreBlitz", html)
        self.assertIn("verify container label", html)
        self.assertNotIn("Compliant (Federal Label", html)
        self.assertNotIn("clear to spray", html.casefold())

    def test_unknown_fills_unconfirmed_status(self):
        state = {}
        bs.apply_acreblitz_result_to_state(state, UNKNOWN_PAYLOAD)
        self.assertEqual(state["batch_sheet_compliance_status"], bs.COMPLIANCE_UNKNOWN)
        html = bs.render_batch_sheet_html(
            "Heli4", "N893PC", "1", _jobs(), logo_src="", driver="Ron Cline",
            compliance=bs.compliance_from_session(state),
        )
        self.assertIn("could not confirm", html)
        self.assertNotIn("clear to spray", html.casefold())

    def test_missing_key_note_leaves_the_batch_sheet_panel_usable(self):
        from streamlit.testing.v1 import AppTest

        script = """
import streamlit as st
import batch_sheet as bs
if not st.session_state.get("_acreblitz_seeded"):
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
    st.session_state["_acreblitz_seeded"] = True
bs.render_batch_sheet_panel("Heli4", "N893PC", "Ron Cline")
"""
        with patch.dict(os.environ, {"ACREBLITZ_API_KEY": ""}, clear=False):
            at = AppTest.from_string(script, default_timeout=60).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        info_text = " ".join(item.value or "" for item in at.info)
        self.assertIn("ACREBLITZ_API_KEY", info_text)
        self.assertTrue(any(widget.label == "Generate batch sheet" for widget in at.button))
        self.assertTrue(any(widget.label == "Compliance status" for widget in at.selectbox))
        check = next(widget for widget in at.button if widget.label == "Check AcreBlitz Compliance")
        self.assertTrue(check.disabled)

    def test_standalone_panel_shows_the_acreblitz_section(self):
        from streamlit.testing.v1 import AppTest

        script = """
import batch_sheet as bs
bs.render_batch_sheet_panel("Heli4", "N893PC", "Ron Cline")
"""
        at = AppTest.from_string(script, default_timeout=60).run()
        self.assertFalse(list(at.exception), [str(item) for item in at.exception])
        markdown = " ".join(item.value or "" for item in at.markdown)
        self.assertIn("AcreBlitz Compliance Check", markdown)
        self.assertTrue(any(widget.label == "Latitude" for widget in at.text_input))
        self.assertTrue(any(widget.label == "Longitude" for widget in at.text_input))


if __name__ == "__main__":
    unittest.main()
