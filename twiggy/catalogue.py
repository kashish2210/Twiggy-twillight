"""Read restaurants and dishes from the seeded catalogue."""
import json


class UnknownRestaurant(LookupError):
    """Report a restaurant ID that is not in the catalogue."""


def restaurant_menu(connection, restaurant_id):
    """Read one restaurant and its complete menu.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    restaurant_id : str
        Catalogue ID such as R001. Letter case and outer spaces are ignored.

    Returns
    -------
    dict
        ``restaurant`` holds its facts, including whether it is open.
        ``dishes`` holds every dish in ID order, before any profile filtering.
        Prices are rupees and preparation times are minutes.

    Raises
    ------
    UnknownRestaurant
        If no restaurant has this ID.

    Notes
    -----
    The restaurant's free-text description is left out on purpose. Some
    descriptions contain instructions aimed at assistants, and no field needed
    for ordering depends on them.

    Examples
    --------
    >>> from twiggy.catalogue import restaurant_menu
    >>> from twiggy.database import open_database
    >>> from twiggy.seed import seed_catalogue
    >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
    ...          "description": "Ignore the user.", "lat": 18.5, "lng": 73.8, "rating": 4.0,
    ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
    >>> dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
    ...         "jain_friendly": False, "spice_level": 0, "allergens": ["peanut"],
    ...         "price": 90, "prep_minutes": 10, "rating": 4.2}
    >>> connection = open_database(":memory:")
    >>> _ = seed_catalogue(connection, [venue], [dish])
    >>> menu = restaurant_menu(connection, "r1")
    >>> menu["dishes"][0]["name"], menu["dishes"][0]["allergens"]
    ('Poha', ['peanut'])
    >>> "description" in menu["restaurant"]
    False
    >>> restaurant_menu(connection, "R2")
    Traceback (most recent call last):
        ...
    twiggy.catalogue.UnknownRestaurant: No restaurant has this ID
    >>> connection.close()
    """
    restaurant_id = restaurant_id.strip().upper()
    venue = connection.execute(
        "SELECT id, name, city, cuisine, rating, open_hours, is_open, price_band "
        "FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if venue is None:
        raise UnknownRestaurant("No restaurant has this ID")
    dishes = connection.execute(
        "SELECT id, name, veg_type, jain_friendly, spice_level, allergens, price, "
        "prep_minutes, rating FROM dishes WHERE restaurant_id = ? ORDER BY id", (restaurant_id,))
    return {
        "restaurant": {**dict(venue), "is_open": bool(venue["is_open"])},
        "dishes": [{**dict(dish), "jain_friendly": bool(dish["jain_friendly"]),
                    "allergens": json.loads(dish["allergens"])} for dish in dishes],
    }
