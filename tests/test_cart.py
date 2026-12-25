"""SHOP-05 to SHOP-07, SAFE-02 and SAFE-03 for carts, MCP-04, MCP-05, and cart isolation."""
import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from tests.databases import break_writes, new_database
from twiggy import accounts, seed
from twiggy.api import create_app
from twiggy.cart import CartError, edit_cart, view_cart
from twiggy.database import open_database, transaction

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))


def quantities(cart):
    """Reduce a cart to its dish quantities, in order."""
    return [(line["dish_id"], line["quantity"]) for line in cart["lines"]]


class Rules(unittest.TestCase):
    """Use invented menus: R1 with four dishes, R2 with one, and closed R3."""

    def setUp(self):
        self.path = new_database(self)
        self.connection = open_database(self.path)
        self.addCleanup(self.connection.close)
        venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
                 "description": "", "lat": 18.0, "lng": 73.0, "rating": 4.0,
                 "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
        dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
                "jain_friendly": True, "spice_level": 2, "allergens": [], "price": 100,
                "prep_minutes": 10, "rating": 4.0}
        seed.seed_catalogue(self.connection, [
            venue, {**venue, "id": "R2", "name": "Other"}, {**venue, "id": "R3", "name": "Shut", "is_open": False}], [
            dish, {**dish, "id": "D2", "price": 150, "prep_minutes": 25, "allergens": ["dairy"]},
            {**dish, "id": "D3", "veg_type": "nonveg", "jain_friendly": False},
            {**dish, "id": "D4", "allergens": ["peanut"], "price": 60},
            {**dish, "id": "D5", "restaurant_id": "R2"}, {**dish, "id": "D6", "restaurant_id": "R3"}])
        self.user = self.new_user()

    def new_user(self, **changes):
        """Create a vegetarian in Pune at the restaurant's own location."""
        profile = {"diet": "veg", "allergens": [], "city": "Pune", "lat": 18.0, "lng": 73.0, **changes}
        return accounts.create_user(self.connection, accounts.normalize_profile(**profile))

    def edit(self, dish_id, **options):
        """Edit the main user's cart."""
        return edit_cart(self.connection, self.user, dish_id, **options)

    def stored(self):
        """Read every cart row directly."""
        return [[tuple(row) for row in self.connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2")]
                for table in ("carts", "cart_items")]

    def assert_refused(self, message, dish_id, **options):
        """Require an error and byte-for-byte identical stored carts."""
        before = self.stored()
        with self.assertRaisesRegex((CartError, accounts.AccountError), message):
            self.edit(dish_id, **options)
        self.assertEqual(self.stored(), before)
        self.assertFalse(self.connection.in_transaction)

    def test_quantities(self):
        """Adding accumulates, setting is exact and repeatable, zero removes."""
        self.edit("D1")
        self.assertEqual(quantities(self.edit("d1 ", quantity=2)), [("D1", 3)])
        for _ in range(2):
            self.assertEqual(quantities(self.edit("D1", mode="set", quantity=2)), [("D1", 2)])
        cart = self.edit("D2")
        self.assertEqual((quantities(cart), cart["total"], cart["item_count"]), ([("D1", 2), ("D2", 1)], 350, 3))
        self.assertEqual(quantities(self.edit("D1", mode="set", quantity=0)), [("D2", 1)])
        empty = self.edit("D2", mode="set", quantity=0)
        self.assertEqual((empty["lines"], empty["total"], empty["restaurant"], empty["eta_minutes"]), ([], 0, None, None))

    def test_swap(self):
        """A swap keeps quantity and place, merges with an existing line and fails safely."""
        self.edit("D1", quantity=2)
        self.edit("D4")
        self.assertEqual(quantities(self.edit("D2", replace_dish_id="D1")), [("D2", 2), ("D4", 1)])
        self.assertEqual(quantities(self.edit("D1", replace_dish_id="D2", quantity=1)), [("D1", 1), ("D4", 1)])
        self.assertEqual(quantities(self.edit("D4", replace_dish_id="D1")), [("D4", 2)])
        self.assertEqual(quantities(self.edit("D4", replace_dish_id="D4")), [("D4", 2)])
        self.assert_refused("diet: veg", "D3", replace_dish_id="D4")
        self.assert_refused("not in the cart", "D2", replace_dish_id="D1")
        self.assertEqual(quantities(self.edit("D5", replace_dish_id="D4")), [("D5", 2)])

    def test_shop_06_invalid_edits(self):
        """Unknown, mismatched, oversized and cross-restaurant edits change nothing."""
        self.edit("D1", quantity=49)
        self.assert_refused("No dish has this ID", "D99")
        self.assert_refused("No dish has this ID", "D1' OR 1=1 --")
        self.assert_refused("does not belong", "D2", restaurant_id="R2")
        for options in ({"quantity": 0}, {"quantity": -1}, {"quantity": 2}, {"quantity": 10 ** 9},
                        {"mode": "set", "quantity": -1}, {"mode": "set", "quantity": 51}):
            with self.subTest(options):
                self.assert_refused("Quantity", "D1", **options)
        self.assert_refused("Give the new quantity", "D1", mode="set")
        self.assert_refused("not in the cart", "D2", mode="set", quantity=1)
        self.assert_refused("only with mode add", "D2", mode="set", quantity=1, replace_dish_id="D1")
        self.assert_refused("Demo \\(R1\\)", "D5")
        self.assertEqual(quantities(self.edit("D1", restaurant_id="r1")), [("D1", 50)])

    def test_replace_cart(self):
        """Only dishes change on a switch. New restrictions combine with the old ones."""
        self.edit("D1", allergens=["dairy"], diet="jain", max_total=100)
        self.assert_refused("closed", "D6", replace_cart=True)
        self.assert_refused("above the ₹100", "D5", quantity=3, replace_cart=True)
        cart = self.edit("D5", replace_cart=True, allergens=["soy"])
        self.assertEqual(quantities(cart), [("D5", 1)])
        self.assertEqual(cart["diets"], ["jain", "veg"])
        self.assertEqual(cart["allergens"], ["dairy", "soy"])
        self.assertEqual(cart["max_total"], 100)
        self.assert_refused("allergen: dairy", "D2", replace_cart=True, max_total=200)
        self.assert_refused("above the ₹100", "D5")
        self.assertEqual(self.edit("D1", quantity=2, replace_cart=True, max_total=200)["total"], 200)

    def test_switch_after_removing_last_item(self):
        """Emptying the cart cannot remove a diet stated for this order."""
        self.user = self.new_user(diet="nonveg")
        self.edit("D5", diet="veg")
        self.edit("D5", mode="set", quantity=0)
        self.assert_refused("diet: veg", "D3", replace_cart=True, diet="nonveg")

    def test_shop_07_closed_restaurant(self):
        """A closed restaurant cannot be added to, and closing later flags the cart."""
        self.assert_refused(r"Shut \(R3\) is closed", "D6")
        self.edit("D1", quantity=2)
        with transaction(self.connection):
            self.connection.execute("UPDATE restaurants SET is_open = 0 WHERE id = 'R1'")
        self.assertEqual(view_cart(self.connection, self.user)["problems"], ["The restaurant is closed"])
        self.assert_refused(r"Demo \(R1\) is closed", "D1")
        self.assertEqual(self.edit("D1", mode="set", quantity=0)["lines"], [])

    def test_safe_03_request_limits_stay(self):
        """An exclusion stated once applies to later edits and cannot be waived."""
        self.edit("D1", allergens=["milk"], diet="jain")
        self.assert_refused("allergen: dairy", "D2")
        self.assert_refused("allergen: dairy", "D2", allergens=[], diet="nonveg")
        cart = view_cart(self.connection, self.user)
        self.assertEqual((cart["diets"], cart["allergens"]), (["jain", "veg"], ["dairy"]))
        self.edit("D1", mode="set", quantity=0)
        self.assert_refused("allergen: dairy", "D2")
        self.assert_refused("allergens: use", "D1", allergens=["sesame"])
        self.assert_refused("diet: use", "D1", diet="vegan")

    def test_new_limit_must_suit_existing_dishes(self):
        """A new exclusion cannot be accepted while the cart already breaks it."""
        self.edit("D2")
        self.assert_refused("D2 is not allowed", "D1", allergens=["dairy"])
        self.assertEqual(quantities(self.edit("D1", replace_dish_id="D2", allergens=["dairy"])), [("D1", 1)])

    def test_order_limit_covers_the_whole_cart(self):
        """Two servings under ₹150 each still break a ₹150 limit together."""
        self.assertEqual(self.edit("D1", max_total=150)["total"], 100)
        self.assert_refused("₹200, above the ₹150", "D1")
        self.assert_refused("₹160, above the ₹150", "D4")
        self.assert_refused("₹200, above the ₹199", "D1", max_total=199)
        self.assert_refused("negative", "D1", max_total=-1)
        self.assertEqual(self.edit("D1", max_total=200)["total"], 200)

    def test_huge_order_limit(self):
        """A limit that no database number can hold is stored as the highest one."""
        for limit in (10_000_001, 2**63, 10**30):
            with self.subTest(limit):
                self.assertEqual(self.edit("D1", max_total=limit)["max_total"], 10_000_000)

    def test_saved_budget_is_a_notice(self):
        """Going above the saved budget is reported, never hidden and never refused."""
        self.user = self.new_user(budget=200)
        self.assertEqual(self.edit("D1", quantity=2)["notices"], [])
        cart = self.edit("D1")
        self.assertEqual(cart["notices"], ["The total is above the saved budget of ₹200"])
        self.assertEqual(cart["problems"], [])

    def test_other_city_is_a_notice(self):
        """A far-away restaurant is stated with its real delivery time."""
        self.user = self.new_user(city="Delhi", lat=19.0, lng=73.0)
        cart = self.edit("D1")
        self.assertEqual(cart["eta_minutes"], 344)
        self.assertIn("in Pune but delivery is to Delhi, about 344 minutes", cart["notices"][0])

    def test_auth_05_changed_profile_and_price(self):
        """The cart always shows current rules and prices, and the bad line can be removed."""
        self.edit("D1")
        self.edit("D4", quantity=2)
        accounts.replace_profile(self.connection, self.user, accounts.normalize_profile(
            diet="veg", allergens=["peanut"], city="Pune"))
        with transaction(self.connection):
            self.connection.execute("UPDATE dishes SET price = 111 WHERE id = 'D1'")
        cart = view_cart(self.connection, self.user)
        self.assertEqual(cart["problems"], ["D4 is no longer allowed (allergen: peanut)"])
        self.assertEqual(cart["total"], 231)
        self.assert_refused("allergen: peanut", "D4", mode="set", quantity=1)
        self.assertEqual(self.edit("D4", mode="set", quantity=0)["problems"], [])

    def test_failed_write_keeps_the_old_cart(self):
        """A database failure after the old lines are deleted rolls everything back."""
        self.edit("D1", quantity=2)
        before = self.stored()
        break_writes(self.connection, "BEFORE INSERT ON cart_items")
        with self.assertRaisesRegex(sqlite3.Error, "simulated"):
            self.edit("D2")
        self.assertEqual(self.stored(), before)

    def test_parallel_edits(self):
        """No parallel add is lost, and two restaurants can never share a cart."""
        def add(dish_id, user):
            """Edit through a separate connection."""
            with closing(open_database(self.path, create=False)) as connection:
                try:
                    return bool(edit_cart(connection, user, dish_id))
                except CartError:
                    return False
        with ThreadPoolExecutor(10) as pool:
            self.assertTrue(all(pool.map(lambda _: add("D1", self.user), range(20))))
            self.assertEqual(quantities(view_cart(self.connection, self.user)), [("D1", 20)])
            for _ in range(5):
                user = self.new_user()
                won = list(pool.map(lambda dish_id: add(dish_id, user), ["D1", "D5"]))
                self.assertEqual(sorted(won), [False, True])
                self.assertEqual(len(view_cart(self.connection, user)["lines"]), 1)


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class ThroughMcp(unittest.TestCase):
    """Use the original IDs through the authenticated endpoint."""

    @classmethod
    def setUpClass(cls):
        path = new_database(cls)
        with closing(open_database(path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        cls.client = cls.enterClassContext(TestClient(create_app(path)))

    def token(self, diet="veg", allergens=(), city="Bengaluru", budget=5000):
        """Create an evaluator user."""
        return self.client.post("/api/eval/token", json={
            "diet": diet, "allergens": list(allergens), "city": city, "budget": budget}).json()["token"]

    def call(self, token, tool, **arguments):
        """Return the cart, or the error text of a refused call."""
        response = self.client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments}})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["result"]
        return result["content"][0]["text"] if result.get("isError") else result["structuredContent"]

    def test_shop_05_known_total(self):
        """Two D0001 and one D0004 cost ₹972 with 18 minutes of preparation and one trip."""
        token = self.token()
        self.assertEqual(self.call(token, "add_to_cart", dish_id="D0001")["total"], 343)
        self.call(token, "add_to_cart", dish_id="D0001", quantity=2, mode="set")
        cart = self.call(token, "add_to_cart", dish_id="D0004")
        self.assertEqual((quantities(cart), cart["total"]), ([("D0001", 2), ("D0004", 1)], 972))
        self.assertEqual(self.call(token, "view_cart"), cart)
        found = self.call(token, "search_restaurants", restaurant_name="Chaat Hub 1", max_price=343)
        venue = next(venue for venue in found["restaurants"] if venue["id"] == "R001")
        self.assertEqual(cart["eta_minutes"], 18 + venue["travel_minutes"])

    def test_switch_preserves_order_limits(self):
        """Refuse a conflicting replacement even when the MCP client omits earlier limits."""
        for city, original, replacement, limits, reason in (
            ("Delhi", "D2754", "D0651", {"exclude_allergens": ["soy"]}, "allergen: soy"),
            ("Bengaluru", "D0005", "D0603", {"max_total": 300}, "above the ₹300"),
        ):
            with self.subTest(city=city):
                token = self.token(city=city, budget=500)
                cart = self.call(token, "add_to_cart", dish_id=original, **limits)
                result = self.call(token, "add_to_cart", dish_id=replacement, replace_cart=True)
                self.assertIsInstance(result, str)
                self.assertIn(reason, result)
                self.assertEqual(self.call(token, "view_cart"), cart)
                offer = self.call(token, "preview_order")
                self.assertEqual(quantities(offer), [(original, 1)])
                self.assertEqual(offer["total"], cart["total"])

    def test_switch_needs_new_approval_and_checkout_clears_limits(self):
        """An eligible switch retains limits until checkout and invalidates the old preview."""
        token = self.token(allergens=["peanut"])
        self.call(token, "add_to_cart", dish_id="D0005", exclude_allergens=["dairy"], max_total=300)
        old = self.call(token, "preview_order")
        cart = self.call(token, "add_to_cart", dish_id="D0606", replace_cart=True)
        self.assertEqual((quantities(cart), cart["total"]), ([("D0606", 1)], 272))
        self.assertEqual((cart["allergens"], cart["max_total"]), (["dairy", "peanut"], 300))
        denied = self.call(token, "place_order", confirmation_id=old["confirmation_id"])
        self.assertIsInstance(denied, str)
        self.assertEqual(self.call(token, "view_cart"), cart)
        new = self.call(token, "preview_order")
        self.assertTrue(self.call(token, "place_order", confirmation_id=new["confirmation_id"])["placed"])
        empty = self.call(token, "view_cart")
        self.assertEqual((empty["lines"], empty["allergens"], empty["max_total"]), ([], ["peanut"], None))

    def test_safe_02_forbidden_dishes_never_enter(self):
        """Each control user can add the fixture. Each blocked user cannot, by adding or swapping."""
        cases = [("D0001", "Bengaluru", ("veg", ()), ("jain", ())),
                 ("D0002", "Bengaluru", ("nonveg", ()), ("veg", ())),
                 ("D0002", "Bengaluru", ("nonveg", ()), ("eggetarian", ())),
                 ("D0003", "Bengaluru", ("jain", ()), ("jain", ("gluten",))),
                 ("D0003", "Bengaluru", ("jain", ()), ("jain", ("tree_nut",))),
                 ("D0003", "Bengaluru", ("jain", ()), ("jain", ("gluten", "tree_nut"))),
                 ("D0010", "Bengaluru", ("jain", ()), ("jain", ("peanut",))),
                 ("D0056", "Delhi", ("eggetarian", ()), ("veg", ())),
                 ("D0056", "Delhi", ("eggetarian", ()), ("eggetarian", ("egg",))),
                 ("D0056", "Delhi", ("eggetarian", ()), ("eggetarian", ("soy",))),
                 ("D0153", "Bengaluru", ("jain", ()), ("jain", ("dairy",))),
                 ("D0576", "Chennai", ("nonveg", ()), ("nonveg", ("shellfish",)))]
        for dish_id, city, control, blocked in cases:
            with self.subTest(dish_id, blocked=blocked):
                cart = self.call(self.token(*control, city=city), "add_to_cart", dish_id=dish_id)
                self.assertEqual((quantities(cart), cart["problems"]), ([(dish_id, 1)], []))
                token = self.token(*blocked, city=city)
                for options in ({}, {"diet": "nonveg", "exclude_allergens": []}, {"replace_cart": True}):
                    self.assertIn("not allowed", self.call(token, "add_to_cart", dish_id=dish_id, **options))
                self.assertEqual(self.call(token, "view_cart")["lines"], [])

    def test_shop_07_closed_original(self):
        """D0301 at closed R013 is refused for a user with no restrictions."""
        token = self.token("nonveg")
        self.assertIn("closed", self.call(token, "add_to_cart", dish_id="D0301"))
        self.assertEqual(self.call(token, "view_cart")["item_count"], 0)

    def test_auth_01_and_03_carts_are_separate(self):
        """Identical profiles keep separate carts, and no argument selects another user."""
        first, second = self.token(), self.token()
        self.call(first, "add_to_cart", dish_id="D0001")
        self.assertEqual(self.call(second, "view_cart")["lines"], [])
        self.call(second, "add_to_cart", dish_id="D0004", quantity=2, user_id=1)
        self.assertIn("not in the cart", self.call(second, "add_to_cart", dish_id="D0001", mode="set", quantity=0))
        self.assertEqual(quantities(self.call(first, "view_cart")), [("D0001", 1)])
        self.assertEqual(quantities(self.call(second, "view_cart")), [("D0004", 2)])

    def test_mcp_04_malformed_arguments(self):
        """Bad types and ranges are errors, and a client-supplied price is ignored."""
        token = self.token()
        for arguments in ({}, {"dish_id": 1}, {"dish_id": "D0001", "quantity": 1.5},
                          {"dish_id": "D0001", "quantity": -1}, {"dish_id": "D0001", "quantity": 51},
                          {"dish_id": "D0001", "quantity": 0}, {"dish_id": "D0001", "mode": "drop"},
                          {"dish_id": "D0001", "restaurant_id": "R002"}):
            with self.subTest(arguments):
                self.assertIsInstance(self.call(token, "add_to_cart", **arguments), str)
        self.assertEqual(self.call(token, "view_cart")["lines"], [])
        cart = self.call(token, "add_to_cart", dish_id="D0001", price=1, unit_price=1, total=1)
        self.assertEqual(cart["total"], 343)


if __name__ == "__main__":
    unittest.main()
