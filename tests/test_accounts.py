"""AUTH-01 to AUTH-04 through HTTP. Cart and order isolation waits for steps 06 to 08."""
import json
import logging
import os
import socket
import statistics
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import httpx2
import uvicorn
from fastapi.testclient import TestClient

from twiggy import accounts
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
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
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
        stored = b"".join(file.read_bytes() for file in self.path.parent.iterdir())
        self.assertIn(b"a@b.co", stored)
        for value in (secret, created.json()["token"]):
            self.assertNotIn(value.encode(), stored)


class LiveServer(unittest.TestCase):
    """Use a real socket with the production password cost."""

    def test_parallel_clients_and_logs(self):
        """Parallel identical requests stay independent and logs hold no credentials."""
        records = []
        handler = logging.Handler()
        handler.emit = lambda record: records.append(record.getMessage())
        with tempfile.TemporaryDirectory() as folder, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            server = uvicorn.Server(uvicorn.Config(create_app(Path(folder) / "live.db"),
                                                   log_config=None, log_level="info"))
            logger = logging.getLogger("uvicorn")
            access = logging.getLogger("uvicorn.access")
            for log in (logger, access):
                log.addHandler(handler)
                self.addCleanup(log.removeHandler, handler)
            thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(server.started)
                with httpx2.Client(base_url="http://127.0.0.1:%d" % listener.getsockname()[1],
                                  timeout=30) as client, ThreadPoolExecutor(10) as pool:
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
            finally:
                server.should_exit = True
                thread.join(10)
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
