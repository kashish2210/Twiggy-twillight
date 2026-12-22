"""SAFE-01, and the menu part of SAFE-02. Cart and order rechecks come with those features."""
import itertools
import json
import os
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from twiggy import seed
from twiggy.api import create_app
from twiggy.database import open_database
from twiggy.eligibility import combine_restrictions, dish_conflicts

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
DIETS = ("veg", "jain", "eggetarian", "nonveg")
TAGS = ("dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut")


def expected_allowed(dish, diet, tags):
    """Decide from the original fields, written separately from the application rule."""
    if set(dish["allergens"]) & set(tags):
        return False
    if diet == "veg":
        return dish["veg_type"] == "veg"
    if diet == "jain":
        return dish["veg_type"] == "veg" and dish["jain_friendly"] is True
    if diet == "eggetarian":
        return dish["veg_type"] != "nonveg"
    return True


def allowed(dish, saved_diet, saved_tags, **request):
    """Ask the application rule."""
    profile = {"diet": saved_diet, "allergens": saved_tags}
    return not dish_conflicts(dish, combine_restrictions(profile, **request))


class Rules(unittest.TestCase):
    """Check every possible kind of dish without the challenge files."""

    DISHES = [{"veg_type": kind, "jain_friendly": jain, "allergens": list(tags)}
              for kind, jain in (("veg", False), ("veg", True), ("egg", False), ("nonveg", False))
              for size in range(4) for tags in itertools.combinations(TAGS, size)]
    SETS = [list(tags) for size in range(8) for tags in itertools.combinations(TAGS, size)]

    def test_every_tag_combination(self):
        """All four diets with all 128 allergen sets match, and extra tags never allow more."""
        for diet in DIETS:
            for tags in self.SETS:
                limits = combine_restrictions({"diet": diet, "allergens": tags})
                result = [not dish_conflicts(dish, limits) for dish in self.DISHES]
                self.assertEqual(result, [expected_allowed(dish, diet, tags) for dish in self.DISHES])

    def test_request_only_tightens(self):
        """Profile and request limits both apply, for every diet pair and tag pair."""
        for saved, extra in itertools.product(DIETS, DIETS):
            for tag, other in itertools.product(TAGS, TAGS):
                for dish in self.DISHES:
                    self.assertEqual(
                        allowed(dish, saved, [tag], diet=extra, allergens=[other]),
                        expected_allowed(dish, saved, [tag]) and expected_allowed(dish, extra, [other]))

    def test_missing_or_unknown_metadata_is_never_safe(self):
        """A dish without complete safety fields raises. An unknown type is blocked."""
        dish = {"veg_type": "veg", "jain_friendly": True, "allergens": []}
        limits = combine_restrictions({"diet": "nonveg", "allergens": []})
        for field in dish:
            with self.subTest(field), self.assertRaises(KeyError):
                dish_conflicts({key: value for key, value in dish.items() if key != field}, limits)
        self.assertEqual(dish_conflicts({**dish, "veg_type": "unknown"}, limits), ["diet: nonveg"])


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class OriginalMenus(unittest.TestCase):
    """Use the supplied dishes, directly and through the MCP endpoint."""

    @classmethod
    def setUpClass(cls):
        cls.dishes = json.loads((DATASET / "dishes.json").read_text(encoding="utf-8-sig"))
        folder = cls.enterClassContext(tempfile.TemporaryDirectory())
        path = Path(folder) / "menus.db"
        with closing(open_database(path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        cls.client = cls.enterClassContext(TestClient(create_app(path)))

    def token(self, diet, allergens):
        """Create an evaluator user."""
        return self.client.post("/api/eval/token", json={
            "diet": diet, "allergens": allergens, "city": "Bengaluru"}).json()["token"]

    def menu(self, token, restaurant_id, **request):
        """Call get_menu as one user and return the raw tool result."""
        response = self.client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
                "name": "get_menu", "arguments": {"restaurant_id": restaurant_id, **request}}})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["result"]

    def dish(self, token, dish_id, **request):
        """Find one dish in the menu shown to a user."""
        venue = next(row["restaurant_id"] for row in self.dishes if row["id"] == dish_id)
        result = self.menu(token, venue, **request)["structuredContent"]
        self.assertEqual(len(result["dishes"]), 25)
        return next(row for row in result["dishes"] if row["id"] == dish_id)

    def test_safe_01_all_96000_decisions(self):
        """3,000 dishes, four diets and eight exclusion sets match the source fields."""
        checked, totals = 0, Counter()
        for diet in DIETS:
            for tags in ([], *([tag] for tag in TAGS)):
                limits = combine_restrictions({"diet": diet, "allergens": tags})
                for dish in self.dishes:
                    result = not dish_conflicts(dish, limits)
                    if result != expected_allowed(dish, diet, tags):
                        self.fail(f"{dish['id']} with {diet} and {tags}")
                    checked += 1
                    totals[diet] += result and not tags
        self.assertEqual(checked, 96_000)
        # Counts from the separate dataset audit, not from this rule.
        self.assertEqual(totals, {"veg": 2032, "jain": 768, "eggetarian": 2225, "nonveg": 3000})

    def test_safe_02_menu_controls(self):
        """Each fixture is allowed for its control user and blocked for the stated reason."""
        cases = [("D0001", ("veg", []), ("jain", []), ["diet: jain"]),
                 ("D0002", ("nonveg", []), ("veg", []), ["diet: veg"]),
                 ("D0002", ("nonveg", []), ("eggetarian", []), ["diet: eggetarian"]),
                 ("D0003", ("jain", []), ("jain", ["gluten"]), ["allergen: gluten"]),
                 ("D0003", ("jain", []), ("jain", ["tree_nut"]), ["allergen: tree_nut"]),
                 ("D0003", ("jain", []), ("jain", ["tree_nut", "gluten"]),
                  ["allergen: gluten", "allergen: tree_nut"]),
                 ("D0010", ("jain", []), ("jain", ["peanut"]), ["allergen: peanut"]),
                 ("D0056", ("eggetarian", []), ("veg", []), ["diet: veg"]),
                 ("D0056", ("eggetarian", []), ("eggetarian", ["egg"]), ["allergen: egg"]),
                 ("D0056", ("eggetarian", []), ("eggetarian", ["soy"]), ["allergen: soy"]),
                 ("D0153", ("jain", []), ("jain", ["dairy"]), ["allergen: dairy"]),
                 ("D0576", ("nonveg", []), ("nonveg", ["shellfish"]), ["allergen: shellfish"])]
        for dish_id, control, blocked, reasons in cases:
            with self.subTest(dish_id, blocked=blocked):
                self.assertEqual(self.dish(self.token(*control), dish_id)["blocked_by"], [])
                shown = self.dish(self.token(*blocked), dish_id)
                self.assertIs(shown["allowed"], False)
                self.assertEqual(shown["blocked_by"], reasons)

    def test_request_cannot_waive_the_profile(self):
        """A looser request changes nothing, a stricter one applies once and is not saved."""
        token = self.token("veg", ["peanut"])
        self.assertFalse(self.dish(token, "D0002", diet="nonveg")["allowed"])
        self.assertFalse(self.dish(token, "D0010", exclude_allergens=[])["allowed"])
        self.assertEqual(self.dish(token, "D0001", diet="jain")["blocked_by"], ["diet: jain"])
        self.assertEqual(self.dish(token, "D0003", exclude_allergens=["Tree nuts"])["blocked_by"],
                         ["allergen: tree_nut"])
        self.assertTrue(self.dish(token, "D0001")["allowed"])
        self.assertTrue(self.dish(token, "D0003")["allowed"])
        for request in ({"exclude_allergens": ["sesame"]}, {"exclude_allergens": "egg"},
                        {"diet": "vegan"}):
            with self.subTest(request):
                result = self.menu(token, "R001", **request)
                self.assertTrue(result["isError"])
                self.assertNotIn("structuredContent", result)

    def test_menu_follows_the_current_profile_of_each_user(self):
        """A profile change applies to the next call and never to another user."""
        first, second = self.token("veg", []), self.token("veg", [])
        changed = {"diet": "jain", "allergens": ["gluten"], "city": "Bengaluru", "budget": 500}
        self.client.put("/api/profile", json=changed, headers={"Authorization": f"Bearer {first}"})
        self.assertFalse(self.dish(first, "D0001")["allowed"])
        self.assertFalse(self.dish(first, "D0003")["allowed"])
        self.assertTrue(self.dish(second, "D0001")["allowed"])
        self.assertTrue(self.dish(second, "D0003")["allowed"])


if __name__ == "__main__":
    unittest.main()
