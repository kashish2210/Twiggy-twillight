"""Create one simulated order from one approved offer.

The approval check, the saved order and the emptied cart share one transaction,
so either all of them happen or none do.
"""
import json
import secrets
import time
from datetime import datetime, timezone

from twiggy.approval import _id_hash, use_confirmation


def _public(row):
    """Build the public view of a stored order from its saved facts."""
    return {"order_id": row["id"], "status": row["status"], **json.loads(row["facts"]),
            "placed_at": datetime.fromtimestamp(row["placed_at"], timezone.utc).isoformat(timespec="seconds")}


def place_order(connection, user_id, confirmation_id, *, now=None):
    """Place the approved order, or ask for the second approval.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database with no transaction in progress.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    confirmation_id : str
        Value from :func:`twiggy.approval.preview_order`, or the second value
        from this function.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    dict
        ``placed``, ``total``, ``message``, ``order``, ``confirmation_id`` and
        ``expires_in_seconds``. When ``placed`` is true, ``order`` holds the
        saved order. When it is false, the total is above ₹2,000, nothing was
        ordered, and ``confirmation_id`` holds the second value to use after the
        user agrees again.

    Raises
    ------
    twiggy.approval.ApprovalError
        If the confirmation cannot be used. Nothing is changed.

    Notes
    -----
    Repeating the ID that placed an order returns that same order, at any later
    time. Placing empties the cart and clears its request limits. An order keeps
    the names, prices and address it was approved with.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.approval import preview_order
    >>> from twiggy.cart import edit_cart, view_cart
    >>> from twiggy.database import open_database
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
    >>> _ = edit_cart(connection, user, "D1", quantity=2)
    >>> offer = preview_order(connection, user)
    >>> first = place_order(connection, user, offer["confirmation_id"])
    >>> first["placed"], first["order"]["status"], first["order"]["total"]
    (True, 'PLACED', 180)
    >>> again = place_order(connection, user, offer["confirmation_id"])
    >>> again["order"] == first["order"], view_cart(connection, user)["lines"]
    (True, [])
    >>> connection.close()
    """
    now = time.time() if now is None else now
    id_hash = _id_hash(confirmation_id)
    find = "SELECT * FROM orders WHERE user_id = ? AND id_hash = ?"
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        saved = connection.execute(find, (user_id, id_hash)).fetchone()
        message = "This confirmation already placed this order. Nothing new was ordered"
        if saved is None:
            offer = use_confirmation(connection, user_id, confirmation_id, now=now)
            if not offer["approved"]:
                return {"placed": False, "total": offer["total"], "order": None,
                        "message": f"Nothing is ordered yet. The total is ₹{offer['total']}. Ask the user "
                                   "to approve this amount again, then use the new confirmation_id",
                        "confirmation_id": offer["confirmation_id"],
                        "expires_in_seconds": offer["expires_in_seconds"]}
            facts = {"restaurant": {field: offer["restaurant"][field] for field in ("id", "name", "city")},
                     "lines": [{field: line[field] for field in (
                         "dish_id", "name", "unit_price", "quantity", "line_total")} for line in offer["lines"]],
                     **{field: offer[field] for field in ("item_count", "total", "eta_minutes", "deliver_to")}}
            connection.execute(
                "INSERT INTO orders (id, user_id, id_hash, status, placed_at, facts) "
                "VALUES (?, ?, ?, 'PLACED', ?, ?)",
                (f"ORD-{secrets.token_hex(5).upper()}", user_id, id_hash, now, json.dumps(facts)))
            connection.execute("DELETE FROM carts WHERE user_id = ?", (user_id,))
            saved = connection.execute(find, (user_id, id_hash)).fetchone()
            message = "The order is placed"
        order = _public(saved)
        return {"placed": True, "total": order["total"], "message": message, "order": order,
                "confirmation_id": None, "expires_in_seconds": None}
