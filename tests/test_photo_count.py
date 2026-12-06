"""Photo counting fills boxes from a mocked vision reply. No live AI, no grower names."""
import io
import json
import unittest
from decimal import Decimal

import requests

import photo_count as pc


def _jpeg(size=(32, 24)):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", size, (20, 80, 40)).save(buf, format="JPEG")
    return buf.getvalue()


EXAMPLE = {
    "items": [
        {
            "product": "Interlock",
            "container_size": 2.5,
            "container_unit": "gal",
            "count": 1,
            "cases": "",
            "total_amount": 2.5,
            "total_unit": "gal",
            "confidence": "high",
            "note": "one jug",
        },
        {
            "product": "Stinger",
            "container_size": 2.5,
            "container_unit": "gal",
            "count": 1,
            "cases": "2 x 2.5 gal",
            "total_amount": 7.5,
            "total_unit": "gal",
            "confidence": "high",
            "note": "jug plus a case labeled 2 x 2.5 gal",
        },
        {
            "product": "Preference",
            "container_size": 2.5,
            "container_unit": "gal",
            "count": 1,
            "cases": "",
            "total_amount": 2.5,
            "total_unit": "gal",
            "confidence": "high",
            "note": "",
        },
        {
            "product": "Patriot",
            "container_size": 10,
            "container_unit": "oz",
            "count": 1,
            "cases": "",
            "total_amount": 10,
            "total_unit": "oz",
            "confidence": "medium",
            "note": "small bottle",
        },
        {
            "product": "Sample Dust",
            "container_size": 1,
            "container_unit": "lb",
            "count": 1,
            "cases": "",
            "total_amount": 1,
            "total_unit": "lb",
            "confidence": "low",
            "note": "not on the job",
        },
    ]
}


def _job():
    return {
        "job_number": "1001",
        "acres": "91",
        "products_text": "InterLock (2.813 flozs); Stinger (10 flozs); Preference (2.813 flozs); Patriot (0.1 ounces)",
    }


