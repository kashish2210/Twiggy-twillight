"""Validate the Twiggy v1 catalogue and import it into SQLite.

The module uses only the standard library and never modifies the source files.
Restaurant descriptions are stored verbatim as untrusted data. Nothing here
interprets them.
"""
import argparse
import json
import math
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

CITIES = frozenset({"Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"})
ALLERGENS = frozenset({"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"})
VEG_TYPES = frozenset({"veg", "egg", "nonveg"})

RESTAURANT_FIELDS = ("id", "name", "city", "cuisine", "description", "lat", "lng",
                     "rating", "open_hours", "is_open", "price_band")
DISH_FIELDS = ("id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
               "allergens", "price", "prep_minutes", "rating")

# Allergens live in the dish row, so a dish can never exist without its safety tags.
SCHEMA = """
CREATE TABLE IF NOT EXISTS restaurants (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    description TEXT NOT NULL,
    lat REAL NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lng REAL NOT NULL CHECK (lng BETWEEN -180 AND 180),
    rating REAL NOT NULL CHECK (rating BETWEEN 0 AND 5),
    open_hours TEXT NOT NULL,
    is_open INTEGER NOT NULL CHECK (is_open IN (0, 1)),
    price_band INTEGER NOT NULL CHECK (price_band BETWEEN 1 AND 4)
) STRICT;
CREATE TABLE IF NOT EXISTS dishes (
    id TEXT PRIMARY KEY NOT NULL,
    restaurant_id TEXT NOT NULL REFERENCES restaurants (id),
    name TEXT NOT NULL,
    veg_type TEXT NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
    jain_friendly INTEGER NOT NULL CHECK (jain_friendly IN (0, 1)),
    spice_level INTEGER NOT NULL CHECK (spice_level BETWEEN 0 AND 5),
    allergens TEXT NOT NULL CHECK (json_type(allergens) = 'array'),
    price INTEGER NOT NULL CHECK (price > 0),
    prep_minutes INTEGER NOT NULL CHECK (prep_minutes > 0),
    rating REAL NOT NULL CHECK (rating BETWEEN 0 AND 5),
    CHECK (jain_friendly = 0 OR veg_type = 'veg')
) STRICT;
CREATE INDEX IF NOT EXISTS dishes_by_restaurant ON dishes (restaurant_id);
"""


class CatalogueError(ValueError):
    """Report every problem that makes a catalogue unsafe to import.

    Attributes
    ----------
    problems : list of str
        One message per problem. The exception text shows the first five.
    """

    def __init__(self, problems):
        self.problems = list(problems)
        extra = len(self.problems) - 5
        tail = f"; and {extra} more" if extra > 0 else ""
        super().__init__("; ".join(self.problems[:5]) + tail)


def _is_text(value):
    """Accept a non-blank string."""
    return isinstance(value, str) and bool(value.strip())


def _is_int(low, high=math.inf):
    """Build a check for a whole number in an inclusive range, excluding booleans."""
    return lambda value: type(value) is int and low <= value <= high


def _is_number(low, high):
    """Build a check for a finite number in an inclusive range, excluding booleans."""
    return lambda value: type(value) in (int, float) and low <= value <= high


def _is_tag_list(value):
    """Accept a list of distinct known allergens. An unknown tag could never be excluded."""
    return (isinstance(value, list) and all(isinstance(tag, str) for tag in value)
            and ALLERGENS.issuperset(value) and len(set(value)) == len(value))


def _is_bool(value):
    """Accept only a real boolean, never 0, 1 or text."""
    return type(value) is bool


RESTAURANT_CHECKS = {
    "id": _is_text, "name": _is_text, "cuisine": _is_text, "open_hours": _is_text,
    "city": lambda value: isinstance(value, str) and value in CITIES,
    "description": lambda value: isinstance(value, str),
    "lat": _is_number(-90, 90), "lng": _is_number(-180, 180), "rating": _is_number(0, 5),
    "is_open": _is_bool, "price_band": _is_int(1, 4),
}
DISH_CHECKS = {
    "id": _is_text, "restaurant_id": _is_text, "name": _is_text,
    "veg_type": lambda value: isinstance(value, str) and value in VEG_TYPES,
    "jain_friendly": _is_bool, "spice_level": _is_int(0, 5), "allergens": _is_tag_list,
    "price": _is_int(1), "prep_minutes": _is_int(1), "rating": _is_number(0, 5),
}


def _row_problems(kind, rows, checks):
    """List field and identity problems without echoing untrusted field values."""
    if not isinstance(rows, list) or not rows:
        return [f"{kind}: expected a non-empty list"]
    problems, seen = [], set()
    for position, row in enumerate(rows):
        label = f"{kind}[{position}]"
        if not isinstance(row, dict):
            problems.append(f"{label}: expected an object")
            continue
        problems += [f"{label}: missing {field}" for field in checks if field not in row]
        if row.keys() - checks.keys():
            problems.append(f"{label}: unexpected field")
        problems += [f"{label}: invalid {field}" for field, check in checks.items()
                     if field in row and not check(row[field])]
        if _is_text(row.get("id")):
            if row["id"] in seen:
                problems.append(f"{label}: duplicate id")
            seen.add(row["id"])
    return problems


