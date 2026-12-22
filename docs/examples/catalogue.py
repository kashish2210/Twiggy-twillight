"""Generate and filter the fictional Twiggy documentation catalogue.

This standard-library example has no network access or dependency on the application.
Prices and times are invented. The tags demonstrate filtering only.
"""

CITIES = ("Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune")
KITCHENS = ("Curry Leaf", "Saffron Table", "Tiffin Club")
# Each row gives name, menu category, Jain flag, tags, spice and a base price.
MENUS = (
    (
        ("Lemon rice", "veg", True, ("peanut",), 2, 125),
        ("Idli with tomato chutney", "veg", True, (), 1, 95),
        ("Masala dosa", "veg", False, ("dairy",), 3, 165),
        ("Pepper mushroom fry", "veg", True, (), 5, 220),
        ("Egg appam", "egg", False, ("egg",), 2, 195),
        ("Chilli chicken", "nonveg", False, ("soy",), 5, 305),
        ("Prawn ghee roast", "nonveg", False, ("shellfish", "dairy"), 4, 390),
        ("Coconut payasam", "veg", True, ("tree_nut",), 0, 145),
    ),
    (
        ("Dal tadka", "veg", False, ("dairy",), 2, 190),
        ("Jain paneer tikka", "veg", True, ("dairy",), 3, 270),
        ("Chole kulcha", "veg", False, ("gluten",), 4, 180),
        ("Egg biryani", "egg", False, ("egg", "dairy"), 3, 245),
        ("Chicken dum biryani", "nonveg", False, ("dairy",), 4, 325),
        ("Kashmiri pulao", "veg", True, ("tree_nut",), 1, 285),
        ("Mutton seekh kebab", "nonveg", False, (), 4, 410),
        ("Rose kulfi", "veg", True, ("tree_nut", "dairy"), 0, 120),
    ),
    (
        ("Poha", "veg", False, ("peanut",), 1, 105),
        ("Chilli tofu bowl", "veg", True, ("soy",), 4, 260),
        ("Corn chaat", "veg", True, (), 3, 135),
        ("Egg kathi roll", "egg", False, ("egg", "gluten"), 3, 175),
        ("Veg hakka noodles", "veg", False, ("soy", "gluten"), 2, 215),
        ("Schezwan fried rice", "veg", False, ("soy",), 5, 235),
        ("Fish tikka wrap", "nonveg", False, ("gluten",), 4, 310),
        ("Chicken momos", "nonveg", False, ("gluten", "soy"), 3, 230),
    ),
)


def sample_menu():
    """Return a fresh, deterministic catalogue of fictional dishes.

    Returns
    -------
    list of dict
        One row per dish and city. Prices are whole rupees. The delivery
        estimate is preparation time plus simulated travel, in minutes.

    Notes
    -----
    Each city has three invented kitchens with eight dishes apiece.
    The generator reads no files and changes no application state.

    Examples
    --------
    >>> from catalogue import sample_menu
    >>> rows = sample_menu()
    >>> len(rows), rows[0]["id"], rows[-1]["id"]
    (144, 'EX-001', 'EX-144')
    """
    rows = []
    for city_index, city in enumerate(CITIES):
        for kitchen_index, menu in enumerate(MENUS):
            venue = city_index * len(KITCHENS) + kitchen_index
            travel = 6 + (venue * 7) % 20
            for position, (name, kind, jain, tags, spice, base) in enumerate(menu):
                number = len(rows) + 1
                prep = 6 + (position * 11 + venue * 3) % 24
                price = base + (number * 37 + city_index * 11) % 76 - 15
                rows.append({
                    "id": f"EX-{number:03d}", "city": city,
                    "restaurant": KITCHENS[kitchen_index], "name": name,
                    "veg_type": kind, "jain_friendly": jain, "allergens": list(tags),
                    "spice_level": spice, "price": price, "prep_minutes": prep,
                    "travel_minutes": travel, "eta_minutes": prep + travel,
                })
    return rows


def matching_dishes(rows, *, city=None, diet="nonveg", exclude=(), budget=500, minutes=60):
    """Select demo dishes meeting every filter, preserving their original order.

    Parameters
    ----------
    rows : iterable of dict
        Complete synthetic records from :func:`sample_menu`.
    city : str or None, optional
        Match this city exactly. Omit to include all cities.
    diet : str, optional
        One of veg, jain, eggetarian or nonveg. The last permits every category.
    exclude : iterable of str, optional
        Reject a dish if any listed tag overlaps these exact allergen names.
    budget : int, optional
        Inclusive single-dish price ceiling in rupees.
    minutes : int, optional
        Inclusive limit on the simulated total delivery time in minutes.

    Returns
    -------
    list of dict
        A new list of references to qualifying rows. No match gives an empty list.

    Raises
    ------
    ValueError
        If the diet is unknown or either limit is negative.

    Notes
    -----
    This example neither changes the supplied records nor places orders.
    It expects the generated data and does not validate real menu metadata.

    Examples
    --------
    >>> from catalogue import sample_menu, matching_dishes
    >>> first = sample_menu()[:1]
    >>> matching_dishes(first, exclude=["peanut"])
    []
    >>> matching_dishes(first, budget=147, minutes=12)[0]["id"]
    'EX-001'
    >>> matching_dishes(first, diet="unknown")
    Traceback (most recent call last):
        ...
    ValueError: Unknown diet
    """
    types = {"veg": {"veg"}, "jain": {"veg"}, "eggetarian": {"veg", "egg"},
             "nonveg": {"veg", "egg", "nonveg"}}
    if diet not in types:
        raise ValueError("Unknown diet")
    if budget < 0 or minutes < 0:
        raise ValueError("Limits must be non-negative")
    blocked = set(exclude)
    return [
        row for row in rows
        if (city is None or row["city"] == city)
        and row["veg_type"] in types[diet]
        and (diet != "jain" or row["jain_friendly"])
        and blocked.isdisjoint(row["allergens"])
        and row["price"] <= budget and row["eta_minutes"] <= minutes
    ]
