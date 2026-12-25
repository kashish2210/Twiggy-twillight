"""Keep one safe cart per user.

Every edit is checked and written in a single transaction. A refused edit leaves
the cart exactly as it was. Prices always come from the catalogue.
"""
import json

from twiggy.accounts import MAX_BUDGET, get_profile, normalize_allergens
from twiggy.database import transaction
from twiggy.eligibility import combine_restrictions, dish_conflicts
from twiggy.search import travel_minutes

MAX_QUANTITY = 50


class CartError(ValueError):
    """Refuse a cart edit. The message is safe to show and nothing was changed."""


def _load(connection, user_id):
    """Read the stored request limits and quantities, or an empty cart."""
    row = connection.execute("SELECT diets, allergens, max_total FROM carts WHERE user_id = ?",
                             (user_id,)).fetchone()
    limits = {"diets": json.loads(row["diets"]), "allergens": json.loads(row["allergens"]),
              "max_total": row["max_total"]} if row else {
              "diets": [], "allergens": [], "max_total": None}
    quantities = {item["dish_id"]: item["quantity"] for item in connection.execute(
        "SELECT dish_id, quantity FROM cart_items WHERE user_id = ? ORDER BY position", (user_id,))}
    return limits, quantities


def _dishes(connection, dish_ids):
    """Read current catalogue facts for dishes, with their restaurant's facts."""
    found = {}
    for dish_id in dish_ids:
        row = connection.execute(
            "SELECT dishes.id, dishes.name, veg_type, jain_friendly, spice_level, allergens, price, "
            "prep_minutes, restaurant_id, restaurants.name AS restaurant, city, is_open, lat, lng "
            "FROM dishes JOIN restaurants ON restaurants.id = restaurant_id WHERE dishes.id = ?",
            (dish_id,)).fetchone()
        if row:
            found[dish_id] = {**dict(row), "allergens": json.loads(row["allergens"]),
                              "jain_friendly": bool(row["jain_friendly"]), "is_open": bool(row["is_open"])}
    return found


def _all_limits(profile, limits):
    """Combine the saved profile with the limits kept for this cart."""
    combined = combine_restrictions(profile, allergens=limits["allergens"])
    return {**combined, "diets": sorted({*combined["diets"], *limits["diets"]})}


def _total(dishes, quantities):
    """Add up current catalogue prices."""
    return sum(dishes[dish_id]["price"] * count for dish_id, count in quantities.items())


def _describe(connection, user_id):
    """Build the public view of a cart from current facts."""
    profile = get_profile(connection, user_id)
    limits, quantities = _load(connection, user_id)
    dishes = _dishes(connection, quantities)
    rules = _all_limits(profile, limits)
    lines, problems, notices = [], [], []
    for dish_id, count in quantities.items():
        dish = dishes[dish_id]
        blocked = dish_conflicts(dish, rules)
        if blocked:
            problems.append(f"{dish_id} is no longer allowed ({', '.join(blocked)})")
        lines.append({"dish_id": dish_id, "name": dish["name"], "veg_type": dish["veg_type"],
                      "spice_level": dish["spice_level"], "allergens": dish["allergens"],
                      "unit_price": dish["price"], "quantity": count,
                      "line_total": dish["price"] * count, "blocked_by": blocked})
    total, venue, eta = _total(dishes, quantities), None, None
    if lines:
        first = dishes[lines[0]["dish_id"]]
        venue = {"id": first["restaurant_id"], "name": first["restaurant"], "city": first["city"],
                 "is_open": first["is_open"]}
        travel = travel_minutes((first["lat"], first["lng"]), (profile["lat"], profile["lng"]))
        eta = max(dish["prep_minutes"] for dish in dishes.values()) + travel
        if not first["is_open"]:
            problems.append("The restaurant is closed")
        if first["city"] != profile["city"]:
            notices.append(f"The restaurant is in {first['city']} but delivery is to "
                           f"{profile['city']}, about {eta} minutes away")
    if limits["max_total"] is not None and total > limits["max_total"]:
        problems.append(f"The total is above the ₹{limits['max_total']} limit for this order")
    if total > profile["budget"]:
        notices.append(f"The total is above the saved budget of ₹{profile['budget']}")
    return {"restaurant": venue, "lines": lines, "item_count": sum(quantities.values()),
            "total": total, "eta_minutes": eta, "budget": profile["budget"],
            "max_total": limits["max_total"], **rules, "problems": problems, "notices": notices}


