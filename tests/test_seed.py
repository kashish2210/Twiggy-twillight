"""DATA-01 to DATA-04: seed integrity, checked independently of the importer."""
import contextlib
import copy
import csv
import io
import json
import os
import sqlite3
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from tests.databases import break_writes, new_database
from twiggy import seed
from twiggy.database import transaction

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
needs_dataset = unittest.skipUnless((DATASET / "dishes.json").is_file(),
                                    "challenge dataset is not installed")


def read_json(name):
    """Read one original JSON file without using the importer."""
    return json.loads((DATASET / name).read_text(encoding="utf-8-sig"))


def snapshot(connection):
    """Return every catalogue row in ID order."""
    return [[tuple(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY id")]
            for table in ("restaurants", "dishes")]


def small_catalogue():
    """Build two fictional venues with one dish each."""
    venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
             "description": "Plain text.", "lat": 18.5, "lng": 73.8, "rating": 4.0,
             "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
            "jain_friendly": True, "spice_level": 0, "allergens": ["peanut"],
            "price": 90, "prep_minutes": 10, "rating": 4.2}
    return ([venue, {**venue, "id": "R2"}],
            [dish, {**dish, "id": "D2", "restaurant_id": "R2", "allergens": []}])


@needs_dataset
class OriginalData(unittest.TestCase):
    """Compare a seeded database with the untouched challenge files."""

    @classmethod
    def setUpClass(cls):
        cls.connection = seed.open_database(new_database(cls, memory=True))
        cls.addClassCleanup(cls.connection.close)
        cls.first = seed.seed_catalogue(cls.connection, *seed.load_catalogue(DATASET))

    def test_data_01_matches_csv_and_reseeds_without_change(self):
        """DATA-01: every value agrees with the CSV and a second import adds nothing."""
        self.assertEqual({table: counts["inserted"] for table, counts in self.first.items()},
                         {"restaurants": 120, "dishes": 3000})
        for table in ("restaurants", "dishes"):
            with (DATASET / f"{table}.csv").open(encoding="utf-8-sig", newline="") as file:
                expected = {row["id"]: row for row in csv.DictReader(file)}
            stored = {}
            for row in map(dict, self.connection.execute(f"SELECT * FROM {table}")):
                for flag in ("is_open", "jain_friendly"):
                    if flag in row:
                        row[flag] = bool(row[flag])
                if "allergens" in row:
                    row["allergens"] = set(json.loads(row["allergens"]))
                    source = expected[row["id"]]
                    source["allergens"] = set(filter(None, source["allergens"].split(";")))
                stored[row["id"]] = {key: value if isinstance(value, set) else str(value)
                                     for key, value in row.items()}
            self.assertEqual(stored, expected)

        before = snapshot(self.connection)
        again = seed.seed_catalogue(self.connection, *seed.load_catalogue(DATASET))
        self.assertEqual(again["restaurants"], {"inserted": 0, "updated": 0, "unchanged": 120})
        self.assertEqual(again["dishes"], {"inserted": 0, "updated": 0, "unchanged": 3000})
        self.assertEqual(snapshot(self.connection), before)

    def test_data_01_inventory(self):
        """DATA-01: exact IDs, menu sizes and opening counts."""
        restaurants, dishes = snapshot(self.connection)
        self.assertEqual([row[0] for row in restaurants], [f"R{n:03d}" for n in range(1, 121)])
        self.assertEqual([row[0] for row in dishes], [f"D{n:04d}" for n in range(1, 3001)])
        self.assertEqual(set(Counter(row[1] for row in dishes).values()), {25})
        opened = Counter(row[0] for row in self.connection.execute("SELECT is_open FROM restaurants"))
        self.assertEqual(opened, {1: 111, 0: 9})
        orphans = "SELECT id FROM dishes WHERE restaurant_id NOT IN (SELECT id FROM restaurants)"
        self.assertEqual(self.connection.execute(orphans).fetchall(), [])

    def test_data_02_preserves_variants_zero_and_tags(self):
        """DATA-02: same-name dishes stay distinct and spice zero survives."""
        rows = {row["id"]: row for row in self.connection.execute(
            "SELECT * FROM dishes WHERE id IN ('D0003', 'D0004', 'D0153')")}
        self.assertEqual(rows["D0153"]["spice_level"], 0)
        self.assertEqual(rows["D0003"]["name"], rows["D0004"]["name"])
        self.assertEqual((rows["D0003"]["price"], rows["D0003"]["prep_minutes"]), (343, 10))
        self.assertEqual((rows["D0004"]["price"], rows["D0004"]["prep_minutes"]), (286, 18))
        self.assertEqual(set(json.loads(rows["D0003"]["allergens"])), {"gluten", "tree_nut"})

    def test_data_03_rejects_incomplete_copies(self):
        """DATA-03: a valid but partial or rearranged copy is not a complete seed."""
        restaurants, dishes = read_json("restaurants.json"), read_json("dishes.json")
        moved = copy.deepcopy(dishes)
        moved[0]["restaurant_id"] = "R002"
        cases = {"exactly D0001": (restaurants, dishes[:-1]),
                 "exactly R001": (restaurants + [{**restaurants[0], "id": "R121"}], dishes),
                 "25 per restaurant": (restaurants, moved)}
        for message, (venues, menu) in cases.items():
            with self.subTest(message), tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "restaurants.json").write_text(json.dumps(venues), encoding="utf-8")
                (Path(folder) / "dishes.json").write_text(json.dumps(menu), encoding="utf-8")
                with self.assertRaisesRegex(seed.CatalogueError, message):
                    seed.load_catalogue(folder)

    def test_data_04_matrix_matches_intents(self):
        """DATA-04: the planning matrix repeats the supplied profiles exactly."""
        intents = {row["id"]: row for row in read_json("intents.json")}
        with (ROOT / "tests" / "intent-matrix.csv").open(encoding="utf-8", newline="") as file:
            matrix = list(csv.DictReader(file))
        self.assertEqual(sorted(int(row["intent_id"]) for row in matrix), list(range(1, 41)))
        self.assertEqual(set(intents), set(range(1, 41)))
        self.assertEqual(len({row["text"] for row in intents.values()}), 13)
        self.assertEqual(len({key for row in intents.values() for key in row["expect"]}), 8)
        families = {}
        for row in matrix:
            source = intents[int(row["intent_id"])]
            profile, expect = source["profile"], source["expect"]
            with self.subTest(row["intent_id"]):
                self.assertEqual((row["city"], row["diet"]), (profile["city"], profile["diet"]))
                self.assertEqual(list(filter(None, row["allergen"].split("|"))), profile["allergens"])
                self.assertEqual(row["source_budget_inr"], str(profile.get("budget", "")))
                self.assertEqual(set(row["expect_keys"].split("|")), set(expect))
                self.assertEqual(row["max_total_inr"], str(expect.get("max_total", "")))
            families.setdefault(row["family"], set()).add(source["text"])
        self.assertEqual(len(families), 13)
        self.assertTrue(all(len(texts) == 1 for texts in families.values()))