class PhotoCountTests(unittest.TestCase):
    def test_reference_photo_fills_the_job_and_leaves_an_unknown_product(self):
        items = pc.parse_count_json(json.dumps(EXAMPLE))
        result = pc.assign_counts(items, [_job()])
        filled = {row["product"]: row for row in result["filled"]}
        self.assertEqual(filled["InterLock"]["quantity"], Decimal("2.5"))
        self.assertEqual(filled["InterLock"]["unit"], "gal")
        self.assertEqual(filled["Stinger"]["quantity"], Decimal("7.5"))
        self.assertEqual(filled["Stinger"]["unit"], "gal")
        self.assertEqual(filled["Stinger"]["job_number"], "1001")
        self.assertEqual(filled["Preference"]["quantity"], Decimal("2.5"))
        self.assertEqual(filled["Patriot"]["quantity"], Decimal("10"))
        self.assertEqual(filled["Patriot"]["unit"], "oz (dry)")
        self.assertEqual([row["product"] for row in result["unmatched"]], ["Sample Dust"])
        second = dict(_job(), job_number="1002")
        first_only = pc.assign_counts(items, [_job(), second])
        stinger = next(row for row in first_only["filled"] if row["product"] == "Stinger")
        self.assertEqual(stinger["job_number"], "1001")

    def test_case_label_plus_a_loose_jug_is_seven_and_a_half_gallons(self):
        self.assertEqual(pc.case_amount("STINGER 2 X 2.5 GAL"), Decimal("5"))
        item = pc.normalize_item({
            "product": "Stinger",
            "container_size": "2.5",
            "container_unit": "gal",
            "count": "1",
            "cases": "2 x 2.5 gal",
        })
        self.assertEqual(item["total_amount"], Decimal("7.5"))
        self.assertEqual(item["total_unit"], "gal")

    def test_settings_prefer_xai_and_never_require_a_model_name(self):
        self.assertIsNone(pc.vision_settings({}))
        xai = pc.vision_settings({"XAI_API_KEY": "xai-test-key"})
        self.assertEqual(xai["provider"], "xai")
        self.assertEqual(xai["base_url"], "https://api.x.ai/v1")
        self.assertEqual(xai["model"], pc.XAI_VISION_MODEL)
        both = pc.vision_settings({
            "XAI_API_KEY": "xai-test-key",
            "OPENAI_API_KEY": "sk-test-key",
            "INVENTORY_VISION_MODEL": "grok-test",
        })
        self.assertEqual(both["provider"], "xai")
        self.assertEqual(both["model"], "grok-test")
        openai = pc.vision_settings({"inventory": {"OPENAI_API_KEY": "sk-test-key"}})
        self.assertEqual(openai["provider"], "openai")
        self.assertEqual(openai["base_url"], "https://api.openai.com/v1")
        self.assertEqual(openai["model"], "gpt-4o")

    def test_mocked_call_parses_json_and_hides_the_key(self):
        key = "xai-super-secret-key"
        calls = {}

        class Response:
            status_code = 200
            text = ""

            def json(self):
                return {"choices": [{"message": {"content": "```json\n" + json.dumps(EXAMPLE) + "\n```"}}]}

        def post(url, headers=None, json=None, timeout=None):
            calls["url"] = url
            calls["auth"] = headers["Authorization"]
            calls["model"] = json["model"]
            self.assertIn("data:image/jpeg;base64,", json["messages"][0]["content"][1]["image_url"]["url"])
            return Response()

        counted = pc.count_delivery_photo(_jpeg(), "delivery.jpg", {"XAI_API_KEY": key}, post=post, sleep=lambda _s: None)
        self.assertEqual(calls["url"], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(calls["auth"], "Bearer " + key)
        self.assertEqual(pc.XAI_VISION_MODEL, "grok-4.3")
        self.assertEqual(calls["model"], "grok-4.3")
        self.assertEqual(counted["items"][1]["product"], "Stinger")
        self.assertEqual(counted["items"][1]["total_amount"], Decimal("7.5"))
        self.assertEqual(counted["note"], "")

        class Denied:
            status_code = 401
            text = "rejected " + key

            def json(self):
                return {}

        def deny(*_args, **_kwargs):
            return Denied()

        with self.assertRaises(pc.PhotoCountError) as denied:
            pc.count_delivery_photo(_jpeg(), "delivery.jpg", {"XAI_API_KEY": key}, post=deny, sleep=lambda _s: None)
        self.assertEqual(str(denied.exception), "The photo count was rejected.")
        self.assertNotIn(key, denied.exception.detail)

        waits = []

        def too_slow(*_args, **_kwargs):
            raise requests.Timeout("timed out " + key)

        with self.assertRaises(pc.PhotoCountError) as slow:
            pc.count_delivery_photo(
                _jpeg(), "delivery.jpg", {"XAI_API_KEY": key}, post=too_slow, sleep=waits.append,
            )
        self.assertEqual(str(slow.exception), "xAI was busy, tap Count from photo again.")
        self.assertNotIn(key, str(slow.exception))
        self.assertNotIn(key, slow.exception.detail)
        self.assertEqual(waits, [2, 5])

        class Garbage:
            status_code = 200
            text = "nope"

            def json(self):
                return {"choices": [{"message": {"content": "not json"}}]}

        with self.assertRaises(pc.PhotoCountError) as bad:
            pc.count_delivery_photo(_jpeg(), "delivery.jpg", {"XAI_API_KEY": key}, post=lambda *_a, **_k: Garbage())
        self.assertIn("could not read", str(bad.exception))

    def test_busy_model_is_retried_and_a_missing_model_falls_back(self):
        key = "xai-super-secret-key"
        models = []
        waits = []

        class Response:
            def __init__(self, status, body="{}"):
                self.status_code = status
                self.text = body

            def json(self):
                return {"choices": [{"message": {"content": json.dumps(EXAMPLE)}}]}

        def busy(url, headers=None, json=None, timeout=None):
            models.append(json["model"])
            self.assertEqual(timeout, 90)
            if len(models) < 3:
                return Response(503, '{"error":"Service temporarily unavailable"}')
            return Response(200)

        counted = pc.count_delivery_photo(
            _jpeg(), "delivery.jpg",
            {"XAI_API_KEY": key, "INVENTORY_VISION_MODEL": "grok-4.7"},
            post=busy, sleep=waits.append,
        )
        self.assertEqual(models, ["grok-4.7", "grok-4.7", "grok-4.7"])
        self.assertEqual(waits, [2, 5])
        self.assertEqual(counted["items"][0]["product"], "Interlock")
        self.assertEqual(counted["note"], "")

        seen = []

        def missing(url, headers=None, json=None, timeout=None):
            seen.append(json["model"])
            if json["model"] == "grok-4.7":
                return Response(404, '{"error":"model not found"}')
            return Response(200)

        counted = pc.count_delivery_photo(
            _jpeg(), "delivery.jpg",
            {"XAI_API_KEY": key, "INVENTORY_VISION_MODEL": "grok-4.7"},
            post=missing, sleep=lambda _s: None,
        )
        self.assertEqual(seen, ["grok-4.7", "grok-4.3"])
        self.assertEqual(counted["note"], "grok-4.7 was not available. Counted with grok-4.3.")

    def test_json_is_read_from_reasoning_text(self):
        prose = "I see the jugs.\n" + json.dumps(EXAMPLE) + "\nThat is the full count."
        items = pc.parse_count_json(prose)
        self.assertEqual(items[1]["total_amount"], Decimal("7.5"))
        payload = {
            "choices": [{
                "message": {
                    "content": "Counting now.",
                    "reasoning_content": "Result:\n" + json.dumps(EXAMPLE),
                }
            }]
        }
        items = pc.parse_count_json(pc.choice_text(payload))
        self.assertEqual([row["product"] for row in items], [
            "Interlock", "Stinger", "Preference", "Patriot", "Sample Dust",
        ])

    def test_pdf_is_skipped_and_a_large_photo_is_shrunk(self):
        called = []

        def post(*_args, **_kwargs):
            called.append(True)

        with self.assertRaises(pc.PhotoCountError) as skipped:
            pc.count_delivery_photo(b"%PDF-1.4 fake", "ticket.pdf", {"OPENAI_API_KEY": "sk-test"}, post=post)
        self.assertIn("not a PDF", str(skipped.exception))
        self.assertEqual(called, [])
        jpeg = pc.prepare_count_image(_jpeg((2000, 1000)), "wide.jpg")
        from PIL import Image
        image = Image.open(io.BytesIO(jpeg))
        self.assertLessEqual(max(image.size), 1280)
        self.assertLess(len(jpeg), 500_000)
        self.assertTrue(jpeg.startswith(b"\xff\xd8"))
        turned = Image.new("RGB", (30, 10), (9, 9, 9))
        exif = turned.getexif()
        exif[274] = 6
        raw = io.BytesIO()
        turned.save(raw, format="JPEG", exif=exif)
        upright = Image.open(io.BytesIO(pc.prepare_count_image(raw.getvalue(), "phone.jpg")))
        self.assertEqual(upright.size, (10, 30))


if __name__ == "__main__":
    unittest.main()
