"""MCP-06 and the approval rules in PAY-01 to PAY-04. Orders are in test_orders.py."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from twiggy import accounts, seed
from twiggy.api import create_app
from twiggy.approval import ApprovalError, preview_order, use_confirmation
from twiggy.cart import CartError, edit_cart, view_cart
from twiggy.database import open_database

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
NOW = 1_800_000_000.0


class Rules(unittest.TestCase):
    """Use one invented restaurant with dishes at ₹1, ₹100 and ₹1,000."""

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "approval.db"
        self.connection = open_database(self.path)
        self.addCleanup(self.connection.close)
        venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
                 "description": "", "lat": 18.0, "lng": 73.0, "rating": 4.0,
                 "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
        dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
                "jain_friendly": True, "spice_level": 2, "allergens": [], "price": 1,
                "prep_minutes": 10, "rating": 4.0}
        seed.seed_catalogue(self.connection, [venue], [
            dish, {**dish, "id": "D100", "price": 100}, {**dish, "id": "D1000", "price": 1000}])
        self.profile = {"diet": "veg", "allergens": [], "city": "Pune", "budget": 9000,
                        "lat": 18.0, "lng": 73.0, "address": "1 Sample Road"}
        self.user = self.new_user()

    def new_user(self):
        """Create a user with the shared profile."""
        return accounts.create_user(self.connection, accounts.normalize_profile(**self.profile))

    def offer(self, *dishes, user=None):
        """Put dishes in a new cart and preview it."""
        user = user or self.user
        for number, (dish_id, quantity) in enumerate(dishes):
            edit_cart(self.connection, user, dish_id, quantity=quantity, replace_cart=number == 0)
        return preview_order(self.connection, user, now=NOW)

    def use(self, confirmation_id, user=None, now=NOW, connection=None):
        """Spend a confirmation in its own committed transaction."""
        connection = connection or self.connection
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            return use_confirmation(connection, user or self.user, confirmation_id, now=now)

    def assert_refused(self, message, confirmation_id, **options):
        """Require a refusal that leaves the cart and stored confirmation alone."""
        def state():
            """Read stored rows directly."""
            return [list(map(tuple, self.connection.execute(f"SELECT * FROM {table}")))
                    for table in ("cart_items", "carts", "confirmations")]
        before = state()
        with self.assertRaisesRegex(ApprovalError, message):
            self.use(confirmation_id, **options)
        self.assertEqual(state(), before)

    def test_preview_shows_the_offer_and_changes_no_cart(self):
        """The offer has exact amounts, place, time and expiry. The cart stays."""
        offer = self.offer(("D100", 2), ("D1", 1))
        self.assertEqual((offer["total"], offer["item_count"], offer["eta_minutes"], offer["deliver_to"]),
                         (201, 3, 10, "1 Sample Road"))
        self.assertEqual((offer["expires_in_seconds"], offer["second_approval_required"]), (300, False))
        cart = view_cart(self.connection, self.user)
        self.assertEqual(cart, {key: offer[key] for key in cart})
        stored = self.connection.execute("SELECT * FROM confirmations").fetchone()
        self.assertNotIn(offer["confirmation_id"], map(str, stored))

    def test_pay_01_empty_missing_invented_and_foreign(self):
        """Nothing but the user's own current ID is accepted."""
        with self.assertRaisesRegex(ApprovalError, "empty"):
            preview_order(self.connection, self.user)
        self.assertIsNone(self.connection.execute("SELECT 1 FROM confirmations").fetchone())
        mine = self.offer(("D100", 1))["confirmation_id"]
        other = self.new_user()
        theirs = self.offer(("D100", 1), user=other)["confirmation_id"]
        for value in ("", "made-up", mine.lower() + "x", theirs):
            self.assert_refused("not valid", value)
        self.assert_refused("not valid", mine, user=other)
        self.assertTrue(self.use(mine)["approved"])
        self.assert_refused("not valid", mine)
        self.assertTrue(self.use(theirs, user=other)["approved"])

    def test_pay_01_expiry_edges(self):
        """An ID works just before five minutes, and not at five minutes or later."""
        for offset, valid in ((299.999, True), (300, False), (300.001, False), (10 ** 6, False)):
            with self.subTest(offset):
                confirmation_id = self.offer(("D100", 1))["confirmation_id"]
                if valid:
                    self.assertTrue(self.use(confirmation_id, now=NOW + offset)["approved"])
                else:
                    self.assert_refused("expired", confirmation_id, now=NOW + offset)

    def test_pay_02_and_03_threshold(self):
        """₹1,999 and ₹2,000 need one approval. ₹2,001 needs two."""
        with self.connection:
            self.connection.execute("UPDATE dishes SET price = 999 WHERE id = 'D100'")
        cases = (((("D1000", 1), ("D100", 1)), 1999, False), ((("D1000", 2),), 2000, False),
                 ((("D1000", 2), ("D1", 1)), 2001, True))
        for dishes, total, second in cases:
            with self.subTest(total):
                offer = self.offer(*dishes)
                self.assertEqual((offer["total"], offer["second_approval_required"]), (total, second))
                self.assertIs(self.use(offer["confirmation_id"])["approved"], not second)

    def test_pay_03_second_approval_is_separate(self):
        """The first ID never approves, even when repeated. Only the new ID does."""
        first = self.offer(("D1000", 3))["confirmation_id"]
        answer = self.use(first)
        second = answer["confirmation_id"]
        self.assertEqual((answer["approved"], answer["total"]), (False, 3000))
        self.assertNotEqual(first, second)
        for _ in range(3):
            self.assert_refused("not valid", first)
        self.assertTrue(self.use(second)["approved"])
        self.assert_refused("not valid", second)

    def test_pay_03_second_approval_expires_and_goes_stale(self):
        """The second ID has its own five minutes and the same change checks."""
        second = self.use(self.offer(("D1000", 3))["confirmation_id"], now=NOW + 200)["confirmation_id"]
        self.assert_refused("expired", second, now=NOW + 500)
        second = self.use(self.offer(("D1000", 3))["confirmation_id"])["confirmation_id"]
        edit_cart(self.connection, self.user, "D1")
        self.assert_refused("has changed", second)

    def test_pay_04_any_change_needs_a_new_preview(self):
        """Every material change blocks the old ID, including edits that are undone."""
        def sql(statement):
            """Change the catalogue directly."""
            with self.connection:
                self.connection.execute(statement)

        def edit(*edits):
            """Apply cart edits in order."""
            for dish_id, options in edits:
                edit_cart(self.connection, self.user, dish_id, **options)

        def save(**changes):
            """Replace the profile."""
            accounts.replace_profile(self.connection, self.user,
                                     accounts.normalize_profile(**{**self.profile, **changes}))
        one, two = ({"mode": "set", "quantity": number} for number in (1, 2))
        changes = {
            "quantity": (lambda: edit(("D100", two)), "changed"),
            "quantity restored": (lambda: edit(("D100", two), ("D100", one)), "changed"),
            "same quantity set": (lambda: edit(("D100", one)), "changed"),
            "swap": (lambda: edit(("D1", {"replace_dish_id": "D100"})), "changed"),
            "swap restored": (lambda: edit(("D1", {"replace_dish_id": "D100"}),
                                           ("D100", {"replace_dish_id": "D1"})), "changed"),
            "removed": (lambda: edit(("D100", {"mode": "set", "quantity": 0})), "empty"),
            "price": (lambda: sql("UPDATE dishes SET price = 101 WHERE id = 'D100'"), "changed"),
            "preparation": (lambda: sql("UPDATE dishes SET prep_minutes = 40 WHERE id = 'D100'"), "changed"),
            "closed": (lambda: sql("UPDATE restaurants SET is_open = 0"), "closed"),
            "address": (lambda: save(address="2 Other Road"), "not valid"),
            "diet": (lambda: save(diet="jain"), "not valid"),
            "profile restored": (lambda: (save(diet="jain"), save()), "not valid"),
            "new preview": (lambda: preview_order(self.connection, self.user, now=NOW), "not valid"),
        }
        for name, (change, message) in changes.items():
            with self.subTest(name):
                sql("UPDATE restaurants SET is_open = 1")
                sql("UPDATE dishes SET price = 100, prep_minutes = 10 WHERE id = 'D100'")
                save()
                confirmation_id = self.offer(("D100", 1))["confirmation_id"]
                change()
                self.assert_refused(message, confirmation_id)

    def test_problem_cart_gets_no_confirmation(self):
        """A cart that the new profile forbids cannot be previewed."""
        self.offer(("D100", 1))
        with self.connection:
            self.connection.execute("""UPDATE dishes SET allergens = '["soy"]' WHERE id = 'D100'""")
        accounts.replace_profile(self.connection, self.user, accounts.normalize_profile(
            **{**self.profile, "allergens": ["soy"]}))
        with self.assertRaisesRegex(ApprovalError, "D100 is no longer allowed"):
            preview_order(self.connection, self.user)
        self.assertIsNone(self.connection.execute("SELECT 1 FROM confirmations").fetchone())

    def test_refused_edit_keeps_the_preview(self):
        """An edit that changes nothing does not cancel a valid preview."""
        confirmation_id = self.offer(("D100", 1))["confirmation_id"]
        with self.assertRaises(CartError):
            edit_cart(self.connection, self.user, "D404")
        self.assertTrue(self.use(confirmation_id)["approved"])

    def test_rollback_returns_the_approval(self):
        """If the order cannot be saved, the approval is not lost."""
        confirmation_id = self.offer(("D100", 1))["confirmation_id"]
        with self.assertRaisesRegex(OSError, "simulated"), self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.assertTrue(use_confirmation(self.connection, self.user, confirmation_id, now=NOW)["approved"])
            raise OSError("simulated")
        self.assertTrue(self.use(confirmation_id)["approved"])
        with self.assertRaises(RuntimeError):
            use_confirmation(self.connection, self.user, confirmation_id, now=NOW)

    def test_parallel_use(self):
        """Ten parallel uses of one ID give one approval, or one second request."""
        def attempt(confirmation_id):
            """Use the ID through a separate connection."""
            with closing(open_database(self.path, create=False)) as connection:
                try:
                    return self.use(confirmation_id, connection=connection)["approved"]
                except ApprovalError:
                    return None
        with ThreadPoolExecutor(10) as pool:
            for dishes, expected in ((("D100", 1), True), (("D1000", 3), False)):
                confirmation_id = self.offer(dishes)["confirmation_id"]
                results = list(pool.map(attempt, [confirmation_id] * 10))
                self.assertEqual([result for result in results if result is not None], [expected])


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class ThroughMcp(unittest.TestCase):
    """Preview original dishes through the authenticated endpoint."""

    @classmethod
    def setUpClass(cls):
        folder = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.path = Path(folder) / "preview.db"
        with closing(open_database(cls.path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        cls.client = cls.enterClassContext(TestClient(create_app(cls.path, clock=lambda: NOW)))

    def call(self, token, tool, **arguments):
        """Return the structured result, or the error text of a refused call."""
        response = self.client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments}})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["result"]
        return result["content"][0]["text"] if result.get("isError") else result["structuredContent"]

    def token(self, city, budget=5000):
        """Create an evaluator with no diet limits."""
        return self.client.post("/api/eval/token", json={
            "diet": "nonveg", "allergens": [], "city": city, "budget": budget}).json()["token"]

    def test_mcp_06_original_totals(self):
        """The planned carts cost ₹1,999, ₹2,000, ₹2,001 and ₹3,430."""
        cases = (("Pune", (("D0101", 8), ("D0102", 5)), 1999, False),
                 ("Pune", (("D0101", 10), ("D0106", 5)), 2000, False),
                 ("Bengaluru", (("D0001", 5), ("D0004", 1)), 2001, True),
                 ("Hyderabad", (("D0076", 10),), 3430, True))
        for city, dishes, total, second in cases:
            with self.subTest(total):
                token = self.token(city)
                self.assertIn("empty", self.call(token, "preview_order"))
                for dish_id, quantity in dishes:
                    self.call(token, "add_to_cart", dish_id=dish_id, quantity=quantity)
                offer = self.call(token, "preview_order")
                self.assertEqual((offer["total"], offer["second_approval_required"]), (total, second))
                self.assertEqual(offer["deliver_to"], f"Central point in {city} (no address saved)")
                self.assertGreater(len(offer["confirmation_id"]), 20)
                self.assertEqual(self.call(token, "view_cart")["total"], total)
                with closing(open_database(self.path, create=False)) as connection:
                    expires = connection.execute("SELECT max(expires_at) FROM confirmations").fetchone()[0]
                self.assertEqual(expires, NOW + 300)

    def test_over_budget_is_stated_in_the_preview(self):
        """The user sees that the total is above the saved budget before approving."""
        token = self.token("Bengaluru", budget=500)
        self.call(token, "add_to_cart", dish_id="D0001", quantity=2)
        self.assertEqual(self.call(token, "preview_order")["notices"],
                         ["The total is above the saved budget of ₹500"])


if __name__ == "__main__":
    unittest.main()