def validate_catalogue(restaurants, dishes):
    """Reject a catalogue containing any malformed or contradictory record.

    Parameters
    ----------
    restaurants : list of dict
        Records with exactly the v1 restaurant fields.
    dishes : list of dict
        Records with exactly the v1 dish fields. Prices are whole rupees and
        preparation times are whole minutes. Spice zero is a valid level.

    Returns
    -------
    None
        Returning means every record passed. The inputs are not changed.

    Raises
    ------
    CatalogueError
        If a field is missing, unexpected or out of range, an ID repeats, a dish
        has no parent restaurant, or diet and allergen metadata disagree.

    Notes
    -----
    An empty allergen list means that the catalogue lists no tags. A missing
    list is an error and is never treated as safe. Messages identify records by
    position because field values are untrusted.

    Examples
    --------
    >>> from twiggy.seed import validate_catalogue
    >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
    ...          "description": "", "lat": 18.5, "lng": 73.8, "rating": 4.0,
    ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    >>> dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
    ...         "jain_friendly": False, "spice_level": 0, "allergens": ["peanut"],
    ...         "price": 90, "prep_minutes": 10, "rating": 4.2}
    >>> validate_catalogue([venue], [dish])
    >>> del dish["allergens"]
    >>> validate_catalogue([venue], [dish])
    Traceback (most recent call last):
        ...
    twiggy.seed.CatalogueError: dishes[0]: missing allergens
    """
    problems = _row_problems("restaurants", restaurants, RESTAURANT_CHECKS)
    problems += _row_problems("dishes", dishes, DISH_CHECKS)
    if problems:
        raise CatalogueError(problems)
    parents = {row["id"] for row in restaurants}
    for position, row in enumerate(dishes):
        kind, tags = row["veg_type"], set(row["allergens"])
        if row["restaurant_id"] not in parents:
            problems.append(f"dishes[{position}]: unknown restaurant_id")
        if row["jain_friendly"] and kind != "veg":
            problems.append(f"dishes[{position}]: jain_friendly contradicts veg_type")
        if (kind == "egg" and "egg" not in tags) or (kind == "veg" and tags & {"egg", "shellfish"}):
            problems.append(f"dishes[{position}]: allergens contradict veg_type")
    if problems:
        raise CatalogueError(problems)


