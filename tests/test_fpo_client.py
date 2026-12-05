"""FPO HTML parsers and the read-only login guard. No network, no credentials."""
import unittest

import fpo_client as fpo


LOGIN_HTML = """
<html><body>
<form action="/account/login" method="post">
  <input name="utf8" type="hidden" value="✓">
  <input name="authenticity_token" type="hidden" value="TOKEN123">
  <label>Email</label>
  <input type="email" name="account[email]" id="account_email">
  <input type="password" name="account[password]">
  <input type="submit" name="commit" value="Sign in">
</form>
</body></html>
"""

ALT_LOGIN_HTML = """
<form action="/users/sign_in" method="post">
  <input type="hidden" name="csrf_token" value="ABC">
  <input type="text" name="user[login]" placeholder="Username">
  <input type="password" name="user[password]">
</form>
"""

BATCH_LIST_HTML = """
<table>
  <thead>
    <tr>
      <th>Number</th><th>Schedule Date</th><th>Status</th><th>Pilot/Operator</th>
      <th>Total Acres</th><th>Product(s)</th><th>Customer(s)</th><th>Grower(s)</th>
      <th>Airports/Facilities</th><th>Comments</th><th>Job Type(s)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><a href="/applicators/212/batches/1073660">85</a></td>
      <td>12/04/2026</td>
      <td>Scheduled</td>
      <td>Ron Cline</td>
      <td>230</td>
      <td>Stinger</td>
      <td>Valley Ag Service</td>
      <td>Robert Schnebly</td>
      <td>Sunnyside</td>
      <td></td>
      <td>Spray</td>
    </tr>
    <tr>
      <td><a href="/applicators/212/batches/999">12</a></td>
      <td>11/01/2026</td>
      <td>Billed</td>
      <td>Anthony</td>
      <td>10</td>
      <td></td>
      <td>Other</td>
      <td></td>
      <td></td>
      <td></td>
      <td>Spray</td>
    </tr>
    <tr>
      <td><a href="/applicators/212/batches/1000">13</a></td>
      <td>11/02/2026</td>
      <td>Paid</td>
      <td>Anthony</td>
      <td>4</td>
      <td></td>
      <td>Other</td>
      <td></td>
      <td></td>
      <td></td>
      <td></td>
    </tr>
    <tr>
      <td><a href="/applicators/212/batches/1001">14</a></td>
      <td>11/03/2026</td>
      <td>Unpaid</td>
      <td>Anthony</td>
      <td>4</td>
      <td></td>
      <td>Other</td>
      <td></td>
      <td></td>
      <td></td>
      <td></td>
    </tr>
  </tbody>
</table>
<a rel="next" href="/applicators/212/batches?page=2">Next</a>
"""

BATCH_PAGE_HTML = """
<table>
  <tr>
    <th>Job #</th><th>Release Start</th><th>Status</th><th>Job Type</th><th>Acres</th>
    <th>Products</th><th>GPA</th><th>Customer</th><th>Print?</th><th>Log File(s)</th>
    <th>Grower</th><th>Field(s)</th>
  </tr>
  <tr>
    <td><a href="/partnerships/1380/jobs/3416597">3416597</a></td>
    <td>12/04/2026</td><td>Scheduled</td><td>Spray</td><td>91</td>
    <td>InterLock (2.813 flozs); Patriot (0.1 ounces); Preference (2.813 flozs); Stinger (10.549 flozs)</td>
    <td>5.0</td>
    <td>Valley Ag Service</td>
    <td></td><td></td>
    <td>Robert Schnebly</td>
    <td>3, 5, 7, 9</td>
  </tr>
  <tr>
    <td><a href="/partnerships/1380/jobs/3416705">3416705</a></td>
    <td></td><td>Scheduled</td><td>Spray</td><td>84</td>
    <td>Prowl H2O (4.0 pints)</td>
    <td>5.0</td>
    <td>Valley Ag Service</td>
    <td></td><td></td>
    <td>Tyler Deaton</td>
    <td>Dave 30, Dave 54</td>
  </tr>
  <tr>
    <td><a href="/partnerships/1380/jobs/3416714">3416714</a></td>
    <td></td><td>Scheduled</td><td>Spray</td><td>55</td>
    <td></td>
    <td>5.0</td>
    <td>Valley Ag Service</td>
    <td></td><td></td>
    <td>Tyler Deaton</td>
    <td>B-3 B-4</td>
  </tr>
</table>
"""

