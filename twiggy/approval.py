"""Show an exact offer and accept approval only for that offer.

A confirmation ID proves which offer was shown to which user, and that it is
still current. It cannot prove that a person said yes. The assistant must ask.
"""
import hashlib
import json
import secrets
import time

from twiggy.accounts import get_profile
from twiggy.cart import view_cart
from twiggy.database import transaction

CONFIRMATION_SECONDS = 5 * 60
SECOND_APPROVAL_ABOVE = 2000


class ApprovalError(ValueError):
    """Refuse a preview or confirmation. The message is safe to show."""


def _current_offer(connection, user_id):
    """Read the cart and delivery point, with a hash that changes when any of it does."""
    cart, profile = view_cart(connection, user_id), get_profile(connection, user_id)
    if not cart["lines"]:
        raise ApprovalError("The cart is empty")
    if cart["problems"]:
        raise ApprovalError("Fix the cart first. " + ". ".join(cart["problems"]))
    revision = connection.execute("SELECT revision FROM carts WHERE user_id = ?", (user_id,)).fetchone()[0]
    place = [profile[field] for field in ("address", "city", "lat", "lng")]
    facts = json.dumps([cart, place, revision], sort_keys=True)
    offer = {**cart, "deliver_to": profile["address"] or
             f"Central point in {profile['city']} (no address saved)"}
    return offer, hashlib.sha256(facts.encode()).hexdigest()


def _id_hash(confirmation_id):
    """Hash a confirmation ID, so the database never holds a usable one."""
    return hashlib.sha256(confirmation_id.encode()).hexdigest()


def _issue(connection, user_id, offer_hash, approvals, now):
    """Replace the user's only confirmation with a new one."""
    confirmation_id = secrets.token_urlsafe(16)
    connection.execute("DELETE FROM confirmations WHERE user_id = ?", (user_id,))
    connection.execute("INSERT INTO confirmations VALUES (?, ?, ?, ?, ?)",
                       (user_id, _id_hash(confirmation_id), offer_hash, approvals,
                        now + CONFIRMATION_SECONDS))
    return confirmation_id


def preview_order(connection, user_id, *, now=None):
    """Show the exact order and issue a confirmation ID for it.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database with no transaction in progress.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    dict
        The cart from :func:`twiggy.cart.view_cart` with ``deliver_to``,
        ``confirmation_id``, ``expires_in_seconds`` and
        ``second_approval_required``. No order is created.

    Raises
    ------
    ApprovalError
        If the cart is empty or has a problem. No confirmation is issued.

    Notes
    -----
    A user has one current confirmation. A new preview replaces it.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.approval import preview_order
    >>> from twiggy.cart import edit_cart
    >>> from twiggy.database import open_database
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
    >>> preview_order(connection, user)
    Traceback (most recent call last):
        ...
    twiggy.approval.ApprovalError: The cart is empty
    >>> _ = edit_cart(connection, user, "D1", quantity=2)
    >>> offer = preview_order(connection, user)
    >>> offer["total"], offer["second_approval_required"], offer["expires_in_seconds"]
    (180, False, 300)
    >>> connection.close()
    """
    with transaction(connection):
        offer, offer_hash = _current_offer(connection, user_id)
        confirmation_id = _issue(connection, user_id, offer_hash, 0,
                                 time.time() if now is None else now)
        return {**offer, "confirmation_id": confirmation_id,
                "expires_in_seconds": CONFIRMATION_SECONDS,
                "second_approval_required": offer["total"] > SECOND_APPROVAL_ABOVE}


def use_confirmation(connection, user_id, confirmation_id, *, now=None):
    """Spend one approval inside the caller's transaction.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database with a write transaction in progress. The
        caller creates the order in the same transaction, or rolls back.
    user_id : int
        User ID from :func:`twiggy.accounts.authenticate`, never from input.
    confirmation_id : str
        Value from :func:`preview_order`, or the second value from this function.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    dict
        The current offer with ``approved``. When it is true, the confirmation
        is spent and the order may be created. When it is false, the total is
        above ₹2,000 and this was the first approval. ``confirmation_id`` then
        holds a new value to use after the user agrees again.

    Raises
    ------
    ApprovalError
        If the ID is unknown, spent, replaced, expired or belongs to another
        user, or if anything in the offer has changed.
    RuntimeError
        If no transaction is in progress.

    Examples
    --------
    >>> from twiggy.approval import use_confirmation
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> _ = connection.execute("BEGIN IMMEDIATE")
    >>> use_confirmation(connection, 1, "made-up")
    Traceback (most recent call last):
        ...
    twiggy.approval.ApprovalError: This confirmation is not valid. Preview the order again
    >>> connection.close()
    """
    if not connection.in_transaction:
        raise RuntimeError("use_confirmation needs the caller's transaction")
    now = time.time() if now is None else now
    saved = connection.execute(
        "SELECT offer_hash, approvals, expires_at FROM confirmations WHERE user_id = ? AND id_hash = ?",
        (user_id, _id_hash(confirmation_id))).fetchone()
    if saved is None:
        raise ApprovalError("This confirmation is not valid. Preview the order again")
    if now >= saved["expires_at"]:
        raise ApprovalError("This confirmation has expired. Preview the order again")
    offer, offer_hash = _current_offer(connection, user_id)
    if offer_hash != saved["offer_hash"]:
        raise ApprovalError("The order has changed since the preview. Preview it again")
    if offer["total"] > SECOND_APPROVAL_ABOVE and saved["approvals"] == 0:
        return {**offer, "approved": False,
                "confirmation_id": _issue(connection, user_id, offer_hash, 1, now),
                "expires_in_seconds": CONFIRMATION_SECONDS}
    connection.execute("DELETE FROM confirmations WHERE user_id = ?", (user_id,))
    return {**offer, "approved": True}