class CorruptData(unittest.TestCase):
    """DATA-03 with fictional records, so it always runs."""

    def setUp(self):
        self.connection = seed.open_database(new_database(self, memory=True))
        self.addCleanup(self.connection.close)
        self.restaurants, self.dishes = small_catalogue()
        seed.seed_catalogue(self.connection, self.restaurants, self.dishes)
        self.before = snapshot(self.connection)

    def assert_rejected(self, message):
        """Require the expected error and an unchanged database."""
        with self.assertRaisesRegex(seed.CatalogueError, message):
            seed.seed_catalogue(self.connection, self.restaurants, self.dishes)
        self.assertEqual(snapshot(self.connection), self.before)

    def test_invalid_fields(self):
        """Every malformed value is rejected before any write."""
        cases = [("restaurants", field, value) for field, value in [
            ("lat", 91), ("lng", -181), ("lat", float("nan")), ("lat", "18.5"), ("lat", True),
            ("city", "Goa"), ("is_open", 1), ("is_open", "False"), ("price_band", 0), ("id", " ")]]
        cases += [("dishes", field, value) for field, value in [
            ("price", -1), ("price", 0), ("price", 90.5), ("price", True), ("spice_level", 6),
            ("spice_level", None), ("prep_minutes", 0), ("jain_friendly", 1), ("veg_type", "vegan"),
            ("veg_type", []), ("allergens", None), ("allergens", "peanut"),
            ("allergens", ["peanuts"]), ("allergens", ["peanut", "peanut"]), ("allergens", [["egg"]])]]
        for kind, field, value in cases:
            with self.subTest(kind=kind, field=field, value=value):
                self.restaurants, self.dishes = small_catalogue()
                getattr(self, kind)[0][field] = value
                self.assert_rejected(rf"{kind}\[0\]: invalid {field}")

    def test_missing_and_unexpected_fields(self):
        """Absent metadata is an error for every field, never a safe default."""
        for kind, fields in (("restaurants", seed.RESTAURANT_FIELDS), ("dishes", seed.DISH_FIELDS)):
            for field in fields:
                with self.subTest(kind=kind, field=field):
                    self.restaurants, self.dishes = small_catalogue()
                    del getattr(self, kind)[0][field]
                    self.assert_rejected(rf"{kind}\[0\]: missing {field}")
        self.restaurants, self.dishes = small_catalogue()
        self.dishes[0]["allergen"] = ["egg"]
        self.assert_rejected("unexpected field")

    def test_identity_and_relationships(self):
        """Duplicates, orphans and contradictory safety metadata are rejected."""
        changes = {"duplicate id": {"id": "D2"}, "unknown restaurant_id": {"restaurant_id": "R9"},
                   "jain_friendly contradicts": {"veg_type": "nonveg"},
                   "allergens contradict": {"allergens": ["shellfish"]}}
        for message, change in changes.items():
            with self.subTest(message):
                self.restaurants, self.dishes = small_catalogue()
                self.dishes[0].update(change)
                self.assert_rejected(message)
        self.restaurants, self.dishes = small_catalogue()
        self.dishes[0].update(veg_type="egg", jain_friendly=False)
        self.assert_rejected("allergens contradict")

    def test_missing_source_row_is_not_deleted(self):
        """A smaller valid catalogue cannot silently shrink the database."""
        self.dishes.pop()
        self.assert_rejected("missing from the source")

    def test_failed_write_rolls_back_everything(self):
        """A database failure part way through leaves the previous catalogue intact."""
        break_writes(self.connection, "BEFORE UPDATE ON dishes WHEN (new.id = 'D2')")
        self.restaurants[0]["rating"] = 1.0
        for dish in self.dishes:
            dish["price"] = 500
        with self.assertRaisesRegex(sqlite3.Error, "simulated"):
            seed.seed_catalogue(self.connection, self.restaurants, self.dishes)
        self.assertFalse(self.connection.in_transaction)
        self.assertEqual(snapshot(self.connection), self.before)

    def test_reseed_restores_drift(self):
        """A locally altered price returns to the source value."""
        with transaction(self.connection):
            self.connection.execute("UPDATE dishes SET price = 1 WHERE id = 'D1'")
        report = seed.seed_catalogue(self.connection, self.restaurants, self.dishes)
        self.assertEqual(report["dishes"], {"inserted": 0, "updated": 1, "unchanged": 1})
        self.assertEqual(snapshot(self.connection), self.before)

    def test_unreadable_files_and_repeated_keys(self):
        """Broken JSON fails, including a repeated key that could hide an allergen."""
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "restaurants.json").write_text("[", encoding="utf-8")
            (Path(folder) / "dishes.json").write_text(
                '[{"allergens": ["peanut"], "allergens": []}]', encoding="utf-8")
            with self.assertRaises(seed.CatalogueError) as caught:
                seed.load_catalogue(folder)
        self.assertEqual(caught.exception.problems,
                         ["restaurants.json: invalid JSON", "dishes.json: invalid JSON"])

    def test_command_reports_failure(self):
        """The command returns a failure code and creates no database."""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "new.db"
            with contextlib.redirect_stderr(io.StringIO()) as output:
                code = seed.main(["--dataset", folder, "--database", str(target)])
            self.assertEqual(code, 1)
            self.assertIn("Seed failed", output.getvalue())
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
