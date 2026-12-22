"""Place, track and cancel simulated orders.

The approval check, the saved order and the emptied cart share one transaction,
so either all of them happen or none do. Progress is worked out from the time an
order was placed. No background job runs, so a restart cannot skip, repeat or
lose a stage.
"""
import json
import secrets
import time
from datetime import datetime, timezone

from twiggy.approval import _id_hash, use_confirmation
from twiggy.database import transaction


STAGES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")
CANCELLABLE = ("PLACED", "ACCEPTED")
STAGE_SECONDS = 30
NEWS = {"PLACED": "Your order is placed.", "ACCEPTED": "The restaurant accepted your order.",
        "PREPARING": "Your food is being prepared.", "OUT_FOR_DELIVERY": "Your food is on its way.",
        "DELIVERED": "Your order is delivered.", "CANCELLED": "Your order is cancelled."}


class OrderError(ValueError):
    """Refuse to track or cancel. The message is safe to show and nothing was changed."""


def _utc(seconds):
    """Format Unix time as UTC text."""
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")


def _stage(row, moment):
    """Return the number of the stage that an order had reached at one moment."""
    return min(int(max(0, moment - row["placed_at"]) // row["stage_seconds"]), len(STAGES) - 1)


def _public(row, now):
    """Build the public view of a stored order at one moment."""
    if row["cancelled_at"] is not None:
        status, since = "CANCELLED", row["cancelled_at"]
    else:
        stage = _stage(row, now)
        status, since = STAGES[stage], row["placed_at"] + stage * row["stage_seconds"]
    return {"order_id": row["id"], "status": status, "status_since": _utc(since),
            "can_cancel": status in CANCELLABLE, **json.loads(row["facts"]), "placed_at": _utc(row["placed_at"])}


def _find(connection, user_id, order_id):
    """Read one of the user's own orders, or the newest for None. Another user's order looks unknown."""
    if order_id is None:
        row = connection.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY placed_at DESC, rowid DESC LIMIT 1",
                                 (user_id,)).fetchone()
        if row is None:
            raise OrderError("You have no orders yet")
        return row
    row = connection.execute("SELECT * FROM orders WHERE user_id = ? AND id = ?",
                             (user_id, order_id.strip().upper())).fetchone()
    if row is None:
        raise OrderError("You have no order with this ID")
    return row


def place_order(connection, user_id, confirmation_id, *, now=None, stage_seconds=STAGE_SECONDS):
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
    stage_seconds : float, optional
        How long the simulator keeps this order in each stage. It is saved with
        the order, so a later change affects only new orders.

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
    Repeating the ID that placed an order returns that same order with its
    current status, at any later time. Placing empties the cart and clears its request limits. An order keeps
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
    with transaction(connection):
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
                "INSERT INTO orders (id, user_id, id_hash, placed_at, stage_seconds, facts) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (f"ORD-{secrets.token_hex(5).upper()}", user_id, id_hash, now, stage_seconds, json.dumps(facts)))
            connection.execute("DELETE FROM carts WHERE user_id = ?", (user_id,))
            saved = connection.execute(find, (user_id, id_hash)).fetchone()
            message = "The order is placed"
        order = _public(saved, now)
        return {"placed": True, "total": order["total"], "message": message, "order": order,
                "confirmation_id": None, "expires_in_seconds": None}


def track_order(connection, user_id, order_id=None, *, now=None):
    """Show the current status of one of the user's orders.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    order_id : str or None, optional
        Order to show, ignoring letter case. Defaults to the newest order.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    dict
        The approved order with ``status``, ``status_since`` and ``can_cancel``.
        Nothing is changed.

    Raises
    ------
    OrderError
        If the user has no such order. Another user's order gives the same
        message.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.approval import preview_order
    >>> from twiggy.cart import edit_cart
    >>> from twiggy.database import open_database
    >>> from twiggy.orders import track_order, place_order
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
    >>> _ = edit_cart(connection, user, "D1")
    >>> approved = preview_order(connection, user, now=0)["confirmation_id"]
    >>> order_id = place_order(connection, user, approved, now=0)["order"]["order_id"]
    >>> [track_order(connection, user, order_id, now=now)["status"] for now in (0, 30, 60, 90, 120)]
    ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']
    >>> track_order(connection, user, "ORD-UNKNOWN")
    Traceback (most recent call last):
        ...
    twiggy.orders.OrderError: You have no order with this ID
    >>> connection.close()
    """
    now = time.time() if now is None else now
    return _public(_find(connection, user_id, order_id), now)


def order_progress(connection, user_id, order_id=None, *, now=None):
    """List every status that one of the user's orders has had so far.

    The list is worked out again on each call. A viewer who was away can
    therefore never miss a status, and two viewers always see the same one.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    order_id : str or None, optional
        Order to follow, ignoring letter case. Defaults to the newest order.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    dict
        ``steps`` in order, each with a ``number`` that only grows, ``status``,
        ``since`` and ``text``. ``final`` means that no more will follow.
        ``next_in`` is the number of seconds until the next stage, or None. Also
        ``order_id``, ``restaurant``, ``total`` and ``can_cancel``. The delivery
        address is not included.

    Raises
    ------
    OrderError
        If the user has no such order. Another user's order gives the same
        message.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.approval import preview_order
    >>> from twiggy.cart import edit_cart
    >>> from twiggy.database import open_database
    >>> from twiggy.orders import cancel_order, order_progress, place_order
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
    >>> _ = edit_cart(connection, user, "D1")
    >>> approved = preview_order(connection, user, now=0)["confirmation_id"]
    >>> order_id = place_order(connection, user, approved, now=0)["order"]["order_id"]
    >>> progress = order_progress(connection, user, order_id, now=40)
    >>> [step["status"] for step in progress["steps"]], progress["next_in"], progress["final"]
    (['PLACED', 'ACCEPTED'], 20.0, False)
    >>> _ = cancel_order(connection, user, order_id, now=45)
    >>> progress = order_progress(connection, user, order_id, now=500)
    >>> [(step["number"], step["status"]) for step in progress["steps"]], progress["final"]
    ([(0, 'PLACED'), (1, 'ACCEPTED'), (5, 'CANCELLED')], True)
    >>> connection.close()
    """
    now = time.time() if now is None else now
    row = _find(connection, user_id, order_id)
    cancelled = row["cancelled_at"] is not None
    stage = _stage(row, row["cancelled_at"] if cancelled else now)
    steps = [(number, STAGES[number], row["placed_at"] + number * row["stage_seconds"]) for number in range(stage + 1)]
    if cancelled:
        steps.append((len(STAGES), "CANCELLED", row["cancelled_at"]))
    final = steps[-1][1] in ("DELIVERED", "CANCELLED")
    facts = json.loads(row["facts"])
    return {"order_id": row["id"], "restaurant": facts["restaurant"]["name"], "total": facts["total"],
            "steps": [{"number": number, "status": status, "since": _utc(since), "text": NEWS[status]}
                      for number, status, since in steps],
            "final": final, "can_cancel": steps[-1][1] in CANCELLABLE,
            "next_in": None if final else row["placed_at"] + (stage + 1) * row["stage_seconds"] - now}


def cancel_order(connection, user_id, order_id, *, now=None):
    """Cancel one of the user's orders before preparation starts.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database with no transaction in progress.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    order_id : str
        Order to cancel, ignoring letter case.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    dict
        The order with the status ``CANCELLED``, which is final. Cancelling
        again returns the same result.

    Raises
    ------
    OrderError
        If the user has no such order, or it is past ``ACCEPTED``.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.approval import preview_order
    >>> from twiggy.cart import edit_cart
    >>> from twiggy.database import open_database
    >>> from twiggy.orders import cancel_order, place_order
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
    >>> _ = edit_cart(connection, user, "D1")
    >>> approved = preview_order(connection, user, now=0)["confirmation_id"]
    >>> order_id = place_order(connection, user, approved, now=0)["order"]["order_id"]
    >>> cancel_order(connection, user, order_id, now=60)
    Traceback (most recent call last):
        ...
    twiggy.orders.OrderError: It is too late to cancel. The order is PREPARING
    >>> cancel_order(connection, user, order_id, now=59)["status"]
    'CANCELLED'
    >>> connection.close()
    """
    now = time.time() if now is None else now
    with transaction(connection):
        order = _public(_find(connection, user_id, order_id), now)
        if order["status"] == "CANCELLED":
            return order
        if not order["can_cancel"]:
            raise OrderError(f"It is too late to cancel. The order is {order['status']}")
        connection.execute("UPDATE orders SET cancelled_at = ? WHERE id = ?", (now, order["order_id"]))
        return _public(_find(connection, user_id, order_id), now)