DETAIL_HTML = """
<table>
  <tr><th>Crop</th><td>Grass hay</td></tr>
  <tr><th>Target Pest</th><td>Mayweed</td></tr>
  <tr><th>Comments</th><td>Please let Bob know a day ahead.</td></tr>
  <tr><th>Application Window</th><td>Dec 2–7 (assigned Dec 4)</td></tr>
</table>
"""


class _Resp:
    def __init__(self, text, url, status=200, headers=None):
        self.text = text
        self.url = url
        self.status_code = status
        self.headers = headers or {}


class _Session(fpo.FpoSession):
    def __init__(self, get_response, post_response=None):
        super().__init__()
        self.get_response = get_response
        self.post_response = post_response
        self.posted = None
        self.post_count = 0

    def get(self, url, headers=None, timeout=None):
        return self.get_response

    def post(self, url, data=None, headers=None, timeout=None):
        if not self._allowed_post or not fpo._same_request_target(url, self._allowed_post):
            raise fpo.FpoReadOnlyError()
        self._allowed_post = None
        self.post_count += 1
        self.posted = data
        return self.post_response


class CredentialTests(unittest.TestCase):
    def test_missing_keys_tell_ron_to_use_the_top_of_secrets(self):
        with self.assertRaises(fpo.FpoCredentialsMissing) as caught:
            fpo.credentials_from_mapping({})
        self.assertIn("very top of Secrets", str(caught.exception))
        self.assertIn("above any [bracket] line", str(caught.exception))
        self.assertNotIn("Found key names", str(caught.exception))
        with self.assertRaises(fpo.FpoCredentialsMissing) as blank:
            fpo.credentials_from_mapping({"FPO_USERNAME": "pilot", "FPO_PASSWORD": "  "})
        self.assertIn("FPO_USERNAME", str(blank.exception))
        self.assertIn("FPO_PASSWORD", str(blank.exception))
        self.assertNotIn("pilot", str(blank.exception))
        with self.assertRaises(fpo.FpoCredentialsMissing):
            fpo.credentials_from_mapping(None)

    def test_top_level_keys_are_stripped(self):
        username, password = fpo.credentials_from_mapping({
            "FPO_USERNAME": " pilot ",
            "FPO_PASSWORD": "s3cret",
        })
        self.assertEqual(username, "pilot")
        self.assertEqual(password, "s3cret")

    def test_keys_nested_under_a_section_still_work(self):
        username, password = fpo.credentials_from_mapping({
            "timesheet_pin": {
                "cookie_secret": "not-the-login",
                "FPO_USERNAME": " nested-user ",
                "FPO_PASSWORD": " nested-pass ",
            }
        })
        self.assertEqual((username, password), ("nested-user", "nested-pass"))

    def test_deeper_tables_and_case_insensitive_names(self):
        username, password = fpo.credentials_from_mapping({
            "outer": {"inner": {"fpo_username": "deep-user", "Fpo-Password": "deep-pass"}}
        })
        self.assertEqual((username, password), ("deep-user", "deep-pass"))

    def test_top_level_wins_over_a_nested_copy(self):
        username, password = fpo.credentials_from_mapping({
            "FPO_USERNAME": "top-user",
            "FPO_PASSWORD": "top-pass",
            "timesheet_pin": {"FPO_USERNAME": "nested-user", "FPO_PASSWORD": "nested-pass"},
        })
        self.assertEqual((username, password), ("top-user", "top-pass"))

    def test_shallow_nested_key_wins_over_a_deeper_one(self):
        username, password = fpo.credentials_from_mapping({
            "outer": {
                "FPO_USERNAME": "shallow-user",
                "FPO_PASSWORD": "shallow-pass",
                "inner": {"FPO_USERNAME": "deep-user", "FPO_PASSWORD": "deep-pass"},
            }
        })
        self.assertEqual((username, password), ("shallow-user", "shallow-pass"))

    def test_fpo_section_username_and_password(self):
        username, password = fpo.credentials_from_mapping({
            "FPO": {"username": " fpo-user ", "password": " fpo-pass "}
        })
        self.assertEqual((username, password), ("fpo-user", "fpo-pass"))

    def test_other_sections_username_is_not_the_fpo_login(self):
        with self.assertRaises(fpo.FpoCredentialsMissing) as caught:
            fpo.credentials_from_mapping({
                "timesheet_company_mail": {
                    "username": "gmail-user",
                    "password": "gmail-app-password",
                }
            })
        message = str(caught.exception)
        self.assertNotIn("gmail-user", message)
        self.assertNotIn("gmail-app-password", message)
        self.assertNotIn("Found key names", message)

    def test_partial_find_lists_key_names_and_not_values(self):
        with self.assertRaises(fpo.FpoCredentialsMissing) as caught:
            fpo.credentials_from_mapping({
                "timesheet_pin": {"FPO_PASSWORD": "do-not-show-this"}
            })
        message = str(caught.exception)
        self.assertIn("Found key names: timesheet_pin.FPO_PASSWORD", message)
        self.assertNotIn("do-not-show-this", message)
        self.assertEqual(caught.exception.found_keys, ("timesheet_pin.FPO_PASSWORD",))

    def test_blank_top_level_falls_through_to_a_nested_value(self):
        username, password = fpo.credentials_from_mapping({
            "FPO_USERNAME": "   ",
            "FPO_PASSWORD": "   ",
            "notes": {"fpo_username": "real-user", "fpo_password": "real-pass"},
        })
        self.assertEqual((username, password), ("real-user", "real-pass"))


