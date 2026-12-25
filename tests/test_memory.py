"""EXTRA-02: past orders suggest dishes, and never carry over a price, a limit or an approval."""
import json
import unittest
from contextlib import closing
from unittest import mock

from tests import test_genie
from tests.databases import new_database
from tests.test_genie import NOW, PREVIEW
from twiggy import accounts, seed
from twiggy.approval import preview_order
from twiggy.cart import edit_cart
from twiggy.database import open_database, transaction
from twiggy.memory import past_orders
from twiggy.orders import cancel_order, place_order
from twiggy.search import SearchError

USUAL = ("past_orders", {})


class Rules(unittest.TestCase):
    """Use an invented menu that can change after the order."""

    def setUp(self):
        self.db = open_database(new_database(self))
        self.addCleanup(self.db.close)
        venue = {"id": "R1", "name": "Meera's Kitchen", "city": "Pune", "cuisine": "Healthy", "description": "SECRET NOTE",
                 "lat": 18.0, "lng": 73.0, "rating": 4.0, "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
        dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg", "jain_friendly": True, "spice_level": 2,
                "allergens": ["peanut"], "price": 100, "prep_minutes": 10, "rating": 4.0}
        seed.seed_catalogue(self.db, [venue, {**venue, "id": "R2", "name": "Spice House 7"}], [
            dish, {**dish, "id": "D2", "name": "Keema", "veg_type": "nonveg", "jain_friendly": False, "allergens": []},
            {**dish, "id": "D3", "name": "Idli", "allergens": [], "restaurant_id": "R2"}])
        self.user, self.clock = self.new_user(), NOW

    def new_user(self, **profile):
        """Create a user who eats everything."""
        return accounts.create_user(self.db, accounts.normalize_profile(
            **{"diet": "nonveg", "allergens": [], "city": "Pune", "address": "7 Sample Lane", **profile}))

    def order(self, *dishes, user=None):
        """Place one order, a day after the last one."""
        self.clock += 86_400
        user = user or self.user
        for dish_id, quantity in dishes:
            edit_cart(self.db, user, dish_id, quantity=quantity)
        offer = preview_order(self.db, user, now=self.clock)
        return place_order(self.db, user, offer["confirmation_id"], now=self.clock)["order"]

    def change(self, statement, *values):
        """Change the menu."""
        with transaction(self.db):
            self.db.execute(statement, values)

    def first(self, **options):
        """Return the first entry."""
        return past_orders(self.db, self.user, **options)["orders"][0]

    def test_most_frequent_first(self):
        """The same dishes count together with the latest quantities, and equals are newest first."""
        self.assertEqual(past_orders(self.db, self.user)["orders"], [])
        self.order(("D1", 1), ("D2", 1))
        self.order(("D2", 2), ("D1", 3))
        self.order(("D1", 1))
        self.order(("D3", 1))
        orders = past_orders(self.db, self.user)["orders"]
        self.assertEqual([([(dish["dish_id"], dish["quantity"]) for dish in entry["dishes"]], entry["times_ordered"])
                          for entry in orders], [([("D2", 2), ("D1", 3)], 2), ([("D3", 1)], 1), ([("D1", 1)], 1)])
        self.assertEqual((orders[0]["last_total"], orders[0]["total_now"], orders[0]["last_ordered"]), (500, 500, "2027-01-17"))
        self.assertTrue(all(entry["can_order"] and not entry["problems"] for entry in orders))

    def test_the_latest_is_marked(self):
        """Even on one day, and behind five favourites, the newest order is there and marked."""
        sets = [(("D1", 1),), (("D2", 1),), (("D3", 1),)]
        for dishes in sets:
            self.order(*dishes)
            self.clock -= 86_400 - 60
        self.order(*sets[0])
        self.order(*sets[1])
        self.assertEqual([(entry["dishes"][0]["dish_id"], entry["is_latest"]) for entry in past_orders(self.db, self.user)["orders"]],
                         [("D2", True), ("D1", False), ("D3", False)])
        self.order(*sets[2])
        self.order(*sets[2])
        self.order(("D1", 1), ("D2", 1))
        with mock.patch("twiggy.memory.SHOWN_ORDERS", 2):
            found = past_orders(self.db, self.user)
        self.assertEqual([([dish["dish_id"] for dish in entry["dishes"]], entry["is_latest"]) for entry in found["orders"]],
                         [(["D3"], False), (["D1", "D2"], True)])
        self.assertEqual(found["total_orders"], 4)
        self.assertTrue(self.first(restaurant_name="Spice House")["is_latest"], "the latest from that restaurant")

    def test_cancelled_orders_do_not_count(self):
        """A cancelled order says nothing about taste."""
        order = self.order(("D1", 1))
        cancel_order(self.db, self.user, order["order_id"], now=self.clock)
        self.assertEqual(past_orders(self.db, self.user)["total_orders"], 0)

    def test_restaurant_name(self):
        """Names match as they do in the search."""
        self.order(("D1", 1))
        self.order(("D3", 1))
        for name, expected in (("meera's", ["R1"]), ("Spice House 7", ["R2"]), ("Spice House 77", []), (None, ["R2", "R1"])):
            found = past_orders(self.db, self.user, restaurant_name=name)
            self.assertEqual([entry["restaurant"]["id"] for entry in found["orders"]], expected)

    def test_restaurant_name_without_words(self):
        """A name of only symbols is refused, with or without past orders."""
        for _ in range(2):
            with self.assertRaisesRegex(SearchError, "restaurant_name"):
                past_orders(self.db, self.user, restaurant_name="\U0001f355")
            self.order(("D1", 1))

    def test_users_are_separate_and_nothing_private_is_told(self):
        """Another user sees nothing, and an entry holds no address or merchant description."""
        self.order(("D1", 1))
        self.assertEqual(past_orders(self.db, self.new_user())["orders"], [])
        for secret in ("Sample Lane", "SECRET", "confirmation"):
            self.assertNotIn(secret, json.dumps(past_orders(self.db, self.user)))

    def test_todays_limits_apply(self):
        """A changed profile, and a limit given now, both stop an old favourite."""
        self.order(("D1", 1), ("D2", 1))
        self.assertEqual(self.first(diet="veg")["problems"], ["Keema is not allowed for this user (diet: veg)"])
        self.assertEqual(self.first(allergens=["peanuts"])["problems"], ["Poha is not allowed for this user (allergen: peanut)"])
        accounts.replace_profile(self.db, self.user, accounts.normalize_profile(diet="jain", allergens=["peanut"], city="Pune"))
        entry = self.first(diet="nonveg")
        self.assertEqual((entry["can_order"], [dish["allowed"] for dish in entry["dishes"]]), (False, [False, False]))
        with self.assertRaises(accounts.AccountError):
            self.first(diet="anything")

    def test_todays_menu_applies(self):
        """Price, allergens, name, opening and city are today's, and a removed dish is reported."""
        self.order(("D1", 2))
        self.change("UPDATE dishes SET price = 150, allergens = ?, name = 'New Poha' WHERE id = 'D1'", '["soy"]')
        entry = self.first()
        self.assertEqual((entry["last_total"], entry["total_now"], entry["dishes"][0]["allergens"], entry["dishes"][0]["name"]),
                         (200, 300, ["soy"], "New Poha"))
        self.assertTrue(entry["can_order"])
        self.change("UPDATE restaurants SET is_open = 0 WHERE id = 'R1'")
        self.assertEqual(self.first()["problems"], ["Meera's Kitchen is closed"])
        self.change("UPDATE restaurants SET is_open = 1, city = 'Delhi' WHERE id = 'R1'")
        self.assertEqual(self.first()["problems"], ["The restaurant is in Delhi, but delivery is to Pune"])
        self.change("UPDATE restaurants SET city = 'Pune' WHERE id = 'R1'")
        self.change("DELETE FROM dishes WHERE id = 'D1'")
        entry = self.first()
        self.assertEqual((entry["can_order"], entry["problems"], entry["dishes"]), (False, ["Poha is no longer on the menu"], []))


