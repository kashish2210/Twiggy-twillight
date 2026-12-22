Place an order
==============

``place_order`` turns one approved preview into one simulated order. It takes only
``confirmation_id``. No restaurant is contacted and no money moves.

The steps
---------

1. ``preview_order`` shows the exact order and returns a confirmation ID.
2. The user says yes.
3. ``place_order`` checks everything again and places the order.

Above ₹2,000, step 3 places nothing. The answer has ``"placed": false``, the
amount and a second ``confirmation_id``. The user is asked again, and a second
``place_order`` call with the new ID places the order.

What the answer means
---------------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Answer
     - Meaning
   * - ``placed`` is true
     - ``order`` holds the order ID, the status ``PLACED``, dishes, total, delivery
       estimate and address.
   * - ``placed`` is false
     - Nothing is ordered. A second approval is needed.
   * - An error
     - Nothing is ordered and the cart is unchanged. The message gives the reason.

A denied example: the restaurant closes after the preview. The answer is "Fix the
cart first. The restaurant is closed". See :doc:`approval` for everything that
cancels a confirmation.

If a reply is lost
------------------

Repeat the call with the same ID. If the order was placed, the same order comes
back and nothing new is ordered, even after the five minutes or with a newer cart.
If the first call above ₹2,000 lost its reply, preview the order again.

What is saved
-------------

Placing an order empties the cart and clears its limits. The next cart starts with
the saved profile. The order keeps its dish names, prices and address, even if the
catalogue or the profile changes later.

The approval check, the saved order and the emptied cart are one database
transaction. If any part fails, none of it happens and the approval still works.

Function reference
------------------

.. currentmodule:: twiggy.orders

.. autofunction:: place_order

Checks
------

``tests/test_orders.py`` covers MCP-07, PAY-01 to PAY-07 and the placement parts of
SAFE-02, SHOP-07 and AUTH-05. It includes 20 carts with ten placements each at the
same time, edits and closures during placement, and simulated database failures.

.. code-block:: console

   uv run python -m unittest tests.test_orders -v