def view_cart(connection, user_id):
    """Show one user's cart at current prices and rules.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database. A transaction already in progress is used and
        left open.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.

    Returns
    -------
    dict
        ``lines`` with quantities and rupee amounts, ``total``, the
        ``restaurant`` or None, and ``eta_minutes`` or None. ``problems`` lists
        what stops an order, such as a dish the changed profile no longer
        allows. ``notices`` lists what the user should agree to first, such as a
        total above the saved budget. Nothing is changed.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.cart import view_cart
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> user = create_user(connection, normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> cart = view_cart(connection, user)
    >>> cart["lines"], cart["total"], cart["restaurant"] is None
    ([], 0, True)
    >>> connection.close()
    """
    if connection.in_transaction:
        return _describe(connection, user_id)
    with transaction(connection, write=False):
        return _describe(connection, user_id)


def _new_quantities(quantities, dish_id, quantity, mode, replace_dish_id):
    """Work out the quantities an edit asks for, without checking safety."""
    if replace_dish_id is not None:
        if mode != "add":
            raise CartError("Use replace_dish_id only with mode add")
        if replace_dish_id not in quantities:
            raise CartError("The dish to replace is not in the cart")
        # Rebuild in order, so the new dish takes the old one's place.
        kept = quantities[replace_dish_id] if quantity is None else quantity
        target = kept + (quantities.get(dish_id, 0) if dish_id != replace_dish_id else 0)
        changed = {}
        for line, count in quantities.items():
            if line == replace_dish_id:
                changed[dish_id] = target
            elif line != dish_id:
                changed[line] = count
        added = kept
    elif mode == "set":
        if quantity is None:
            raise CartError("Give the new quantity, or 0 to remove the dish")
        if dish_id not in quantities:
            raise CartError("That dish is not in the cart")
        changed, added = {**quantities, dish_id: quantity}, quantity
    else:
        added = 1 if quantity is None else quantity
        changed = {**quantities, dish_id: quantities.get(dish_id, 0) + added}
    if added < (0 if mode == "set" else 1) or changed[dish_id] > MAX_QUANTITY:
        raise CartError(f"Quantity must be from 1 to {MAX_QUANTITY}")
    return {line: count for line, count in changed.items() if count}