class LoginFormTests(unittest.TestCase):
    def test_authenticity_token_and_field_names(self):
        form = fpo.parse_login_form(LOGIN_HTML, fpo.LOGIN_URL)
        self.assertEqual(form["authenticity_token"], "TOKEN123")
        self.assertEqual(form["username_field"], "account[email]")
        self.assertEqual(form["password_field"], "account[password]")
        self.assertEqual(form["fields"]["utf8"], "✓")
        self.assertEqual(form["fields"]["commit"], "Sign in")
        self.assertNotIn("account[password]", form["fields"])
        self.assertTrue(form["action"].endswith("/account/login"))

    def test_alternate_login_field_names(self):
        form = fpo.parse_login_form(ALT_LOGIN_HTML, fpo.LOGIN_URL)
        self.assertEqual(form["username_field"], "user[login]")
        self.assertEqual(form["password_field"], "user[password]")
        self.assertEqual(form["fields"]["csrf_token"], "ABC")
        self.assertTrue(form["action"].endswith("/users/sign_in"))


class LoginGuardTests(unittest.TestCase):
    def test_cloudflare_challenge_does_not_post_the_password(self):
        session = _Session(_Resp(
            "<html>Just a moment</html>",
            fpo.LOGIN_URL,
            403,
            {"cf-mitigated": "challenge", "server": "cloudflare"},
        ))
        with self.assertRaises(fpo.FpoBlocked) as caught:
            fpo.login("pilot@example.com", "s3cret-password", session=session)
        self.assertEqual(str(caught.exception), "FPO blocked the app's sign-in")
        self.assertNotIn("s3cret-password", str(caught.exception))
        self.assertEqual(session.post_count, 0)

    def test_rejected_sign_in_hides_the_password(self):
        session = _Session(
            _Resp(LOGIN_HTML, fpo.LOGIN_URL),
            _Resp(LOGIN_HTML, fpo.LOGIN_URL),
        )
        with self.assertRaises(fpo.FpoLoginFailed) as caught:
            fpo.login("pilot@example.com", "s3cret-password", session=session)
        self.assertNotIn("s3cret-password", str(caught.exception))
        self.assertEqual(session.posted["authenticity_token"], "TOKEN123")
        self.assertEqual(session.posted["account[password]"], "s3cret-password")

    def test_session_refuses_any_post_except_the_login_it_was_allowed(self):
        session = fpo.FpoSession()
        with self.assertRaises(fpo.FpoReadOnlyError):
            session.post(fpo.BATCHES_URL, data={"number": "85"})
        with self.assertRaises(fpo.FpoReadOnlyError):
            session.put(fpo.BATCHES_URL)
        with self.assertRaises(fpo.FpoReadOnlyError):
            session.delete(fpo.BATCHES_URL)