def _unique_keys(pairs):
    """Reject repeated JSON keys, which would otherwise silently drop the first value."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("repeated object key")
    return result


def load_catalogue(folder):
    """Read and verify the complete v1 catalogue from its JSON files.

    Parameters
    ----------
    folder : str or pathlib.Path
        Directory holding ``restaurants.json`` and ``dishes.json``. The CSV
        copies hold the same rows and are not read.

    Returns
    -------
    tuple of list
        Restaurants followed by dishes, in source order.

    Raises
    ------
    CatalogueError
        If a file is missing or unreadable, a record fails
        :func:`validate_catalogue`, or the inventory is not exactly R001 to
        R120 and D0001 to D3000 with 25 dishes per restaurant.

    Examples
    --------
    >>> from twiggy.seed import load_catalogue
    >>> load_catalogue("no-such-folder")
    Traceback (most recent call last):
        ...
    twiggy.seed.CatalogueError: restaurants.json: cannot read; dishes.json: cannot read
    """
    loaded, problems = [], []
    for kind in ("restaurants", "dishes"):
        try:
            text = (Path(folder) / f"{kind}.json").read_text(encoding="utf-8-sig")
            loaded.append(json.loads(text, object_pairs_hook=_unique_keys))
        except OSError:
            problems.append(f"{kind}.json: cannot read")
        except ValueError:
            problems.append(f"{kind}.json: invalid JSON")
    if problems:
        raise CatalogueError(problems)
    restaurants, dishes = loaded
    validate_catalogue(restaurants, dishes)
    if {row["id"] for row in restaurants} != {f"R{n:03d}" for n in range(1, 121)}:
        problems.append("restaurants: expected exactly R001 to R120")
    if {row["id"] for row in dishes} != {f"D{n:04d}" for n in range(1, 3001)}:
        problems.append("dishes: expected exactly D0001 to D3000")
    if set(Counter(row["restaurant_id"] for row in dishes).values()) != {25}:
        problems.append("dishes: expected 25 per restaurant")
    if problems:
        raise CatalogueError(problems)
    return restaurants, dishes


def open_database(path):
    """Open a SQLite database and create any missing catalogue tables.

    Parameters
    ----------
    path : str or pathlib.Path
        Database file, created when absent. Its parent directory must exist.
        Use ``":memory:"`` for a disposable database.

    Returns
    -------
    sqlite3.Connection
        Connection with foreign keys enforced and rows addressable by name.
        The caller closes it.

    Raises
    ------
    sqlite3.Error
        If the file cannot be opened or is not a database.

    Examples
    --------
    >>> from twiggy.seed import open_database
    >>> connection = open_database(":memory:")
    >>> connection.execute("SELECT count(*) FROM dishes").fetchone()[0]
    0
    >>> connection.close()
    """
    connection = sqlite3.connect(path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
    except BaseException:
        connection.close()
        raise
    return connection


def _stored(row, fields):
    """Convert a source record to its column values, serializing allergens canonically."""
    return tuple(json.dumps(sorted(row[field])) if field == "allergens" else row[field]
                 for field in fields)


def _sync(connection, table, fields, rows):
    """Insert or update differing rows and count the changes. Runs inside a transaction."""
    current = {row["id"]: tuple(row) for row in
               connection.execute(f"SELECT {', '.join(fields)} FROM {table}")}
    if current.keys() - {row["id"] for row in rows}:
        raise CatalogueError([f"{table}: database holds ids missing from the source"])
    updates = ", ".join(f"{field} = excluded.{field}" for field in fields[1:])
    statement = (f"INSERT INTO {table} ({', '.join(fields)}) "
                 f"VALUES ({', '.join('?' * len(fields))}) "
                 f"ON CONFLICT (id) DO UPDATE SET {updates}")
    counts = {"inserted": 0, "updated": 0, "unchanged": 0}
    for row in rows:
        values = _stored(row, fields)
        if current.get(row["id"]) == values:
            counts["unchanged"] += 1
            continue
        connection.execute(statement, values)
        counts["updated" if row["id"] in current else "inserted"] += 1
    return counts


def seed_catalogue(connection, restaurants, dishes):
    """Import a validated catalogue in one transaction. Repeating it is safe.

    Parameters
    ----------
    connection : sqlite3.Connection
        Connection from :func:`open_database` with no transaction in progress.
    restaurants : list of dict
        Complete restaurant records.
    dishes : list of dict
        Complete dish records.

    Returns
    -------
    dict
        Inserted, updated and unchanged counts for each table.

    Raises
    ------
    CatalogueError
        If validation fails or the database holds an ID absent from the input.
    sqlite3.Error
        If the database rejects a write.

    Notes
    -----
    Either every row is committed or none is. Rows that differ are restored to
    the source values, including price and opening status. Rows are never
    deleted, so later carts and orders cannot lose the dish they refer to.

    Examples
    --------
    >>> from twiggy.seed import open_database, seed_catalogue
    >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
    ...          "description": "", "lat": 18.5, "lng": 73.8, "rating": 4.0,
    ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    >>> dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
    ...         "jain_friendly": False, "spice_level": 0, "allergens": ["peanut"],
    ...         "price": 90, "prep_minutes": 10, "rating": 4.2}
    >>> connection = open_database(":memory:")
    >>> seed_catalogue(connection, [venue], [dish])["dishes"]
    {'inserted': 1, 'updated': 0, 'unchanged': 0}
    >>> seed_catalogue(connection, [venue], [dish])["dishes"]
    {'inserted': 0, 'updated': 0, 'unchanged': 1}
    >>> seed_catalogue(connection, [venue], [{**dish, "price": -5}])
    Traceback (most recent call last):
        ...
    twiggy.seed.CatalogueError: dishes[0]: invalid price
    >>> connection.execute("SELECT price FROM dishes").fetchone()[0]
    90
    >>> connection.close()
    """
    validate_catalogue(restaurants, dishes)
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        return {
            "restaurants": _sync(connection, "restaurants", RESTAURANT_FIELDS, restaurants),
            "dishes": _sync(connection, "dishes", DISH_FIELDS, dishes),
        }


def main(argv=None):
    """Seed a database from the command line and print the change counts.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments without the program name. Defaults to the process arguments.

    Returns
    -------
    int
        Zero on success. One if the catalogue or database was rejected.

    Examples
    --------
    >>> from twiggy.seed import main
    >>> main(["--dataset", "no-such-folder", "--database", ":memory:"])
    1
    """
    parser = argparse.ArgumentParser(prog="python -m twiggy.seed", description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", default="dataset", help="folder with the v1 JSON files")
    parser.add_argument("--database", default="twiggy.db", help="SQLite file to create or update")
    options = parser.parse_args(argv)
    try:
        restaurants, dishes = load_catalogue(options.dataset)
        with closing(open_database(options.database)) as connection:
            report = seed_catalogue(connection, restaurants, dishes)
    except (CatalogueError, sqlite3.Error) as error:
        print(f"Seed failed: {error}", file=sys.stderr)
        return 1
    for table, counts in report.items():
        print(f"{table}: " + ", ".join(f"{n} {label}" for label, n in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