def edit_cart(connection, user_id, dish_id, *, quantity=None, mode="add", replace_dish_id=None,
              restaurant_id=None, replace_cart=False, diet=None, allergens=(), max_total=None):
    """Add, change, swap or remove one dish, or refuse and change nothing.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database with no transaction in progress.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    dish_id : str
        Dish to add or change, ignoring letter case.
    quantity : int or None, optional
        Servings. Adding defaults to one and swapping keeps the old quantity.
        One line holds at most 50.
    mode : str, optional
        ``add`` increases the quantity. ``set`` replaces the quantity of a dish
        already in the cart, and zero removes it.
    replace_dish_id : str or None, optional
        Dish in the cart to swap for ``dish_id`` in one step.
    restaurant_id : str or None, optional
        If given, the dish must belong to this restaurant.
    replace_cart : bool, optional
        Replace the dishes while retaining the order's diets, excluded
        allergens and spending cap. A refused change leaves the cart intact.
    diet, allergens : optional
        Extra limits, as in :func:`twiggy.eligibility.combine_restrictions`.
        They stay with the cart for every later edit.
    max_total : int or None, optional
        Highest cart total in rupees, inclusive. It stays with the cart until a
        new value is given. A number above ₹10,000,000 is stored as ₹10,000,000.

    Returns
    -------
    dict
        The changed cart, as from :func:`view_cart`.

    Raises
    ------
    CartError
        If the dish is unknown, closed, not allowed, from another restaurant,
        has a bad quantity or takes the total above ``max_total``.
    twiggy.accounts.AccountError
        If an extra diet or allergen is unknown.

    Notes
    -----
    Removing a dish always works, even when the profile no longer allows it. A
    total above the saved budget is reported in ``notices`` and not refused,
    because the user may choose to spend more.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.cart import edit_cart, view_cart
    >>> from twiggy.database import open_database
    >>> from twiggy.seed import seed_catalogue
    >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
    ...          "description": "", "lat": 18.5, "lng": 73.8, "rating": 4.0,
    ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    >>> poha = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
    ...         "jain_friendly": False, "spice_level": 0, "allergens": ["peanut"],
    ...         "price": 90, "prep_minutes": 10, "rating": 4.2}
    >>> keema = {**poha, "id": "D2", "name": "Keema", "veg_type": "nonveg", "allergens": []}
    >>> connection = open_database(":memory:")
    >>> _ = seed_catalogue(connection, [venue], [poha, keema])
    >>> user = create_user(connection, normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> edit_cart(connection, user, "D1", quantity=2)["total"]
    180
    >>> edit_cart(connection, user, "D2")
    Traceback (most recent call last):
        ...
    twiggy.cart.CartError: D2 is not allowed for this user (diet: veg)
    >>> view_cart(connection, user)["total"]
    180
    >>> edit_cart(connection, user, "D1", mode="set", quantity=0)["lines"]
    []
    >>> connection.close()
    """
    dish_id = dish_id.strip().upper()
    replace_dish_id = replace_dish_id.strip().upper() if replace_dish_id is not None else None
    if max_total is not None and max_total < 0:
        raise CartError("max_total cannot be negative")
    with transaction(connection):
        profile = get_profile(connection, user_id)
        limits, before = _load(connection, user_id)
        if replace_cart:
            # A restaurant switch replaces the dishes within the same order.
            before = {}
        limits = {"diets": sorted({*limits["diets"], *([diet] if diet is not None else [])}),
                  "allergens": sorted({*limits["allergens"], *normalize_allergens(allergens)}),
                  "max_total": limits["max_total"] if max_total is None else min(max_total, MAX_BUDGET)}
        combine_restrictions(profile, diet=diet)
        rules = _all_limits(profile, limits)

        after = _new_quantities(before, dish_id, quantity, mode, replace_dish_id)
        dishes = _dishes(connection, {**before, **after, dish_id: 0})
        dish = dishes.get(dish_id)
        if dish is None:
            raise CartError("No dish has this ID")
        if restaurant_id is not None and restaurant_id.strip().upper() != dish["restaurant_id"]:
            raise CartError(f"{dish_id} does not belong to that restaurant")
        if dish_id in after:
            others = {dishes[line]["restaurant"]: dishes[line]["restaurant_id"] for line in after
                      if dishes[line]["restaurant_id"] != dish["restaurant_id"]}
            if others:
                name, other_id = next(iter(others.items()))
                raise CartError(f"The cart holds dishes from {name} ({other_id}). One order uses one "
                                "restaurant. Ask the user before switching with replace_cart")
            if not dish["is_open"]:
                raise CartError(f"{dish['restaurant']} ({dish['restaurant_id']}) is closed")
        # Always check the edited dish. New limits must also suit the dishes already there.
        checked = after if diet is not None or allergens else {dish_id: 0} if dish_id in after else {}
        for line in checked:
            blocked = dish_conflicts(dishes[line], rules)
            if blocked:
                raise CartError(f"{line} is not allowed for this user ({', '.join(blocked)})")
        total, cap = _total(dishes, after), limits["max_total"]
        if cap is not None and total > cap and (max_total is not None or total > _total(dishes, before)):
            raise CartError(f"The total would be ₹{total}, above the ₹{cap} limit for this order")

        connection.execute(
            "INSERT INTO carts (user_id, diets, allergens, max_total, revision) VALUES (?, ?, ?, ?, 1) "
            "ON CONFLICT (user_id) DO UPDATE SET diets = excluded.diets, allergens = excluded.allergens, "
            "max_total = excluded.max_total, revision = carts.revision + 1",
            (user_id, json.dumps(limits["diets"]), json.dumps(limits["allergens"]), cap))
        connection.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
        connection.executemany("INSERT INTO cart_items VALUES (?, ?, ?, ?)", [
            (user_id, line, count, position) for position, (line, count) in enumerate(after.items())])
        return _describe(connection, user_id)
