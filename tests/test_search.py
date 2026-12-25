"""SHOP-01 to SHOP-04, the search part of SHOP-08, and MCP-02."""
import json
import math
import os
import random
import re
import unittest
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from tests.databases import new_database
from twiggy import accounts, search, seed
from twiggy.api import create_app
from twiggy.database import open_database
from twiggy.eligibility import combine_restrictions

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
TAGS = ("dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut")
needs_dataset = unittest.skipUnless((DATASET / "dishes.json").is_file(),
                                    "challenge dataset is not installed")


def dish_ids(found):
    """Collect the dish IDs on one page."""
    return {dish["id"] for venue in found["restaurants"] for dish in venue["dishes"]}


class Fictional(unittest.TestCase):
    """Use small invented menus, so these checks always run."""

    def setUp(self):
        self.connection = open_database(new_database(self, memory=True))
        self.addCleanup(self.connection.close)
        self.venue = {"id": "R1", "name": "Spice House 77", "city": "Pune", "cuisine": "Healthy",
                      "description": "", "lat": 18.0, "lng": 73.0, "rating": 4.0,
                      "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
        self.dish = {"id": "D1", "restaurant_id": "R1", "name": "Egg Biryani", "veg_type": "nonveg",
                     "jain_friendly": False, "spice_level": 0, "allergens": [], "price": 100,
                     "prep_minutes": 10, "rating": 4.0}

    def find(self, venues, dishes, *, profile=None, limits=None, **filters):
        """Seed the given rows and search them from the first venue's location."""
        seed.seed_catalogue(self.connection, venues, dishes)
        user = {"city": "Pune", "lat": 18.0, "lng": 73.0, "budget": 500, **(profile or {})}
        return search.search_restaurants(
            self.connection, user, limits or {"diets": ["nonveg"], "allergens": []}, **filters)

    def test_shop_02_one_dish_must_satisfy_everything(self):
        """A cheap dish and a different veg dish do not add up to a match."""
        dishes = [{**self.dish, "id": "D1", "price": 100},
                  {**self.dish, "id": "D2", "price": 400, "veg_type": "veg"}]
        veg = {"diets": ["veg"], "allergens": []}
        found = self.find([self.venue], dishes, limits=veg, max_price=200)
        self.assertEqual((found["restaurants"], found["total_dishes"], found["next_page"]), ([], 0, None))
        self.assertEqual(dish_ids(self.find([self.venue], dishes, limits=veg, max_price=400)), {"D2"})
        self.assertEqual(dish_ids(self.find([self.venue], dishes, max_price=200)), {"D1"})

    def test_shop_03_eta(self):
        """No distance leaves 10 minutes. One degree north adds 334 for a total of 344."""
        self.assertEqual(self.find([self.venue], [self.dish])["restaurants"][0]["dishes"][0]["eta_minutes"], 10)
        far = self.find([self.venue], [self.dish], profile={"lat": 19.0})["restaurants"][0]
        self.assertEqual((far["travel_minutes"], far["dishes"][0]["eta_minutes"]), (334, 344))

    def test_shop_04_deadline_is_inclusive(self):
        """Of 29, 30 and 31 minutes, a 30-minute limit keeps the first two."""
        dishes = [{**self.dish, "id": f"D{n}", "prep_minutes": n} for n in (29, 30, 31)]
        self.assertEqual(dish_ids(self.find([self.venue], dishes, max_eta_minutes=30)), {"D29", "D30"})

    def test_saved_budget_is_the_default_limit(self):
        """The result states whether the limit came from the profile or the request."""
        dishes = [{**self.dish, "id": f"D{n}", "price": n} for n in (300, 301, 900)]
        found = self.find([self.venue], dishes, profile={"budget": 300})
        self.assertEqual((dish_ids(found), found["max_price"], found["price_limit_source"]),
                         ({"D300"}, 300, "saved budget"))
        found = self.find([self.venue], dishes, profile={"budget": 300}, max_price=900)
        self.assertEqual((found["total_dishes"], found["price_limit_source"]), (3, "request"))

    def test_closed_restaurant_is_named_but_not_offered(self):
        """A closed match is reported apart from the results and totals."""
        found = self.find([{**self.venue, "is_open": False}], [self.dish])
        self.assertEqual((found["restaurants"], found["total_restaurants"]), ([], 0))
        self.assertEqual(found["closed_matches"], [{"id": "R1", "name": "Spice House 77"}])
        self.assertEqual(self.find([{**self.venue, "is_open": False}], [self.dish],
                                   dish_name="dosa")["closed_matches"], [])

    def test_names(self):
        """Words match in any order from their start. Numbers match only exactly."""
        for text, expected in (("biryani", 1), ("BIRYANIS egg", 1), ("bir", 1), ("", 1), ("gg", 0),
                               ("egg curry", 0), ("  ", 1), ("_", 0), ("\U0001f355 biryani", 1)):
            with self.subTest(dish=text):
                self.assertEqual(self.find([self.venue], [self.dish], dish_name=text)["total_dishes"], expected)
        for text, expected in (("spice house", 1), ("Spice House 77", 1), ("Spice House 7", 0),
                               ("spice's", 1)):
            with self.subTest(restaurant=text):
                self.assertEqual(self.find([self.venue], [self.dish],
                                           restaurant_name=text)["total_dishes"], expected)
        veggie = [{**self.dish, "name": "Veggie Bowl"}]
        self.assertEqual(self.find([self.venue], veggie, dish_name="egg")["total_dishes"], 0)

    def test_name_without_words(self):
        """A name of only symbols is refused, because ignoring it would offer every dish."""
        for field in ("dish_name", "restaurant_name"):
            for text in ("\U0001f355", "%", ".*(", " ?! "):
                with self.subTest(field=field, text=text), self.assertRaisesRegex(search.SearchError, field):
                    self.find([self.venue], [self.dish], **{field: text})

    def test_huge_price_limit(self):
        """A limit that no database number can hold finds everything and is reported as applied."""
        for limit in (10_000_001, 2**63, 10**30):
            with self.subTest(limit):
                found = self.find([self.venue], [self.dish], max_price=limit)
                self.assertEqual((found["total_dishes"], found["max_price"], found["price_limit_source"]),
                                 (1, 10_000_000, "request"))

    def test_order_and_pages(self):
        """Sorting covers all matches before paging, and pages never repeat or skip."""
        venues = [{**self.venue, "id": f"R{n}", "rating": rating}
                  for n, rating in ((1, 3.0), (2, 5.0), (3, 4.0), (4, 5.0))]
        dishes = [{**self.dish, "id": f"D{n}", "restaurant_id": f"R{n}", "price": price, "prep_minutes": prep}
                  for n, price, prep in ((1, 50, 30), (2, 90, 20), (3, 70, 5), (4, 80, 25))]
        for sort_by, expected in (("rating", "2431"), ("price", "1342"), ("eta", "3241")):
            with self.subTest(sort_by):
                seen, page = [], 1
                while page:
                    found = self.find(venues, dishes, sort_by=sort_by, page=page, page_size=3)
                    self.assertEqual((found["total_restaurants"], found["total_dishes"]), (4, 4))
                    seen += [venue["id"][1] for venue in found["restaurants"]]
                    page = found["next_page"]
                self.assertEqual("".join(seen), expected)
        beyond = self.find(venues, dishes, page=9)
        self.assertEqual((beyond["restaurants"], beyond["next_page"], beyond["total_dishes"]), ([], None, 4))


@needs_dataset
class OriginalData(unittest.TestCase):
    """Compare searches with answers calculated from the source files."""

    @classmethod
    def setUpClass(cls):
        restaurants, cls.dishes = (json.loads((DATASET / name).read_text(encoding="utf-8-sig"))
                                   for name in ("restaurants.json", "dishes.json"))
        cls.venues = {row["id"]: row for row in restaurants}
        path = new_database(cls)
        cls.connection = open_database(path)
        cls.addClassCleanup(cls.connection.close)
        seed.seed_catalogue(cls.connection, *seed.load_catalogue(DATASET))
        cls.client = cls.enterClassContext(TestClient(create_app(path)))

    def direct(self, city, diet="nonveg", allergens=(), budget=10_000, **filters):
        """Search as a user at the city's default point, with all matches on one page."""
        profile = accounts.normalize_profile(diet=diet, allergens=allergens, city=city, budget=budget)
        return search.search_restaurants(self.connection, profile, combine_restrictions(profile),
                                         page_size=20, **filters)

    def call(self, profile, **arguments):
        """Call the MCP tool as a new evaluator user."""
        token = self.client.post("/api/eval/token", json=profile).json()["token"]
        response = self.client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "search_restaurants", "arguments": arguments}})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["result"]

    def test_shop_01_and_mcp_02(self):
        """The restaurant rating filter does not apply to dishes. R001 offers D0001."""
        profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
        found = self.call(profile, cuisine="south indian", min_rating=4.7, max_price=349,
                          page_size=20)["structuredContent"]
        self.assertTrue(all(venue["rating"] >= 4.7 and venue["cuisine"] == "South Indian"
                            for venue in found["restaurants"]))
        venue = next(venue for venue in found["restaurants"] if venue["id"] == "R001")
        shown = {dish["id"]: dish for dish in venue["dishes"]}
        self.assertEqual((shown["D0001"]["price"], shown["D0001"]["rating"]), (343, 4.1))
        self.assertTrue(shown.keys().isdisjoint({"D0002", "D0010"}))
        self.assertEqual((found["diets"], found["allergens"], found["city"]),
                         (["veg"], ["peanut"], "Bengaluru"))
        self.assertNotIn("description", json.dumps(found))

    def test_shop_04_constrained_bengaluru_search(self):
        """The first sample intent has exactly five answers with known delivery times."""
        profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}
        found = self.call(profile, min_spice=4, max_price=299, max_eta_minutes=30,
                          sort_by="eta", page_size=20)["structuredContent"]
        times = {dish["id"]: dish["eta_minutes"] for venue in found["restaurants"] for dish in venue["dishes"]}
        self.assertEqual(times, {"D0601": 29, "D0618": 24, "D1815": 25, "D2114": 22, "D2421": 27})
        self.assertEqual((found["total_dishes"], found["next_page"]), (5, None))
        fastest = [venue["dishes"][0]["eta_minutes"] for venue in found["restaurants"]]
        self.assertEqual(fastest, sorted(fastest))

    def test_shop_08_price_edge(self):
        """₹343 is outside 'under 343' and inside 'at most 343'."""
        for limit, expected in ((342, False), (343, True)):
            found = self.direct("Bengaluru", "veg", restaurant_name="Chaat Hub 1", max_price=limit)
            self.assertEqual("D0001" in dish_ids(found), expected)

    def test_counts_match_the_earlier_audit(self):
        """Four request families match counts recorded before this code existed."""
        audit = {"Bengaluru": (0, 36, 0, 133, 169), "Chennai": (26, 0, 0, 111, 168),
                 "Delhi": (0, 22, 0, 82, 160), "Hyderabad": (20, 0, 0, 127, 138),
                 "Mumbai": (23, 0, 0, 104, 166), "Pune": (0, 30, 0, 105, 202)}
        for city, expected in audit.items():
            with self.subTest(city):
                found = (self.direct(city, dish_name="chicken biryani"),
                         self.direct(city, "veg", ["tree_nut"], cuisine="Desserts", max_price=149),
                         self.direct(city, "veg", ["soy"], cuisine="Chinese"),
                         self.direct(city, "jain", ["gluten"]),
                         self.direct(city, "veg", ["dairy"], max_price=349))
                self.assertEqual(tuple(result["total_dishes"] for result in found), expected)

    def test_missing_items_stay_missing(self):
        """Pune has no paneer biryani and Bengaluru has no Spice House 7."""
        pune = self.direct("Pune", "veg", dish_name="paneer biryani")
        self.assertEqual((pune["total_dishes"], pune["closed_matches"]), (0, []))
        venue = self.direct("Bengaluru", restaurant_name="Spice House 7")
        self.assertEqual((venue["total_dishes"], venue["closed_matches"]), (0, []))

    def test_random_filters_match_a_separate_calculation(self):
        """300 random filter sets agree with source rows, and tightening never adds a dish."""
        choose = random.Random(505)
        minutes = {}
        for venue in self.venues.values():
            lat, lng = accounts.CITY_POINTS[venue["city"]]
            a, b, c, d = map(math.radians, (venue["lat"], venue["lng"], lat, lng))
            # Spherical law of cosines, a different formula from the application's.
            angle = math.acos(math.sin(a) * math.sin(c) + math.cos(a) * math.cos(c) * math.cos(b - d))
            minutes[venue["id"]] = math.ceil(6371 * angle * 3)
        types = {"veg": "veg", "jain": "veg", "eggetarian": "veg egg", "nonveg": "veg egg nonveg"}
        cuisines = [None] * 16 + sorted({venue["cuisine"] for venue in self.venues.values()})
        non_empty = 0
        for number in range(300):
            city, diet = choose.choice(list(accounts.CITY_POINTS)), choose.choice(list(types))
            tags = choose.sample(TAGS, choose.randint(0, 3))
            cuisine = choose.choice(cuisines)
            price, rating = choose.randint(150, 700), choose.choice([0, 0, 3.5, 4, 4.5])
            low, eta = choose.choice([0, 0, 1, 2, 4]), choose.randint(20, 80)
            word = choose.choice([None] * 6 + ["paneer", "chicken", "dosa"])

            def expected(limit):
                """List matching source dishes for one price limit."""
                return {dish["id"] for dish in self.dishes
                        for venue in [self.venues[dish["restaurant_id"]]]
                        if venue["is_open"] and venue["city"] == city and venue["rating"] >= rating
                        and cuisine in (None, venue["cuisine"]) and dish["price"] <= limit
                        and dish["veg_type"] in types[diet].split()
                        and (diet != "jain" or dish["jain_friendly"])
                        and not set(tags) & set(dish["allergens"]) and dish["spice_level"] >= low
                        and dish["prep_minutes"] + minutes[venue["id"]] <= eta
                        and (word is None or re.search(rf"\b{word}", dish["name"], re.I))}
            with self.subTest(number):
                filters = {"cuisine": cuisine, "min_rating": rating, "min_spice": low,
                           "max_eta_minutes": eta, "dish_name": word}
                found = dish_ids(self.direct(city, diet, tags, max_price=price, **filters))
                self.assertEqual(found, expected(price))
                self.assertLessEqual(dish_ids(self.direct(city, diet, tags, max_price=price - 60, **filters)), found)
                non_empty += bool(found)
        self.assertGreater(non_empty, 100)

    def test_mcp_02_bad_filters_and_extra_limits(self):
        """Malformed filters are errors. Request limits add to the saved profile."""
        profile = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}
        for arguments in ({"cuisine": "Martian"}, {"max_price": -1}, {"max_price": "cheap"},
                          {"min_rating": 6}, {"min_spice": 4, "max_spice": 2}, {"page": 0},
                          {"page_size": 21}, {"sort_by": "description"}, {"exclude_allergens": ["sesame"]},
                          {"diet": "vegan"}):
            with self.subTest(arguments):
                self.assertTrue(self.call(profile, **arguments)["isError"])
        refused = self.call(profile, dish_name="\U0001f355")
        self.assertTrue(refused["isError"])
        self.assertIn("dish_name: use letters or numbers", refused["content"][0]["text"])
        self.assertEqual(self.call(profile, max_price=10**30)["structuredContent"]["max_price"], 10_000_000)
        found = self.call(profile, diet="nonveg", exclude_allergens=["milk"])["structuredContent"]
        self.assertEqual((found["diets"], found["allergens"]), (["nonveg", "veg"], ["dairy", "peanut"]))
        self.assertEqual((found["max_price"], found["price_limit_source"]), (500, "saved budget"))
        self.assertGreater(found["total_dishes"], 0)
        for venue in found["restaurants"]:
            for dish in venue["dishes"]:
                self.assertEqual(dish["veg_type"], "veg")
                self.assertTrue({"dairy", "peanut"}.isdisjoint(dish["allergens"]))


if __name__ == "__main__":
    unittest.main()
