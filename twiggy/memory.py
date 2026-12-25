"""Remember what a user ordered before.

Only the choice of dishes comes from the past. Prices, allergens, opening status
and the user's limits are always read again, so an old order grants nothing.
"""
import json
from datetime import datetime, timezone

from twiggy.accounts import get_profile
from twiggy.cart import _dishes
from twiggy.eligibility import combine_restrictions, dish_conflicts
from twiggy.search import _check_name, _name_matches

READ_ORDERS = 50
SHOWN_ORDERS = 5


def past_orders(connection, user_id, *, restaurant_name=None, diet=None, allergens=()):
    """List a user's own past orders, the most frequent first, as they stand today.

    Orders with the same dishes from the same restaurant count as one entry. It
    has the quantities of the latest of them. Cancelled orders are left out.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    restaurant_name : str or None, optional
        Words in the restaurant's name, as in :func:`twiggy.search.search_restaurants`.
    diet, allergens : optional
        Extra limits, as in :func:`twiggy.eligibility.combine_restrictions`.

    Returns
    -------
    dict
        ``orders`` holds at most five entries, and ``total_orders`` counts all of
        them. Each has ``restaurant``, ``dishes`` with today's facts,
        ``times_ordered``, ``last_ordered``, ``last_total`` and ``total_now``.
        ``is_latest`` marks the newest order, which is always among them.
        ``can_order`` is False if anything in ``problems`` stands in the way.
        There is no delivery address. Nothing is changed.

    Raises
    ------
    twiggy.accounts.AccountError
        If an extra diet or allergen is unknown.
    twiggy.search.SearchError
        If the restaurant name has no letters or numbers.

    Notes
    -----
    The last 50 orders that were not cancelled are read. An entry is only a
    suggestion. :func:`twiggy.cart.edit_cart` checks each dish again.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile, replace_profile
    >>> from twiggy.approval import preview_order
    >>> from twiggy.cart import edit_cart
    >>> from twiggy.database import open_database
    >>> from twiggy.memory import past_orders
    >>> from twiggy.orders import place_order
    >>> from twiggy.seed import seed_catalogue
    >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
    ...          "description": "", "lat": 18.5, "lng": 73.8, "rating": 4.0,
    ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    >>> dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
    ...         "jain_friendly": False, "spice_level": 0, "allergens": ["peanut"],
    ...         "price": 90, "prep_minutes": 10, "rating": 4.2}
    >>> connection = open_database(":memory:")
    >>> _ = seed_catalogue(connection, [venue], [dish])
    >>> user = create_user(connection, normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> past_orders(connection, user)["orders"]
    []
    >>> for _ in range(2):
    ...     cart = edit_cart(connection, user, "D1")
    ...     placed = place_order(connection, user, preview_order(connection, user)["confirmation_id"])
    >>> usual = past_orders(connection, user, restaurant_name="demo")["orders"][0]
    >>> usual["dishes"][0]["name"], usual["times_ordered"], usual["can_order"]
    ('Poha', 2, True)
    >>> replace_profile(connection, user, normalize_profile(diet="veg", allergens=["peanut"], city="Pune"))
    >>> past_orders(connection, user)["orders"][0]["problems"]
    ['Poha is not allowed for this user (allergen: peanut)']
    >>> connection.close()
    """
    _check_name("restaurant_name", restaurant_name)
    profile = get_profile(connection, user_id)
    limits = combine_restrictions(profile, diet=diet, allergens=allergens)
    groups = {}
    for row in connection.execute(
            "SELECT placed_at, facts FROM orders WHERE user_id = ? AND cancelled_at IS NULL "
            "ORDER BY placed_at DESC, rowid DESC LIMIT ?", (user_id, READ_ORDERS)).fetchall():
        facts = json.loads(row["facts"])
        key = facts["restaurant"]["id"], frozenset(line["dish_id"] for line in facts["lines"])
        # The newest order comes first, so it gives the quantities.
        groups.setdefault(key, {"placed_at": row["placed_at"], "facts": facts, "times": 0})["times"] += 1
    newest_first = [entry for entry in (_today(connection, group, profile, limits) for group in groups.values())
                    if _name_matches(entry["restaurant"]["name"], restaurant_name or "")]
    # Sorting keeps the order of equals, so the newer one stays first.
    shown = sorted(newest_first, key=lambda entry: -entry["times_ordered"])[:SHOWN_ORDERS]
    # Two orders on one day look alike by date, so say which is the latest, and never leave it out.
    if newest_first and newest_first[0] not in shown:
        shown[-1] = newest_first[0]
    for entry in shown:
        entry["is_latest"] = entry is newest_first[0]
    return {"orders": shown, "total_orders": len(newest_first), **limits}


def _today(connection, group, profile, limits):
    """Describe one past order with today's facts, and say what stands in its way."""
    facts, venue = group["facts"], dict(group["facts"]["restaurant"])
    found = _dishes(connection, [line["dish_id"] for line in facts["lines"]])
    dishes, problems = [], []
    for line in facts["lines"]:
        dish = found.get(line["dish_id"])
        if dish is None or dish["restaurant_id"] != venue["id"]:
            problems.append(f"{line['name']} is no longer on the menu")
            continue
        blocked = dish_conflicts(dish, limits)
        if blocked:
            problems.append(f"{dish['name']} is not allowed for this user ({', '.join(blocked)})")
        dishes.append({"dish_id": dish["id"], "name": dish["name"], "spice_level": dish["spice_level"],
                       "allergens": dish["allergens"], "price": dish["price"], "quantity": line["quantity"],
                       "allowed": not blocked})
        venue.update(name=dish["restaurant"], city=dish["city"])
        if not dish["is_open"]:
            closed = f"{dish['restaurant']} is closed"
            problems += [closed] if closed not in problems else []
    if venue["city"] != profile["city"]:
        problems.append(f"The restaurant is in {venue['city']}, but delivery is to {profile['city']}")
    return {"restaurant": venue, "dishes": dishes, "times_ordered": group["times"],
            "last_ordered": datetime.fromtimestamp(group["placed_at"], timezone.utc).date().isoformat(),
            "last_total": facts["total"], "total_now": sum(dish["price"] * dish["quantity"] for dish in dishes),
            "can_order": not problems, "problems": problems}
