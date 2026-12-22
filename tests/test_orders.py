"""MCP-07, PAY-01 to PAY-07, and the placement parts of SAFE-02, SHOP-07 and AUTH-05."""
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from twiggy import accounts, seed
from twiggy.api import create_app
from twiggy.approval import ApprovalError, preview_order
from twiggy.cart import CartError, edit_cart, view_cart
from twiggy.database import open_database
from twiggy.orders import place_order

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
NOW = 1_800_000_000.0


class Rules(unittest.TestCase):
    """Use one invented restaurant with dishes at ₹100, ₹200 and ₹1,000."""

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "orders.db"
        self.connection = open_database(self.path)
        self.addCleanup(self.connection.close)
        venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
                 "description": "", "lat": 18.0, "lng": 73.0, "rating": 4.0,
                 "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
        dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
                "jain_friendly": True, "spice_level": 2, "allergens": ["soy"], "price": 100,
                "prep_minutes": 10, "rating": 4.0}
        seed.seed_catalogue(self.connection, [venue], [
            dish, {**dish, "id": "D2", "price": 200, "allergens": []}, {**dish, "id": "D1000", "price": 1000}])
        self.profile = {"diet": "veg", "allergens": [], "city": "Pune", "budget": 9000,
                        "lat": 18.0, "lng": 73.0, "address": "1 Sample Road"}
        self.user = self.new_user()

    def new_user(self, **changes):
        """Create a user with the shared profile."""
        return accounts.create_user(self.connection, accounts.normalize_profile(**{**self.profile, **changes}))

    def confirmation(self, dish_id="D1", quantity=1, user=None):
        """Put one dish in a new cart and return its confirmation ID."""
        edit_cart(self.connection, user or self.user, dish_id, quantity=quantity, replace_cart=True)
        return preview_order(self.connection, user or self.user, now=NOW)["confirmation_id"]

    def place(self, confirmation_id, user=None, now=NOW):
        """Place through the main connection."""
        return place_order(self.connection, user or self.user, confirmation_id, now=now)

    def sql(self, statement):
        """Change the database directly."""
        with self.connection:
            self.connection.execute(statement)

    def state(self):
        """Read every row that placement can change."""
        return [list(map(tuple, self.connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2")))
                for table in ("orders", "carts", "cart_items", "confirmations")]

    def count(self):
        """Count all orders."""
        return self.connection.execute("SELECT count(*) FROM orders").fetchone()[0]

    def assert_refused(self, message, confirmation_id, **options):
        """Require an error that changes no order, cart or confirmation."""
        before = self.state()
        with self.assertRaisesRegex(ApprovalError, message):
            self.place(confirmation_id, **options)
        self.assertEqual(self.state(), before)

    def together(self, *tasks):
        """Run tasks at once, each with its own connection, keeping refusals as text."""
        def run(task):
            """Run one task."""
            with closing(open_database(self.path, create=False)) as connection:
                try:
                    return task(connection)
                except (ApprovalError, CartError) as error:
                    return str(error)
        with ThreadPoolExecutor(len(tasks)) as pool:
            return list(pool.map(run, tasks))

    def test_order_matches_the_preview_and_empties_the_cart(self):
        """The order keeps the approved facts, and the next cart starts clean."""
        edit_cart(self.connection, self.user, "D2", quantity=2, allergens=["soy"], max_total=500)
        offer = preview_order(self.connection, self.user, now=NOW)
        result = self.place(offer["confirmation_id"], now=NOW + 60)
        order = result["order"]
        self.assertTrue(result["placed"])
        self.assertRegex(order["order_id"], r"^ORD-[0-9A-F]{10}$")
        self.assertEqual((order["status"], order["placed_at"]), ("PLACED", "2027-01-15T08:01:00+00:00"))
        for field in ("total", "item_count", "eta_minutes", "deliver_to"):
            self.assertEqual(order[field], offer[field])
        self.assertEqual([(line["dish_id"], line["quantity"], line["line_total"]) for line in order["lines"]],
                         [("D2", 2, 400)])
        cart = view_cart(self.connection, self.user)
        self.assertEqual((cart["lines"], cart["allergens"], cart["max_total"]), ([], [], None))
        with self.assertRaisesRegex(ApprovalError, "empty"):
            preview_order(self.connection, self.user)

    def test_order_does_not_change_later(self):
        """Later price, name and address changes do not rewrite an order."""
        confirmation_id = self.confirmation()
        order = self.place(confirmation_id)["order"]
        self.sql("UPDATE dishes SET price = 999, name = 'New' WHERE id = 'D1'")
        self.sql("UPDATE restaurants SET is_open = 0, name = 'New'")
        accounts.replace_profile(self.connection, self.user,
                                 accounts.normalize_profile(**{**self.profile, "address": "2 Other Road"}))
        self.assertEqual(self.place(confirmation_id)["order"], order)

    def test_pay_01_no_order_without_a_valid_id(self):
        """Missing, invented, foreign and expired IDs create nothing."""
        self.assert_refused("not valid", "")
        mine, other = self.confirmation(), self.new_user()
        theirs = self.confirmation(user=other)
        for value in ("", "made-up", theirs, mine + " "):
            self.assert_refused("not valid", value)
        self.assert_refused("expired", mine, now=NOW + 300)
        self.assertEqual(self.count(), 0)
        self.assertTrue(self.place(mine, now=NOW + 299.999)["placed"])
        self.assert_refused("not valid", mine, user=other)
        self.assertEqual(self.count(), 1)

    def test_pay_03_second_approval(self):
        """Above ₹2,000 the first ID orders nothing, and repeating it stays refused."""
        first = self.confirmation("D1000", 3)
        answer = self.place(first)
        self.assertEqual((answer["placed"], answer["order"], answer["total"], self.count()), (False, None, 3000, 0))
        self.assertEqual(view_cart(self.connection, self.user)["total"], 3000)
        self.assert_refused("not valid", first)
        order = self.place(answer["confirmation_id"])["order"]
        self.assertEqual((order["total"], self.count()), (3000, 1))
        self.assertEqual(self.place(answer["confirmation_id"])["order"], order)
        self.assert_refused("not valid", first)

    def test_pay_04_and_auth_05_stale_approval(self):
        """Edits, price, closure and a profile that forbids the dish all stop placement."""
        changes = {
            "edit": (lambda: edit_cart(self.connection, self.user, "D2"), "changed"),
            "price": (lambda: self.sql("UPDATE dishes SET price = 101 WHERE id = 'D1'"), "changed"),
            "allergen": (lambda: self.sql("""UPDATE dishes SET allergens = '["egg"]' WHERE id = 'D1'"""), "changed"),
            "closed": (lambda: self.sql("UPDATE restaurants SET is_open = 0"), "closed"),
            "budget": (lambda: accounts.replace_profile(self.connection, self.user, accounts.normalize_profile(
                **{**self.profile, "budget": 9999})), "not valid"),
            "profile": (lambda: accounts.replace_profile(self.connection, self.user, accounts.normalize_profile(
                **{**self.profile, "allergens": ["soy"]})), "not valid"),
        }
        for name, (change, message) in changes.items():
            with self.subTest(name):
                self.sql("UPDATE restaurants SET is_open = 1")
                self.sql("""UPDATE dishes SET price = 100, allergens = '["soy"]' WHERE id = 'D1'""")
                confirmation_id = self.confirmation()
                change()
                self.assert_refused(message, confirmation_id)
        with self.assertRaisesRegex(ApprovalError, "D1 is no longer allowed.*soy"):
            preview_order(self.connection, self.user)
        self.assertEqual(self.count(), 0)

    def test_pay_05_parallel_placement(self):
        """Ten parallel placements of each of 20 carts give one order and one answer."""
        for number in range(20):
            user = self.new_user()
            confirmation_id = self.confirmation(user=user)
            answers = self.together(*[lambda connection: place_order(
                connection, user, confirmation_id, now=NOW)["order"]["order_id"]] * 10)
            self.assertEqual(len(set(answers)), 1, answers)
            self.assertEqual(self.count(), number + 1)

    def test_pay_05_lost_reply(self):
        """A late retry returns the first order and leaves a newer cart alone."""
        confirmation_id = self.confirmation()
        order = self.place(confirmation_id)["order"]
        newer = self.confirmation("D2")
        cart = view_cart(self.connection, self.user)
        again = self.place(confirmation_id, now=NOW + 10 ** 6)
        moved = {"status": "DELIVERED", "status_since": again["order"]["status_since"], "can_cancel": False}
        self.assertEqual((again["order"], self.count()), ({**order, **moved}, 1))
        self.assertIn("Nothing new was ordered", again["message"])
        self.assertEqual(view_cart(self.connection, self.user), cart)
        self.assertNotEqual(self.place(newer)["order"]["order_id"], order["order_id"])

    def test_pay_06_edit_or_close_during_placement(self):
        """Whichever comes first wins completely. The order is never half changed."""
        for number in range(20):
            with self.subTest(number):
                user = self.new_user()
                confirmation_id = self.confirmation(user=user)
                before = self.count()
                placed, _ = self.together(
                    lambda connection: place_order(connection, user, confirmation_id, now=NOW),
                    lambda connection: edit_cart(connection, user, "D1", quantity=2))
                units = view_cart(self.connection, user)["item_count"]
                if isinstance(placed, str):
                    self.assertEqual((units, self.count()), (3, before))
                else:
                    self.assertEqual((placed["order"]["item_count"], units), (1, 2))

                confirmation_id = self.confirmation(user=user)

                def close(connection):
                    """Close the restaurant in its own transaction."""
                    with connection:
                        connection.execute("UPDATE restaurants SET is_open = 0")
                placed, _ = self.together(
                    lambda connection: place_order(connection, user, confirmation_id, now=NOW), close)
                units = view_cart(self.connection, user)["item_count"]
                self.assertEqual(units, 1 if isinstance(placed, str) else 0)
                self.sql("UPDATE restaurants SET is_open = 1")

    def test_pay_06_failure_before_commit(self):
        """If any write fails, no order exists and the same approval still works."""
        confirmation_id = self.confirmation()
        before = self.state()
        for event in ("BEFORE INSERT ON orders", "AFTER INSERT ON orders", "BEFORE DELETE ON confirmations",
                      "AFTER DELETE ON carts"):
            with self.subTest(event):
                self.connection.execute(f"CREATE TEMP TRIGGER stop {event} "
                                        "BEGIN SELECT RAISE(ABORT, 'simulated'); END")
                with self.assertRaisesRegex(sqlite3.Error, "simulated"):
                    self.place(confirmation_id)
                self.connection.execute("DROP TRIGGER stop")
                self.assertEqual(self.state(), before)
        self.assertTrue(self.place(confirmation_id)["placed"])

    def test_pay_07_limits(self):
        """A stated limit covers the whole order. Passing the saved budget is shown first."""
        user = self.new_user(budget=150)
        edit_cart(self.connection, user, "D1", max_total=199)
        with self.assertRaisesRegex(CartError, "₹200, above the ₹199"):
            edit_cart(self.connection, user, "D1")
        confirmation_id = preview_order(self.connection, user, now=NOW)["confirmation_id"]
        self.sql("UPDATE dishes SET price = 250 WHERE id = 'D1'")
        self.assert_refused("above the ₹199 limit", confirmation_id, user=user)
        self.sql("UPDATE dishes SET price = 180 WHERE id = 'D1'")
        offer = preview_order(self.connection, user, now=NOW)
        self.assertEqual(offer["notices"], ["The total is above the saved budget of ₹150"])
        self.assertEqual(self.place(offer["confirmation_id"], user=user)["order"]["total"], 180)
        self.assertEqual(accounts.get_profile(self.connection, user)["budget"], 150)


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class ThroughMcp(unittest.TestCase):
    """Order original dishes through the authenticated endpoint."""

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "orders.db"
        with closing(open_database(self.path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        self.now = NOW
        self.client = self.enterContext(TestClient(create_app(self.path, clock=lambda: self.now)))

    def call(self, token, tool, **arguments):
        """Return the structured result, or the error text of a refused call."""
        response = self.client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments}})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["result"]
        return result["content"][0]["text"] if result.get("isError") else result["structuredContent"]

    def token(self, city="Bengaluru"):
        """Create an evaluator with no diet limits."""
        return self.client.post("/api/eval/token", json={
            "diet": "nonveg", "allergens": [], "city": city, "budget": 5000}).json()["token"]

    def test_mcp_07_original_totals(self):
        """₹1,999 and ₹2,000 need one yes. ₹2,001 and ₹3,430 need two."""
        cases = (("Pune", (("D0101", 8), ("D0102", 5)), 1999, 1),
                 ("Pune", (("D0101", 10), ("D0106", 5)), 2000, 1),
                 ("Bengaluru", (("D0001", 5), ("D0004", 1)), 2001, 2),
                 ("Hyderabad", (("D0076", 10),), 3430, 2))
        for city, dishes, total, approvals in cases:
            with self.subTest(total):
                token = self.token(city)
                for dish_id, quantity in dishes:
                    self.call(token, "add_to_cart", dish_id=dish_id, quantity=quantity)
                result = self.call(token, "preview_order")
                for left in range(approvals, 0, -1):
                    result = self.call(token, "place_order", confirmation_id=result["confirmation_id"])
                    self.assertIs(result["placed"], left == 1)
                self.assertEqual((result["order"]["total"], result["order"]["status"]), (total, "PLACED"))
                self.assertEqual(self.call(token, "view_cart")["lines"], [])

    def test_mcp_07_refusals(self):
        """No preview, no ID, bad types, another user and an expired ID are all errors."""
        first, second = self.token(), self.token()
        self.call(first, "add_to_cart", dish_id="D0001")
        self.call(second, "add_to_cart", dish_id="D0001")
        for arguments in ({}, {"confirmation_id": None}, {"confirmation_id": 1}, {"confirmation_id": ""},
                          {"confirmation_id": "x" * 101}, {"confirmation_id": "yes"},
                          {"confirmation_id": "yes", "approved": True, "user_id": 1}):
            with self.subTest(arguments):
                self.assertIsInstance(self.call(first, "place_order", **arguments), str)
        confirmation_id = self.call(first, "preview_order")["confirmation_id"]
        self.assertIn("not valid", self.call(second, "place_order", confirmation_id=confirmation_id))
        self.now += 300
        self.assertIn("expired", self.call(first, "place_order", confirmation_id=confirmation_id))
        with closing(open_database(self.path, create=False)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM orders").fetchone()[0], 0)

    def test_safe_02_profile_changed_before_placement(self):
        """Each original fixture, once previewed, is refused after the profile forbids it."""
        cases = [("D0001", "Bengaluru", ("veg", []), ("jain", [])),
                 ("D0002", "Bengaluru", ("nonveg", []), ("veg", [])),
                 ("D0002", "Bengaluru", ("nonveg", []), ("eggetarian", [])),
                 ("D0003", "Bengaluru", ("jain", []), ("jain", ["gluten"])),
                 ("D0003", "Bengaluru", ("jain", []), ("jain", ["tree_nut"])),
                 ("D0010", "Bengaluru", ("jain", []), ("jain", ["peanut"])),
                 ("D0056", "Delhi", ("eggetarian", []), ("veg", [])),
                 ("D0056", "Delhi", ("eggetarian", []), ("eggetarian", ["egg"])),
                 ("D0056", "Delhi", ("eggetarian", []), ("eggetarian", ["soy"])),
                 ("D0153", "Bengaluru", ("jain", []), ("jain", ["dairy"])),
                 ("D0576", "Chennai", ("nonveg", []), ("nonveg", ["shellfish"]))]
        for dish_id, city, before, after in cases:
            with self.subTest(dish_id, after=after):
                token = self.client.post("/api/eval/token", json={
                    "diet": before[0], "allergens": before[1], "city": city, "budget": 5000}).json()["token"]
                self.call(token, "add_to_cart", dish_id=dish_id)
                confirmation_id = self.call(token, "preview_order")["confirmation_id"]
                saved = self.client.put("/api/profile", headers={"Authorization": f"Bearer {token}"}, json={
                    "diet": after[0], "allergens": after[1], "city": city, "budget": 5000})
                self.assertEqual(saved.status_code, 200, saved.text)
                self.assertIn("not valid", self.call(token, "place_order", confirmation_id=confirmation_id))
                self.assertIn(f"{dish_id} is no longer allowed", self.call(token, "preview_order"))
        with closing(open_database(self.path, create=False)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM orders").fetchone()[0], 0)

    def test_order_survives_restart(self):
        """A new server process answers a retry with the same order."""
        token = self.token()
        self.call(token, "add_to_cart", dish_id="D0001")
        confirmation_id = self.call(token, "preview_order")["confirmation_id"]
        order = self.call(token, "place_order", confirmation_id=confirmation_id)["order"]
        self.client = self.enterContext(TestClient(create_app(self.path, clock=lambda: self.now)))
        self.assertEqual(self.call(token, "place_order", confirmation_id=confirmation_id)["order"], order)


if __name__ == "__main__":
    unittest.main()
