"""AUTH-01 to AUTH-04 through HTTP. Cart and order isolation waits for steps 06 to 08."""
import json
import os
import statistics
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest import mock

import httpx2
from fastapi.testclient import TestClient

from tests.databases import SERVER, new_database
from tests.live import running_server
from twiggy import accounts, amazon
from twiggy.api import create_app
from twiggy.database import open_database

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
JUDGE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
PASSWORD = "correct horse battery"


def bearer(token):
    """Build the authorization header for one token."""
    return {"Authorization": f"Bearer {token}"}


class ApiCase(unittest.TestCase):
    """Give each test a new database, a controlled clock and cheap password hashing."""

    def setUp(self):
        self.path = new_database(self)
        self.now = 1_800_000_000.0
        patch = mock.patch.object(accounts, "PASSWORD_COST", (16, 8, 1))
        patch.start()
        self.addCleanup(patch.stop)
        self.client = TestClient(create_app(self.path, clock=lambda: self.now))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def token(self, **changes):
        """Issue an evaluator token for the sample profile with changes."""
        response = self.client.post("/api/eval/token", json={**JUDGE, **changes})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["token"]

    def profile(self, token):
        """Read the profile belonging to a token."""
        response = self.client.get("/api/profile", headers=bearer(token))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def sign_up(self, email="asha@example.com", **profile):
        """Register a synthetic user."""
        return self.client.post("/api/auth/signup", json={
            "email": email, "password": PASSWORD, "profile": {**JUDGE, **profile}})

    def log_in(self, email="asha@example.com", password=PASSWORD):
        """Submit login details."""
        return self.client.post("/api/auth/login", json={"email": email, "password": password})

    def count(self, table):
        """Count stored rows directly."""
        connection = open_database(self.path)
        try:
            return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        finally:
            connection.close()


class EvalToken(ApiCase):
    """AUTH-01 and the evaluator parts of AUTH-04."""

    def test_auth_01_identical_requests_create_independent_users(self):
        """Exact response shape, separate users and no shared changes."""
        response = self.client.post("/api/eval/token", json=JUDGE)
        self.assertEqual(list(response.json()), ["token"])
        first, second = response.json()["token"], self.token()
        self.assertNotEqual(first, second)
        self.assertEqual(self.count("users"), 2)
        changed = {**JUDGE, "diet": "jain", "city": "Pune", "budget": 900}
        self.assertEqual(self.client.put("/api/profile", json=changed,
                                         headers=bearer(first)).status_code, 200)
        self.assertEqual(self.profile(first)["diet"], "jain")
        untouched = self.profile(second)
        self.assertEqual({key: untouched[key] for key in JUDGE}, JUDGE)

    def test_auth_01_every_diet_city_and_allergen_set(self):
        """All profile values round-trip."""
        for diet in ("veg", "jain", "eggetarian", "nonveg"):
            for city in accounts.CITY_POINTS:
                for allergens in ([], ["egg"], ["dairy", "gluten", "tree_nut"]):
                    with self.subTest(diet=diet, city=city, allergens=allergens):
                        sent = {"diet": diet, "city": city, "allergens": allergens, "budget": 700}
                        stored = self.profile(self.token(**sent))
                        self.assertEqual({key: stored[key] for key in sent}, sent)
                        self.assertEqual((stored["lat"], stored["lng"]), accounts.CITY_POINTS[city])

    def test_lenient_but_never_drops_a_restriction(self):
        """Common spellings map to tags. Omitted budget is 500. Extra fields are harmless."""
        cases = {("Peanuts",): ["peanut"], ("tree nut", "tree-nuts"): ["tree_nut"],
                 ("nuts",): ["peanut", "tree_nut"], ("egg", "egg"): ["egg"]}
        for sent, expected in cases.items():
            self.assertEqual(self.profile(self.token(allergens=list(sent)))["allergens"], expected)
        body = {key: JUDGE[key] for key in ("diet", "allergens")} | {"city": "bengaluru", "name": "x"}
        stored = self.profile(self.client.post("/api/eval/token", json=body).json()["token"])
        self.assertEqual((stored["city"], stored["budget"]), ("Bengaluru", 500))
        self.assertEqual(self.profile(self.token(budget=499.9))["budget"], 499)

    def test_auth_04_invalid_profiles_create_nothing(self):
        """Every malformed profile gets a client error and no user."""
        changes = [{"diet": "vegan"}, {"diet": None}, {"allergens": "peanut"}, {"allergens": None},
                   {"allergens": ["sesame"]}, {"allergens": [1]}, {"allergens": [""]},
                   {"budget": -1}, {"budget": "500"}, {"budget": True}, {"budget": 1e12},
                   {"city": "Goa"}, {"city": 4}, {"lat": 12.9}, {"lat": 91, "lng": 0},
                   {"address": "x" * 301}]
        for change in changes:
            with self.subTest(change):
                response = self.client.post("/api/eval/token", json={**JUDGE, **change})
                self.assertEqual(response.status_code, 422, response.text)
                self.assertNotIn("token", response.json())
        for missing in ("diet", "allergens", "city"):
            body = {key: value for key, value in JUDGE.items() if key != missing}
            self.assertEqual(self.client.post("/api/eval/token", json=body).status_code, 422)
        for raw in (b"{", b"[]", b"", b'{"diet":"veg","allergens":[],"city":"Pune","budget":NaN}',
                    b'{"diet":"veg","allergens":[],"city":"Pune","budget":1e999}',
                    b'{"diet":"veg","allergens":[],"city":"Pune","address":"\\ud800"}'):
            with self.subTest(raw):
                response = self.client.post("/api/eval/token", content=raw,
                                            headers={"Content-Type": "application/json"})
                self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.count("users"), 0)


