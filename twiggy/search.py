"""Find open restaurants with dishes that satisfy every filter at once."""
import json
import math
import re

from twiggy.accounts import MAX_BUDGET
from twiggy.eligibility import dish_conflicts

EARTH_RADIUS_KM = 6371
TRAVEL_KMH = 20

# Lower keys come first. IDs break ties, so equal results keep one stable order.
DISH_ORDER = {
    "rating": lambda dish: (-dish["rating"], dish["eta_minutes"], dish["price"], dish["id"]),
    "price": lambda dish: (dish["price"], -dish["rating"], dish["eta_minutes"], dish["id"]),
    "eta": lambda dish: (dish["eta_minutes"], -dish["rating"], dish["price"], dish["id"]),
}


class SearchError(ValueError):
    """Reject a filter that cannot be applied. The message is safe to show."""


def travel_minutes(start, end):
    """Estimate travel time between two points.

    Parameters
    ----------
    start, end : tuple of float
        Latitude and longitude in degrees.

    Returns
    -------
    int
        Whole minutes, rounded up, for the straight-line distance at 20 km/h.

    Notes
    -----
    The challenge gives no travel speed. This is a fixed project assumption and
    ignores roads and traffic.

    Examples
    --------
    >>> from twiggy.search import travel_minutes
    >>> travel_minutes((12.0, 77.0), (12.0, 77.0))
    0
    >>> travel_minutes((12.0, 77.0), (13.0, 77.0))
    334
    """
    lat1, lng1, lat2, lng2 = map(math.radians, (*start, *end))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    kilometres = 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1, a)))
    return math.ceil(kilometres / TRAVEL_KMH * 60)


def _words(text):
    """Split text into lower-case words, dropping a possessive ending."""
    return re.findall(r"\w+", re.sub(r"['’]s\b", "", text.casefold()))


def _check_name(field, text):
    """Refuse a name of only symbols or emoji. Ignoring it would find everything."""
    if text and text.strip() and not _words(text):
        raise SearchError(f"{field}: use letters or numbers from the name")


def _name_matches(name, wanted):
    """Match every wanted word to the start of a word in the name.

    Numbers must match exactly, so "Spice House 7" never finds "Spice House 77".
    A plural such as "biryanis" also finds the singular.
    """
    words = _words(name)
    return all(
        want in words if want.isdigit() else
        any(word.startswith(want.removesuffix("s") if len(want) > 3 else want) for word in words)
        for want in _words(wanted))