class ParseTests(unittest.TestCase):
    def test_batch_85_internal_id_and_pagination(self):
        parsed = fpo.parse_batch_list_html(BATCH_LIST_HTML, fpo.BATCHES_URL)
        batch = fpo.find_batch(parsed["batches"], "85")
        self.assertEqual(batch["internal_id"], "1073660")
        self.assertEqual(batch["number"], "85")
        self.assertEqual(batch["status"], "Scheduled")
        self.assertEqual(batch["pilot"], "Ron Cline")
        self.assertEqual(batch["total_acres"], "230")
        self.assertEqual(batch["customers"], "Valley Ag Service")
        self.assertFalse(batch["closed"])
        self.assertTrue(fpo.find_batch(parsed["batches"], "12")["closed"])
        self.assertTrue(fpo.find_batch(parsed["batches"], "13")["closed"])
        self.assertFalse(fpo.find_batch(parsed["batches"], "14")["closed"])
        self.assertEqual(parsed["next_url"], fpo.BATCHES_URL + "?page=2")
        self.assertEqual(fpo.find_batch(parsed["batches"], "085")["internal_id"], "1073660")

    def test_closed_status_words_are_whole_words(self):
        self.assertTrue(fpo.is_closed_status("Billed"))
        self.assertTrue(fpo.is_closed_status("Paid"))
        self.assertTrue(fpo.is_closed_status("Billed / Paid"))
        self.assertFalse(fpo.is_closed_status("Unpaid"))
        self.assertFalse(fpo.is_closed_status("Scheduled"))
        self.assertFalse(fpo.is_closed_status(""))

    def test_batch_85_jobs_keep_fpo_gpa(self):
        parsed = fpo.parse_batch_html(BATCH_PAGE_HTML, fpo.BATCHES_URL + "/1073660")
        jobs = {job["job_number"]: job for job in parsed["jobs"]}
        self.assertEqual(set(jobs), {"3416597", "3416705", "3416714"})
        first = jobs["3416597"]
        self.assertEqual(first["acres"], "91")
        self.assertEqual(first["gpa"], "5.0")
        self.assertEqual(first["customer"], "Valley Ag Service")
        self.assertEqual(first["grower"], "Robert Schnebly")
        self.assertEqual(first["fields"], ["3", "5", "7", "9"])
        self.assertIn("Patriot (0.1 ounces)", first["products_text"])
        self.assertEqual(jobs["3416705"]["fields"], ["Dave 30", "Dave 54"])
        self.assertEqual(jobs["3416714"]["fields"], ["B-3", "B-4"])
        self.assertIn("Prowl H2O (4.0 pints)", jobs["3416705"]["products_text"])

    def test_job_detail_and_a_page_that_does_not_match(self):
        detail = fpo.parse_job_detail_html(DETAIL_HTML)
        self.assertEqual(detail["crop"], "Grass hay")
        self.assertEqual(detail["pest"], "Mayweed")
        self.assertIn("Bob", detail["comments"])
        self.assertIn("Dec 2", detail["application_window"])
        blank = fpo.parse_job_detail_html("<html><body><p>No labels here.</p></body></html>")
        self.assertEqual(blank, fpo.blank_job_detail())
        colon = fpo.parse_job_detail_html("<div>Crop: Alfalfa\nPest: Thistle\n</div>")
        self.assertEqual(colon["crop"], "Alfalfa")
        self.assertEqual(colon["pest"], "Thistle")

    def test_challenge_page_detection(self):
        self.assertTrue(fpo.is_blocked_response(403, {"cf-mitigated": "challenge"}, ""))
        self.assertTrue(fpo.is_blocked_response(200, {}, "<html>Just a moment</html>"))
        self.assertTrue(fpo.is_blocked_response(403, {"server": "cloudflare"}, "<html></html>"))
        self.assertFalse(fpo.is_blocked_response(200, {"server": "cloudflare"}, "<table></table>"))
        self.assertFalse(fpo.is_blocked_response(404, {}, "missing"))


if __name__ == "__main__":
    unittest.main()