class Accounts(ApiCase):
    """AUTH-02, AUTH-03 for profiles, and bearer checks from AUTH-04."""

    def test_auth_02_profile_survives_logout_and_login(self):
        """A changed profile persists and the signed-out token stops working."""
        created = self.sign_up()
        self.assertEqual(created.status_code, 201)
        old = created.json()["token"]
        change = {"diet": "eggetarian", "allergens": ["soy"], "city": "Pune", "budget": 850,
                  "address": "12 Sample Road", "lat": 18.5, "lng": 73.9}
        self.assertEqual(self.client.put("/api/profile", json=change, headers=bearer(old)).status_code, 200)
        other = self.log_in().json()["token"]
        self.assertEqual(self.client.post("/api/auth/logout", headers=bearer(old)).status_code, 204)
        for method, path in (("GET", "/api/profile"), ("PUT", "/api/profile"), ("POST", "/api/auth/logout")):
            self.assertEqual(self.client.request(method, path, json=change,
                                                 headers=bearer(old)).status_code, 401)
        self.assertEqual(self.profile(other), {**change, "email": "asha@example.com"})
        self.assertEqual(self.profile(self.log_in("ASHA@example.com ").json()["token"])["budget"], 850)

    def test_city_change_drops_old_location(self):
        """A replaced profile cannot keep an address or point in the previous city."""
        token = self.sign_up(address="1 Old Road", lat=13.0, lng=77.6).json()["token"]
        self.client.put("/api/profile", json={**JUDGE, "city": "Delhi"}, headers=bearer(token))
        stored = self.profile(token)
        self.assertIsNone(stored["address"])
        self.assertEqual((stored["lat"], stored["lng"]), accounts.CITY_POINTS["Delhi"])

    def test_invalid_profile_update_changes_nothing(self):
        """A misspelled or missing field cannot weaken a saved exclusion."""
        token = self.sign_up().json()["token"]
        before = self.profile(token)
        without = {key: value for key, value in JUDGE.items() if key != "allergens"}
        for body in ({**JUDGE, "allergen": []}, without, {**JUDGE, "city": "Goa"},
                     {**JUDGE, "user_id": 2}):
            self.assertEqual(self.client.put("/api/profile", json=body,
                                             headers=bearer(token)).status_code, 422)
        self.assertEqual(self.profile(token), before)

    def test_auth_02_wrong_login_and_duplicate(self):
        """Unknown email and wrong password look the same. Duplicates change nothing."""
        self.sign_up()
        wrong, unknown = self.log_in(password="not the password"), self.log_in("ravi@example.com")
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())
        self.assertEqual(self.sign_up("Asha@Example.com", diet="nonveg").status_code, 409)
        self.assertEqual(self.count("users"), 1)
        self.assertEqual(self.profile(self.log_in().json()["token"])["diet"], "veg")
        for email, password in (("no-at-sign", PASSWORD), ("a@b", PASSWORD), ("a@b.co", "short"),
                                ("a@b.co", "x" * 129), ("a@b.co", None)):
            with self.subTest(email=email):
                body = {"email": email, "password": password, "profile": JUDGE}
                self.assertEqual(self.client.post("/api/auth/signup", json=body).status_code, 422)

    def test_login_limit(self):
        """Ten failures pause one email, including the right password, until the window ends."""
        self.sign_up()
        self.sign_up("ravi@example.com")
        codes = [self.log_in(password="wrong password").status_code for _ in range(11)]
        self.assertEqual(codes, [401] * 10 + [429])
        self.assertEqual(self.log_in().status_code, 429)
        self.assertEqual(self.log_in("ravi@example.com").status_code, 200)
        self.now += accounts.LOGIN_WINDOW_SECONDS
        self.assertEqual(self.log_in().status_code, 200)
        self.assertEqual([self.log_in(password="wrong password").status_code for _ in range(10)], [401] * 10)

    def test_demo_becomes_an_account(self):
        """Signing up in a demo keeps the same user. An evaluator token or a taken email changes nobody."""
        demo = self.client.post("/api/auth/demo", json=JUDGE).json()["token"]
        self.assertEqual(self.profile(demo)["demo_messages_left"], 3)
        self.sign_up("taken@example.com")
        body = {"email": "taken@example.com", "password": PASSWORD, "profile": {**JUDGE, "city": "Pune"}}
        self.assertEqual(self.client.post("/api/auth/signup", headers=bearer(demo), json=body).status_code, 409)
        self.assertEqual(self.profile(demo)["demo_messages_left"], 3, "a refused sign-up leaves the demo as it was")
        body["email"] = "new@example.com"
        token = self.client.post("/api/auth/signup", headers=bearer(demo), json=body).json()["token"]
        for each in (token, demo):
            saved = self.profile(each)
            self.assertEqual((saved["email"], saved["city"], saved.get("demo_messages_left")), ("new@example.com", "Pune", None))
        self.assertEqual(self.log_in("new@example.com").status_code, 200)
        judge = self.token()
        self.assertNotIn("demo_messages_left", self.profile(judge))
        for old in (judge, token, "made-up"):
            body["email"] = f"other{len(old)}{old[:3]}@example.com".lower()
            self.assertEqual(self.client.post("/api/auth/signup", headers=bearer(old), json=body).status_code, 201)
        self.assertIsNone(self.profile(judge)["email"])
        self.assertEqual(self.profile(token)["email"], "new@example.com")

    def test_login_with_amazon(self):
        """An Amazon account signs up once with a profile, keeps a demo's user, and then signs in without one."""
        body = {"code": "c", "verifier": "v" * 43, "return_address": "https://example.com/"}
        self.assertEqual(self.client.get("/api/auth/options").json(), {"amazon_client_id": None, "demo_messages": 3})
        self.assertEqual(self.client.post("/api/auth/amazon", json=body).status_code, 503)
        with mock.patch.dict(os.environ, {"AMAZON_CLIENT_ID": "public", "AMAZON_CLIENT_SECRET": "hidden"}), \
                TestClient(create_app(self.path, clock=lambda: self.now)) as client, \
                mock.patch.object(amazon, "account_id", side_effect=lambda code, *_: code) as asked:
            def enter(code, headers=None, **more):
                """Come back from Amazon as the person named by the code."""
                return client.post("/api/auth/amazon", headers=headers, json={**body, "code": code, **more})
            options = client.get("/api/auth/options")
            self.assertEqual(options.json()["amazon_client_id"], "public")
            self.assertNotIn("hidden", options.text)
            self.assertEqual(enter("A").status_code, 404, "a diet is never guessed")
            first = enter("A", profile=JUDGE).json()["token"]
            self.assertEqual(asked.call_args.args, ("A", "v" * 43, "https://example.com/", "public", "hidden"))
            client.put("/api/profile", headers=bearer(first), json={**JUDGE, "city": "Delhi"})
            self.assertEqual(self.profile(enter("A", profile=JUDGE).json()["token"])["city"], "Delhi")
            demo = client.post("/api/auth/demo", json={**JUDGE, "city": "Pune"}).json()["token"]
            enter("B", bearer(demo))
            self.assertEqual((self.profile(demo)["city"], self.profile(demo).get("demo_messages_left")), ("Pune", None))
            judge = self.token()
            self.assertEqual(enter("C", bearer(judge)).status_code, 404, "only a demo can become an account")
            for change in ({"verifier": "short"}, {"return_address": "javascript:1"}, {"user_id": 1}):
                self.assertEqual(enter("A", **change).status_code, 422)
            asked.side_effect = amazon.AmazonError("Amazon did not confirm the sign-in. Please try again")
            self.assertEqual(enter("A").status_code, 502)
        with mock.patch.dict(os.environ, {"AMAZON_CLIENT_ID": "public"}), self.assertRaises(ValueError):
            create_app(self.path)

    def test_amazon_answers(self):
        """The secret goes only to Amazon's token address, and a bad answer never repeats what was sent."""
        seen = []

        def reply(request):
            """Answer like Amazon, or badly at the chosen step."""
            seen.append(request)
            if len(seen) == bad[0]:
                return bad[1]
            return httpx2.Response(200, json={"access_token": "granted"} if len(seen) == 1 else {"user_id": "amzn1.account.A"})

        def ask():
            """Exchange one code with a new record of requests."""
            seen.clear()
            return amazon.account_id("the-code", "the-verifier", "https://example.com/", "public", "hidden",
                                     transport=httpx2.MockTransport(reply))
        bad = (0, None)
        self.assertEqual(ask(), "amzn1.account.A")
        self.assertEqual([str(request.url) for request in seen], [amazon.TOKEN_ADDRESS, amazon.PROFILE_ADDRESS])
        self.assertIn(b"hidden", seen[0].content)
        self.assertEqual(seen[1].headers["Authorization"], "Bearer granted")
        for bad in ((1, httpx2.Response(400, json={"error": "invalid_grant"})), (1, httpx2.Response(200, text="hidden")),
                    (1, httpx2.Response(200, json=[])), (2, httpx2.Response(401)), (2, httpx2.Response(200, json={"user_id": ""})),
                    (2, httpx2.Response(302, headers={"Location": "https://example.com/"}))):
            with self.subTest(bad), self.assertRaises(amazon.AmazonError) as caught:
                ask()
            self.assertNotRegex(str(caught.exception), "hidden|the-code|granted")

    def test_auth_04_bad_bearers(self):
        """Missing, malformed, invented and expired credentials get 401."""
        token = self.token()
        for headers in ({}, bearer("made-up"), bearer(""), {"Authorization": token},
                        {"Authorization": f"Basic {token}"}):
            with self.subTest(list(headers)):
                response = self.client.get("/api/profile", headers=headers)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")
        self.assertEqual(self.client.get(f"/api/profile?token={token}").status_code, 401)
        self.now += accounts.TOKEN_SECONDS - 1
        self.profile(token)
        self.now += 1
        self.assertEqual(self.client.get("/api/profile", headers=bearer(token)).status_code, 401)

    def test_auth_02_credentials_never_leak(self):
        """Errors never repeat input, and the database file holds only hashes."""
        secret = "leak-check-password"
        bodies = [{"email": "a@b.co", "password": secret, "profile": {**JUDGE, "diet": secret}},
                  {"email": "a@b.co", "password": [secret], "profile": JUDGE},
                  {"email": "a@b.co", "password": secret}]
        for body in bodies:
            response = self.client.post("/api/auth/signup", json=body)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn(secret, response.text)
        created = self.client.post("/api/auth/signup", json={
            "email": "a@b.co", "password": secret, "profile": JUDGE})
        self.assertNotIn(secret, created.text)
        self.assertEqual(created.headers["Cache-Control"], "no-store")
        if SERVER:
            with closing(open_database(self.path)) as connection:
                tables = [row[0] for row in connection.execute(
                    "SELECT tablename FROM pg_tables WHERE schemaname = 'twiggy'")]
                stored = repr([list(connection.execute(f"SELECT * FROM {table}")) for table in tables]).encode()
        else:
            stored = b"".join(file.read_bytes() for file in self.path.parent.iterdir())
        self.assertIn(b"a@b.co", stored)
        for value in (secret, created.json()["token"]):
            self.assertNotIn(value.encode(), stored)