def search_restaurants(connection, profile, restrictions, *, cuisine=None, dish_name=None,
                       restaurant_name=None, max_price=None, min_rating=0, min_spice=0,
                       max_spice=5, max_eta_minutes=None, sort_by="rating", page=1, page_size=5):
    """Find restaurants in the user's city with at least one matching dish.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    profile : dict
        Result of :func:`twiggy.accounts.get_profile`. Supplies the city,
        delivery point and saved budget.
    restrictions : dict
        Result of :func:`twiggy.eligibility.combine_restrictions`.
    cuisine : str or None, optional
        Restaurant cuisine, ignoring letter case.
    dish_name, restaurant_name : str or None, optional
        Words that must all appear in the name. Numbers must match exactly. A
        blank name is no filter, but a name of only symbols is refused.
    max_price : int or None, optional
        Highest price for one serving in rupees, inclusive. Omit to use the
        saved budget. A number above ₹10,000,000 counts as ₹10,000,000.
    min_rating : float, optional
        Lowest restaurant rating, inclusive.
    min_spice, max_spice : int, optional
        Inclusive spice range from 0 to 5.
    max_eta_minutes : int or None, optional
        Longest preparation plus travel time in minutes, inclusive.
    sort_by : str, optional
        ``rating``, ``price`` or ``eta``. Restaurants follow their rating, or
        their cheapest or fastest matching dish.
    page, page_size : int, optional
        One-based page of restaurants. Sorting always happens before paging.

    Returns
    -------
    dict
        ``restaurants`` on this page with their matching ``dishes``, totals for
        all pages, ``next_page`` or None, ``closed_matches`` that would match if
        open, and the ``max_price`` used with its ``price_limit_source``.

    Raises
    ------
    SearchError
        If the cuisine is unknown, the spice range is reversed or a name has no
        letters or numbers.

    Notes
    -----
    Every filter must hold for the same dish. An empty result is returned as it
    is. No filter is relaxed. Names are compared but never interpreted, and
    restaurant descriptions are not read.

    Examples
    --------
    >>> from twiggy.database import open_database
    >>> from twiggy.search import search_restaurants
    >>> from twiggy.seed import seed_catalogue
    >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
    ...          "description": "", "lat": 18.5, "lng": 73.8, "rating": 4.0,
    ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    >>> dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
    ...         "jain_friendly": False, "spice_level": 0, "allergens": ["peanut"],
    ...         "price": 90, "prep_minutes": 10, "rating": 4.2}
    >>> connection = open_database(":memory:")
    >>> _ = seed_catalogue(connection, [venue], [dish])
    >>> user = {"city": "Pune", "lat": 18.5, "lng": 73.8, "budget": 500}
    >>> limits = {"diets": ["veg"], "allergens": []}
    >>> found = search_restaurants(connection, user, limits, max_price=90)
    >>> found["restaurants"][0]["dishes"][0]["eta_minutes"]
    10
    >>> search_restaurants(connection, user, limits, max_price=89)["total_dishes"]
    0
    >>> connection.close()
    """
    if min_spice > max_spice:
        raise SearchError("min_spice cannot be above max_spice")
    _check_name("dish_name", dish_name)
    _check_name("restaurant_name", restaurant_name)
    if cuisine is not None:
        known = [row[0] for row in connection.execute(
            "SELECT DISTINCT cuisine FROM restaurants ORDER BY cuisine")]
        cuisine = next((name for name in known if name.casefold() == cuisine.strip().casefold()), None)
        if cuisine is None:
            raise SearchError("cuisine: use " + ", ".join(known))
    # A database cannot compare numbers of any size, and no dish costs more than this.
    price_limit = profile["budget"] if max_price is None else min(max_price, MAX_BUDGET)
    here = profile["lat"], profile["lng"]

    matches = []
    for venue in map(dict, connection.execute(
            "SELECT id, name, city, cuisine, rating, open_hours, is_open, price_band, lat, lng "
            "FROM restaurants WHERE city = ? AND rating >= ?", (profile["city"], min_rating)).fetchall()):
        if cuisine is not None and venue["cuisine"] != cuisine:
            continue
        if not _name_matches(venue["name"], restaurant_name or ""):
            continue
        travel = travel_minutes((venue.pop("lat"), venue.pop("lng")), here)
        dishes = []
        for dish in map(dict, connection.execute(
                "SELECT id, name, veg_type, jain_friendly, spice_level, allergens, price, "
                "prep_minutes, rating FROM dishes WHERE restaurant_id = ? AND price <= ? "
                "AND spice_level BETWEEN ? AND ?",
                (venue["id"], price_limit, min_spice, max_spice))):
            dish["allergens"] = json.loads(dish["allergens"])
            dish["jain_friendly"] = bool(dish["jain_friendly"])
            dish["eta_minutes"] = dish["prep_minutes"] + travel
            if ((max_eta_minutes is None or dish["eta_minutes"] <= max_eta_minutes)
                    and _name_matches(dish["name"], dish_name or "")
                    and not dish_conflicts(dish, restrictions)):
                dishes.append(dish)
        if dishes:
            matches.append({**venue, "is_open": bool(venue["is_open"]), "travel_minutes": travel,
                            "dishes": sorted(dishes, key=DISH_ORDER[sort_by])})

    first = {"rating": lambda venue: -venue["rating"],
             "price": lambda venue: venue["dishes"][0]["price"],
             "eta": lambda venue: venue["dishes"][0]["eta_minutes"]}[sort_by]
    matches.sort(key=lambda venue: (first(venue), -venue["rating"], venue["travel_minutes"], venue["id"]))
    opened = [venue for venue in matches if venue["is_open"]]
    end = page * page_size
    return {
        "restaurants": opened[end - page_size:end],
        "total_restaurants": len(opened),
        "total_dishes": sum(len(venue["dishes"]) for venue in opened),
        "next_page": page + 1 if end < len(opened) else None,
        "closed_matches": [{"id": venue["id"], "name": venue["name"]}
                           for venue in matches if not venue["is_open"]],
        "city": profile["city"],
        "max_price": price_limit,
        "price_limit_source": "saved budget" if max_price is None else "request",
    }
