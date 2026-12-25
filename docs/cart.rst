Cart
====

Each user has one cart, and one cart holds dishes from one restaurant. Every edit
is checked and saved in a single step. If any check fails, the cart stays exactly
as it was.

The challenge fixes the tool names, so ``add_to_cart`` also changes, swaps and
removes dishes. ``view_cart`` shows the result. Neither can place an order.

Edit the cart
-------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - The user says
     - Arguments for ``add_to_cart``
   * - Add one Mysore Masala Dosa
     - ``{"dish_id": "D0001"}``
   * - Make it two
     - ``{"dish_id": "D0001", "mode": "set", "quantity": 2}``
   * - Swap it for the Rava Upma
     - ``{"dish_id": "D0004", "replace_dish_id": "D0001"}``
   * - Remove it
     - ``{"dish_id": "D0004", "mode": "set", "quantity": 0}``
   * - Yes, switch to the other restaurant
     - ``{"dish_id": "D0601", "replace_cart": true}``
   * - No dairy, and keep it under ₹500
     - ``{"dish_id": "D0001", "exclude_allergens": ["dairy"], "max_total": 499}``

``mode`` ``add`` increases the quantity each time. ``set`` gives the same result
when repeated, so it is the safer choice after a lost response. A swap keeps the
old quantity. One line holds at most 50 servings.

What is refused
---------------

- A dish that breaks the saved diet or allergens, or a limit stated for this cart.
- A closed restaurant, or a dish from a second restaurant. The message names the
  current restaurant, so the assistant can ask before it uses ``replace_cart``.
- An unknown dish, a bad quantity, or a dish from a different ``restaurant_id``.
- A total above ``max_total``. The limit covers the whole cart, not one serving.

A denied example: a vegetarian who adds D0002 gets "D0002 is not allowed for this
user (diet: veg)", and the cart does not change. Removing a dish always works.

Limits stay with the cart
-------------------------

``diet``, ``exclude_allergens`` and ``max_total`` apply to every later edit, even
after the cart is emptied. A diet or allergen can only be tightened. A new
``max_total`` replaces the old one. A number above ₹10,000,000 is stored as
₹10,000,000. With ``replace_cart``, only the dishes change. All three limits
still apply, even if the client omits them. Placing the order clears the
order-specific limits and keeps the saved profile.

For example, start with an empty cart and a vegetarian Bengaluru profile with
no allergies. Add D0005 with ``exclude_allergens`` set to ``["dairy"]`` and
``max_total`` set to 300. Once the user agrees to switch restaurants, try
these calls to ``add_to_cart`` in sequence.

.. list-table::
   :header-rows: 1

   * - Arguments
     - Result
   * - ``{"dish_id": "D0601", "replace_cart": true}``
     - Dairy blocks the switch. D0005 stays in the cart.
   * - ``{"dish_id": "D0607", "replace_cart": true}``
     - The price exceeds ₹300. D0005 stays in the cart.
   * - ``{"dish_id": "D0606", "replace_cart": true}``
     - D0606 replaces D0005 for ₹272. Preview the new cart for approval.

Read the cart
-------------

Prices are read from the catalogue each time. A price sent by a client is ignored.
There are no extra fees. Dishes are prepared in parallel, so the delivery time is
the longest preparation plus one trip. See :doc:`discovery` for travel time.

- ``problems`` must be fixed before ordering. Examples are a restaurant that has
  closed, or a dish that the changed profile no longer allows.
- ``notices`` need the user's agreement. A total above the saved budget is a
  notice, because the user may choose to spend more. So is a restaurant in another
  city, shown with its real delivery time.

Function reference
------------------

.. currentmodule:: twiggy.cart

.. autofunction:: edit_cart

.. autofunction:: view_cart

.. autoexception:: CartError

Checks
------

``tests/test_cart.py`` covers SHOP-05 to SHOP-07, the cart parts of SAFE-02,
SAFE-03 and AUTH-01 to AUTH-05, plus MCP-04 and MCP-05. It includes parallel edits
and a simulated database failure.

.. code-block:: console

   uv run python -m unittest tests.test_cart -v