class InTheChat(test_genie.Chat):
    """Ask for the usual with a scripted model."""

    def buy(self, dish="D0001"):
        """Order one dish through the chat."""
        self.say("order it", ("add_to_cart", {"dish_id": dish}), PREVIEW)
        self.assertEqual(self.say("yes")["kind"], "placed")

    def profile(self, **changes):
        """Replace the saved profile."""
        self.client.put("/api/profile", headers=self.auth, json={
            "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000, **changes})

    def test_the_usual_still_needs_a_yes(self):
        """The usual becomes a cart and a preview, and only a new yes orders it."""
        self.buy()
        self.model.seen = []
        answer = self.say("the usual", USUAL, ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertEqual((answer["kind"], answer["preview"]["total"], self.orders()), ("approval", 343, 1))
        self.assertEqual([(call["label"], call["result"]) for call in answer["calls"]][1],
                         ("Looking at your past orders", "1 different past order"))
        self.assertIn('\\"times_ordered\\": 1', self.model.seen[1])
        self.assertEqual((self.say("yes")["kind"], self.orders()), ("placed", 2))

    def test_a_yes_to_a_suggestion_is_not_an_approval(self):
        """Genie may ask about the usual. The yes to that question orders nothing."""
        self.buy()
        self.say("hungry", USUAL, "Would you like your usual Mysore Masala Dosa?")
        answer = self.say("yes", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertEqual((answer["kind"], self.orders()), ("approval", 1))

    def test_a_changed_profile_blocks_the_usual(self):
        """The model is told the problem, and the cart refuses if it tries anyway."""
        self.buy("D0003")
        self.profile(allergens=["gluten"])
        self.model.seen = []
        answer = self.say("the usual", USUAL, ("add_to_cart", {"dish_id": "D0003"}), "It no longer suits you.")
        self.assertIn('\\"can_order\\": false', self.model.seen[1])
        self.assertIn("allergen: gluten", self.model.seen[1])
        self.assertEqual((answer["calls"][-1]["ok"], self.cart(), self.orders()), (False, {}, 1))
        self.assertIn("not allowed", answer["calls"][-1]["note"])

    def test_limits_said_in_the_chat_count(self):
        """A diet from earlier in this chat reaches the look-up, even if the model leaves it out."""
        self.start(diet="nonveg")
        self.say("jain food please", ("search_restaurants", {"diet": "jain"}), "Here is one.")
        answer = self.say("the usual", USUAL, "None.")
        self.assertEqual(answer["calls"][1]["arguments"], {"diet": "jain"})
        self.say("no peanuts in my usual", ("past_orders", {"exclude_allergens": ["peanut"]}), "None.")
        answer = self.say("something", ("search_restaurants", {}), "Here.")
        self.assertEqual(answer["calls"][1]["arguments"], {"diet": "jain", "exclude_allergens": ["peanut"]})

    def test_wrong_arguments_are_refused(self):
        """The model cannot name a user, and a bad argument is explained."""
        for arguments in ({"user_id": 1}, {"diet": "keto"}, {"exclude_allergens": ["gold"]}, {"restaurant_name": 5},
                          {"restaurant_name": "\U0001f355"}):
            answer = self.say("the usual", ("past_orders", arguments), "Sorry.")
            self.assertFalse(answer["calls"][-1]["ok"], arguments)
            self.assertTrue(answer["calls"][-1]["note"])

    def test_the_tool_belongs_to_genie_only(self):
        """The model is offered the memory, but /mcp keeps its eight tools."""
        self.say("hi", "Hello.")
        self.assertIn("past_orders", self.model.tools)
        self.assertNotIn("place_order", self.model.tools)
        listed = self.client.post("/mcp", headers={**self.auth, "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
        self.assertEqual(len(listed), 8)
        self.assertNotIn("past_orders", [tool["name"] for tool in listed])


if __name__ == "__main__":
    unittest.main()