class LiveServer(unittest.TestCase):
    """Use a real socket with the production password cost."""

    def test_parallel_clients_and_logs(self):
        """Parallel identical requests stay independent and logs hold no credentials."""
        with running_server(create_app(new_database(self))) as (base, records):
            with httpx2.Client(base_url=base, timeout=30) as client, ThreadPoolExecutor(10) as pool:
                tokens = list(pool.map(
                    lambda n: client.post("/api/eval/token", json=JUDGE).json()["token"], range(30)))
                self.assertEqual(len(set(tokens)), 30)
                budgets = list(pool.map(lambda pair: client.put(
                    "/api/profile", json={**JUDGE, "budget": pair[0]},
                    headers=bearer(pair[1])).json()["budget"], enumerate(tokens)))
                self.assertEqual(budgets, list(range(30)))
                read = [client.get("/api/profile", headers=bearer(token)).json()["budget"]
                        for token in tokens]
                self.assertEqual(read, list(range(30)))
                body = {"email": "asha@example.com", "password": PASSWORD, "profile": JUDGE}
                codes = sorted(pool.map(
                    lambda n: client.post("/api/auth/signup", json=body).status_code, range(4)))
                self.assertEqual(codes, [201, 409, 409, 409])
                login = client.post("/api/auth/login",
                                    json={"email": body["email"], "password": PASSWORD})
                self.assertEqual(login.status_code, 200)
        text = "\n".join(records)
        self.assertIn("/api/eval/token", text)
        for secret in (PASSWORD, login.json()["token"], *tokens):
            self.assertNotIn(secret, text)


class Reference(unittest.TestCase):
    """Keep fixed values and documentation aligned with their sources."""

    @unittest.skipUnless((DATASET / "restaurants.json").is_file(), "challenge dataset is not installed")
    def test_city_points_are_dataset_medians(self):
        """Default coordinates equal the median restaurant location."""
        rows = json.loads((DATASET / "restaurants.json").read_text(encoding="utf-8-sig"))
        expected = {city: tuple(round(statistics.median(row[axis] for row in rows if row["city"] == city), 6)
                                for axis in ("lat", "lng")) for city in {row["city"] for row in rows}}
        self.assertEqual(accounts.CITY_POINTS, expected)

    def test_every_route_is_documented(self):
        """The accounts page names each published method and path."""
        page = (ROOT / "docs" / "accounts.rst").read_text(encoding="utf-8")
        for path, methods in create_app(":memory:").openapi()["paths"].items():
            for method in methods:
                self.assertIn(f"``{method.upper()} {path}``", page)


if __name__ == "__main__":
    unittest.main()
